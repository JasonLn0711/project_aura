from tests.fake_diarization import FakeDiarization
import json
import multiprocessing
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from reuse_fixtures import SessionCore
from aura.sdk import AuraClient


def fake_inference(kind, payload):
    if kind == "load":
        return {"model": "test-double", "device": "test"}
    if kind == "chunk":
        return dict(text="測試逐字稿", start_sample=payload["start"], end_sample=payload["end"])
    if kind == "export":
        from aura.session_runtime import execute
        return execute(kind, payload)
    return {"text": "精修版本", "segments": [], "diarization": {"state": "completed"}}


class Speech:
    def is_speech(self, *args):
        return True


def test_server(root, exporting=None, release_export=None):
    from aura.service import serve
    def inference(kind, payload):
        if kind == "export" and exporting is not None and not exporting.is_set():
            exporting.set()
            if not release_export.wait(12):
                raise TimeoutError("Test never released export")
        return fake_inference(kind, payload)
    with patch("aura.audio.vad.SileroStreamVAD", return_value=Speech()):
        serve(root, core=SessionCore(root, executor=inference, diarization_factory=FakeDiarization))


def wait_state(client, sid, state):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        s = client.request("get", {"session_id": sid})
        if s["state"] == state:
            return s
        if s["state"] == "failed":
            raise AssertionError(s["error"])
        time.sleep(0.02)
    raise AssertionError(f"Expected {state}, got {s['state']}")


class SharedSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.core = SessionCore(self.root, executor=fake_inference, diarization_factory=FakeDiarization)

    def tearDown(self):
        self.core.close()
        self.tmp.cleanup()

    def test_oversized_context_preserves_loaded_model_without_creating_sessions(self):
        import datetime
        from types import SimpleNamespace
        from huggingface_hub.errors import LocalEntryNotFoundError
        from aura.asr.hotwords import validate_cached_context
        from aura.config import MODEL_ID

        self.core.pool = Mock()
        self.core.keep_model = True
        self.core.model_state = dict(state="loaded", asr_model="breeze", error=None)
        before = self.core.request("model.status")
        start = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)
        media = self.root / "input.wav"
        media.touch()
        tokenizer = SimpleNamespace(encode=lambda text: SimpleNamespace(ids=list(text)))
        with patch("huggingface_hub.hf_hub_download", return_value="cached-tokenizer") as cached, \
                patch("tokenizers.Tokenizer.from_file", return_value=tokenizer):
            validate_cached_context(dict(prompt="", hotwords="a" * 199))  # Exactly 200 tokens.
            for command, args in (
                ("record", {}),
                ("schedule", dict(start_at=start.isoformat(), stop_at=(start + datetime.timedelta(hours=1)).isoformat())),
                ("transcribe", dict(path=str(media))),
            ):
                with self.subTest(command=command), self.assertRaisesRegex(ValueError, "201 tokens"):
                    self.core.request(command, dict(args, options=dict(asr_model="breeze", prompt="", hotwords="a" * 200)))
            cached.assert_called_with(MODEL_ID, "tokenizer.json", local_files_only=True)
            cached.reset_mock()
            validate_cached_context(dict(asr_model="parakeet-tdt-0.6b-v2"))
            cached.assert_not_called()
            cached.side_effect = LocalEntryNotFoundError("not cached")
            validate_cached_context(dict(hotwords="a" * 200))
        self.assertEqual(self.core.request("sessions"), [])
        self.assertEqual(self.core.request("model.status"), before)
        self.assertEqual(self.core.db.execute("SELECT count(*) FROM jobs").fetchone()[0], 0)
        self.core.pool.shutdown.assert_not_called()

    def test_shared_preferences_validate_and_survive_restart(self):
        self.core.request("preferences.set", {"profile": "reuse-v1", "hotwords": "AURA"})
        with self.assertRaises(ValueError):
            self.core.request("preferences.set", {"beam_size": 0})
        self.core.close()
        self.core = SessionCore(self.root, executor=fake_inference, diarization_factory=FakeDiarization)
        sid = self.record()
        self.assertEqual(self.core.request("get", {"session_id": sid})["options"]["profile"], "reuse-v1")

    def test_legacy_audio_preferences_select_m4a(self):
        for fmt in ("wav", "mp3"):
            self.assertEqual(self.core.request("preferences.set", {"audio_format": fmt})["audio_format"], "m4a")
            self.assertEqual(self.core.request("preferences.get")["audio_format"], "m4a")

    def test_schedule_without_confirmation_and_legacy_false_field(self):
        import datetime
        start = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)
        s = self.core.request("schedule", {"start_at": start.isoformat(), "stop_at": (start + datetime.timedelta(hours=1)).isoformat()})
        self.assertEqual(s["state"], "scheduled")
        s = self.core.request("record", {"consent": False, "capture_location": "client"})
        self.assertEqual(s["state"], "starting")

    def record(self):
        s = self.core.request("record", {"capture_location": "client", "options": {"audio_format": "wav"}})
        wait_state(self.core, s["id"], "recording")
        return s["id"]

    def test_record_stop_deadline_validation_persistence_and_auto_stop(self):
        import datetime
        for value in ("bad", "2020-01-01T00:00:00+08:00", "2099-01-01T00:00:00", 123):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "future ISO 8601"):
                self.core.request("record", {"stop_at": value})
        self.assertEqual(self.core.request("sessions"), [])
        end = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))) + datetime.timedelta(days=1)
        s = self.core.request("record", dict(capture_location="client", stop_at=end.isoformat()))
        sid = s["id"]
        expected = end.astimezone(datetime.timezone.utc).isoformat()
        self.assertEqual(s["stop_at"], expected)
        saved = json.loads(self.core.db.execute("SELECT data FROM sessions WHERE id=?", (sid,)).fetchone()[0])
        self.assertEqual(saved["stop_at"], expected)
        wait_state(self.core, sid, "recording")
        self.core.request("producer.open", {"session_id": sid})
        with self.assertRaisesRegex(ValueError, f"/attach {sid}.*?/stop {sid}"):
            self.core.request("model.load", {"asr_model": "breeze"})
        with patch("aura.session_core.now", return_value=expected):
            with self.core.changed:
                self.core.changed.notify_all()
            wait_state(self.core, sid, "stopping")
            self.core.request("producer.stopped", {"session_id": sid})
            wait_state(self.core, sid, "ready")

    def test_next_recording_accepts_pcm_while_previous_wav_and_asr_are_blocked(self):
        from threading import Event
        from aura.audio.recording_session import RecordingSession

        finalizing, finish_wav = Event(), Event()
        finalize = RecordingSession.finalize
        a = self.record()
        self.core.request("producer.open", {"session_id": a})
        first_pcm = b"\xe8\x03" * 480
        second_pcm = b"\xd0\x07" * 480
        self.core.ingest(a, 0, first_pcm, ["mixed"])

        def blocked_finalize(recording, **kwargs):
            if recording.session_dir == self.core.directory(a):
                finalizing.set()
                if not finish_wav.wait(5):
                    raise TimeoutError("Test never released WAV finalization")
            return finalize(recording, **kwargs)

        with patch.object(RecordingSession, "finalize", blocked_finalize):
            try:
                self.assertEqual(self.core.request("stop", {"session_id": a})["state"], "stopping")
                b = self.record_pending()
                self.assertEqual(self.core.request("get", {"session_id": b})["state"], "starting")
                with self.assertRaisesRegex(ValueError, "A recording is active"):
                    self.record_pending()
                self.core.request("producer.stopped", {"session_id": a})
                self.assertTrue(finalizing.wait(5))
                wait_state(self.core, b, "recording")
                self.core.request("producer.open", {"session_id": b})
                self.assertEqual(self.core.ingest(b, 0, second_pcm, ["mixed"])["input_sequence"], 1)
                for sid, pcm in ((a, first_pcm), (b, second_pcm)):
                    journal = self.core.directory(sid) / ".capture/mixed.pcm"
                    self.assertEqual(journal.read_bytes(), pcm)
                    self.core.request("edit", {"session_id": sid, "revision": 0, "text": sid})
                self.core.request("stop", {"session_id": b})
                self.core.request("producer.stopped", {"session_id": b})
            finally:
                finish_wav.set()
            for sid in (a, b):
                saved = wait_state(self.core, sid, "ready")
                self.assertEqual(saved["transcript"], sid)
                self.assertTrue(Path(saved["artifacts"]["m4a"]).is_relative_to(self.core.directory(sid)))

    def record_pending(self):
        return self.core.request("record", {"capture_location": "client"})["id"]

    def test_live_segmentation_options_schedule_and_legacy_sessions(self):
        import datetime
        from aura.session_core import options_for
        defaults = options_for()
        self.assertEqual((defaults["live_segmentation"], defaults["live_max_segment_len_sec"],
                          defaults["live_silence_ms"]), ("adaptive", 20, 800))
        for key, values in (("live_max_segment_len_sec", [True, "20", float("nan"), float("inf"), 1, 31]),
                            ("live_silence_ms", [True, 800.0, 199, 2001]),
                            ("live_segmentation", [None, "semantic"])):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.core.request("record", {"options": {key: value}})
        start = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)
        selected = dict(live_segmentation="fixed", live_max_segment_len_sec=12, live_silence_ms=800)
        scheduled = self.core.request("schedule", dict(start_at=start.isoformat(),
            stop_at=(start + datetime.timedelta(hours=1)).isoformat(), options=selected))
        self.core.request("preferences.set", dict(live_max_segment_len_sec=30, live_silence_ms=2000))
        self.core.close()
        self.core = SessionCore(self.root, executor=fake_inference, diarization_factory=FakeDiarization)
        saved = self.core.request("get", {"session_id": scheduled["id"]})
        self.assertEqual({key: saved["options"][key] for key in selected}, selected)

        sid = self.record()
        # Simulate a pre-upgrade session without the new option fields.
        for key in selected:
            self.core.sessions[sid]["options"].pop(key)
        with patch("aura.audio.vad.SileroStreamVAD", return_value=Speech()):
            self.core.ingest(sid, 0, bytes(960), ["mixed"])
        from test_asr_recovery import wait_for
        wait_for(self.core, sid, lambda item: item["enhancement"]["processed_samples"] == 480)
        interval = self.core.detectors[sid][1]
        self.assertEqual((interval.segmentation, interval.max_samples, interval.silence_limit),
                         ("fixed", 12 * 16000, 12800))

    def test_adaptive_session_flushes_pause_and_stop_tails(self):
        sid = self.record()
        self.core.request("producer.open", {"session_id": sid})
        with patch("aura.audio.vad.SileroStreamVAD", return_value=Speech()):
            self.core.ingest(sid, 0, bytes(960), ["mixed"])
            from test_asr_recovery import wait_for
            wait_for(self.core, sid, lambda item: item["enhancement"]["processed_samples"] == 480)
            self.assertEqual(self.core.detectors[sid][1].segmentation, "adaptive")
            self.core.request("pause", {"session_id": sid})
            s = self.core.request("producer.paused", {"session_id": sid})
            s = wait_for(self.core, sid, lambda item: item.get("last_split", {}).get("reason") == "pause")
            self.assertEqual(s["last_split"], dict(reason="pause", start_sample=0,
                                                 end_sample=480, terminal=True))
            wait_state(self.core, sid, "paused")
            wait_state(self.core, sid, "paused")
            self.core.request("resume", {"session_id": sid})
            self.core.ingest(sid, 1, bytes(960), ["mixed"])
            self.core.request("stop", {"session_id": sid})
            s = self.core.request("producer.stopped", {"session_id": sid})
            s = wait_for(self.core, sid, lambda item: item.get("last_split", {}).get("reason") == "stop")
            self.assertEqual(s["last_split"], dict(reason="stop", start_sample=480,
                                                 end_sample=960, terminal=True))
        wait_state(self.core, sid, "ready")
        payloads = [json.loads(r[0]) for r in self.core.db.execute(
            "SELECT payload FROM jobs WHERE session=? AND kind='chunk' ORDER BY id", (sid,))]
        self.assertEqual([p["split_reason"] for p in payloads], ["pause", "stop"])

    def test_cross_client_pause_resume_stop_preserves_samples_and_edits(self):
        sid = self.record()
        self.core.request("producer.open", {"session_id": sid})
        with patch("aura.audio.vad.SileroStreamVAD", return_value=Speech()):
            for seq in range(4):
                self.core.ingest(sid, seq, b"\x01\x00" * 480, ["mixed"])
            self.core.request("pause", {"session_id": sid})
            self.core.request("producer.paused", {"session_id": sid})
            with self.assertRaisesRegex(ValueError, "not accepting audio"):
                self.core.ingest(sid, 4, bytes(960), ["mixed"])
            s = self.core.request("get", {"session_id": sid})
            self.core.request("edit", dict(session_id=sid, revision=s["revision"], text="使用者的文字\n  保留空白"))
            wait_state(self.core, sid, "paused")
            self.core.request("resume", {"session_id": sid})
            self.core.ingest(sid, 4, bytes(960), ["mixed"])
        self.core.request("stop", {"session_id": sid})
        self.core.request("producer.stopped", {"session_id": sid})
        s = wait_state(self.core, sid, "ready")
        self.assertEqual(s["samples"], 2400)
        self.assertEqual(s["transcript"], "使用者的文字\n  保留空白")
        from aura.audio.normalization import probe_duration_seconds
        self.assertAlmostEqual(probe_duration_seconds(s["artifacts"]["m4a"]), 2400 / 16000, delta=0.1)
        self.assertNotIn("wav", s["artifacts"])
        self.assertFalse(list(self.core.directory(sid).glob("*.wav")))
        self.assertNotIn("refined.txt", s["artifacts"])
        self.core.request("refine", {"session_id": sid})
        s = wait_state(self.core, sid, "ready")
        self.assertEqual(s["transcript"], "使用者的文字\n  保留空白")
        self.assertEqual(Path(s["artifacts"]["refined.txt"]).read_text(encoding="utf-8"), "精修版本\n")
        self.assertEqual(self.core.request("export", {"session_id": sid, "format": "refined"})["path"], s["artifacts"]["refined.txt"])
        payload = json.loads(self.core.db.execute("SELECT payload FROM jobs WHERE session=? AND kind='file'", (sid,)).fetchone()[0])
        self.assertEqual(payload["path"], s["artifacts"]["m4a"])

    def test_multitrack_recording_keeps_only_mixed_m4a_and_updates_locators(self):
        sid = self.record()
        with patch("aura.audio.vad.SileroStreamVAD", return_value=Speech()):
            for seq in range(4):
                self.core.ingest(sid, seq, bytes(960 * 3), ["mixed", "microphone", "system"])
        self.core.request("stop", {"session_id": sid})
        s = wait_state(self.core, sid, "ready")
        directory = self.core.directory(sid)
        self.assertEqual(s["options"]["audio_format"], "m4a")
        self.assertEqual([p.name for p in directory.glob("*.m4a")], [f"{sid}.m4a"])
        self.assertFalse(list(directory.rglob("*.wav")))
        self.assertFalse(list(directory.rglob("*.pcm")))
        manifest = json.loads((directory / "session.json").read_text())
        self.assertEqual(manifest["audio_tracks"], {"mixed": f"{sid}.m4a"})
        self.assertEqual(json.loads((directory / "segments.json").read_text())["audio_path"], s["artifacts"]["m4a"])
        for fmt in ("wav", "mp3"):
            with self.assertRaisesRegex(ValueError, "M4A"):
                self.core.request("export", {"session_id": sid, "format": fmt})

    def test_failed_export_preserves_wav_and_recovery_retries_retention(self):
        attempts = 0
        def execute(kind, payload):
            nonlocal attempts
            if kind == "export":
                attempts += 1
                if attempts == 1:
                    raise RuntimeError("Encoder unavailable")
            return fake_inference(kind, payload)
        self.core.execute_override = execute
        sid = self.record()
        with patch("aura.audio.vad.SileroStreamVAD", return_value=Speech()):
            self.core.ingest(sid, 0, bytes(960), ["mixed"])
        self.core.request("stop", {"session_id": sid})
        failed = wait_state(self.core, sid, "failed")
        self.assertTrue(Path(failed["artifacts"]["wav"]).is_file())
        self.core.request("recover", {"session_id": sid})
        saved = wait_state(self.core, sid, "ready")
        self.assertTrue(Path(saved["artifacts"]["m4a"]).is_file())
        self.assertFalse(list(self.core.directory(sid).glob("*.wav")))
        self.assertEqual(attempts, 2)

    def test_request_replay_cannot_duplicate_recording_or_change_payload(self):
        a = self.core.request("record", {"consent": True}, request_id="same")
        b = self.core.request("record", {"consent": True}, request_id="same")
        self.assertEqual(a, b)
        with self.assertRaises(ValueError):
            self.core.request("record", {"consent": False}, request_id="same")
        self.assertEqual(len(self.core.request("sessions")), 1)

    def test_stale_editor_revision_is_rejected(self):
        sid = self.record()
        self.core.request("edit", dict(session_id=sid, revision=0, text="first"))
        with self.assertRaisesRegex(ValueError, "Transcript changed"):
            self.core.request("edit", dict(session_id=sid, revision=0, text="overwrite"))

    def test_rescue_and_frame_validation(self):
        with self.assertRaises(ValueError):
            self.core.request("record", {"options": {"profile": "rescue-offline"}})
        sid = self.record()
        with self.assertRaises(ValueError):
            self.core.ingest(sid, 0, b"broken", ["mixed"])
        with self.assertRaises(ValueError):
            self.core.ingest(sid, 1, bytes(960), ["mixed"])

    def test_failed_disk_write_does_not_claim_saved_edit(self):
        sid = self.record()
        with patch.object(self.core, "_write_text", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.core.request("edit", dict(session_id=sid, revision=0, text="important"))
        self.assertEqual(self.core.request("get", {"session_id": sid})["revision"], 0)

    def test_restart_retains_session_identity_and_recovery_status(self):
        sid = self.record()
        with patch("aura.audio.vad.SileroStreamVAD", return_value=Speech()):
            self.core.ingest(sid, 0, bytes(960), ["mixed"])
        self.core.close()
        self.core = SessionCore(self.root, executor=fake_inference, diarization_factory=FakeDiarization)
        s = self.core.request("get", {"session_id": sid})
        self.assertEqual(s["state"], "recoverable")
        self.core.request("refine", {"session_id": sid})
        saved = wait_state(self.core, sid, "ready")
        self.assertTrue(Path(saved["artifacts"]["m4a"]).is_file())
        self.assertFalse(list(self.core.directory(sid).rglob("*.wav")))


class TransportTests(unittest.TestCase):
    def test_real_transport_two_clients_audio_and_export(self):
        with tempfile.TemporaryDirectory() as root:
            process = multiprocessing.get_context("spawn").Process(target=test_server, args=(root,))
            process.start()
            try:
                path = Path(root) / "connection.json"
                for _ in range(150):
                    if path.exists():
                        break
                    time.sleep(0.05)
                connection = json.loads(path.read_text(encoding="utf-8"))
                with AuraClient(connection) as gui, AuraClient(connection) as cli:
                    s = gui.request("record", {"capture_location": "client", "options": {"audio_format": "wav"}})
                    sid = s["id"]
                    wait_state(cli, sid, "recording")
                    gui.open_audio(sid, ["mixed"])
                    gui.send_audio(sid, 0, bytes(960))
                    cli.request("pause", {"session_id": sid})
                    gui.request("producer.paused", {"session_id": sid})
                    wait_state(cli, sid, "paused")
                    cli.request("stop", {"session_id": sid})
                    gui.request("producer.stopped", {"session_id": sid})
                    wait_state(cli, sid, "ready")
                    target = Path(root) / "export.txt"
                    progress = []
                    cli.download(sid, "txt", target, on_progress=lambda done,total: progress.append((done,total)))
                    self.assertEqual(progress[-1], (target.stat().st_size, None))
                    media = Path(root) / "upload.wav"
                    media.write_bytes(bytes(44))
                    uploaded = []
                    remote = cli.upload(media, on_progress=lambda done,total: uploaded.append((done,total)))
                    self.assertEqual(Path(remote).read_bytes(), media.read_bytes())
                    self.assertEqual(uploaded[-1], (44,44))
                    self.assertIn("測試", target.read_text(encoding="utf-8"))
                    with self.assertRaises(ValueError):
                        cli.download(sid, "txt", target)
                # Exercise the real detached producer control loop with a synthetic device.
                import threading
                import numpy as np
                from aura.producer import capture
                class Device:
                    def read_tracks(self):
                        time.sleep(.03)
                        return {"mixed": np.ones(480, dtype=np.int16)}
                    def close(self):
                        pass
                def open_device(_mode, *, before_start=None):
                    if before_start:
                        before_start(["mixed"])
                    return Device()
                errors = []
                with AuraClient(connection) as controller:
                    sid = controller.request("record", {"capture_location": "client", "options": {"audio_format": "wav"}})["id"]
                    wait_state(controller, sid, "recording")
                    def run_capture():
                        try:
                            capture(sid)
                        except Exception as exc:
                            errors.append(exc)
                    with patch("aura.producer.AuraClient", side_effect=lambda *a, **k: AuraClient(connection)), patch("aura.audio.inputs.open_audio_reader", side_effect=open_device), patch.dict(os.environ, {"AURA_DATA_DIR": root}):
                        thread = threading.Thread(target=run_capture, daemon=True)
                        thread.start()
                        for _ in range(100):
                            if controller.request("get", {"session_id": sid})["samples"] >= 480:
                                break
                            time.sleep(.02)
                        controller.request("pause", {"session_id": sid})
                        paused = wait_state(controller, sid, "paused")
                        self.assertGreater(paused["samples"], 0)
                        time.sleep(.1)
                        self.assertEqual(controller.request("get", {"session_id": sid})["samples"], paused["samples"])
                        controller.request("resume", {"session_id": sid})
                        time.sleep(.2)
                        controller.request("stop", {"session_id": sid})
                        wait_state(controller, sid, "ready")
                        thread.join(5)
                        self.assertFalse(thread.is_alive())
                        self.assertEqual(errors, [])
                from websockets.sync.client import connect
                with self.assertRaises(Exception):
                    connect(connection["url"], additional_headers={"Authorization": "Bearer wrong"}, proxy=None)
            finally:
                process.terminate()
                process.join(10)
                if process.is_alive():
                    process.kill()
                    process.join()
                process.close()
