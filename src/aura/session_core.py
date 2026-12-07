"""Single-owner session core: durable audio, serialized commands, bounded inference."""
import datetime
import json
import math
import os
from pathlib import Path
import sqlite3
import threading
import uuid

from aura.metadata import __version__
from aura.audio.recording_session import RecordingSession, write_session_manifest

PROFILES = {"reuse-v1": ("off", "off")}

ACTIVE = {"starting", "recording", "pausing", "paused", "stopping", "draining", "importing", "refining", "exporting"}
CAPTURING = {"recording", "pausing", "paused", "stopping"}


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def default_root():
    return Path(os.environ.get("AURA_DATA_DIR", Path.home() / ".local/share/project-aura")).expanduser()


def options_for(values=None, preferences=None):
    from aura.config import DEFAULT_LIVE_PROMPT
    from aura.asr.models import MODEL_KEYS, PARAKEET, PARAKEET_DEFAULTS
    result = dict(asr_model="breeze", profile="reuse-v1", language="zh", beam_size=5, prompt=DEFAULT_LIVE_PROMPT,
                  hotwords="", punctuation=True, target_dbfs=-20.0, diarization=True, audio_format="m4a",
                  live_segmentation="adaptive", live_max_segment_len_sec=20.0, live_silence_ms=800)
    values = values or {}
    if isinstance(values, dict):
        values = {k: v for k, v in values.items() if k not in ("min_speakers", "max_speakers", "use_exclusive")}
    if not isinstance(values, dict) or set(values) - result.keys():
        raise ValueError("Unknown transcription options")
    preferences = {k: v for k, v in (preferences or {}).items() if k in result}
    selected = values.get("asr_model", preferences.get("asr_model", "breeze"))
    if selected not in MODEL_KEYS:
        raise ValueError("Unknown ASR model")
    result.update(preferences)
    result["profile"] = "reuse-v1"
    if selected == PARAKEET:
        result.update(PARAKEET_DEFAULTS)
        for key, expected in PARAKEET_DEFAULTS.items():
            if key in values and values[key] != expected:
                raise ValueError(f"Parakeet requires {key}={expected!r}; use Breeze for Whisper controls or Chinese.")
    result.update(values)
    if result["profile"] not in PROFILES:
        raise ValueError("Audio profiles have been removed. Omit --profile; AURA uses NVIDIA RE-USE.")
    if result["live_segmentation"] not in ("adaptive", "fixed"):
        raise ValueError("live_segmentation must be adaptive or fixed")
    maximum = result["live_max_segment_len_sec"]
    if type(maximum) not in (float, int) or not math.isfinite(maximum) or not 2 <= maximum <= 30:
        raise ValueError("live_max_segment_len_sec must be between 2 and 30 seconds")
    if type(result["live_silence_ms"]) is not int or not 200 <= result["live_silence_ms"] <= 2000:
        raise ValueError("live_silence_ms must be between 200 and 2000 milliseconds")
    if type(result["beam_size"]) is not int or not 1 <= result["beam_size"] <= 10:
        raise ValueError("beam_size must be between 1 and 10")
    if result["language"] not in (None, "zh", "en"):
        raise ValueError("language must be zh, en, or null for detection")
    if any(type(result[k]) is not bool for k in ("punctuation", "diarization")):
        raise ValueError("Punctuation and diarization must be boolean")
    if type(result["target_dbfs"]) not in (float, int) or not -60 <= result["target_dbfs"] <= -1:
        raise ValueError("target_dbfs must be between -60 and -1")
    if result["audio_format"] not in ("m4a", "wav", "mp3"):
        raise ValueError("Unsupported audio export format")
    # Accept legacy clients/preferences while enforcing the current delivery contract.
    result["audio_format"] = "m4a"
    for key in ("prompt", "hotwords"):
        if not isinstance(result[key], str) or len(result[key]) > 8192:
            raise ValueError(f"Invalid {key}")
    result["denoise"], result["distance"] = PROFILES[result["profile"]]
    return result


