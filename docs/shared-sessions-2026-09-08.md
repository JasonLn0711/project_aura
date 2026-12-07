# Shared GUI, terminal, and SSH sessions

See the [complete C4 model](architecture/c4/README.md) for the current process,
component, data-store and deployment views, including interactive navigation
and downloadable SVG/PNG diagrams.

> Audio-processing update, 2026-10-17: the [RE-USE C4 architecture](architecture/reuse-c4.md) supersedes the selectable enhancement profiles and ClearVoice integration described below. Earlier dated decisions and evaluation evidence are preserved as history.

October 18 follow-up: [speech-suppression diagnosis and recovery](audit-events/2026-10-18-reuse-speech-guard/audit-event.md)
records live-only speech protection, bounded repair and retained-audio completion.
The linked audit records the release behavior at the time. Current recording
exports normalize and encode the live RE-USE journal after the stop boundary.

AURA now runs one session service per operating-system account. The desktop and
terminal use `aura.sdk.AuraClient` for the same sessions, settings, revision
checks, exports, and recording controls. Closing a client detaches it. An
explicit Stop finalizes the recording. The Python service and Rust capture helper belong to the
`project_aura` repository.

The GUI banner, window title, footer, CLI welcome, and `aura --version` share
`aura.metadata.__version__`. The repository bump script synchronizes package,
metadata, lockfile, README version, and release-candidate markers.

## Install and operate

```bash
make setup-app
uv run --no-sync aura --version
uv run --no-sync aura                  # interactive terminal with slash commands
uv run --no-sync aura gui              # desktop; project-aura is also supported
uv run --no-sync aura sessions
uv run --no-sync aura record --source microphone --detach
uv run --no-sync aura attach SESSION_ID
uv run --no-sync aura pause SESSION_ID
uv run --no-sync aura unpause SESSION_ID
uv run --no-sync aura stop SESSION_ID
uv run --no-sync aura refine SESSION_ID
uv run --no-sync aura export SESSION_ID --format refined --output refined.txt
uv run --no-sync aura export SESSION_ID --format txt --output meeting.txt
uv run --no-sync aura transcribe meeting.wav --profile light
```

Use `/help` in the interactive terminal to see one command per line with a
short English description. The list shares descriptions with Tab completion,
including session controls, output files, model controls and service features.
Add `--help` to a recording or session command for its arguments, for example
`/record --help`. Display toggles show their `on|off` values directly in the list.
The interface provides command completion and a transcript that updates above
the prompt. `/status` prints the current state; `/graphs on|off` controls the
compact audio and pending-work history. `/animations on|off` enables or freezes
the owl for the current CLI process; live status continues to update. It owns transcription operations; an LLM agent is a separate
product work package.

`aura schedule --start-at 2026-10-01T09:00:00+08:00 --stop-at
2026-10-01T10:00:00+08:00 --source microphone` schedules capture on
the service host. The service must remain running.

After `/stop`, use `/record` to reserve the next session. The new capture
starts after the previous producer releases its audio sources and acknowledges
its final frame. It can save audio while the previous session finishes RE-USE,
transcription, or export. Each session keeps separate audio and transcript
files. ASR and export jobs share a serial inference queue, so live text may lag
when earlier work is still running.
Stop drains pending frames and flushes the live RE-USE stream. Export uses
the completed enhanced PCM, including completed repair ranges. Unresolved
gaps keep the original audio available for recovery.

To start immediately and stop at a specified time, use
`/record --source system --model breeze --stop-at "2026-10-01T19:00:00+08:00"`.
Choose a future ISO 8601 timestamp including the timezone; `+08:00` is Taiwan
time. The deadline is saved with the session and uses the same stop handling
as scheduled recordings. Recognition/finalization can continue after capture
stops. The capture scheduler checks deadlines independently of the inference
queue. An older service is rejected before starting a timed recording;
finish active work and restart the service to activate this capability.

`/quit` and terminal closure detach without stopping recording. If `/model`
reports active work, use `/sessions` and `/attach SESSION_ID` to inspect it,
then `/stop SESSION_ID` when you intend to end capture. Wait for finalization
before switching models. Preserve the full hotword file and use a prioritized
copy if the combined prompt and vocabulary exceeds the 200-token budget.

uv manages Python dependencies and the environment. FFmpeg, PortAudio system
libraries, NVIDIA drivers, and OpenSSH are installed through the operating
system. Install uv before setup. Startup uses `--no-sync` so the chosen profile
stays intact; update dependencies deliberately through `uv sync --locked` with
the same extras. Stop active sessions and the service before changing its environment.

## Delete saved sessions

Inside the interactive `aura` prompt, use slash commands directly; do not
prepend `uv run --no-sync aura`. List sessions, then preview the target:

```text
/sessions
/delete SESSION_ID
```

The preview shows the title, state, server-side session directory, removed and
retained data, and an exact confirmation command. To permanently delete it,
repeat the full UUID as confirmation:

```text
/delete SESSION_ID --confirm FULL_SESSION_UUID
```

`SESSION_ID` selects the target; replace `FULL_SESSION_UUID` with the complete
UUID shown by the preview. `/delete` requires an explicit target even when a
session is attached. `/delete --help` displays the command options.

