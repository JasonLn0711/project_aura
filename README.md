# Project AURA: Local Desktop and CLI Audio Assistant

<!--
README FORMAT CONTRACT

Keep the rendered sections in this exact order:
1. Product Purpose
2. Project Status
3. Latest Update
4. Core Capabilities
5. Architecture and Ownership
6. Evidence-First Session Contract
7. Desktop Workflow
8. Installation
9. Configuration Defaults
10. Feature Behavior
11. Session Artifacts and Data Layout
12. Validation and Evidence
13. Development and Testing
14. Windows Runtime Path
15. Release and Versioning
16. Troubleshooting
17. Documentation Map
18. Repository Data Stewardship
19. License

Keep all rendered README copy in English. Place an explanatory caption
immediately after every screenshot, diagram, or illustration. Preserve
operational depth while routing dated history to GitHub Releases, design
detail to docs/, and measured runtime packets to artifacts/.

Preserve the Refactor Version, Latest Published Tag, Next Release Candidate
rows and the Latest Update heading because scripts/bump_version.py updates
them during release preparation.
-->

Project AURA brings desktop and command-line recording, RTX/CUDA speech
recognition, transcript editing, and local export to one shared session service.
Use it for meetings, lectures, and imported media, with Breeze as the default
model and optional Parakeet v2 for English transcription.