class SessionCore:
    def __init__(self, root=None, executor=None, enhancement_worker_factory=None, diarization_factory=None):
        from aura.audio.reuse_policy import POLICIES, SPEECH_GUARD
        self.live_enhancement_policy = os.environ.get('AURA_LIVE_ENHANCEMENT_POLICY', SPEECH_GUARD)
        if self.live_enhancement_policy not in POLICIES:
            raise ValueError('Unsupported AURA_LIVE_ENHANCEMENT_POLICY')
        self.root = Path(root or default_root()).resolve()
        self.root.mkdir(parents=True, mode=0o700, exist_ok=True)
        from aura.audit import AuditRecorder
        self.audit = AuditRecorder(self.root / "audit")
        self.lock = threading.RLock()
        self.changed = threading.Condition(self.lock)
        self.db = sqlite3.connect(self.root / "sessions.sqlite3", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=FULL;
            CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, session TEXT NOT NULL, kind TEXT NOT NULL,
                payload TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued');
            CREATE TABLE IF NOT EXISTS migrations(name TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS commands(id TEXT PRIMARY KEY, command TEXT NOT NULL, result TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS stream_cursors(session TEXT PRIMARY KEY, next_sequence INTEGER NOT NULL);
        """)
        if "progress" not in {r[1] for r in self.db.execute("PRAGMA table_info(events)")}:
            self.db.execute("ALTER TABLE events ADD COLUMN progress INTEGER NOT NULL DEFAULT 0")
        self.db.execute("CREATE INDEX IF NOT EXISTS events_session_progress ON events(session,progress,seq)")
        if not self.db.execute("SELECT 1 FROM migrations WHERE name='nemotron-default-on'").fetchone():
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO preferences VALUES ('diarization', 'true')")
                self.db.execute("DELETE FROM preferences WHERE key IN ('min_speakers','max_speakers','use_exclusive')")
                self.db.execute("INSERT INTO migrations VALUES ('nemotron-default-on')")
        self.sessions = {r["id"]: json.loads(r["data"]) for r in self.db.execute("SELECT * FROM sessions")}
        from aura.diarization.live import LiveDiarization
        self.diarization_factory = diarization_factory or LiveDiarization
        self.diarizers = {}
        self.diarization_starting = set()
        for cursor in self.db.execute('SELECT * FROM stream_cursors'):
            s = self.sessions.get(cursor['session'])
            if s and s.get('stream'):
                s.update(input_sequence=cursor['next_sequence'], samples=cursor['next_sequence'] * 480)
                s['stream']['durable_sequence'] = cursor['next_sequence']
        self.recordings = {}
        self.detectors = {}
        self.producers = set()
        self.enhancers = {}
        self.live_enhancement_slot = threading.Lock()
        self.recoveries = {}
        self.enhancement_worker_factory = enhancement_worker_factory
        self.pool = None
        self.pool_model = None
        self.model_control = None
        self.keep_model = False
        self.model_state = dict(state="unloaded", asr_model=None, error=None)
        self.execute_override = executor
        self.last_event_revision = {}
        self.shutdown = False
        from aura.reuse_live_repair import LiveRepair
        self.live_repair = LiveRepair(self)
        for s in self.sessions.values():
            s["options"]["audio_format"] = "m4a"
            if s["state"] in ACTIVE:
                s["interrupted_state"] = s["state"]
                s["producer_connected"] = False
                s["state"] = "recoverable"
                s["error"] = "Service restarted; preserved audio is ready for recovery"
                self._save(s)
        self.db.execute("UPDATE jobs SET state='queued' WHERE state='running'")
        self.db.commit()
        self.worker = threading.Thread(target=self._work, name="aura-inference", daemon=True)
        self.worker.start()
        self.diarization_thread = threading.Thread(target=self._diarization_work, name="aura-diarization", daemon=True)
        self.diarization_thread.start()
        self.scheduler = threading.Thread(target=self._schedule, name="aura-scheduler", daemon=True)
        self.scheduler.start()
        self.live_repair.start()

    def _schedule(self):
        with self.changed:
            while not self.shutdown:
                timestamp = now()
                for s in self.sessions.values():
                    if s["state"] in ("starting", "recording", "paused") and s.get("stop_at", "9999") <= timestamp:
                        self._request("stop", {"session_id": s["id"]})
                    if s["state"] == "scheduled" and s["start_at"] <= timestamp:
                        try:
                            self._record_available()
                        except ValueError as exc:
                            s.update(state="failed", error=str(exc))
                        else:
                            s["state"] = "starting"
                        self._save(s)
                if not any(s["state"] in CAPTURING or
                           (s["state"] == "failed" and s["producer_connected"])
                           for s in self.sessions.values()):
                    pending = next((s for s in self.sessions.values() if s["state"] == "starting"), None)
                    if pending:
                        pending["state"] = "recording"
                        self._job(pending, "load", prompt=pending["options"]["prompt"], hotwords=pending["options"]["hotwords"])
                        self._save(pending)
                self.changed.wait(.1)

    def _save(self, session, event="session.updated", *, progress=False):
        session["updated_at"] = now()
        data = json.dumps(session, ensure_ascii=False)
        self.db.execute("INSERT OR REPLACE INTO sessions VALUES (?,?)", (session["id"], data))
        snapshot = dict(session)
        if progress:
            for key in ("transcript", "live_text", "segments", "asr_issues"):
                snapshot.pop(key, None)
        # Progress events carry small deltas; transcripts travel only when their revision changes.
        if self.last_event_revision.get(session["id"]) == session["revision"]:
            snapshot.pop("transcript", None)
            snapshot.pop("live_text", None)
        if not progress:
            self.last_event_revision[session["id"]] = session["revision"]
        self.db.execute("INSERT INTO events(session,data,progress) VALUES (?,?,?)",
            (session["id"], json.dumps({"type": event, "session": snapshot}), int(progress)))
        self.db.execute("DELETE FROM events WHERE session=? AND progress=1 AND seq NOT IN "
            "(SELECT seq FROM events WHERE session=? AND progress=1 ORDER BY seq DESC LIMIT 100)",
            (session["id"], session["id"]))
        if session["state"] not in ACTIVE and session["state"] != "scheduled":
            self.db.execute("DELETE FROM events WHERE session=? AND progress=1", (session["id"],))
        self.db.commit()
        with self.changed:
            self.changed.notify_all()

    def _get(self, sid):
        if sid not in self.sessions:
            raise ValueError("Unknown session")
        return self.sessions[sid]

    def _model_available(self):
        if self.model_state["state"] in ("loading", "unloading"):
            raise ValueError("ASR model is loading or unloading; wait for /model status before starting work.")

    def _available(self):
        active = next((s for s in self.sessions.values() if s["state"] in ACTIVE), None)
        if active:
            raise ValueError(f"A recording or transcription job is active ({active['state']}); "
                             f"/attach {active['id']} to inspect or /stop {active['id']} to finish it. "
                             "/quit only detaches; recording continues.")
        self._model_available()

    def _record_available(self):
        if self.model_control:
            raise ValueError("A model change is in progress; wait for /model status before starting a recording.")
        for active in self.sessions.values():
            if active["state"] in ("starting", "recording", "pausing", "paused"):
                raise ValueError(f"A recording is active ({active['state']}); /stop {active['id']} to finish it.")

    def _new(self, args, state):
        from aura.asr.hotwords import validate_cached_context
        options = options_for(args.get("options", {}), self._preferences())
        validate_cached_context(options)
        if args.get("source", "system_microphone") not in ("microphone", "system", "system_microphone"):
            raise ValueError("Unknown capture source")
        sid = str(uuid.uuid4())
        title = args.get("title") or "Meeting"
        if not isinstance(title, str) or len(title) > 200:
            raise ValueError("Title must contain at most 200 characters")
        session = dict(id=sid, title=title, state=state, created_at=now(), options=options,
                       transcript="", live_text="", revision=0, edited=False, samples=0, input_sequence=0,
                       pauses=[], artifacts={}, segments=[], error=None, source=args.get("source", "system_microphone"),
                       capture_location=args.get("capture_location", "server"),
                       capture_backend=args.get("capture_backend", "python"), producer_connected=False)
        session["enhancement"] = dict(strategy="reuse-v1", input_samples=0, processed_samples=0,
                                      policy=self.live_enhancement_policy,
                                      boundaries=[], live_complete=False,
                                      health=dict(status="healthy", reset_count=0), gaps=[])
        self.sessions[sid] = session
        self.directory(sid).mkdir(mode=0o700, parents=True)
        self._save(session)
        return session

    def directory(self, sid):
        if str(uuid.UUID(sid)) != sid:
            raise ValueError("Invalid session ID")
        return self.root / "sessions" / sid

    def _delete_session(self, args, *, preview):
        import shutil
        s = self._get(args["session_id"])
        sid = s["id"]
        if s["state"] not in ("ready", "failed", "recoverable", "cancelled", "deleting") or s.get("producer_connected") or sid in self.producers:
            raise ValueError(f"Session is {s['state']}; /stop {sid} and wait for capture and processing to finish before deleting")
        if self.db.execute("SELECT 1 FROM jobs WHERE session=? AND state='running'", (sid,)).fetchone():
            raise ValueError("A session job is still running; wait before deleting")
        directory = self.directory(sid)
        if directory.is_symlink() or directory.parent.resolve() != self.root / "sessions":
            raise ValueError("Refusing to delete a session directory redirected by a symlink")
        if preview:
            return dict(session_id=sid, title=s["title"], state=s["state"], directory=str(directory),
                        removes="Session directory (audio, transcripts, artifacts), session history, jobs and cached responses",
                        retains="Source media and uploads outside this directory, external exports, backups and operation audit logs",
                        confirm=f"/delete {sid} --confirm {sid}")
        if args.get("confirm") != sid:
            raise ValueError(f"Preview /delete {sid}, then repeat with --confirm {sid}")
        # Persist intent before file removal so failures remain visible and retryable after restart.
        s["state"] = "deleting"
        self._save(s)
        rec = self.recordings.get(sid)
        if rec:
            rec._close()
            self.recordings.pop(sid)
        if directory.exists():
            shutil.rmtree(directory)
        with self.db:
            for table in ("events", "jobs", "stream_cursors"):
                self.db.execute(f"DELETE FROM {table} WHERE session=?", (sid,))
            self.db.execute("DELETE FROM commands WHERE instr(command, ?) > 0 OR instr(result, ?) > 0", (sid, sid))
            self.db.execute("DELETE FROM sessions WHERE id=?", (sid,))
        self.sessions.pop(sid)
        self.detectors.pop(sid, None)
        self.last_event_revision.pop(sid, None)
        self.changed.notify_all()
        return dict(deleted=sid)

    def _job(self, s, kind, **payload):
        options = dict(payload.get("options", s["options"]))
        if kind == 'chunk' and s.get('recovery_active') and 'recovery_language' in s:
            options['language'] = s['recovery_language']
        payload.update(options=options, directory=str(self.directory(s["id"])))
        self.db.execute("INSERT INTO jobs(session,kind,payload) VALUES (?,?,?)", (s["id"], kind, json.dumps(payload)))
        self.db.commit()
        self.changed.notify_all()

    def request(self, command, args=None, request_id=None):
        args = args or {}
        if not isinstance(args, dict):
            raise ValueError("Command arguments must be an object")
        with self.lock:
            signature = json.dumps([command, args], sort_keys=True)
            cache_command = request_id and command not in ("get", "sessions", "capabilities", "export", "preferences.get", "model.status", "delete.preview", "delete")
            if cache_command:
                previous = self.db.execute("SELECT command,result FROM commands WHERE id=?", (request_id,)).fetchone()
                if previous:
                    if previous[0] != signature:
                        raise ValueError("Request ID already used for a different command")
                    return json.loads(previous[1])
            result = self._request(command, args)
            if command not in ("get", "sessions", "capabilities", "preferences.get", "model.status"):
                self.audit.record("session.command", category="session", details={"command": command})
            # Snapshot before returning: callers never share mutable session state.
            result = json.loads(json.dumps(result))
            if cache_command:
                self.db.execute("INSERT INTO commands VALUES (?,?,?)", (request_id, signature, json.dumps(result)))
                self.db.commit()
            return result

    def _preferences(self):
        values = {r[0]: json.loads(r[1]) for r in self.db.execute("SELECT key,value FROM preferences")}
        if "audio_format" in values:
            values["audio_format"] = "m4a"
        if values.get("profile") not in (None, "reuse-v1"):
            previous = values["profile"]
            values["profile"] = "reuse-v1"
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES (?,?)", ("profile", json.dumps("reuse-v1")))
            self.db.commit()
            self.preference_migration = f"Audio profile {previous} migrated to NVIDIA RE-USE."
        return values

    def _request(self, command, args):
        if command == "model.status":
            return dict(self.model_state, default=self._preferences().get("asr_model", "breeze"),
                        kept_loaded=self.keep_model)
        if command in ("model.load", "model.unload"):
            from aura.asr.models import MODEL_KEYS
            if set(args) - {"asr_model"}:
                raise ValueError("Unknown model options")
            self._available()
            key = args.get("asr_model", self._preferences().get("asr_model", "breeze"))
            if key not in MODEL_KEYS:
                raise ValueError("Unknown ASR model")
            self.model_state = dict(state="loading" if command == "model.load" else "unloading",
                                    asr_model=key if command == "model.load" else self.model_state["asr_model"], error=None)
            self.model_control = (command, key)
            self.changed.notify_all()
            return self._request("model.status", {})
        if command == "preferences.get":
            return self._preferences()
        if command == "preferences.set":
            values = {**self._preferences(), **args}
            if 'capture_source' in args and args['capture_source'] not in ('system', 'microphone', 'system_microphone'):
                raise ValueError('Unknown capture source')
            options_for({k: v for k, v in args.items() if k != 'capture_source'}, self._preferences())
            if "audio_format" in args:
                args = {**args, "audio_format": "m4a"}
                values["audio_format"] = "m4a"
            self.db.executemany("INSERT OR REPLACE INTO preferences VALUES (?,?)", [(k, json.dumps(v)) for k, v in args.items()])
            self.db.commit()
            return values
        if command == "capabilities":
            import shutil
            from aura.asr.models import capabilities
            from aura.diarization.nemotron import runtime_python
            return dict(audio_stream_v2=dict(packet_frames=4, window_frames=32), model_control=True, record_stop_at=True, session_delete=True, recover=True, enhancement_recovery=True, recover_language=True, live_enhancement_guard=True, asr_models=capabilities(), diarization={"model": "nvidia/Nemotron-3-Diarization", "default_enabled": True, "streaming": True, "max_speakers": 8,
                        "interpreter_available": runtime_python().is_file(), "runtime_probe": "not_performed",
                        "install": "python3 scripts/setup_nemotron.py"}, protocol=1, service_version=__version__,
                        diagnostics={"data_dir": str(self.root), "service_log": str(self.root / "service.log"),
                                     "capture_log": str(self.root / "capture.log")}, ffmpeg=bool(shutil.which("ffmpeg")), profiles=list(PROFILES), capture_format="s16le/16000/mono", single_owner=True,
                        enhancement_strategy="reuse-v1", enhancement_backends=["nvidia/Real-time_RE-USE", "nvidia/RE-USE"])
        if command == "sessions":
            if args.get("summary"):
                from aura.sdk import session_summary, session_order
                return sorted((session_summary(s) for s in self.sessions.values()), key=session_order, reverse=True)
            return list(reversed(list(self.sessions.values())))
        if command == "get":
            s = self._get(args["session_id"])
            s.setdefault('enhancement', {})['live_repair_work'] = dict(
                active=self.live_repair.active_session == s['id'], paused=self.live_repair.paused and self.live_repair.active_session == s['id'],
                queued=sum(g.get('live_repair') == 'queued' for g in s['enhancement'].get('gaps', [])))
            s["backlog"] = self.db.execute("SELECT count(*) FROM jobs WHERE session=? AND state IN ('queued','running')", (s["id"],)).fetchone()[0]
            counts = dict(self.db.execute("SELECT state,count(*) FROM jobs WHERE session=? AND kind='chunk' GROUP BY state", (s["id"],)).fetchall())
            s["work"] = {k: counts.get(k, 0) for k in ("queued", "running", "done", "failed")}
            if s["state"] == "exporting" and s["options"].get("profile") == "reuse-v1":
                manifest_path = self.directory(s["id"]) / "session.json"
                if manifest_path.exists():
                    manifest = json.loads(manifest_path.read_text())
                    s["enhancement"].update(phase=manifest.get("enhancement_phase", "pending"),
                                             offline_progress=manifest.get("enhancement_progress"))
            return s
        if command in ("delete.preview", "delete"):
            return self._delete_session(args, preview=command == "delete.preview")
        if command in ("record", "schedule"):
            args = {"source": self._preferences().get('capture_source', 'system_microphone'), **args}
            backend = args.get("capture_backend", "python")
            if backend not in ("rust", "python"):
                raise ValueError("Unknown capture backend")
            if backend == "rust" and args.get("capture_location", "server") == "server":
                from aura.native_capture import preflight
                preflight(args.get("source", "system_microphone"))
        if command == "record":
            self._record_available()
            if args.get("source", "system_microphone") not in ("microphone", "system", "system_microphone"):
                raise ValueError("Unknown capture source")
            if args.get("capture_location", "server") not in ("server", "client"):
                raise ValueError("Unknown capture location")
            opts = options_for(args.get("options", {}), self._preferences())
            if opts["profile"] == "rescue-offline":
                raise ValueError("Rescue offline is available for imported audio")
            stop_at = args.get("stop_at")
            if stop_at is not None:
                try:
                    end = datetime.datetime.fromisoformat(stop_at)
                except (TypeError, ValueError) as exc:
                    raise ValueError("stop_at must be a future ISO 8601 time with timezone") from exc
                if end.tzinfo is None or end <= datetime.datetime.now(datetime.timezone.utc):
                    raise ValueError("stop_at must be a future ISO 8601 time with timezone")
                stop_at = end.astimezone(datetime.timezone.utc).isoformat()
            s = self._new(args, "starting")
            if stop_at is not None:
                s["stop_at"] = stop_at
                self._save(s)
            return s
        if command == "schedule":
            if args.get("capture_location", "server") != "server":
                raise ValueError("Scheduled recording requires server-side capture")
            start = datetime.datetime.fromisoformat(args["start_at"])
            end = datetime.datetime.fromisoformat(args["stop_at"])
            if start.tzinfo is None or end.tzinfo is None or start <= datetime.datetime.now(datetime.timezone.utc) or end <= start:
                raise ValueError("Use a future timezone-aware start and a later stop")
            if options_for(args.get("options", {}), self._preferences())["profile"] == "rescue-offline":
                raise ValueError("Offline rescue is an import-only profile")
            s = self._new(args, "scheduled")
            s.update(start_at=start.astimezone(datetime.timezone.utc).isoformat(), stop_at=end.astimezone(datetime.timezone.utc).isoformat())
            self._save(s)
            return s
        if command == "transcribe":
            self._model_available()
            if any(s["state"] in ACTIVE for s in self.sessions.values()):
                raise ValueError("Finish the active recording before importing media")
            path = Path(args["path"]).resolve()
            if not path.is_file():
                raise ValueError("Import file is unavailable on the server")
            s = self._new(args, "importing")
            s["source_path"] = str(path)
            self._job(s, "file", path=str(path), purpose="import")
            self._save(s)
            return s
        s = self._get(args["session_id"])
        if s["state"] == "deleting":
            raise ValueError("Session deletion is incomplete; retry /delete with confirmation")
        if command == "capture.failed":
            message = str(args.get("error", "Capture failed"))[:2000]
            if s["state"] == "failed":
                s["capture_error"] = message
                self._save(s)
                return s
            if s["state"] not in CAPTURING and s["state"] != "starting":
                return s
            self._flush(s)
            if s.get("error"):
                s["capture_error"] = message
            else:
                s["error"] = message
            s["state"] = "failed"
            self._save(s)
            return s
        if command == "producer.open":
            if s["id"] in self.producers or s["state"] != "recording":
                raise ValueError("Session is not accepting a capture producer")
            self.producers.add(s["id"])
            s["producer_connected"] = True
        elif command == "pause":
            if s["state"] not in ("recording", "pausing", "paused"):
                raise ValueError("Pause requires a recording session")
            if s["state"] == "recording":
                s["state"] = "pausing" if s["producer_connected"] or s.get('stream') else "paused"
                s["pauses"].append(dict(started_at=now(), sample=s["samples"]))
                if s["state"] == "paused":
                    self._flush(s, "pause")
        elif command == "producer.paused":
            if s["state"] != "pausing":
                raise ValueError("Session is not pausing")
            self._flush(s, "pause")
            s["capture_paused_ack"] = True
            running = self.db.execute("SELECT count(*) FROM jobs WHERE session=? AND state='running'", (s["id"],)).fetchone()[0]
            if not running and s["options"].get("profile") != "reuse-v1":
                s["state"] = "paused"
        elif command == "resume":
            if s["state"] != "paused":
                raise ValueError("Resume requires a paused session")
            if s["pauses"]:
                s["pauses"][-1]["resumed_at"] = now()
            self.detectors.pop(s["id"], None)
            s["capture_paused_ack"] = False
            s["state"] = "recording"
        elif command == "stop":
            if s["state"] in ("scheduled", "starting"):
                s["state"] = "cancelled"
                self._save(s)
                return s
            if s["state"] in ("ready", "stopping", "draining"):
                return s
            if s["state"] not in ("recording", "paused", "pausing"):
                raise ValueError("Stop requires an active recording")
            s["state"] = "stopping" if s["producer_connected"] or s.get("stream") else "draining"
            if s["state"] == "draining":
                self._flush(s, "stop")
        elif command == "producer.stopped":
            if s["state"] != "stopping":
                raise ValueError("Capture stop acknowledgement requires a stopping session")
            self._flush(s, "stop")
            s["state"] = "draining"
            s["producer_connected"] = False
            self.producers.discard(s["id"])
        elif command == "edit":
            if args.get("revision") != s["revision"]:
                raise ValueError("Transcript changed; reload the current revision before saving")
            text = args.get("text")
            if not isinstance(text, str) or len(text) > 8_000_000:
                raise ValueError("Invalid transcript text")
            self._write_text(s, "transcript.txt", text)
            s.update(transcript=text, revision=s["revision"] + 1, edited=True)
        elif command == "recover":
            self._available()
            if s.get("audio_removed"):
                raise ValueError("Audio was discarded by its owner; recovery is unavailable")
            if s["state"] not in ("ready", "recoverable", "failed") or s.get("source_path"):
                raise ValueError("Recover requires a stopped, saved recording")
            if 'language' in args:
                s['recovery_language'] = options_for({'language': args['language']}, s['options'])['language']
            if s["options"].get("profile") == "reuse-v1":
                if self.db.execute("SELECT count(*) FROM jobs WHERE session=? AND state='running'", (s["id"],)).fetchone()[0]:
                    raise ValueError("A retained job is still stopping; retry recovery after it finishes")
                source = self.directory(s['id']) / '.capture/mixed.pcm'
                if s['enhancement'].get('live_complete') and source.is_file():
                    from aura.reuse_recovery import start_recovery
                    return start_recovery(self, s, source)
                if s["enhancement"].get("live_complete"):
                    from aura.audio.enhancement_health import pending_gaps
                    if pending_gaps(s):
                        raise ValueError('Original audio required to recover enhancement gaps is unavailable; preserve the recording source')
                    pending = self.db.execute("SELECT count(*) FROM jobs WHERE session=? AND kind='chunk' AND state='failed'", (s["id"],)).fetchone()[0]
                    if pending:
                        self._recovery_job_options(s)
                        self.db.execute("UPDATE jobs SET state='queued' WHERE session=? AND kind='chunk' AND state='failed'", (s["id"],))
                        s.update(state="draining", error=None, recovery_active=True)
                        self._save(s)
                        return s
                    exports = self.db.execute("SELECT count(*) FROM jobs WHERE session=? AND kind='export' AND state='failed'", (s["id"],)).fetchone()[0]
                    if not exports:
                        if s["options"].get("diarization") and s.get("diarization", {}).get("state") != "completed":
                            s.update(state="draining", recovery_active=True)
                            s["diarization"] = dict(state="recovering", active=[], processed_sample=0)
                            self._save(s)
                        return s
                    self.db.execute("UPDATE jobs SET state='queued' WHERE session=? AND kind='export' AND state='failed'", (s["id"],))
                    s.update(state="exporting", error=None)
                else:
                    previous = self.enhancers.pop(s["id"], None)
                    if previous and previous.thread.is_alive():
                        raise ValueError("Enhancement is still stopping; retry recovery shortly")
                    s.update(state="draining", error=None)
                    s['recovery_active'] = True
                    if s['options'].get('diarization') and s.get('diarization', {}).get('state') != 'completed':
                        s['diarization'] = dict(state='recovering', active=[], processed_sample=0)
                    manifest_path = self.directory(s["id"]) / "session.json"
                    if s["id"] not in self.recordings and manifest_path.exists():
                        self.recordings[s["id"]] = RecordingSession(self.directory(s["id"]), json.loads(manifest_path.read_text()))
                    s["enhancement"].pop("error", None)
                    self.db.execute("UPDATE jobs SET state='queued' WHERE session=? AND kind='chunk' AND state='failed'", (s["id"],))
                    self._recovery_job_options(s)
                    self._flush(s, "stop")
                self._save(s)
                return s
            rows = self.db.execute("SELECT * FROM jobs WHERE session=? AND kind='chunk' AND state IN ('failed','queued') ORDER BY id", (s["id"],)).fetchall()
            if not rows and s["state"] == "ready" and s["transcript"].strip() and s.get("diarization", {}).get("state") != "failed":
                return s
            from aura.audio.recording_session import recover_recording_session
            if s["id"] in self.recordings:
                paths = self.recordings.pop(s["id"]).finalize(keep_pcm=True)
            elif s["artifacts"].get("wav") and Path(s["artifacts"]["wav"]).is_file():
                paths = {"mixed": Path(s["artifacts"]["wav"])}
            elif s["artifacts"].get("m4a"):
                paths = {"mixed": Path(s["artifacts"]["m4a"])}
            else:
                paths = recover_recording_session(self.directory(s["id"]) / "session.json", keep_pcm=True)
            self._recover_unqueued_audio(s, paths["mixed"])
            rows = self.db.execute("SELECT * FROM jobs WHERE session=? AND kind='chunk' AND state IN ('failed','queued') ORDER BY id", (s["id"],)).fetchall()
            s["artifacts"][paths["mixed"].suffix.lstrip(".")] = str(paths["mixed"])
            previous_error = s.get("error")
            if not s.get("asr_issues"):
                for event in self.db.execute("SELECT data FROM events WHERE session=? ORDER BY seq", (s["id"],)):
                    snapshot = json.loads(event[0]).get("session", {})
                    if snapshot.get("state") == "failed" and snapshot.get("error"):
                        previous_error = snapshot["error"]
                        break
            for row in rows:
                payload = json.loads(row["payload"])
                if not Path(payload["path"]).exists():
                    payload["path"] = str(paths["mixed"])
                    self.db.execute("UPDATE jobs SET payload=? WHERE id=?", (json.dumps(payload), row["id"]))
                if row["state"] == "failed" and not any(i["job_id"] == row["id"] for i in s.get("asr_issues", [])):
                    self._issue(s, row, payload, previous_error or "Previously failed chunk")
                self.db.execute("UPDATE jobs SET state='queued' WHERE id=?", (row["id"],))
            previous_diarizer = self.diarizers.pop(s["id"], None)
            if previous_diarizer:
                previous_diarizer.close()
            s.update(state="draining", recovery_active=True)
            if s["options"].get("diarization", False):
                s["diarization"] = {"state": "recovering", "active": [], "processed_sample": 0}
        elif command == "refine":
            self._available()
            if s.get("audio_removed"):
                raise ValueError("Audio was discarded by its owner; refinement is unavailable")
            if s["state"] not in ("ready", "recoverable", "failed"):
                raise ValueError("Refine requires a saved recording")
            path = s["artifacts"].get("m4a") or s["artifacts"].get("wav") or s.get("source_path")
            if not path:
                from aura.audio.recording_session import recover_recording_session
                paths = recover_recording_session(self.directory(s["id"]) / "session.json")
                path = str(paths["mixed"])
                s["artifacts"][paths["mixed"].suffix.lstrip(".")] = path
            s["state"] = "refining"
            refine_options = options_for(args.get("options", {}), self._preferences())
            self._job(s, "file", path=path, purpose="refine", options=refine_options)
        elif command == "export":
            fmt = args.get("format", "txt")
            if fmt == "txt":
                text = s["transcript"]
                return {"name": f'{s["id"]}.txt', "text": text + ("\n" if text and not text.endswith("\n") else "")}
            if fmt in ("refined", "recovered"):
                if fmt == "recovered":
                    path = s["artifacts"].get("recovered.txt")
                    if not path:
                        raise ValueError("Run recovery before exporting recovered text")
                    return {"path": path}
                path = s["artifacts"].get("refined.txt")
                if not path:
                    raise ValueError("Run refinement before exporting refined text")
                return {"path": path}
            if fmt == "json":
                return {"name": f'{s["id"]}.json', "text": json.dumps(s, ensure_ascii=False, indent=2)}
            if fmt in ("wav", "mp3"):
                raise ValueError("Recording audio export uses M4A; select format=m4a")
            if fmt != "m4a" or fmt not in s["artifacts"]:
                raise ValueError("Requested audio artifact is not available")
            return {"path": s["artifacts"][fmt]}
        else:
            raise ValueError(f"Unknown command: {command}")
        self._save(s)
        return s

    def _recovery_job_options(self, s):
        if 'recovery_language' not in s:
            return
        for row in self.db.execute("SELECT id,payload FROM jobs WHERE session=? AND kind='chunk' AND state IN ('failed','queued')", (s['id'],)).fetchall():
            payload = json.loads(row['payload'])
            payload['options']['language'] = s['recovery_language']
            self.db.execute('UPDATE jobs SET payload=? WHERE id=?', (json.dumps(payload), row['id']))

    def _issue(self, s, row, payload, error):
        issues = s.setdefault("asr_issues", [])
        issue = next((i for i in issues if i["job_id"] == row["id"]), None)
        if issue is None:
            issue = dict(job_id=row["id"], start_sample=payload["start"],
                         end_sample=payload["end"], error=str(error)[:2000])
            issues.append(issue)
        issue.update(status="pending", last_error=str(error)[:2000])

    def _recover_unqueued_audio(self, s, path):
        """Re-segment the durable suffix which never became a chunk job."""
        import wave
        import numpy as np
        from aura.audio.vad import SileroStreamVAD, SpeechIntervals
        from aura.config import CHUNK_SIZE
        path = Path(path)
        if path.suffix == ".m4a":
            import subprocess
            decoded = self.directory(s["id"]) / "recovery-input.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path),
                            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(decoded)], check=True)
            path = decoded
        if path.suffix not in (".wav", ".pcm"):
            raise ValueError("Unsupported retained audio for recovery")
        ends = [json.loads(r[0])["end"] for r in self.db.execute(
            "SELECT payload FROM jobs WHERE session=? AND kind='chunk'", (s["id"],))]
        start = max(ends, default=0)
        is_pcm = path.suffix == ".pcm"
        with (path.open("rb") if is_pcm else wave.open(str(path))) as audio:
            if not is_pcm and (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, 16000):
                raise ValueError("Recovery audio must be mono PCM16 at 16 kHz")
            total = path.stat().st_size // 2 if is_pcm else audio.getnframes()
            s["samples"] = total
            s["input_sequence"] = total // CHUNK_SIZE
            if start >= total:
                return
            try:
                vad = SileroStreamVAD()
            except Exception:
                import webrtcvad
                vad = webrtcvad.Vad(3)
            intervals = SpeechIntervals(CHUNK_SIZE,
                max_seconds=s["options"].get("live_max_segment_len_sec", 12),
                silence_ms=s["options"].get("live_silence_ms", 800),
                segmentation=s["options"].get("live_segmentation", "fixed"))
            intervals.position = start
            if is_pcm:
                audio.seek(start * 2)
            else:
                audio.setpos(start)
            def enqueue(chunk):
                if chunk is not None and chunk.start_sample < total:
                    self._job(s, "chunk", path=str(path), start=chunk.start_sample,
                        end=min(chunk.end_sample, total), terminal=chunk.terminal,
                        split_reason="recovery")
            read = (lambda: audio.read(CHUNK_SIZE * 2)) if is_pcm else (lambda: audio.readframes(CHUNK_SIZE))
            while raw := read():
                raw = raw.ljust(CHUNK_SIZE * 2, b"\0")
                enqueue(intervals.push(np.frombuffer(raw, dtype="<i2"), vad.is_speech(raw, 16000)))
            enqueue(intervals.finish("stop"))

    def _write_text(self, s, name, text):
        path = self.directory(s["id"]) / name
        temp = path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8") as f:
            f.write(text + ("\n" if text and not text.endswith("\n") else ""))
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        s["artifacts"][name] = str(path)

    def _write_search_artifacts(self, s):
        from dataclasses import asdict
        from aura.ui.transcript_io import prepare_transcript, write_json_file
        directory = self.directory(s["id"])
        manifest_path = directory / "session.json"
        manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {
            "schema_version": 1, "meeting_id": s["id"], "status": "ready",
            "workflow": "import", "source_path": s.get("source_path"), "audio_tracks": {},
            "started_at": s["created_at"], "ended_at": now(),
        }
        prepared = prepare_transcript(s["transcript"], enable_punctuation=False, enable_glossary_correction=False)
        write_json_file(directory / "prepared_transcript.json", asdict(prepared))
        write_json_file(directory / "segments.json", {"segments": s.get("segments", []),
            "audio_path": s.get("source_path") or s["artifacts"].get("m4a") or s["artifacts"].get("wav")})
        manifest.update(title=s["title"], prepared_transcript="prepared_transcript.json",
                        transcript_sha256=prepared.content_sha256, audio_profile=s["options"]["profile"],
                        asr_model=s["options"].get("asr_model", "breeze"), runtime=s.get("runtime"),
                        diarization=s.get("diarization"),

                        live_enhancement_policy=s.get('enhancement', {}).get('policy', 'reference-v1'),
                        enhancement_gaps=s.get('enhancement', {}).get('gaps', []))
        write_session_manifest(manifest_path, manifest)

    def ingest(self, sid, sequence, pcm, tracks):
        import numpy as np
        from aura.audio.vad import SileroStreamVAD, SpeechIntervals
        from aura.config import SAMPLE_RATE, CHUNK_SIZE
        with self.lock:
            s = self._get(sid)
            if s["state"] not in ("recording", "pausing", "stopping") or (s["state"] == "pausing" and s.get("capture_paused_ack")):
                raise ValueError("Session is not accepting audio")
            if sequence != s["input_sequence"]:
                raise ValueError("Audio sequence mismatch; reconnect using the session snapshot")
            if not tracks or len(set(tracks)) != len(tracks) or "mixed" not in tracks or set(tracks) - {"mixed", "microphone", "system"}:
                raise ValueError("Invalid audio tracks")
            if len(pcm) != CHUNK_SIZE * 2 * len(tracks):
                raise ValueError("Audio frames must contain 30 ms of 16 kHz signed 16-bit PCM per track")
            if sid not in self.recordings:
                rec = RecordingSession.start(self.directory(sid), recording_name=sid, capture_mode=s["source"], sample_rate=SAMPLE_RATE, sample_width=2)
                rec.manifest["meeting_id"] = sid
                if s["options"].get("profile") == "reuse-v1":
                    rec.manifest["enhancement_delivery_mode"] = "live-pcm"
                write_session_manifest(rec.manifest_path, rec.manifest)
                self.recordings[sid] = rec
            data = {track: pcm[i * CHUNK_SIZE * 2:(i + 1) * CHUNK_SIZE * 2] for i, track in enumerate(tracks)}
            rec = self.recordings[sid]
            rec.append_pcm(data)
            if s["options"].get("profile") == "reuse-v1":
                rec.checkpoint()
                s["samples"] += CHUNK_SIZE
                s["input_sequence"] += 1
                samples = np.frombuffer(data["mixed"], dtype="<i2").astype(np.float32)
                s["audio_level"] = min(1.0, float(np.sqrt(np.mean(samples ** 2))) / 32768)
                self._start_enhancer(s)
                if s["input_sequence"] % 34 == 0:
                    self._save(s, progress=True)
                return {"state": s["state"], "input_sequence": s["input_sequence"]}
            if sid not in self.detectors:
                try:
                    vad = SileroStreamVAD()
                    s["vad_backend"] = "silero-v6"
                except Exception as exc:
                    import webrtcvad
                    vad = webrtcvad.Vad(3)
                    s["vad_backend"] = "webrtc-fallback"
                    s["warning"] = str(exc)
                intervals = SpeechIntervals(CHUNK_SIZE,
                    max_seconds=s["options"].get("live_max_segment_len_sec", 12.0),
                    silence_ms=s["options"].get("live_silence_ms", 800),
                    segmentation=s["options"].get("live_segmentation", "fixed"))
                intervals.position = s["samples"]
                self.detectors[sid] = (vad, intervals, {"misses": 0})
            vad, intervals, stats = self.detectors[sid]
            try:
                speech = vad.is_speech(data["mixed"], SAMPLE_RATE)
            except Exception as exc:
                import webrtcvad
                vad = webrtcvad.Vad(3)
                self.detectors[sid] = (vad, intervals, stats)
                s.update(vad_backend="webrtc-fallback", warning=str(exc))
                speech = vad.is_speech(data["mixed"], SAMPLE_RATE)
            if getattr(vad, "guard_used", False) is True:
                s["vad_backend"] = "silero-v6+webrtc-guard"
            stats["misses"] = 0 if speech else stats["misses"] + 1
            from aura.audio.meeting_distance import meeting_distance_policy_for
            from aura.audio.vad import should_treat_frame_as_speech
            policy = meeting_distance_policy_for(s["options"]["distance"])
            samples = np.frombuffer(data["mixed"], dtype="<i2")
            rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
            s["audio_level"] = min(1.0, rms / 32768)
            speech = should_treat_frame_as_speech(speech, rms,
                intervals.active, stats["misses"], policy.live_energy_gate_rms, (policy.live_energy_bridge_ms + 29) // 30)
            signal = s.setdefault("capture_signal", {"peak_rms": 0.0, "speech_frames": 0})
            signal["peak_rms"] = max(signal["peak_rms"], rms)
            signal["speech_frames"] += int(speech)
            if signal["speech_frames"]:
                s.pop("capture_warning", None)
            elif s["samples"] + CHUNK_SIZE >= SAMPLE_RATE * 10:
                s["capture_warning"] = (
                    "Audio received, but no speech detected; no audio sent to ASR."
                    if signal["peak_rms"] >= 80 else
                    "No audible input detected. Check playback, mute, and the selected audio source."
                )
            chunk = intervals.push(samples, speech)
            s["samples"] += CHUNK_SIZE
            self.changed.notify_all()
            s["input_sequence"] += 1
            if chunk:
                self._enqueue_chunk(s, chunk)
            # PCM is journaled continuously; snapshots are checkpointed once per second.
            if s["input_sequence"] % 34 == 0:
                self._save(s, progress=True)
            return {"state": s["state"], "input_sequence": s["input_sequence"]}

    def _enqueue_chunk(self, s, chunk):
        self.recordings[s["id"]].checkpoint()
        s["last_split"] = dict(reason=chunk.split_reason, start_sample=chunk.start_sample,
                               end_sample=chunk.end_sample, terminal=chunk.terminal)
        self._job(s, "chunk", path=str(self.directory(s["id"]) / ".capture/mixed.pcm"),
                  start=chunk.start_sample, end=chunk.end_sample, terminal=chunk.terminal,
                  split_reason=chunk.split_reason)

    def _start_enhancer(self, s):
        if s["id"] not in self.enhancers:
            s["enhancement"].update(input_samples=0, processed_samples=0, completed_boundaries=0, live_complete=False)
            from aura.reuse_capture import ReuseCapture
            self.enhancers[s["id"]] = ReuseCapture(self, s["id"])

    def _flush(self, s, reason="flush"):
        if s["options"].get("profile") == "reuse-v1":
            enhancement = s["enhancement"]
            boundary = dict(sample=s["samples"], action="stop" if reason == "stop" else "pause")
            if not enhancement["boundaries"] or enhancement["boundaries"][-1] != boundary:
                enhancement["boundaries"].append(boundary)
            self._start_enhancer(s)
            return
        detector = self.detectors.pop(s["id"], None)
        if detector:
            chunk = detector[1].finish(reason)
            if chunk:
                self._enqueue_chunk(s, chunk)

    def disconnected(self, sid, generation=None):
        with self.lock:
            if self.shutdown:
                return
            s = self._get(sid)
            if generation is not None and s.get("stream", {}).get("generation") != generation:
                return
            self.producers.discard(sid)
            s["producer_connected"] = False
            if s.get("stream") and s["state"] in ("recording", "pausing", "paused", "stopping"):
                s["warning"] = "Capture disconnected; waiting for durable audio replay"
                self._save(s)
                return
            if s["state"] in ("recording", "pausing", "stopping"):
                self._flush(s)
                stopping = s["state"] == "stopping"
                s["state"] = "draining" if stopping else "paused"
                s["warning"] = "Capture producer disconnected; accepted audio is draining" if stopping else "Capture producer disconnected; resume explicitly"
            self._save(s)

    def events(self, sid=None, after=0):
        with self.changed:
            rows = self.db.execute("SELECT * FROM events WHERE seq>? AND (? IS NULL OR session=?) ORDER BY seq LIMIT 100", (after, sid, sid)).fetchall()
            return [dict(seq=r["seq"], **json.loads(r["data"])) for r in rows]

    def _execute(self, kind, payload):
        if self.execute_override:
            return self.execute_override(kind, payload)
        model_key = payload.get("options", {}).get("asr_model", "breeze")
        if kind != "export" and self.pool is not None and self.pool_model != model_key:
            self.keep_model = False
            self.pool.shutdown()
            self.pool = None
        if kind != "export":
            self.pool_model = model_key
        if self.pool is None:
            from aura.worker import InferenceWorker
            self.pool = InferenceWorker()
        from aura.session_runtime import execute
        return self.pool.submit(execute, kind, payload).result()

    def _control_model(self, command, key):
        try:
            if command == "model.load":
                result = self._execute("load", {"options": options_for({"asr_model": key})})
                with self.changed:
                    self.model_control = None
                    self.keep_model = True
                    self.model_state = dict(state="loaded", asr_model=key, runtime=result, error=None)
                    self.db.execute("INSERT OR REPLACE INTO preferences VALUES (?,?)", ("asr_model", json.dumps(key)))
                    self.db.commit()
            else:
                if self.pool:
                    self.pool.shutdown()
                with self.changed:
                    self.model_control = None
                    self.pool = None
                    self.keep_model = False
                    self.model_state = dict(state="unloaded", asr_model=None, error=None)
        except Exception as exc:
            if self.pool:
                self.pool.shutdown()
            with self.changed:
                self.model_control = None
                self.pool = None
                self.keep_model = False
                self.model_state = dict(state="error", asr_model=key, error=str(exc))
        finally:
            with self.changed:
                self.changed.notify_all()

    def _enhanced_job_ready(self, row):
        session = self.sessions[row["session"]]
        if row["kind"] != "chunk" or session["options"].get("profile") != "reuse-v1":
            return True
        # A restarted consumer truncates and deterministically regenerates its
        # journal. Do not let retained ASR jobs read an incomplete replay prefix.
        payload = json.loads(row['payload'])
        if payload.get('enhancement_gap_id'):
            return True  # Recovery flushes and fsyncs the exact range before enqueue.
        return payload["end"] <= session["enhancement"].get("processed_samples", 0)

    def _work(self):
        while True:
            with self.changed:
                if self.shutdown:
                    break
                control = self.model_control
            if control:
                self._control_model(*control)
                continue
            with self.changed:
                if self.shutdown:
                    break
                # A control request may arrive between the two lock acquisitions.
                if self.model_control:
                    continue
                row = next((r for r in self.db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY id")
                    if self.sessions[r["session"]]["state"] not in ("paused", "pausing", "recoverable", "failed", "deleting")
                    and self._enhanced_job_ready(r)), None)
                finalizing = next((s for s in self.sessions.values()
                                   if s["state"] == "draining" and self._can_finalize(s)
                                   and not self.db.execute("SELECT 1 FROM jobs WHERE session=? AND state IN ('queued', 'running') LIMIT 1",
                                                           (s["id"],)).fetchone()), None)
                if finalizing is None and not row:
                    if self.pool and not self.keep_model and not any(s["state"] in ACTIVE for s in self.sessions.values()):
                        self.pool.shutdown()
                        self.pool = None
                        self.model_state = dict(state="unloaded", asr_model=None, error=self.model_state.get("error"))
                    self.changed.wait(0.2)
                    continue
                if finalizing is None:
                    if row["kind"] != "export" and (self.pool is None or self.pool_model != json.loads(row["payload"])["options"].get("asr_model", "breeze")):
                        self.model_state = dict(state="loading", asr_model=json.loads(row["payload"])["options"].get("asr_model", "breeze"), error=None)
                    self.db.execute("UPDATE jobs SET state='running' WHERE id=?", (row["id"],))
                    self.db.commit()
            if finalizing is not None:
                self._finalize(finalizing)
                continue
            try:
                if row["kind"] == "load":
                    self._start_diarization(self.sessions[row["session"]])
                result = self._execute(row["kind"], json.loads(row["payload"]))
                with self.changed:
                    s = self.sessions[row["session"]]
                    if row["kind"] != "export":
                        self.model_state = dict(state="loaded", asr_model=json.loads(row["payload"])["options"].get("asr_model", "breeze"),
                                                runtime=result.get("runtime", result if row["kind"] == "load" else {}), error=None)
                    if "runtime" in result:
                        s["runtime"] = result["runtime"]
                    if row["kind"] == "load":
                        s["runtime"] = result
                    elif row["kind"] == "chunk":
                        text = result["text"].strip()
                        payload = json.loads(row['payload'])
                        if payload.get('enhancement_gap_id') and not text:
                            from aura.asr.models import ASROutputError
                            raise ASROutputError('Recovered speech produced no ASR text; original audio retained')
                        if text:
                            s.pop("capture_warning", None)
                            from aura.asr.file_pipeline import format_timestamp
                            from dataclasses import asdict
                            from aura.review import ReviewSegment
                            segment = asdict(ReviewSegment(
                                f'live-{result["start_sample"]}', round(result["start_sample"] / 16),
                                round(result["end_sample"] / 16), text))
                            segments = s.setdefault("segments", [])
                            if (s.get("recovery_active") or payload.get('enhancement_gap_id') or
                                    any(g['reason'] == 'live_repair' for g in s.get('enhancement', {}).get('gaps', []))):
                                segments[:] = [x for x in segments if x["segment_id"] != segment["segment_id"]]
                                segments.append(segment)
                                segments.sort(key=lambda x: x["start_ms"])
                                s["live_text"] = "".join(f'[{format_timestamp(x["start_ms"] / 1000)}] {x["text"]}\n' for x in segments)
                            else:
                                segments.append(segment)
                                s["live_text"] += f'[{format_timestamp(result["start_sample"] / 16000)}] {text}\n'
                            if not s["edited"]:
                                s["transcript"] = s["live_text"]
                                s["revision"] += 1
                            self._label_live(s)
                            self._write_text(s, "live.txt", s["live_text"])
                        for gap in s.get('enhancement', {}).get('gaps', []):
                            if gap['id'] == payload.get('enhancement_gap_id'):
                                gap['status'] = 'resolved'
                        from aura.reuse_live_repair import resolve_live_gaps
                        resolve_live_gaps(s)
                        for issue in s.get("asr_issues", []):
                            if issue["job_id"] == row["id"]:
                                issue["status"] = "resolved"
                    elif row["kind"] == "export":
                        s["artifacts"]["m4a"] = result["path"]
                        from aura.audio.enhancement_health import pending_gaps
                        if not pending_gaps(s) and not self._pending_audio(s):
                            from aura.audio.retention import complete_recording_m4a
                            def persist_audio(output):
                                s["artifacts"].pop("wav", None)
                                s["artifacts"].pop("mp3", None)
                                s["artifacts"]["m4a"] = str(output)
                                s["delivery_committed"] = True
                                self._save(s)
                            complete_recording_m4a(self.directory(s["id"]) / "session.json",
                                                   result["path"], persist=persist_audio)
                        s["state"] = "ready"
                    else:
                        purpose = json.loads(row["payload"])["purpose"]
                        if 'diarization' in result:
                            key = 'refined_diarization' if purpose == 'refine' else 'diarization'
                            s[key] = result['diarization']
                            self._write_text(s, key + '.json', json.dumps(result.get('speaker_turns', [])))
                            if purpose == 'refine' and result['diarization']['state'] == 'completed':
                                s['diarization'] = dict(result['diarization'], superseded_by='refined_diarization')
                        self._write_text(s, "refined.txt" if purpose == "refine" else "transcript.txt", result["text"])
                        if purpose == "import":
                            if not s["edited"]:
                                s["transcript"] = result["text"]
                            s["segments"] = result.get("segments", [])
                            s["revision"] += 1
                            if s["edited"]:
                                self._write_text(s, "transcript.txt", s["transcript"])
                        else:
                            from aura.ui.transcript_io import write_json_file
                            write_json_file(self.directory(s["id"]) / "refined_segments.json", result.get("segments", []))
                        self._write_search_artifacts(s)
                        s["state"] = "ready"
                        if purpose == "refine" and not s.get("source_path"):
                            audio = s["artifacts"].get("wav") or s["artifacts"].get("m4a")
                            if audio:
                                s["state"] = "exporting"
                                self._job(s, "export", path=audio)
                    self.db.execute("UPDATE jobs SET state='done' WHERE id=?", (row["id"],))
                    if s["state"] == "pausing" and s.get("capture_paused_ack"):
                        s["state"] = "paused"
                    self._save(s)
            except Exception as exc:
                with self.changed:
                    s = self.sessions[row["session"]]
                    from aura.asr.models import ASROutputError
                    payload = json.loads(row["payload"])
                    if row["kind"] == "chunk":
                        self._issue(s, row, payload, exc)
                    if row["kind"] == "chunk" and isinstance(exc, ASROutputError):
                        self.db.execute("UPDATE jobs SET state='failed' WHERE id=?", (row["id"],))
                        if s["state"] == "pausing" and s.get("capture_paused_ack"):
                            s["state"] = "paused"
                        self._save(s)
                        continue
                    if row["kind"] == "load":
                        s["warning"] = f"ASR startup failed; captured audio is retained: {exc}"
                        self.model_state = dict(state="error", asr_model=payload["options"].get("asr_model", "breeze"), error=str(exc))
                        self.db.execute("UPDATE jobs SET state='failed' WHERE id=?", (row["id"],))
                        self._save(s)
                        continue
                    s.update(state="failed", error=s.get("error") or str(exc))
                    if row["kind"] != "export":
                        self.keep_model = False
                        self.model_state = dict(state="error", asr_model=json.loads(row["payload"])["options"].get("asr_model", "breeze"), error=str(exc))
                    self.db.execute("UPDATE jobs SET state='failed' WHERE id=?", (row["id"],))
                    self._save(s)

    def _can_finalize(self, s):
        if s["options"].get("diarization", False) and s.get("diarization", {}).get("state") not in ("completed", "failed"):
            return False
        if s.get('enhancement', {}).get('recovery_scanning'):
            return False
        if self.live_repair.active_session == s['id']:
            return False
        return s["options"].get("profile") != "reuse-v1" or s["enhancement"].get("live_complete")

    def _finalize(self, s):
        try:
            from aura.reuse_recovery import resolve_scanned_gaps
            with self.changed:
                resolve_scanned_gaps(s)
                rec = self.recordings.pop(s["id"], None)
            if rec:
                if s["options"].get("profile") == "reuse-v1":
                    rec.manifest["enhancement_strategy"] = "reuse-v1"
                    journal = ".capture/enhanced.pcm"
                    if rec.manifest.get("enhancement_delivery_mode") == "live-pcm":
                        rec.manifest["reuse_delivery"] = dict(journal=journal, samples=s["samples"], repairs=[])
                    rec.manifest.setdefault("audio_cleanup_pending", []).append(journal)
                paths = rec.finalize(keep_pcm=True)
                with self.changed:
                    s["artifacts"]["wav"] = str(paths["mixed"])
            with self.changed:
                self._finish_finalization(s)
        except Exception as exc:
            with self.changed:
                s.update(state="failed", error=str(exc))
                self._save(s)

    def _finish_finalization(self, s):
        self._write_text(s, "live.txt", s["live_text"])
        self._write_text(s, "transcript.txt", s["transcript"])
        self._write_search_artifacts(s)
        manifest_path = self.directory(s["id"]) / "session.json"
        manifest = json.loads(manifest_path.read_text())
        if delivery := manifest.get("reuse_delivery"):
            repairs = []
            for row in self.db.execute("SELECT payload FROM jobs WHERE session=? AND kind='chunk' AND state='done' ORDER BY id", (s["id"],)):
                payload = json.loads(row["payload"])
                if payload.get("enhancement_gap_id"):
                    repairs.append(dict(start=payload["start"], end=payload["end"],
                                        path=str(Path(payload["path"]).relative_to(manifest_path.parent))))
            delivery["repairs"] = repairs
            write_session_manifest(manifest_path, manifest)
        finished_diarizer = self.diarizers.pop(s["id"], None)
        if finished_diarizer:
            finished_diarizer.close()
        s["state"] = "ready"
        if s.pop("recovery_active", False):
            self._write_text(s, "recovered.txt", s["live_text"])
            if not any(i["status"] == "pending" for i in s.get("asr_issues", [])):
                if s.get("error"):
                    s["recovered_error"] = s.pop("error")
                s["error"] = None
        # Recovery also reaches this path after the original recorder is gone.
        if s["artifacts"].get("wav") or s["artifacts"].get("m4a"):
            s["state"] = "exporting"
            self._job(s, "export", path=s["artifacts"].get("wav") or s["artifacts"]["m4a"])
        self._save(s)

    def _pending_audio(self, s):
        return (any(i["status"] == "pending" for i in s.get("asr_issues", [])) or
                (s["options"].get("diarization", False) and s.get("diarization", {}).get("state") != "completed"))

    def _start_diarization(self, s):
        sid = s["id"]
        with self.changed:
            if not s["options"].get("diarization", False) or sid in self.diarizers or sid in self.diarization_starting:
                return
            self.diarization_starting.add(sid)
            s["diarization"] = dict(state='loading', active=[], processed_sample=0)
            self._save(s, progress=True)
            source = self.directory(sid) / '.capture/mixed.pcm'
            media = False
            if s.get('recovery_active') and not source.is_file():
                source = Path(s['artifacts'].get('m4a') or s['artifacts']['wav'])
                media = True
        try:
            diarizer = self.diarization_factory(self.directory(sid), source, media=media)
            with self.changed:
                self.diarizers[sid] = diarizer
                s['diarization'] = dict(diarizer.status)
                s['artifacts']['diarization.jsonl'] = str(diarizer.output)
                self._save(s, progress=True)
        except Exception as exc:
            with self.changed:
                s['diarization'] = dict(state='failed', active=[], processed_sample=0, error=str(exc))
                self._save(s)
            raise
        finally:
            with self.changed:
                self.diarization_starting.discard(sid)

    def _label_live(self, s):
        from aura.diarization.live import label_segments
        from aura.asr.file_pipeline import format_timestamp
        diarizer = self.diarizers.get(s['id'])
        if not diarizer or s['edited']:
            return
        if label_segments(s['segments'], diarizer.turns, diarizer.status['processed_sample'], diarizer.finalized):
            s['live_text'] = ''.join(
                f"[{format_timestamp(x['start_ms'] / 1000)}] " +
                (f"{x['speaker']}: " if x.get('speaker', 'SPEAKER_UNKNOWN') != 'SPEAKER_UNKNOWN' else '') +
                x['text'] + '\n' for x in s['segments'])
            s['transcript'] = s['live_text']
            s['revision'] += 1
            self._write_text(s, 'live.txt', s['live_text'])
            return True
        return False

    def _diarization_work(self):
        while True:
            with self.changed:
                if self.shutdown:
                    return
                recover = next((s for s in self.sessions.values() if s['state'] in ('recording', 'pausing', 'paused', 'stopping', 'draining') and
                    s['options'].get('diarization', False) and s.get('diarization', {}).get('state') == 'recovering'), None)
                work = next(((sid, d) for sid, d in self.diarizers.items() if
                    self.sessions[sid]['state'] in ('recording', 'pausing', 'paused', 'stopping', 'draining') and
                    self.sessions[sid].get('diarization', {}).get('state') not in ('completed', 'failed')), None)
                if not work and not recover:
                    stale = [sid for sid in self.diarizers if self.sessions[sid]['state'] in ('failed', 'recoverable', 'ready', 'cancelled', 'deleting')]
                    for sid in stale:
                        self.diarizers.pop(sid).close()
                    self.changed.wait(.1)
                    continue
            if recover:
                try:
                    self._start_diarization(recover)
                except Exception:
                    pass
                continue
            sid, diarizer = work
            try:
                with self.changed:
                    s = self.sessions[sid]
                    final = s['state'] == 'draining'
                    if final and sid in self.recordings:
                        self.recordings[sid].checkpoint()
                    available = s['samples'] if diarizer.media else (diarizer.source.stat().st_size // 2 if diarizer.source.exists() else 0)
                event = diarizer.advance(available, final)
                with self.changed:
                    if event is None:
                        self.changed.wait(.05)
                        continue
                    s['diarization'] = dict(diarizer.status,
                        lag_seconds=max(0, (s['samples'] - diarizer.status['processed_sample']) / 16000),
                        recovering=bool(s.get('recovery_active')))
                    changed = self._label_live(s)
                    self._save(s, event='diarization.updated', progress=not changed)
                    if event['done']:
                        diarizer.close()
            except Exception as exc:
                with self.changed:
                    self.sessions[sid]['diarization'].update(state='failed', error=str(exc), active=[])
                    self._save(self.sessions[sid])
                diarizer.close()

    def close(self):
        with self.changed:
            self.shutdown = True
            self.changed.notify_all()
        self.diarization_thread.join()
        for diarizer in self.diarizers.values():
            diarizer.close()
        self.diarizers.clear()
        self.live_repair.close()
        for enhancer in self.enhancers.values():
            enhancer.close()
        for recovery in self.recoveries.values():
            recovery.close()
        if self.pool:
            self.pool.shutdown()
        self.worker.join()
        self.scheduler.join()
        with self.lock:
            for sid, rec in self.recordings.items():
                rec._close()
                self.sessions[sid]["interrupted_state"] = self.sessions[sid]["state"]
                self.sessions[sid]["state"] = "recoverable"
                self._save(self.sessions[sid])
            self.db.close()