From a shell, use `uv run --no-sync aura delete SESSION_ID` with the same
confirmation flag. A unique prefix can select the preview target; confirmation
must always match the full UUID. `--json` supports scripts. The shared service
exposes `delete.preview` with `session_id`, and `delete` with `session_id` plus
`confirm` containing that same full UUID. Older services fail visibly before
deletion; finish active work before restarting the service to activate support.

Deletion removes the owned session directory, including audio, transcripts and
artifacts, along with session history, jobs and cached responses referencing
that session. External source media, shared uploads, separately exported files,
backups and operation audit logs remain. This is logical deletion, not secure
erasure of SQLite free pages or storage backups.

Only `ready`, `failed`, `recoverable` and `cancelled` sessions are deletable.
Active or paused work, connected capture producers and running jobs block
deletion. Stop a scheduled session to cancel it first. Stop recording and wait
for processing before deletion; the service rechecks these conditions at
confirmation time. A failed filesystem operation leaves a visible `deleting`
session with its queued work disabled. Retry the same confirmed command after
resolving the filesystem error, including after a service restart. Some files
may already have been removed; deletion cannot be undone.

The CLI detaches when its selected session is deleted. No actual saved session
is deleted merely by installing this feature or requesting a preview.

The [September 14 Planning note](https://github.com/JasonLn0711/planning-everything-track/blob/main/weeks/2026-W38/days/2026-09-14.md#aura-interactive-session-deletion--first-principle)
records the operator clarification and its evidence boundary: documenting or
testing the workflow does not authorize deletion of a real saved session.

The [December 7 closeout](audit-events/2026-12-07-transcript-archive/audit-event.md#course-session-closeout)
records a course session whose transcript was exported before authorized audio
removal. The operator checked the session directory and the native capture
directory separately.

## Adaptive live segmentation

New recordings use adaptive endpointing and display completed recognition
results. With the default 20-second maximum, the first 10 seconds require an
800 ms pause. Between 10 and 20 seconds, the required pause decreases linearly
to 400 ms. Continuous speech reaches a forced boundary at 20 seconds, rounded
up to the next 30 ms audio frame. This boundary retains the unfinished-phrase
marker for punctuation. Audio capture and source timestamps remain continuous.
Silence alone does not create periodic recognition jobs; pause and stop flush
the remaining speech interval.

```bash
# Adaptive defaults, also accepted by /record in the interactive workspace.
uv run --no-sync aura record --segmentation adaptive --max-segment-seconds 20 --silence-ms 800
# Restore the previous fixed endpointing behavior.
uv run --no-sync aura record --segmentation fixed --max-segment-seconds 12 --silence-ms 800
```

Both `record` and `schedule` accept these flags. The shared SDK option names
are `live_segmentation`, `live_max_segment_len_sec`, and `live_silence_ms`.
Maximum segment length accepts finite values from 2 to 30 seconds; silence
accepts integer values from 200 to 2000 ms. Adaptive mode starts reducing the
silence threshold halfway through the configured maximum and reaches half
the configured silence at the maximum. Fixed mode keeps the silence threshold
constant. Service preferences supply omitted values, and each new session
freezes its effective options. GUI recordings use the same service defaults.
Imported-file transcription does not use this live segmentation policy.

Existing sessions without these options retain fixed 12-second / 800 ms
behavior. `/inspect` shows effective stored options and `last_split` with the
reason, source sample range, and terminal marker. Reasons are `silence`,
`max_duration`, `pause`, `stop`, or `flush` for other lifecycle flushes. Each
persisted chunk job also retains its split reason.

Finish active work before restarting the service to activate updated code.
The initial adaptive settings are engineering defaults, not measured quality
or latency improvements. Recognition and queue time add to the segment wait;
the maximum is not a display deadline. Real classroom-audio acceptance remains
a separate validation step. The design follows the gradually reduced silence
threshold principle documented in [Microsoft's time segmentation
strategy](https://learn.microsoft.com/en-us/cpp/cognitive-services/speech/microsoft-cognitiveservices-speech-namespace).

## Resume history and diagnose sessions

```bash
uv run --no-sync aura resume --all       # searchable picker on this service
uv run --no-sync aura resume --last      # most recently updated session
uv run --no-sync aura resume SESSION_ID  # full UUID or unique UUID prefix
uv run --no-sync aura inspect SESSION_ID
uv run --no-sync aura doctor
uv run --no-sync aura --ssh gpu-host resume --all
uv run --no-sync aura --json resume --all
uv run --no-sync aura --json inspect SESSION_ID
```

`resume` with no arguments opens the same picker as `resume --all`. History
includes sessions created through the GUI, CLI, or SDK on the selected service.
Each operating-system account and `AURA_DATA_DIR` owns its history; an SSH host
selects that remote service. The current checkout folder does not filter history.
The picker searches titles and IDs. Arrow keys move through a bounded list,
Enter opens the selected workspace, and Escape cancels. Rows show session ID,
state, last update, and title. Duplicate titles remain distinguishable by ID.
UUID prefixes must resolve uniquely; ambiguous prefixes list matching full IDs.

Reopening restores the saved transcript and follows new updates while retaining
the session's recording state. Use `/unpause` to restart a paused recording.
Completed, failed, and recoverable sessions open for inspection and available
exports; fresh capture begins through `/record`. `/resume` and `/attach` switch
workspaces, and `/quit` or `/detach` leave capture under explicit `/stop` control.
`--last` selects the most recently updated session, with UUID as a stable tie
breaker. Choose either an explicit ID or `--last`.

**CLI migration from v1.16.0:** scripts that used `aura resume ID` to restart
capture now use `aura unpause ID`. The SDK/service `resume` operation and GUI
pause/resume button retain their recording behavior. `aura attach ID` retains
its transcript-following behavior. Existing `sessions` API responses remain
available; the new SDK requests summary rows for history navigation.

The interactive workspace prints a saved error when it changes. `/status`
includes that error; `/inspect [ID]` shows timestamps, capture source and location,
work counts, and artifact paths. `/doctor` reports client and running-service
versions, existing capabilities, and log locations. Older services report
`unknown` version, and a mismatch is visible at startup. Diagnostics use the
normal connection flow, including service startup when needed. Finish active
recordings and jobs before restarting an older service to load updated code.
The service's version is independent of the CLI's `aura --version` output.

Global `--ssh` and `--json` options precede the command. JSON output contains
session snapshots for explicit selections and summary arrays for picker modes.
Redirected/noninteractive resume follows the same selection rules using plain
output, so scripts receive data without an interactive picker. Diagnostics
report connection and dependency metadata; physical device capture and model
inference have their own validation paths. The lab PC's reported zero-audio
failure can be inspected by its saved ID before selecting a device-specific fix.

## Saved capture source — November 5

CLI `record` and `schedule` use the service's saved `capture_source` preference
when `--source` is omitted. Existing installations without that preference keep
`system_microphone`. An explicit `--source system`, `--source microphone` or
`--source system_microphone` overrides the preference. SDK operators can set it
through `preferences.set` with `{"capture_source": "system"}`; invalid values
are rejected. The GUI independently restores and saves its source dropdown on
the presenting computer.

GX10's November 5 repair saved `system` for the service and GUI because the
requested operating scope uses desktop audio only. The HDMI monitor was detected
and exercised with real playback, recording, transcription and M4A export.
For an interactive local session, `/record` now uses that saved choice; explicit
`/record --source system` remains available. Start desktop playback to supply
audio; an idle or suspended monitor is not evidence of a missing device.

An idle ASR `unloaded` status supports automatic loading on recording/import.
Use `/model load` to preload and `/model unload` to release the worker after
active work finishes. `/doctor` includes diarization metadata and interpreter
availability; `runtime_probe=not_performed` keeps this dependency check distinct
from live inference. Python device capture reports missing PortAudio when that
backend is opened, while the Pulse path can load independently.

The [source and repair event](audit-events/2026-11-05-system-audio-repair/audit-event.md)
and [availability packet](../artifacts/asr-repair-2026-11-05/README.md) connect
operating behavior to measured functional evidence, repository test conditions
and the Planning publication receipt. Microphone, second-host, quality and
timing acceptance retain separate gates.

## Find and open output files

In the interactive workspace, `/files` lists the selected session's output
paths. `/files --open` opens its local folder in the system file manager.
Without a selection, `/files` uses the most recently updated session;
`/files --last` always uses that session. To search by meeting title, run
`/resume`, select a result, then run `/files`.

```text
/files
/files --open
/files --last
/files SESSION_ID
/export SESSION_ID --format txt --output "./meeting.txt"
```

The same commands work from a shell:

```bash
uv run --no-sync aura files --last
uv run --no-sync aura files SESSION_ID --open
uv run --no-sync aura --json files --last
uv run --no-sync aura export SESSION_ID --format txt --output "./meeting.txt"
```

`files` accepts a full UUID or a unique UUID prefix. An explicit ID and `--last`
are mutually exclusive. It displays the service's registered artifact paths,
with `transcript.txt` first, and derives the session folder from the service's
reported data root. The usual location is
`~/.local/share/project-aura/sessions/SESSION_ID/`; `AURA_DATA_DIR` can change it.
An older service that does not report its data root still supplies registered
artifact paths, while the folder is marked unavailable.

During recording, `live.txt` contains completed live transcription chunks.
Stop/finalization writes `transcript.txt`; editor saves can also create it.
`refined.txt`, `recovered.txt`, and audio formats appear when those outputs have
been produced. `files` reads existing metadata and leaves capture running.
`export --format txt` saves the current text snapshot, even during recording,
and prints the absolute destination path. Export refuses to overwrite an
existing destination; choose a new filename for another snapshot.

With `--ssh HOST`, paths belong to the remote service. Use
`uv run --no-sync aura --ssh HOST export SESSION_ID --format txt --output "./meeting.txt"`
to download text to this computer. `files --open` supports local folders only.
A headless terminal can use the printed paths or export without a file manager.
These commands reuse the existing session and capability APIs, so updating the
CLI is sufficient; an active service can keep running.

## Remote operation

Use the same published source checkout on each computer. Prepare the CUDA host:

```bash
uv sync --locked --extra server --extra cli --extra capture --extra punctuation
```

Prepare the connecting computer (omit capture for a terminal-only client):

```bash
uv sync --locked --extra cli --extra capture
```

For direct SSH terminal use with server-side devices:

```bash
ssh -t jnclaw@SERVER_IP 'cd /home/jnclaw/every_on_git_jnclaw/project_aura && uv run --no-sync aura'
```

For client-side audio forwarding, the SDK invokes the server command by name.
Make the host’s uv-installed `.venv/bin/aura` entry point available as `aura`
in its SSH command environment. Verify with `ssh HOST command -v aura`.
Configure a working
OpenSSH host alias with key authentication and a verified host key.

```bash
uv run --no-sync aura --ssh gpu-host sessions
uv run --no-sync aura --ssh gpu-host record --source microphone --capture-location server
uv run --no-sync aura --ssh gpu-host record --source microphone --capture-location client
uv run --no-sync aura --ssh gpu-host export SESSION_ID --format txt --output meeting.txt
```

The SDK starts an authenticated loopback WebSocket service through SSH and
forwards it with `ssh -L`. The service binds `127.0.0.1`, uses a random bearer
token stored with owner-only permissions, and rejects browser origins. SSH
keys and host verification remain owned by OpenSSH. The desktop's connection
field accepts the same host alias. “Service host capture” selects host devices;
“This computer capture” sends local audio through the tunnel. The detached
capture helper keeps its own connection when the presentation client closes.

Ubuntu is the exercised platform. Cross-computer SSH and physical microphone
acceptance remain installation checks on the target machines; Windows launch
scripts retain the desktop entry point and dependencies.

## Ownership and bounded work

- `session_core.py`: SQLite WAL sessions, persistent job queue, settings,
  ordered events, revision checks, scheduling, and lifecycle state.
- `session_runtime.py`: one spawned ASR worker, reusing punctuation, enhancement,
  file transcription, and export functions. Nemotron live diarization has its own
  isolated worker and event sequence; see [its operating contract](nemotron-diarization.md).
- `service.py`: account lock, authenticated WebSocket transport, uploads,
  downloads, and capture-helper launch.
- `sdk.py`: shared request, event subscription, audio streaming, file transfer,
  and SSH connection methods. Importing the SDK loads neither Qt nor CUDA.
- `producer.py` and `audio/inputs.py`: detached device capture and disk-backed
  forwarding. Source tracks are journaled before VAD and transcription.
- `cli.py` and `ui/transcription_tab.py`: terminal and desktop presentation.

The queue stores audio offsets instead of accumulated NumPy chunks. One
inference job runs at a time; a slower worker leaves durable queued audio.
Pause closes the capture admission path, finishes the current inference, and
holds queued inference until Resume or Stop. Stop drains accepted audio and
exports it. Refinement is an explicit second pass saved to `refined.txt`;
manual editor text stays in `transcript.txt`.

Client capture retains a local recovery spool as well as the server's accepted
journal. This costs disk space and preserves audio across a broken connection.
The legacy Python producer pauses on disconnect. The Rust producer uses the
negotiated replay contract below to preserve the current recording across
network interruptions. Historical completed recordings still require explicit
recovery or refinement.

## Data and recovery

`AURA_DATA_DIR` selects the service root; its default is
`~/.local/share/project-aura`. Keep it on a local writable filesystem.

```text
sessions.sqlite3                 # sessions, events, jobs, shared preferences
connection.json                  # private local token and process locator
service.log / capture.log
sessions/UUID/
  session.json
  .capture/*.pcm                 # working audio; retained while recovery is pending
  live.txt / transcript.txt / refined.txt
  prepared_transcript.json / segments.json
  refined_segments.json
  UUID.m4a                      # retained mixed audio after successful completion
capture_sources/UUID/            # local source recovery spool
uploads/                        # explicitly uploaded media
audit/                          # content-free command audit
drafts/UUID.txt                  # unsent desktop text preserved at detach
```

The manifest and API artifact locators are authoritative. Export copies an
artifact to a chosen destination with overwrite protection. Service restart
marks interrupted work recoverable. Select it and request explicit refinement
from preserved audio. An unsent desktop draft remains in `drafts/UUID.txt` for
manual recovery. Session source journals remain available until export validation
and pending transcription recovery complete. Stopping the service is an operator action; closing the desktop
preserves ongoing sessions.

### Mixed-M4A retention and existing recordings

Completed recording sessions retain one mixed M4A/AAC-LC 96k file. The exporter
checks AAC metadata, verifies duration against the mixed source (within 100 ms
for container/codec padding), and decodes the complete output before removing
registered WAV/MP3 tracks and completed PCM journals. Legacy `audio_format`
values `wav` and `mp3` select M4A. GUI and CLI audio export offer M4A.

Capture, encoding failures, and pending transcription gaps preserve working
audio. Successful gap recovery runs the same retention step. Refinement reads
the retained M4A; gap recovery prefers original WAV/PCM while gaps remain and
can decode M4A intervals for older retained-only sessions.
Manifests, segment audio locators, and service artifacts point to the retained
file. Evidence playback resolves the current manifest even for an older text
index. Cleanup records pending deletions before removing files, so a failed
deletion can be retried without losing the M4A or transcript.

Preview existing recordings from the repository root:

```bash
PYTHONPATH=src uv run --no-sync python scripts/cleanup_recording_audio.py \
  --legacy-root . --data-root "$HOME/.local/share/project-aura"
```

Repeat with `--apply` to validate or create M4A files and remove redundant audio.
The service data directory must be offline: the tool takes the same exclusive
lock as the service and refuses to edit a live owner's database. Let active work
finish before stopping/restarting the service. Legacy folders can be processed
separately with `--legacy-root . --apply` while the service remains active.

The legacy scan selects `NAME/NAME_session/session.json` packages. Imported
sources, independent backups (including `capture_sources`), transcripts, and
audio splitter output retain their existing behavior. Active, unfinished, or
recoverable service sessions are skipped. Missing/mismatched source locators,
invalid M4A files, and redirected paths are reported for review; the tool does
not guess replacement sources or scan arbitrary WAV/MP3 files for deletion.
JSON lines report retained/deleted files, skipped sessions, and released bytes.

## Audio profiles and evidence

Light (`noisereduce`, normal room policy) is the requested product default.
Off preserves the direct input path; medium increases denoise strength;
far-speaker adds bounded gain and a longer VAD energy bridge. These controls
are implemented and exercised by regression tests. They represent different
capture conditions; quality improvement requires paired reference review.
Offline rescue uses the existing optional enhancement runner and its reported
fallback when the separate environment is unavailable. It applies to imports.

The product keeps bundled stateful Silero with a reported WebRTC fallback.
The comparison harness pins Breeze CUDA/int8 and separates the enhancement
arms (Off, Light, FastEnhancer-B, DPDFNet2) from the VAD arms (bundled Silero,
Silero 6.2.1, FireRed Stream-VAD). The 17-case corpus is present locally.
Acoustic review, reviewed numbers/terms, and 16 kHz speech-boundary annotations
activate its quality comparison. The generated review template is under the
local study's `review-20260908` directory. Its current status is `PREFLIGHT_ONLY`.
Candidate adapter availability is separate from a completed comparison.

Upstream references: [Silero 6.2.1](https://github.com/snakers4/silero-vad/releases/tag/v6.2.1),
[DPDFNet 0.6.0](https://github.com/ceva-ip/DPDFNet/releases/tag/v0.6.0),
[FastEnhancer ONNX DNS](https://github.com/aask1357/fastenhancer/releases/tag/onnx-dns-v1.0.0),
and [FireRedVAD](https://github.com/FireRedTeam/FireRedVAD).

## Validation receipt

The [availability packet](../artifacts/shared-session-availability-2026-09-08/)
contains two successful public-audio CUDA checks through the service: one WAV
and one M4A delivery path. Both exercised two SDK clients, ordered audio,
pause/resume, non-empty transcription, persistence, and export. Each used one
source clip and one session. These are `LIVE_MINIMUM_COMPLETED` with
`valid_target_runtime`; accuracy and latency are `not_evaluated`. The desktop
also rendered the resulting persisted public transcript through the actual
service. Regression tests use explicit test doubles for deterministic control
and failure cases.

The v1.16.0 full regression suite passes 295 tests. A clean CLI-only installation
imports the SDK without Qt, PyAudio, NumPy, or model dependencies. The detached
producer control loop passes with a synthetic device; this is a functional
test distinct from physical microphone acceptance.

Run `make check` through uv. The availability script requires
`--activate-availability`, an authorized input WAV, and a new output directory.
The paired driver `scripts/run_preprocessing_study.py` generates its review
packet before activation. Physical-device acceptance, second-host SSH, and the
reviewed preprocessing comparison remain separate validation layers.

## Planning connection

The [September 8 day receipt](https://github.com/JasonLn0711/planning-everything-track/blob/main/weeks/2026-W37/days/2026-09-08.md#project-aura-shared-service-and-uv-receipt)
and [project locator](https://github.com/JasonLn0711/planning-everything-track/blob/main/data/projects/2026-05-project-aura-refactor.md)
track capacity, source publication, and the next acceptance gate. This repository
owns implementation and validation; Planning preserves the learning allocation
and records actual AURA work time as unreported. Source publication is distinct
from a release tag or completion of the quality comparison.

Source checkpoints: `4de00a4` owns the shared runtime and clients; `0cabed3`
owns functional and review-gated study checks; `5aa5b13` owns the uv setup,
CI and Windows launcher changes. Source publication uses remote `main`;
`v1.17.0` remains a separately governed release candidate.

## v1.16.0 validation and compatibility

Version display uses runtime metadata in the GUI banner, title and footer, and
in the CLI welcome and `--version`. The CLI version command exits before service
connection. The version bump includes package metadata, lockfile, README and date.
The [version receipt](../artifacts/shared-session-availability-2026-09-08/version-1.16.0.json)
records the v1.16.0 checks; the earlier WAV/M4A receipts retain their original
execution provenance. No new ASR inference is counted for this presentation update.

Windows CI on the preceding source exposed open SQLite connections during
atomic index replacement, locale-dependent test reads, and POSIX permission
assertions. Explicit connection closure and UTF-8 reads address the first two;
mode-bit assertions apply on POSIX, while Windows access remains governed by
its account directory and ACLs. Native Windows validation runs in hosted CI.

## Direct recording and terminal presentation

The [CLI welcome](../README.md#cli-welcome) and [recording view](../README.md#cli-recording)
show the v1.18.0 interface supplied by the user. The
[screenshot source records](../artifacts/cli-garden-preview/README.md#user-provided-screenshots)
connect those images to the palette previews and synthetic terminal validation.

Record and Schedule use the selected source immediately. The GUI checkbox and
service confirmation gate have been removed. Old `--consent` flags and SDK
fields remain accepted as ignored compatibility inputs. Device availability,
source validation and explicit Stop retain their operating roles. Finish active
recordings before restarting an older service process to load updated code.

The scrolling terminal uses the existing prompt toolkit with a layered gray
`slate` palette, muted blue owl and taupe flowers. `aura --palette sage` selects
warm gray and sage accents for both the workspace and resume picker. The palette
applies to that CLI process. Text uses the terminal's default foreground and
background; the toolbar explicitly disables inherited reverse video. Completion
menus use a neutral background with a darker, bold selection.

A sound garden with microphone flowers, fireflies and an extended wave-shaped
lawn appears once in the startup scrollback on terminals at least
80 columns wide and 30 rows tall. The lawn is decorative. Smaller terminals
show a compact welcome; the live workspace keeps the owl beside session state.
The owl blinks while idle, flaps while recording, rests while paused and briefly
raises its wings when ready. Failures, pending gaps and disconnects take priority
over celebration. `/animations off` freezes the character and activity spinner;
`/graphs off` independently hides the measured history. Neither setting persists
across CLI processes.

The opening shortcuts list `/record`, `/resume`, `/model` and `/help`. Startup
and the live toolbar show only a friendly model name and load state, such as
`ASR: Parakeet v2 · unloaded`. `/model` provides model choices, language support,
preload/unload commands, and automatic-loading guidance when unloaded. It also
shows the current and default model separately when they differ. Load errors
remain visible in scrollback and `/model`; JSON retains canonical model IDs.
Querying model status leaves loading under the existing explicit controls.

The prompt remains usable while commands and transcript
updates arrive. Audio level and pending-work graphs use actual session values,
with client history bounded to 60 observations and refresh capped at four times
per second. Captured-audio duration comes from source samples. Uploads show byte
progress; downloads report transferred bytes; stopped-recording queues show
completed versus total chunk jobs. Open-ended recording and unknown-duration
jobs display state/activity rather than a percentage. Disconnects stop graph
updates. Below 60 columns or 20 rows, status collapses to compact text with
warnings first. The session picker displays up to eight rows and reduces its
page size in short terminals. Tab shows command descriptions; Enter executes.
`NO_COLOR` disables color, and terminals without Unicode use ASCII decorations
with escaped unsupported text. Redirected bare invocation prints help without
starting the service; JSON stays decoration-free.

The [CLI preview packet](../artifacts/cli-garden-preview/README.md) contains
rendered synthetic welcome, recording, paused, ready, disconnected and picker
states for both palettes on light and dark backgrounds, plus animations. The
renderer merges framework defaults and application styles, including toolbar
ancestors and reverse video. These are UI review artifacts; the synthetic PTY
check separately exercises actual terminal input and redraw.

`uv run --no-sync python scripts/check_terminal_pty.py` exercises owl/version,
transcript arrival during partially typed input, resize, animation and graph
toggles, and recording preservation across detach and exit
with synthetic audio/ASR. Linux CI runs it separately from the regression suite.
The command-line version remains available without starting the service.

## v1.17.0 validation

The [v1.17.0 receipt](../artifacts/shared-session-availability-2026-09-08/version-1.17.0.json)
records 302 passing regression tests, version/lock/link checks, and package
builds. The Linux PTY check exercises title search, arrow selection, Escape
cancellation, restored transcripts, saved failure reasons, typing during live
updates, and clean exit using synthetic audio and ASR. Session tests establish
read-only reopening across paused, active, completed, failed, and recoverable
states, while `unpause` exercises the existing service recording operation.
The earlier public-audio receipts retain their original live inference counts.

Hosted [Linux CI](https://github.com/JasonLn0711/project_aura/actions/runs/34222936459)
and [Windows CI](https://github.com/JasonLn0711/project_aura/actions/runs/34222936393)
passed for source `412bbc8`, including the Linux terminal interaction check.


## Optional Parakeet v2 integration (unreleased)

The session `options.asr_model` field accepts `breeze` (the default) and
`parakeet-tdt-0.6b-v2`. Legacy sessions and queued jobs without the field resolve
to Breeze. Preferences affect new sessions; recording, queued chunks, and
refinement retain the session snapshot. No database migration is required.

The existing single-worker process pool owns both runtimes. It closes the old
worker before a different ASR model starts, and retains the existing idle cleanup.
The service and GUI import only model metadata; NeMo and CUDA objects remain in
the inference process. `capabilities.asr_models` is additive to protocol version 1
and reports static capabilities, optional dependency presence, and local cache
presence. Its `runtime_probe` is `not_performed`; actual runtime receipts belong
to the sessions that exercised inference.

CLI record, transcribe, and schedule commands accept `--model`. The server-local
`models download parakeet-tdt-0.6b-v2` command retrieves a pinned official checkpoint;
normal inference loads it offline. English-only settings are resolved centrally,
with inherited Breeze prompts/hotwords excluded from the effective Parakeet
snapshot and explicit incompatible options rejected. GUI controls preserve
Breeze values while disabled for Parakeet.

Imported speech scratch audio is decoded to 16 kHz mono PCM through either the
FFmpeg or Python preparation path. NeMo segment timestamps enter the existing
review artifact contract with `asr_logprob=null`. Live review segments retain
AURA's durable capture-interval coordinates. Runtime receipts identify the
checkpoint revision, NeMo/PyTorch versions, precision, and attention configuration.

See the [availability packet](../artifacts/asr-parakeet-availability/README.md#initial-availability)
for the exercised paths and remaining validation boundaries.


### Interactive model lifecycle controls

`aura model` and `/model` show `model.status`. A model name or `load` submits
`model.load`; `unload` submits `model.unload`. The existing inference worker
handles controls asynchronously while status queries remain available. Controls
are rejected during active work or another load/unload. `model_control=true`
advertises support; old services receive explicit restart guidance in the CLI.

A successful explicit load persists the shared model default and retains its
worker until explicit unload, a different-model job, or service shutdown.
Failed loading releases the worker and preserves the prior default. Ordinary
recording/import loads retain the existing idle release policy. Session model
snapshots and stored transcripts are unchanged by model selection. Entering the
CLI does not allocate GPU memory; the banner, toolbar, and `/model` show that state.


### Tab completion and inference decisions

The workspace uses `WorkspaceCompleter` with the existing argparse definitions
and prompt_toolkit Tab behavior. Commands, model choices, options and local paths
complete in context; Enter executes. Tests apply completions to real input buffers
and the PTY check sends actual Tab keys. Reopen the CLI after updating the client.

[ASR inference decision](asr-inference-decision-2026-09-09.md) preserves the source
questions, `uv run --no-sync aura` explanation, memory accounting, framework
options and deferred precision gate. The [public validation summary](../artifacts/asr-parakeet-availability/README.md)
separates 317 software tests from the two earlier real availability attempts.

## Recover transcription gaps

For a missing RE-USE worker, provision and verify the runtime on the service
host before recovery. Inspect the native spool and service cursor separately
when the capture helper stopped during a failure. The [December 6 recovery
case](audit-events/2026-12-06-reuse-runtime-repair/audit-event.md#recovery-and-evidence)
shows how the retained native audio and recovered service export can differ.

A recoverable ASR output error leaves a sample-indexed entry in `asr_issues` and
allows capture and later chunks to continue. The CLI and GUI display the pending
gap count. CUDA/worker, storage, corrupt-input and unknown failures still stop
work and preserve the original cause; secondary capture errors stay separate.

After stopping, run:

```text
/inspect
/recover
/export SESSION_ID --format recovered --output recovered.txt
/export SESSION_ID --format m4a --output recording.m4a
```

The shell equivalent is `uv run --no-sync aura recover SESSION_ID`. Recovery accepts
full or unique-prefix IDs; `/recover` defaults to the attached session. The GUI
provides “補轉錄缺段” and a Recovered text export choice. Old services receive a
restart message through the additive `recover` capability. Restart only after
active work ends; reopen clients to load updated controls.

Updated RE-USE services also detect source speech that enhancement suppresses,
including after earlier speech was transcribed successfully. `/inspect` exposes
`enhancement.health` and source-sample-indexed `enhancement.gaps`. A model-state
reset can restore new output while the historical gap remains pending. Capture
and original-audio preservation continue; raw audio is never substituted for
enhanced ASR input.

After Stop, `/recover SESSION_ID --language zh` scans interior unqueued speech
as well as the suffix, enhances only those intervals with fresh RE-USE state,
and queues the resulting enhanced audio. The language override applies to
recovery jobs only; the recording's original options and existing text remain
available. `--language en` and `--language auto` are also supported. Clients
check the additive `recover_language` capability before sending this option.
Pending enhancement gaps prevent original-audio cleanup even when an M4A has
been prepared. If the original is unavailable, recovery reports that boundary
and preserves the existing transcript. Stop does not automatically launch a
full-recording ASR pass.

Recovery attempts each failed/queued chunk once in source order, keeps successful
chunks, and records unresolved gaps for another explicit request. Repeating a
completed recovery does no inference. Human edits remain unchanged; recovered
machine text is saved separately. Failed/queued chunks retain PCM through
finalization; older finalized recordings can supply exact intervals from WAV.
Pending issues remain visible after audio export, and their WAV/PCM is removed
only after recovery succeeds and M4A validation completes. No session-table migration or
automatic model fallback is introduced.

Live Parakeet chunks use capture sample coordinates and text-only decoding;
file/refinement paths keep NeMo segment timestamps. This removes unused timestamp
work from live chunks without inventing model timestamps or dropping short speech.
The [recovery receipt](../artifacts/asr-recovery-2026-09-09/README.md) records the
actual incident, first recovery failure, subsequent repair and successful recovery.

## Recording retention — October 1, 2026

Default M4A recordings retain one validated mixed AAC file. Successful finalization
updates durable artifact and evidence-search references before releasing WAV, PCM,
and separate source tracks. Unresolved ASR failures retain their recovery inputs.
Recovery and refinement support retained M4A. The October 1 implementation also
offered temporary WAV downloads; the [October 13 retention decision](#mixed-m4a-retention-and-existing-recordings)
now selects M4A-only recording exports and preserves independent capture spools.

The event store retains transcript revisions, state transitions, and failure/recovery
evidence. Capture progress omits accumulated transcript segments and retains at
most 100 active updates; completed sessions release those progress rows. Historical
event references describe their original artifact state. Current session metadata
provides the retained locator. Owner-discarded audio is marked `audio_removed`,
which disables recovery and refinement while preserving existing text.

The [October 1 storage receipt](https://github.com/JasonLn0711/planning-everything-track/blob/main/data/projects/2026-04-ubuntu-storage-governance/2026-10-01-ssd-retention/README.md)
records aggregate host cleanup and preservation checks. Private recordings,
transcripts, deletion manifests, and database maintenance logs remain on the host.
That receipt separates source publication, normal next-start activation, and a
future short-recording playback/download acceptance check.

The [October 13 decision and cleanup receipt](audio-retention-2026-10-13.md) records
the adopted scope, aggregate reclaimed space, integration choices and deferred
activation gate.


## Linux native capture and reconnect delivery

The Linux CLI and desktop default to Rust capture. The Python service owns
SQLite sessions, transcript revisions, inference jobs, and exports. One
supervised Python child owns the GPU model; Rust owns capture and delivery.
Breeze continues to use CTranslate2's C++/CUDA engine. CPU-only clients never
load ASR weights. Parakeet's existing CUDA and precision contract is preserved.

### Installation and compatibility

Use `make setup-client` for a dedicated ARM64 or amd64 client checkout and
`make setup-app` for the application. Both install the native helper. Source
builds require Rust 1.99.1; `make build-capture check-capture` builds and checks
it. CI builds Linux binaries on ARM64 and amd64 and attaches checksums. Client
runtime dependencies are Python's base package, PulseAudio/PipeWire's `pactl`
and `parec`, and OpenSSH for remote connections. Desktop clients also use the
`gui` extra. The Python wheel remains separate from the native executable.

`AURA_CAPTURE_BINARY` selects an explicit executable. Otherwise AURA checks
beside its Python interpreter, PATH, and the checkout's release build. The
helper's initialization and audio protocol versions are checked before use.
An older service remains compatible with protocol-v1 clients; Rust recording
requires the advertised `audio_stream_v2` capability. Select
`--capture-backend python` explicitly for the legacy producer.

The current GX10 CTranslate2 wheel is a local CUDA 13 build with a checked
receipt and interpreter-specific shared-library paths. `scripts/setup_gpu_runtime.py`
checks its hash and backend without inference. `--restore` restores that
reviewed wheel; `--sync` synchronizes application extras first. These mutations
require the account's AURA service to be stopped. The wheel alone cannot
activate another ARM64 host. The normal amd64 server profile retains its CUDA
libraries. Backend capability checks, model loading, and real inference remain
separate readiness layers.

### Durable delivery

Capture uses mono PCM16 at 16 kHz, in 480-sample frames. Mixed recording retains
the existing source balance and headroom rules. The helper opens explicit
PulseAudio sources, journals complete frames locally, and keeps file handles
open while forwarding. Credentials reach the helper through a private pipe;
OpenSSH continues to own remote authentication and host verification.

Protocol-v2 `audio.open` adds `stream_version=2` and a persistent `producer_id`
to the existing session and track arguments. It returns the current input
sequence and connection generation. Binary messages contain a little-endian
64-bit first-frame sequence followed by one to four frames in frame-major,
then declared-track order. Each track contributes 960 bytes per frame. At most
32 frames are unacknowledged. Partial packets flush within 120 ms and at
control boundaries. A cumulative response reports the next durable sequence.
PCM synchronization precedes committing that cursor. Identical replay is
acknowledged without appending; conflicting bytes and sequence gaps fail.

`audio.status` accepts captured/sent sequence counters and returns a compact
state snapshot. `audio.finish` carries `action=pause|stop` and the final
sequence; every preceding frame must be accepted before finalization. A stale
connection generation cannot append audio or disconnect its replacement.

The local spool remains under
`capture_sources/SESSION_ID/native/`, with a private manifest and frame journal.
An exclusive spool lock prevents competing local helpers. The service owns
its received track journals and durable cursor. Existing audio-retention
rules still govern the completed M4A; local source spools remain available
for recovery and are not silently removed.

### Speech detection and empty transcripts

Live capture uses Silero with a sustained WebRTC speech guard. When Silero
rejects a frame, 300 ms of continuous WebRTC speech detection above the
minimum energy gate can open a segment; the 320 ms pre-roll retains its onset.
Sessions that use the guard report `silero-v6+webrtc-guard`. This fallback can
admit additional non-speech material and needs separate accuracy evaluation.

After ten seconds without detected speech, the CLI and desktop distinguish
silent input from received audio that has not reached ASR. Capturing audio and
reaching `ready` do not establish that a transcript was produced. Empty completed
sessions can use `/recover SESSION_ID` to re-segment retained M4A audio with
the current detector. Existing text and completed chunk jobs are preserved.

### Interruptions and controls

During a network outage, capture continues locally and reconnects with capped
backoff. The supervisor renews SSH forwarding and service credentials when
needed. A scheduled stop is also enforced by the helper while disconnected.
An explicit remote Pause or Stop takes effect at the capture device when the
connection returns; that interval remains in the local spool. Closing the UI
continues to detach. Sending SIGINT to the helper stops local capture and
allows pending delivery to finish when connectivity returns.

Source failures or less than 1 GiB of available spool storage stop capture
with an error and preserve existing audio. Capture, upload, and transcription
progress remain distinct. A disconnected service reports upload backlog as
unknown rather than presenting an old counter as current.

Service restart reconciles complete journal frames and re-segments the
unqueued suffix. Existing jobs and human edits remain intact. Stop intent
survives a producer disconnect. Deadline handling runs independently of the
model worker, and a stuck worker is terminated after the configurable safety
watchdog; its retained audio remains available for recovery.

### Validation

The [October 17 packet](../artifacts/live-streaming-2026-10-17/README.md)
separates Python/Rust regression checks, synthetic capture/transport resource
measurements, and real Breeze CUDA availability. The real check uses an
isolated virtual audio sink with public audio, never the user's microphone or
system monitor. Physical microphone acceptance and physical amd64-to-DGX
streaming remain separate target-machine checks. Accuracy, model ranking,
and ASR latency are not evaluated by this work.