Fig. 1 shows the command-line entry point; Fig. 2 shows the recording workspace.
See [installation](#installation), [CLI operation](#interactive-cli-workspace),
and the [desktop workflow](#desktop-workflow) to start using the same service.

<a id="cli-welcome"></a>

![AURA v1.18.0 CLI welcome with sound garden, command shortcuts and loaded Parakeet status](img/cli-welcome-v1.18.0.png)

*Fig. 1. AURA v1.18.0 command-line workspace with a grayscale sound garden, startup shortcuts, and automatic speech recognition (ASR) model status.*

<a id="cli-recording"></a>

![AURA v1.18.0 CLI recording with timestamped English transcript and audio and queue indicators](img/cli-recording-v1.18.0.png)

*Fig. 2. AURA v1.18.0 recording view with timestamped transcript updates, captured-audio duration, audio-level and queue indicators, and recording controls.*

<p>
  <img alt="Maintained repository status" src="https://img.shields.io/badge/Status-Maintained-brightgreen?logo=github">
  <img alt="Continuous integration status" src="https://github.com/JasonLn0711/project_aura/actions/workflows/ci.yml/badge.svg">
  <img alt="Python 3.10 or newer" src="https://img.shields.io/badge/Python-3.10%2B-blue?logo=python">
  <img alt="Breeze and optional Parakeet ASR" src="https://img.shields.io/badge/ASR-Breeze%20%2B%20Parakeet-orange">
  <img alt="PyQt6 desktop interface" src="https://img.shields.io/badge/UI-PyQt6-9cf">
  <img alt="MIT license" src="https://img.shields.io/badge/License-MIT-yellow.svg">
</p>

*Repository indicators summarize maintenance, CI, runtime, ASR, UI, and license status.*

## Product Purpose

AURA turns live audio and imported media into an editable transcript backed by
preserved audio. GUI, CLI, and SSH clients share recording and transcription
state through the same SDK. Breeze supports Chinese and mixed-language work
with Mandarin punctuation; optional Parakeet v2 handles English. Stopping a recording
saves the live text and audio; full-recording refinement runs on explicit request.

The repository owns the desktop and CLI applications, reusable audio and ASR services,
regression checks, platform packaging, and dated runtime evidence.

## Project Status

| Field | Value |
| --- | --- |
| Project Name | Project AURA / Ultimate Audio Assistant |
| Refactor Version | `1.18.0` |
| Latest Published Tag | `v1.14.0` |
| Next Release Candidate | `v1.18.0` |
| Release State | Versioned shared-service source; physical-device, SSH and quality acceptance follow the documented gates |
| Primary Platform | Ubuntu 22.04 / 24.04 desktop |
| Python Runtime | Python 3.10+ |
| ASR Model | Breeze by default; optional English `nvidia/parakeet-tdt-0.6b-v2` |
| ASR Runtime | NVIDIA RTX/CUDA: Breeze `int8`; optional Linux Parakeet FP32 |
| Transcript Editor | Plain text with persistent local hotword hints |
| Desktop UI | PyQt6 |
| Project Lead | Jason Chia-Sheng Lin, National Yang Ming Chiao Tung University |
| License | MIT |

### Release lineage

| Release | Contribution |
| --- | --- |
| `v1.18.0` candidate | Optional Parakeet, model lifecycle controls, contextual Tab completion, gap recovery, and configurable CLI presentation |
| `v1.17.0` source checkpoint | Searchable session history, workspace resume, capture unpause, and client/service diagnostics |
| `v1.16.0` source checkpoint | Shared GUI/CLI/SSH sessions, explicit refinement, Light profile, uv setup, and synchronized interface versions |
| `v1.15.0` source checkpoint | Durable sessions, crash recovery, plain text editing, and local evidence search |
| `v1.14.0` | Operator-focused workspace, content-free local audit events, runtime diagnostics, integrity checks, and synchronized version automation |
| `v1.13.0` | Windows onboarding, portable packaging, RTX diagnostics, output policy, scheduling, and broader artifact visibility |
| `v1.12.0` | Structured transcript artifacts, progress telemetry, audio-quality controls, and modular transcription services |

GitHub Releases owns the durable release chronology. The sections below
describe the current product contract and link each capability to its
canonical design or evidence source.

## Latest Update — v1.18.0 (2026-09-09)

AURA v1.18.0 adds optional English Parakeet v2, explicit model loading and
unloading, contextual Tab completion, and recovery of saved transcription gaps.
The package, lockfile, GUI and CLI share the synchronized runtime version.

The September 10 CLI presentation update adds layered slate/sage palettes,
compact ASR status, an extended sound garden, and independent animation and
graph controls. The [CLI presentation packet](artifacts/cli-garden-preview/README.md)
connects the user-provided screenshots, synthetic previews and terminal checks.
Runtime/package metadata remains at 1.18.0.

The September 10 recording update checks cached Breeze prompt/hotword budgets
before creating sessions and adds configurable adaptive live segmentation.
Completed recognition results remain the displayed output; old sessions retain
fixed endpointing. The [recording validation receipt](artifacts/cli-recording-2026-09-10/README.md)
separates software checks from pending classroom-audio acceptance.

The subsequent [CLI operations checkpoint](artifacts/cli-recording-2026-09-10/README.md#cli-operations-closeout)
adds timed recording stops, confirmed inactive-session deletion, output-file
locators and one-command-per-line English help. File discovery reuses existing
service APIs; timed stops and deletion check service support before proceeding.

- `/model` shows actual load state; model selection preloads explicitly while
  new sessions retain their own model settings.
- Tab completes commands, model names, options and local paths; Enter executes.
- Live Parakeet uses capture sample coordinates. Recoverable output errors leave
  visible gaps while capture continues; fatal failures preserve the first cause.
- `/recover` retries saved gaps once per request, preserves manual edits, and
  exports recovered machine text separately.
- The recovery checkpoint passed 321 regression tests and a synthetic Linux PTY
  check. Two real recovery jobs preserved 54 earlier segments and produced 56
  total segments with no remaining queued or failed jobs. This is functional
  evidence; accuracy, latency and framework comparisons remain unevaluated.
- The [FAQ](#faq) covers CLI naming, startup, models, recovery, remote microphones,
  Tailscale and transport limitations. Cross-computer live acceptance remains a
  separate gate.

The [M4A retention receipt](docs/audio-retention-2026-10-13.md) records cleanup evidence and the next service activation gate.

[Operator guide](docs/shared-sessions-2026-09-08.md),
[inference decisions](docs/asr-inference-decision-2026-09-09.md), and
[recovery evidence](artifacts/asr-recovery-2026-09-09/README.md) preserve the detailed
contracts. This source version is prepared for release; the published-tag marker
changes only when the corresponding tag is published.

## Core Capabilities

| Capability | Current operating scope |
| --- | --- |
| Interactive CLI | Shares GUI sessions with searchable history, contextual Tab completion, slate/sage palettes, and live audio/queue indicators |
| Live recording | Captures system audio, microphone audio, or a balanced mixed stream through PulseAudio/PipeWire sources |
| Durable capture | Writes append-only PCM journals and atomic session state for recovery and final audio reconstruction |
| Scheduled recording | Persists a timezone-aware start and stop time for service-host capture |
| Media import | Processes common FFmpeg audio and video containers through the shared serial queue |
| GPU-only ASR | Runs Breeze ASR 25 by default; optional Parakeet v2 adds English ASR on a Linux CUDA server |
| Traditional Chinese punctuation | Restores punctuation during ASR, with protected terms and a visible rule fallback |
| Hotwords | Saves a local editable vocabulary list and imports UTF-8 text; combined prompt and hotwords are validated before ASR |
| Transcript editor | Supports ordinary text editing and export with concurrent-edit protection during refinement |
| Speaker diarization | Identifies up to eight speakers with Nemotron in live recordings and complete files; enabled by default |
| Evidence search | Rebuilds a local SQLite FTS5 index for meetings, segments, and confirmed actions |
| Audio preparation | Uses NVIDIA Real-time RE-USE for live audio and reuses the enhanced PCM for normalized M4A export |
| Meeting-distance modes | Offers `off`, `normal`, `far-speaker`, and `rescue-offline` policies with explicit activation paths |
| Track Splitter | Finds natural pause points around a target duration and exports ordered media chunks |
| Runtime Diagnostics | Reports GPU, CUDA, ASR model, FFmpeg, audio device, disk capacity, and output-path readiness |
| Service capability check | Reports available profiles, FFmpeg, and optional enhancement runners |
| Local audit trail | Records content-free app and workflow events with redaction, retention, owner permissions, and hash-chain integrity |
| Windows onboarding | Provides check/start wrappers, diagnostic reports, hosted CI, RTX smoke scripts, and portable release packaging |

## Architecture and Ownership

The codebase keeps testable product logic outside Qt widgets and gives each
runtime concern one clear owner.

The [complete C4 architecture](docs/architecture/c4/README.md) provides an
interactive viewer, C1–C4 diagrams, dynamic flows, deployment views and a full
source ownership map. Run `make architecture-setup architecture-build`, then
`make architecture-serve` to browse locally. The
[diagram catalog](docs/architecture/c4/view-catalog.md) also provides SVG/PNG
exports for documents and presentations.

![AURA C4 system context with operator, audio services and provisioning dependencies](artifacts/architecture-c4/images/C1_Context.svg)

*AURA processes recordings locally; model provisioning and release checks have separate network relationships.*

```text
project_aura/
├── pyproject.toml                  # package and dependency contract
├── Makefile                       # setup, check, build, and version commands
├── Start-AURA.* / Check-AURA.*    # Windows onboarding entry points
├── config/
│   └── domain_glossary.yaml        # conservative ASR correction terms
├── src/
│   ├── aura/
│   │   ├── asr/                    # transcription and punctuation services
│   │   ├── audio/                  # capture, denoise, export, and splitting
│   │   ├── diarization/            # live and file speaker labeling
│   │   ├── system/                 # CUDA, paths, diagnostics, and updates
│   │   ├── ui/                     # PyQt6 widgets and interaction wiring
│   │   ├── audit.py                # content-free local audit events
│   │   ├── evidence_search.py      # rebuildable SQLite FTS5 index
│   │   ├── review.py               # transcript review and revision state
│   │   └── scheduling.py           # wall-clock scheduling rules
│   └── asr_postprocess/            # glossary correction package
├── scripts/                        # diagnostics, evaluation, and release tools
├── tests/                          # standard-library regression suite
├── docs/                           # design, setup, strategy, and roadmaps
├── artifacts/                      # measured public runtime evidence
└── img/                            # semantic product screenshots
```

*Fig. 3. Module ownership keeps audio, ASR, UI, and evidence services independently testable.*

### Module ownership

- `src/aura/session_core.py` owns shared sessions, persisted preferences, and the job queue.
- `src/aura/sdk.py` provides the common GUI, CLI, and SSH API.
- `src/aura/session_runtime.py` owns ASR and file/export jobs in the supervised
  inference subprocess; RE-USE uses separate isolated worker processes.
- `src/aura/settings.py` retains inspectable defaults for existing utilities.
- `src/aura/asr/` owns file and live transcription behavior.
- `src/aura/audio/` owns source discovery, capture, mixing, denoise, export,
  recording durability, and media splitting.
- `src/aura/diarization/` owns speaker-model activation and timestamp overlap
  assignment.
- `src/aura/review.py` preserves segment serialization and historical review
  compatibility for local retrieval.
- `src/aura/evidence_search.py` owns rebuildable cross-meeting retrieval.
- `src/aura/system/` owns platform facts and readiness checks shared by the UI
  and command-line diagnostics.
- `src/aura/ui/` owns presentation, signals, and operator interaction.

The architecture rule is simple: behavior that can be verified independently
from Qt belongs in a service module with a focused regression check.

## Evidence-First Session Contract

### One meeting identity

Every recording or import receives one `meeting_id`. The corresponding
`session.json` acts as the artifact locator for audio, transcript segments,
and exported files. Each downstream stage reuses
the same identity.

### Durable audio source

The capture loop appends PCM frames to `.capture/` journals for the mixed
stream and each active source. Final WAV files are reconstructed from these
journals. Default recording exports retain only the mixed M4A after its duration,
track layout, and complete decode have been validated. WAV, PCM, and separate
source tracks are released after durable references are updated. Unresolved ASR
failures preserve recovery inputs. Recording output uses M4A; independent capture
recovery spools and imported sources retain their existing custody.

### Transcript states and revisions

Live recognition provides provisional text. The durable audio pass creates final
machine segments for local retrieval. The editor supports free-form corrections;
export preserves its text, including whitespace. A trailing newline is added when
needed. Per-line confirmation and claim-review screens have been removed.

### Historical session compatibility

Historical summaries and review events remain readable in local session custody.
New sessions produce transcript artifacts. Summary generation and claim-review
implementation have been retired from the application.

### Rebuildable local retrieval

Canonical session artifacts remain the source of truth. `aura-evidence rebuild`
creates an atomic SQLite FTS5 derivative for fast local search. Query commands
open the index in read-only mode, and index replacement begins after schema and
version validation.

The current tool surface focuses on review and retrieval:

- meeting search;
- segment search;
- audio-span lookup;
- confirmed action retrieval from historical sessions.

External action connectors form a separately activated work package after a
real consumer, repeated operational demand, item-level approval, and audit
evidence establish the value.

## Desktop Workflow

### Transcription workspace

![Project AURA transcription workspace with CUDA status, waveform, Traditional Chinese transcript, and review controls](./img/transcription-workspace-v1.14.0.png)

*Fig. 4. Historical v1.14.0 workspace layout shows capture, waveform, and output placement; the current transcript area is a plain text editor.*

1. Run `aura gui` or `project-aura`. The shared service starts locally.
2. Select a session or choose microphone, system audio, or both for a new recording.
3. Open advanced settings for the audio profile, language, hotwords, scheduling,
   speaker labels, and shared GUI/CLI defaults.
4. Start recording or import media directly.
5. Edit and save transcript text. Pause holds capture and queued recognition;
   the current inference completes safely.
6. Stop to save accepted audio and text. Select Refine for an explicit second pass.
7. Export text, JSON, or M4A audio. Attach from `aura` to control the same session.

### Settings and Runtime Diagnostics

![AURA shared workspace displaying a public transcript from the session service](img/shared-workspace-v1.16.0.png)

*Fig. 5. AURA v1.16.0 desktop banner identifies the source version while displaying a persisted public-audio session through the shared SDK.*

Advanced settings exposes a service capability check and shared defaults. The
connection field accepts an SSH host alias; the capture-location selector
chooses the service host or this computer. The runtime log displays service
errors and command results. Full platform diagnostics remain available through
the repository diagnostic scripts.

For slash commands, server installation, SSH forwarding, recovery, and the
validation scope, see [Shared sessions](docs/shared-sessions-2026-09-08.md).
New recordings use [adaptive live segmentation](docs/shared-sessions-2026-09-08.md#adaptive-live-segmentation):
an 800 ms endpoint pause gradually decreases after 10 seconds, with a 20-second
audio-segment cap. CLI options support tuning and the previous fixed 12-second
behavior. Queue and recognition time are additional to the segment wait.

### Track Splitter

![Project AURA Track Splitter with source, output, target duration, tolerance, progress, and processing details](./img/track-splitter-v1.14.0.png)

*Fig. 6. Track Splitter presents the complete source-to-output sequence and keeps duration targets, tolerance, progress, and processing details visible during long media jobs.*

The Track Splitter workflow:

1. Select an audio or video source.
2. Select the output directory.
3. Set the target segment length and tolerance.
4. Start processing.
5. Review ordered chunks created near natural pauses.

## Installation

### Recommended Linux runtime

- Ubuntu 22.04 or 24.04 desktop
- Python 3.10 or newer
- NVIDIA GPU with an activated CUDA runtime on the inference server; ARM64 and amd64 clients can run without a GPU
- PulseAudio or PipeWire with PulseAudio compatibility
- FFmpeg, PortAudio development headers, and Python development headers
- `uv` for the repository Make targets; Rust 1.99.1 for building the Linux capture helper

Install system packages:

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg pulseaudio-utils portaudio19-dev python3-dev
```

### Standard application environment

The standard profile includes the application and the model-backed
Traditional Chinese punctuation path:

```bash
make setup-app
uv run --no-sync aura gui
```

`pyproject.toml` and `uv.lock` form the dependency contract for local setup,
CI, and release builds.

### Linux capture clients and DGX servers

Linux recording uses the Rust `aura-capture` helper for source capture, mixing,
local audio spooling, and pipelined delivery. ASR remains on the NVIDIA GPU
server. CPU-only ARM64 and amd64 clients need the base Python package,
`pulseaudio-utils`, OpenSSH, and the helper; they do not need model weights,
CUDA, Torch, or faster-whisper.

```bash
make setup-client
uv run --no-sync aura --ssh gpu-host record --capture-location client --source microphone
```

`make setup-client` installs the base client profile. Use it in a client
checkout; it does not preserve an inference server's optional dependencies.
Build the helper with Rust 1.99.1, or install the matching Linux CI binary and
verify its supplied checksum. `make install-capture` builds it and installs it
beside the current checkout's Python interpreter. The explicit
`--capture-backend python` option retains the legacy capture path.

On the current GX10, `make setup-app` recognizes the local CUDA 13 build receipt
and restores its reviewed CTranslate2 wheel after dependency synchronization.
Finish active work and stop the service before changing its environment.
Check the existing build without changing it with:

```bash
uv run --no-sync python scripts/setup_gpu_runtime.py
```

The GX10 wheel depends on this checkout's native shared library and RPATH; it
is not a portable ARM64 distribution. Other GPU servers need a CUDA-enabled
CTranslate2 build matching their host. See the
[native streaming contract](docs/shared-sessions-2026-09-08.md#linux-native-capture-and-reconnect-delivery)
for delivery, recovery, installation, and compatibility details.

### Direct uv setup

The base package includes the interactive CLI. From the repository directory,
install its dependencies and open the workspace with:

```bash
uv run aura
```

For the desktop, local capture, inference, and Chinese punctuation, install the
application extras:

```bash
uv sync --locked --extra cli --extra gui --extra capture --extra server --extra punctuation
python3 scripts/setup_nemotron.py
make install-capture
uv run --no-sync aura gui
```

The `cli` extra remains supported for existing installation commands. After
installing application extras, use `uv run --no-sync aura` to open the CLI with
that environment.

The package exposes three entry points:

- `aura`: interactive terminal; `aura gui`: desktop
- `project-aura`: desktop
- `aura-evidence`

### Complete development environment

```bash
make setup-dev
```

This profile installs every declared optional dependency group for development,
testing, evaluation, diarization, punctuation, and model research.

### Transcription-only setup

The transcription application requires no LLM service. Existing Ollama
installations and user model files are left under their owner's control.

### Speaker diarization

Nemotron 3 diarization is enabled by default. Install its isolated Python 3.12
CUDA runtime and pinned model before starting a recording:

```bash
python3 scripts/setup_nemotron.py
uv run --no-sync aura doctor
```

The setup script leaves ASR and punctuation dependencies in the main environment.
Model weights are cached locally; audio stays on the server. Public model access
worked without a token during setup. An optional `HF_TOKEN` can authenticate Hub
downloads; it is not a diarization readiness requirement.

Use `--no-diarization` for an ASR-only recording or import. See the
[Nemotron operating contract](docs/nemotron-diarization.md) for defaults,
recovery, dependencies, and validation boundaries.

## Configuration Defaults

| Setting | Default |
| --- | --- |
| Sample rate | `16000 Hz` |
| Audio frame | `30 ms` / `480 samples` |
| Live VAD | Stateful bundled Silero v6; WebRTC level `3` fallback |
| ASR model | `SoybeanMilk/faster-whisper-Breeze-ASR-25` |
| ASR device | `cuda` |
| ASR compute type | `int8` |
| ASR beam size | `5` |
| Language | `zh` |
| Target volume | `-20 dBFS` |
| Live capture source | System audio and microphone |
| Live maximum segment | `12.0 seconds` |
| Live energy gate | `1000.0 RMS` |
| Recording delivery format | `M4A / AAC-LC 96k` |
| Meeting distance mode | `normal` through the Light profile |
| Audio enhancement | Fixed `reuse-v1`: NVIDIA Real-time RE-USE with retained-source recovery |
| Speaker diarization | Enabled; `nvidia/Nemotron-3-Diarization`; up to `8` speakers |
| Traditional Chinese punctuation | Active |
| Splitter target | `40 minutes` |
| Splitter tolerance | `5 minutes` |

### Runtime environment variables

| Variable | Purpose |
| --- | --- |
| `AURA_CAPTURE_BINARY` | Explicit path to the Linux Rust capture helper |
| `AURA_WORKER_WATCHDOG_SECONDS` | GPU worker safety watchdog, default `300`; not an ASR latency metric |
| `AURA_RUNTIME_DIR` | Location for transient normalized WAV files and live transcript backup |
| `AURA_AUDIT_DIR` | Local audit-event directory |
| `AURA_AUDIT_ENABLED` | Audit-event activation control |
| `AURA_AUDIT_RETENTION_DAYS` | Local audit retention period; default `90` days |
| `HF_TOKEN` | Optional authenticated model downloads |
| `AURA_NEMOTRON_PYTHON` | Interpreter for the isolated Nemotron environment |
| `AURA_REUSE_RUNTIME` | Root containing the isolated `reuse-venv` and pinned `reuse-source` snapshots on the CUDA host |

The default transient runtime directory is:

```text
/tmp/project_aura/
```

Set a dedicated path when the runtime needs a different temporary storage
location:

```bash
export AURA_RUNTIME_DIR=/path/to/runtime
```

## Feature Behavior

### Interactive CLI workspace

The interactive `aura` workspace opens with a sound garden and keeps a small
animated owl beside session status. The default `slate` palette uses layered
grays with muted blue and taupe; `aura --palette sage` selects warm gray and sage.
Text and toolbar backgrounds follow the terminal theme. `/animations off`
freezes motion while live status continues; `/graphs off` hides audio and queue
history. Smaller terminals use a compact layout. See the
[light and dark previews and terminal validation](artifacts/cli-garden-preview/README.md).

Start the default palette or select sage for this CLI process:

```bash
uv run --no-sync aura
uv run --no-sync aura --palette sage
```

The opening command list includes `/record`, `/resume`, `/model`, and `/help`.
`/help` displays one command per line with a short English description, shared
with Tab completion. Use `/record --help` for recording options.
Startup and the live status bar show a short summary such as `ASR: Parakeet v2 · unloaded`; `/model` shows
language support, model controls and any load error:

```text
/model                              # Show selected model and actual load state
/model parakeet-tdt-0.6b-v2          # Select English Parakeet and preload it
/model breeze                       # Select Breeze and preload it
/model load                         # Preload the saved default
/model unload                       # Release the ASR worker and GPU memory
```

Press **Tab** to complete commands, options, model names, and local file paths:
`/mo` completes to `/model`, `/model para` completes the Parakeet model name,
and `/record --mo` completes to `/record --model`. When several choices match,
Tab fills their shared prefix; press Tab again to cycle the choices. Press
**Enter** to execute the completed command. Reopen the CLI after updating to
use the new completion behavior. On Windows, use forward slashes in paths
(`C:/Audio/meeting.wav`) and quote paths containing spaces.

Model commands are listed in `/help` and completion. Startup reports the ASR load
state; opening the CLI preserves the service's existing model state. `/record` and `/transcribe`
load their selected model automatically. Explicit preloading runs in the background
and reports `loading`, `loaded`, or an error. A successful selection becomes the
shared default for new sessions; existing sessions keep their own model. Finish
active work before switching or unloading. A failed load keeps the previous default.
For shell scripts, use `aura model ...` and poll `aura --json model status` until
`state` is `loaded` or `error` before continuing.

Explicitly preloaded models stay resident across idle periods and CLI disconnects
until `/model unload`, a different-model job, or service shutdown. This lets an
operator choose when to hold GPU resources. The [CLI model-control receipt](artifacts/asr-parakeet-availability/README.md#cli-model-controls)
records actual preload, reuse through transcription, and worker exit after unload.

### GPU-only ASR

AURA ASR runs on the CUDA execution contract. The settings layer, model loader,
file pipeline, live queue, runtime report, and smoke scripts share the same
device requirement. Runtime activation stops at a clear product-facing gate
when CUDA libraries or the ASR model require attention.

The file-transcription prompt guides the recognizer toward a professional
Traditional Chinese meeting record with full-width punctuation that follows
the speaker's tone. The Settings panel provides an editable prompt for each
workflow.

### Optional English ASR: Parakeet v2

**Local addition (unreleased):** select `parakeet-tdt-0.6b-v2` for English
file imports, live VAD segments, and explicit recording refinement. Breeze
remains the default for Chinese and mixed-language work. Windows clients can
connect to the Linux inference server through the existing SSH workflow.

Install the optional runtime on a Linux Python 3.12 server, then download the
pinned checkpoint explicitly:

```bash
uv sync --locked --extra cli --extra server --extra parakeet --inexact
uv run --no-sync aura models download parakeet-tdt-0.6b-v2
uv run --no-sync aura transcribe english.wav --model parakeet-tdt-0.6b-v2
uv run --no-sync aura record --model parakeet-tdt-0.6b-v2 --source microphone
```

After updating, finish active work and restart the service so it loads the new
code. In the GUI, choose **Parakeet v2** in the ASR model selector.
The shared-defaults button applies the selection to future GUI and CLI sessions.
Existing sessions retain their own model, including during refinement; legacy
sessions use Breeze. `aura doctor` reports the available model capabilities,
optional dependencies, and cached checkpoint without loading weights onto CUDA.

Parakeet supplies English punctuation and segment timestamps. Its selection
sets English and disables Whisper prompts, hotwords, beam-size controls, and
Chinese punctuation restoration. Breeze vocabulary and prompt preferences are
retained. Explicit incompatible options receive an error. Speech-input scratch
files use 16 kHz mono PCM; source recordings and delivery audio keep their existing
formats. NeMo scores are not reported as Whisper log probabilities.

One subprocess owns ASR. Jobs for the same model reuse it while the worker is
active; switching models closes the old subprocess before loading the next.
Idle workspaces release automatically loaded workers; explicit preloads remain
until released as described above. Parakeet uses NeMo 3.0.0, CUDA FP32,
batch size 1, local attention `[128, 128]`, and automatic subsampling chunking.
Live output uses AURA's existing VAD segments; native streaming, hotword boosting,
quantization, and Windows-native NeMo remain separate work packages.

The [public-audio availability packet](artifacts/asr-parakeet-availability/README.md#initial-availability)
records three real CUDA inferences across import, live segmentation, and
refinement, with persisted transcripts and exports. This is functional
availability evidence; accuracy, latency, throughput, long-recording acceptance,
physical microphone acceptance, and cross-model ranking remain unevaluated.
The [NVIDIA checkpoint](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2),
revision `ae9ad07059c7c739ffaf932226a8fe64ae2620b0`, is attributed to NVIDIA
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The [ASR inference decision](docs/asr-inference-decision-2026-09-09.md) explains
FP32 memory use, PyTorch/ONNX alternatives, CLI startup, and the next optimization
gate. Framework and precision comparisons remain deferred.

For saved transcription gaps, use `/inspect` and `/recover` after stopping.
Recovery preserves human edits and exports machine text separately. See the
[recovery guide](docs/shared-sessions-2026-09-08.md#recover-transcription-gaps) and
[verified incident receipt](artifacts/asr-recovery-2026-09-09/README.md).

### Live capture and audio preservation

- Capture source choices include system audio, microphone, and a mixed stream.
- PulseAudio/PipeWire discovery resolves the default sink monitor and
  microphone source.
- Active-source RMS balancing applies bounded gain and mix headroom.
- The live queue retains source timestamps and reports processing and queue time.
  Denoising and segment gain run in the ASR worker so capture can keep journaling.
- The inactivity safeguard closes a live recording after 20 continuous minutes
  of speech inactivity and trims the trailing inactive frames.
- Completed recordings retain one mixed M4A/AAC file. Export validation checks
  duration and decodes the complete file before removing session WAV/MP3 tracks
  and completed PCM journals. Pending transcription gaps retain their recovery
  audio until recovery succeeds.

### Traditional Chinese punctuation and hotwords

The CPU punctuation model `p208p2002/zh-wiki-punctuation-restore` loads with ASR
and retries when the model is reloaded. Its tokenizer uses overlapping windows
for long passages; existing punctuation no longer skips restoration. Offset-based
insertion protects identifiers, URLs, decimals, and mixed English terms. A content
check rejects any model result that rewrites words. Model failure uses a visible
rule fallback while transcription stays available.

Hotwords are recognizer hints, shared by live, file, and final transcription.
The recording keeps the vocabulary snapshot used when it started. Automatic fuzzy
replacement on save is disabled. The standalone glossary research helper remains
available only through explicit opt-in.
The combined prompt and vocabulary must fit 200 tokenizer tokens. With a cached
Breeze tokenizer, new recording, scheduling and import requests reject overflow
before creating a session or changing the loaded model. Worker validation remains
in place when the tokenizer is absent. Keep a full vocabulary file and supply a
prioritized shorter copy using `--hotwords-file`; terms are never silently truncated.
See the [local vocabulary workflow](docs/labsync-hotwords.md) for candidate
selection, exact token budgets, and saved-preference behavior.

### Speaker diarization

Nemotron identifies anonymous speaker activity independently of the ASR queue.
During recording, the service reads the continuously saved mixed PCM, maintains
speaker cache across chunks, and publishes activity before ASR finishes a phrase.
Overlapping speakers can be active together. Transcript segments receive the
speaker with greatest time overlap; multi-speaker segments are flagged for review.

Complete files use the same stateful engine with incremental FFmpeg decoding.
Speaker intervals and labeled segments are saved alongside the transcript.
Human-edited text and confirmed labels remain under operator control.

New sessions default to diarization on. The first upgrade migrates shared
preferences once; subsequent explicit choices persist. Old transcript artifacts
remain unchanged. `aura refine SESSION --no-diarization` explicitly requests an
ASR-only refinement. Speaker identities are local to each inference session;
matching channel numbers across recordings do not establish a person's identity.

The [validation packet](artifacts/nemotron/README.md) separates implemented
behavior, real execution, latency acceptance, and physical microphone acceptance.

### Summary retirement

New transcripts contain no generated summary. Dedicated LLM code, prompts,
dependencies, UI controls, and summary evaluation runners have been removed.
Historical reports remain dated evidence of the former implementation.

### NVIDIA RE-USE audio processing

New sessions use the fixed `reuse-v1` strategy. Real-time RE-USE enhances the
persisted capture stream before VAD and live ASR. Stop finishes the remaining
live frames and pending ASR. Export uses that enhanced PCM for volume normalization
and 16 kHz mono AAC/M4A encoding. Live transcripts and edits are preserved.
Use `/record` after `/stop` to reserve the next session. It starts receiving audio
as soon as the previous capture acknowledges its final frame, while earlier
sessions can continue processing. See the [shared session workflow](docs/shared-sessions-2026-09-08.md).

ClearVoice and the previous selectable enhancement backends are retired from
product operation. Existing profile preferences migrate to RE-USE. Explicit
legacy `--profile` values receive an instruction to omit the removed option.
Historical evaluation documents retain their original evidence and dates.

Provision RE-USE separately on the NVIDIA service host with
`python3 scripts/setup_reuse_runtime.py`. This leaves the custom CTranslate2
ASR environment intact. CPU-only ARM64 and amd64 clients retain capture,
transport and control support. NVIDIA's RE-USE models use a noncommercial
license; the adopted deployment scope is personal research.

Enhancement failures preserve original audio for recovery. Successful delivery
requires M4A validation and an atomic manifest commit before working audio is
removed. Model availability, streaming acceptance and production activation are
separate checks; see the [C4 architecture and activation gates](docs/architecture/reuse-c4.md)
and [GB10 availability evidence](artifacts/reuse-availability-2026-10-17/README.md).

### Runtime diagnostics and local audit

The runtime report centralizes platform facts for command-line tools, ASR
activation guidance, and the desktop UI. The local audit system records
content-free lifecycle, UI, model, recording, import, splitter, and
diagnostic events.

Audit stewardship includes:

- transcript, summary, audio, prompt, credential, and path redaction;
- stable lowercase event identifiers;
- per-session sequence numbers;
- SHA-256 hash-chain integrity;
- owner-focused local permissions;
- configurable retention;
- Markdown and JSON analysis reports;
- workflow completion, latency, repeated-action, and anomaly review signals.

Canonical design:
[`docs/audit-event-system-design.md`](docs/audit-event-system-design.md).

### Track Splitter

Track Splitter decodes the source through FFmpeg/pydub, locates silence near
the configured target duration, exports ordered chunks, and reports progress.
MP3 exports reuse the source bitrate when the media metadata provides it.

## Session Artifacts and Data Layout

### Output location policy

The shared service stores sessions under `AURA_DATA_DIR` (default
`~/.local/share/project-aura`). Export copies artifacts to a selected local
destination, including downloads from an SSH host. Each session UUID owns its
journal, text revisions, and artifact locators.

Use `/files` in the CLI workspace to list the selected session's output paths,
or `/files --open` to open its local folder. Without a selection, `/files`
locates the most recently updated session. Search meeting titles with `/resume`,
then use `/files` on the selected result.

```bash
uv run --no-sync aura files --last
uv run --no-sync aura files SESSION_ID --open
uv run --no-sync aura export SESSION_ID --format txt --output "./meeting.txt"
```

`live.txt` holds completed live chunks; stop/finalization writes
`transcript.txt`. Export saves the current text snapshot to the chosen local
file and reports its absolute path. For JSON output, UUID prefixes, and remote
files, see [find and open output files](docs/shared-sessions-2026-09-08.md#find-and-open-output-files).

### Canonical session package

`session.json` preserves the meeting identity and source audio locators.
`live.txt`, `transcript.txt`, and explicit `refined.txt` preserve live, edited,
and refined output. `prepared_transcript.json` and `segments.json` retain the
local evidence-search contract. Raw PCM journals and WAV tracks preserve audio
during capture, processing, and gap recovery. After successful export and recovery,
the session retains only mixed M4A audio; refinement reads that M4A directly.
Import sources and independent capture recovery spools keep their existing custody.
See [mixed-M4A retention and existing recordings](docs/shared-sessions-2026-09-08.md#mixed-m4a-retention-and-existing-recordings)
for the preview and cleanup commands.

Progress snapshots omit cumulative transcript segments, retain at most 100 active
updates, and are cleared when a session finishes. Transcript revisions, state
transitions, and failure evidence remain durable.

The [shared-session data layout](docs/shared-sessions-2026-09-08.md#data-and-recovery)
documents service state, uploads, private connection credentials, capture recovery
spools, and unsent editor drafts. Historical session packages remain readable by
the evidence tools.

### Evidence search commands

```bash
aura-evidence rebuild outputs/transcripts outputs/aura-evidence.sqlite3
aura-evidence search-meetings outputs/aura-evidence.sqlite3 "acceptance"
aura-evidence search-segments outputs/aura-evidence.sqlite3 "organization name"
aura-evidence confirmed-actions outputs/aura-evidence.sqlite3
```

The rebuild command writes an atomic derivative from canonical session
artifacts. Meeting, segment, and confirmed-action queries use read-only index
connections.

## Validation and Evidence

### Current evidence summary

The [October 17 native streaming packet](artifacts/live-streaming-2026-10-17/README.md)
records successful Rust capture through a virtual audio monitor into Breeze
CUDA/int8 on the ARM64 GB10, live text before capture ends, pause/resume,
source-frame preservation, and validated M4A export. A separate synthetic
100 ms transport workload compares capture CPU, memory, and upload backlog.
ASR accuracy and latency remain `not_evaluated`. Linux ARM64/amd64 CI is
configured; physical amd64-to-DGX and microphone acceptance remain pending.


The [2026-09-08 shared-service packet](artifacts/shared-session-availability-2026-09-08/)
records two successful public-audio CUDA availability checks, with shared
controls and WAV/M4A export. Quality and latency are `not_evaluated`; the paired
denoise/VAD study awaits acoustic reference review. See the
[implementation and validation scope](docs/shared-sessions-2026-09-08.md).

| Evidence layer | Result |
| --- | --- |
| Regression suite | October 25 Nemotron integration: 362 passing tests; see the [validation packet](artifacts/nemotron/README.md) |
| Nemotron runtime | Complete-file and original-speed 82.94-minute streaming checks passed; speaker-update p95 1.252 seconds |
| Terminal interaction | Synthetic Linux PTY checks passed for slate and sage; includes resize, completion, session navigation, model controls, and detach/exit |
| Product screenshots | User-provided v1.18.0 welcome and recording views; [source records](artifacts/cli-garden-preview/README.md#user-provided-screenshots) preserve image provenance |
| AURA ASR live minimum | 10 real CUDA/int8 transcriptions over five public Common Voice 24 zh-TW clips |
| Paired ASR runtime | AURA Breeze ASR 25 and Meetily Breeze ASR 26 each classify as `valid_target_runtime` |
| Historical LLM packet | Retained evidence for the retired implementation |
| CI | Ubuntu compile/unit checks and Windows hosted smoke and packaging checks |

The
[2026-08-26 Linux native readiness snapshot](artifacts/runtime-readiness/2026-08-26-092252-linux-native-preflight.md)
records the activated RTX/CUDA ASR model-load path, audio and output readiness,
and the former Ollama activation gate. Its status
is `PREFLIGHT_ONLY`; the dated live packets below retain runtime-validity
ownership.

### GPU-only ASR packet

This dated packet preserves the historical paired study. The active ASR
validation contract is availability-first: one explicitly activated real
inference confirms that the pinned system is available and produces a usable
transcript. Accuracy, latency, throughput, VRAM, and cross-model ranking remain
outside that availability check. The retired
`scripts/benchmark_aura_meetily_asr.py` entry point exits before model loading.

[`artifacts/asr-benchmark/2026-07-13-common-voice24-minimum/`](artifacts/asr-benchmark/2026-07-13-common-voice24-minimum/)
contains:

- five public Common Voice 24 zh-TW clips with reference text;
- 20 real transcriptions across the paired AURA and Meetily paths;
- request summaries and run configuration;
- event traces and error logs;
- GPU telemetry;
- latency analysis;
- runtime validity classification;
- source manifest and final decision report.

The clean-speech packet remains historical evidence for its dated execution.
Future audio preprocessing research uses a separately activated study with one
fixed ASR runtime and reviewed ground truth; it evaluates preprocessing effects,
not ASR model performance.

Audit event:
[`docs/audit-events/2026-07-14-gpu-only-asr-live-benchmark/audit-event.md`](docs/audit-events/2026-07-14-gpu-only-asr-live-benchmark/audit-event.md).

### Local Gemma 4 packet

[`artifacts/llm-runtime/2026-07-23-ollama-gemma4-e4b-qat-minimum/`](artifacts/llm-runtime/2026-07-23-ollama-gemma4-e4b-qat-minimum/)
contains:

- the exact Ollama and model configuration;
- 12 real model requests;
- a complete nine-field AURA summary run;
- request summaries and event traces;
- GPU telemetry with AURA ASR resident;
- schema and runtime validity reports;
- latency, analysis, source manifest, and final product decision.

This historical packet records the retired implementation. Current transcription
uses no LLM runtime. September 7 front-end checks are recorded in
[`artifacts/asr-front-end/2026-09-07/runtime-smoke.json`](artifacts/asr-front-end/2026-09-07/runtime-smoke.json).

## Development and Testing

### Run the complete check

```bash
make check
```

This command compiles source and tests, then runs the standard-library
regression suite.

Equivalent commands:

```bash
PYTHONPATH=src python -m unittest discover -s tests
python -m compileall src tests
```

### Focused release checks

```bash
PYTHONPATH=src python -m unittest -q \
  tests.test_versioning \
  tests.test_bump_version
```

### Coverage areas

The regression suite covers:

- file import preparation, formatting, cleanup, queueing, and cancellation;
- durable recording journals, checkpoints, recovery, and partial audio
  preservation;
- session identity and historical transcript/review artifact compatibility;
- historical confirmed-action search;
- SQLite schema validation, atomic rebuild, read-only queries, and path
  containment;
- CUDA activation, model loading, runtime diagnostics, and report formatting;
- live capture source discovery, RMS mixing, VAD, inactivity safeguards, and
  telemetry;
- mixed-M4A retention, legacy codec helpers, normalization, limiter behavior,
  FFmpeg progress, and retryable audio cleanup;
- punctuation, glossary correction, correction logs, and artifact naming;
- speaker diarization timestamps, default migration, and streaming continuity;
- plain text editing, hotwords, concurrent-edit protection, and summary-free packaging;
- RE-USE streaming, offline delivery, source retention, and activation gates;
- scheduled recording calculations;
- Track Splitter selection, ordering, export, and progress;
- audit redaction, integrity, retention, reporting, and workflow analysis;
- Windows-hosted setup, packaging layout, and RTX smoke contracts.

### Build artifacts

```bash
make build
```

The build uses `uv build` to produce a source distribution and wheel from the
package metadata.

## Windows Runtime Path

### Portable onboarding

1. Install or update the NVIDIA driver.
2. Extract `aura-windows-portable-v<version>.zip`.
3. Run `Check-AURA.bat`.
4. Review `diagnostic_report.txt`.
5. Run `Start-AURA.bat`.

The wrappers prepare `.venv`, install dependencies, verify FFmpeg and NVIDIA
visibility, run the shared RTX/CUDA diagnostics, and launch the same PyQt6
application used by Linux.

### Developer validation

```powershell
nvidia-smi
python scripts/runtime_report.py
python scripts/windows_gpu_smoke.py
python scripts/windows_asr_artifact_smoke.py
```

The Windows path includes:

- hosted GitHub Actions for compile, unit, PyQt import, runtime report, and
  portable packaging;
- a gated self-hosted RTX lane for real model-load and ASR artifact smoke;
- root-level PowerShell and batch entry points;
- a versioned portable ZIP builder;
- platform-specific setup and activation guidance.

Detailed guides:

- [`docs/windows_setup.md`](docs/windows_setup.md)
- [`docs/windows_native_roadmap.md`](docs/windows_native_roadmap.md)
- [`docs/windows_known_issues.md`](docs/windows_known_issues.md)

## Release and Versioning

Project AURA uses semantic versioning. Package versions use
`MAJOR.MINOR.PATCH`; Git tags and GitHub Releases use `vMAJOR.MINOR.PATCH`.

Prepare a version:

```bash
make bump-version BUMP=patch RELEASE_DATE=YYYY-MM-DD
make check
make build
```

The version helper synchronizes:

- `pyproject.toml`;
- `src/aura/metadata.py`;
- `uv.lock`;
- the README `Refactor Version` row;
- the README `Next Release Candidate` row;
- the README `Latest Update` heading.

`Latest Published Tag` records the release tag that currently exists. The
candidate row records the package version preparing for its next annotated tag
and GitHub Release.

The complete release contract is documented in
[`docs/versioning.md`](docs/versioning.md).

## Troubleshooting

### GPU memory pressure

- Breeze uses `int8`; the optional Parakeet runtime uses FP32.
- Close other GPU-intensive applications before long recordings.
- Use Runtime Diagnostics to review device state and model readiness.
- The shared service closes its inference subprocess when idle and before
  switching models, releasing that process's CUDA allocations. Explicitly
  preloaded models stay resident until `/model unload`, a different-model job,
  or service shutdown.

### CUDA activation

- Run `nvidia-smi`.
- Run `python scripts/runtime_report.py`.
- Confirm CUDA, cuBLAS, cuDNN, `ctranslate2`, and `faster-whisper` readiness.
- Refresh the desktop environment with `make setup-app` after dependency updates.

### Audio source discovery

- Confirm microphone and output devices in system settings.
- Confirm the PulseAudio/PipeWire compatibility service.
- Inspect sources with:

```bash
pactl info
pactl list short sources
```

- Runtime status and event logs record the selected source and active capture
  path.

### Punctuation activation

If punctuation falls back to rules, install the `punctuation` extra and reload
the ASR model. Reload clears the cached punctuation load failure and retries.
Finish and drain active recordings before reloading the worker.
Keep the runtime log for the exact dependency or model-access error. The
[punctuation runtime guide](docs/punctuation-runtime.md) provides the compatible
Torch/torchvision pair and a real cached-model check that fails on rule fallback.

### Speaker diarization activation

- Run `python3 scripts/setup_nemotron.py` and check `aura doctor`.
- Resolve missing runtime, model cache, or CUDA errors before recording, or
  explicitly select `--no-diarization`.
- During recording, a diarization failure leaves audio and ASR running and marks
  speaker analysis as failed. Use recovery after stopping to retry from saved audio.
- Catch-up status means speaker activity is delayed; it is not a current-speaker
  assertion. Preserve pending audio until analysis completes.

### Long media and output size

- Keep FFmpeg visible on `PATH`.
- Select an output location with at least 1 GiB of available capacity.
- Use Track Splitter for delivery-sized media chunks.
- Review processing metrics for normalization stages, elapsed time, and export
  paths.

### FAQ

#### How do I start the CLI, and what does `uv run --no-sync aura` mean?

For a first launch from the repository directory, run `uv run aura`; the base
package includes the terminal dependencies. Once your application environment
is installed, run:

```bash
uv run --no-sync aura
```

`uv` manages the Python project environment; `run` executes its `aura` entrypoint.
`--no-sync` uses installed dependencies without synchronizing them first. It does
not freeze source code. Reopen the client after source updates; install newly
required dependencies deliberately. Use `/doctor` to check client/service versions,
and restart an older backend only after active work finishes.

The welcome screen lists `/record`, `/resume`, `/model`, and `/help`. Use
`uv run --no-sync aura --palette sage` for warm gray accents; slate is the default.
`/animations off` freezes the owl, while `/graphs off` hides measured history.
See the [CLI workspace guide](#interactive-cli-workspace) and [Fig. 1](#cli-welcome).

#### How do I name a session and complete commands?

```text
/record --title "English meeting" --model parakeet-tdt-0.6b-v2
/transcribe recording.wav --title "Interview"
```

`--title` names a new session; quote names containing spaces. The default is
`Meeting`. Existing-session renaming is not currently exposed by the CLI.
Press Tab after `/mo`, `/model para`, or `/record --mo` to complete the command,
model or option. Press Tab again to cycle matches; Enter executes.

#### Why is ASR unloaded, and how do I switch models?

Entering the CLI does not allocate GPU memory. Recording and transcription load
the selected model automatically. Use these commands for explicit control:

```text
/model
/model parakeet-tdt-0.6b-v2
/model breeze
/model load
/model unload
```

A successful selection becomes the shared default for new sessions. Existing
sessions retain their model snapshot. Explicit preloads remain resident across
idle periods and CLI disconnects; unload explicitly when finished. Parakeet v2
is English-only and requires the optional Linux CUDA runtime and downloaded
checkpoint described in [the setup instructions](#optional-english-asr-parakeet-v2).

#### Why can a 0.6B model use several GB of GPU memory?

0.6B means approximately 600 million parameters. FP32 weights alone are roughly
2.4 GB in decimal units; buffers, activations, CUDA workspaces and allocator
reservations add to that. AURA currently uses FP32 for Parakeet. FP16/BF16 and
ONNX alternatives are candidates, not verified improvements for this application.
See [memory accounting and precision decisions](docs/asr-inference-decision-2026-09-09.md#memory-and-precision-interpretation).

#### What should I do after a transcription gap or failed session?

Use `/inspect` to read the original cause and saved artifacts. After stopping,
`/recover` retries failed and queued recording chunks once; `/resume` only reopens
a workspace. The GUI provides a recovery button. Human edits remain unchanged;
export recovered machine text separately:

```text
/recover
/export SESSION_ID --format recovered --output recovered.txt
/export SESSION_ID --format m4a --output recording.m4a
```

Known output errors allow recording to continue with a visible gap count. Runtime,
storage and unknown failures stop work. See [recovery behavior and limitations](docs/shared-sessions-2026-09-08.md#recover-transcription-gaps).

#### Can another computer send its microphone audio to this GPU backend?

Yes. Install the CLI and capture extras on the recording computer:

```bash
uv sync --locked --extra cli --extra capture
uv run --no-sync aura --ssh USER@GPU_HOST
```

Then enter:

```text
/record --title "Remote meeting" --source microphone --capture-location client --model parakeet-tdt-0.6b-v2
```

`client` selects the recording computer's microphone. The default `server` selects
backend devices. The client needs Python, uv, SSH, audio-device dependencies and
local storage, but no GUI, CUDA or ASR weights. The GPU host needs the full backend.
Use SSH key authentication; `ssh -o BatchMode=yes USER@GPU_HOST 'command -v aura'`
must succeed. Audio is saved locally and forwarded to the backend; the CLI receives
updated text. Follow the [remote setup guide](docs/shared-sessions-2026-09-08.md#remote-operation).

#### Is free Tailscale enough, and is live audio UDP or TCP?

Tailscale Personal supports a personal two-computer setup; check the
[current plan and eligibility](https://tailscale.com/pricing). Use ordinary
OpenSSH over the Tailscale address. AURA sends WebSocket audio through an SSH TCP
tunnel. A direct Tailscale connection normally carries that traffic over WireGuard
UDP; DERP relay uses a different outer transport. AURA itself remains TCP-based.
See [Tailscale connection types](https://tailscale.com/docs/reference/connection-types).

Each uncompressed 16 kHz, 16-bit mono track carries about 256 kbps before protocol
overhead. However, the current sender waits for a reply after every 30-ms frame.
A sustained network round trip plus server handling time above that frame duration
can accumulate upload lag even when bandwidth is sufficient. A paid plan does not
remove this application-level limitation. Check `tailscale ping GPU_HOST` and
`tailscale status`; direct connectivity is preferable to relay for performance.
See [Tailscale troubleshooting](https://tailscale.com/docs/reference/troubleshooting/poor-performance-tailnet).

Audio is forwarded continuously, while ASR text is produced in VAD-delimited
chunks rather than token-by-token. Bounded pipelining/batched acknowledgements,
WAN reconnect behavior and two-host sustained capture require their own validation;
they are not delivered by this version bump.

#### Should I install AURA with npm or pnpm?

This repository is a Python/uv application, with `pyproject.toml` and `uv.lock`.
It has no Node package installation to migrate. A similarly named Node/Electron
project needs its own repository-specific instructions.

## Documentation Map

| Document | Purpose |
| --- | --- |
| [Complete C4 model and interactive architecture](docs/architecture/c4/README.md) | Source-backed C1–C4, dynamic/deployment diagrams, SVG/PNG and reproducible rendering |
| [`docs/shared-sessions-2026-09-08.md`](docs/shared-sessions-2026-09-08.md) | Shared service, remote capture, CLI operations, and gap recovery |
| [CLI screenshots, previews and validation](artifacts/cli-garden-preview/README.md) | Original screenshot provenance, slate/sage previews, animation and synthetic terminal checks |
| [`docs/asr-inference-decision-2026-09-09.md`](docs/asr-inference-decision-2026-09-09.md) | Model/precision decisions, memory interpretation, and optimization gates |
| [`docs/architecture_decisions.md`](docs/architecture_decisions.md) | Module ownership, GPU execution, session identity, evidence, output, and platform decisions |
| [`docs/aura-llm-agent-product-strategy.md`](docs/aura-llm-agent-product-strategy.md) | Historical product strategy; summary implementation retired September 7 |
| [`docs/audit-event-system-design.md`](docs/audit-event-system-design.md) | Audit schema, privacy, integrity, retention, analysis, and operator controls |
| [`docs/asr_postprocess_fuzzy_glossary.md`](docs/asr_postprocess_fuzzy_glossary.md) | Glossary correction thresholds, artifacts, and validation path |
| [`docs/denoise_upgrade_plan.md`](docs/denoise_upgrade_plan.md) | Far-field corpus, denoise candidates, evaluation metrics, and promotion gate |
| [`docs/first-principles-aura-meetily-review.md`](docs/first-principles-aura-meetily-review.md) | Cross-repository product ownership and capability migration evidence |
| [`docs/refactor_plan.md`](docs/refactor_plan.md) | Refactor phases, module boundaries, and acceptance checks |
| [`docs/versioning.md`](docs/versioning.md) | Semantic version synchronization, checks, builds, tags, and releases |
| [`docs/windows_setup.md`](docs/windows_setup.md) | Windows environment preparation and RTX validation |
| [`docs/windows_native_roadmap.md`](docs/windows_native_roadmap.md) | Windows runtime and portable release direction |
| [`docs/windows_known_issues.md`](docs/windows_known_issues.md) | Platform activation guidance and tracked validation layers |

## Repository Data Stewardship

- Application source, tests, small stable fixtures, documentation, and public
  evidence packets belong in version control.
- Private recordings and transcripts belong in the operator-selected output
  location, `outputs/`, or a dedicated data repository.
- Canonical `*_session/` directories created inside the checkout remain
  ignored local operator data.
- `tests/fixtures/` carries small, stable samples that directly support
  regression checks.
- `artifacts/` carries public, source-described, reproducible runtime evidence.
- `.record/`, local virtual environments, build products, transient runtime
  files, and private operator data stay within their designated local storage.
- Audit events remain content-free and apply redaction, local permissions,
  retention, and integrity controls.
- Credentials remain in local environment or secret-store paths.

## License

Project AURA is available under the [MIT License](./LICENSE).

Copyright (c) 2026 Jason Chia-Sheng Lin.
