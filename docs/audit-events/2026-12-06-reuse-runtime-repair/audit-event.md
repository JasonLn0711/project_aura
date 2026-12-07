# RE-USE runtime repair — December 6, 2026

## Failure and repair

Jason reported a local AURA v1.18.0 recording that moved from `recording`
to `failed` after Breeze loaded. The terminal reported:

```text
AURA: RE-USE enhancement failed: RE-USE runtime is unavailable. On the CUDA host run: python3 scripts/setup_reuse_runtime.py. Original audio retained; use /recover after repair.
```

The local service lacked `runtime/reuse-venv`. The documented installer
created the isolated environment and installed PyTorch and torchaudio for CUDA
13.0. Compiling the extensions with the available CUDA 13.3 compiler failed
with a compiler/header mismatch. The repair installed the upstream Linux x86_64
CPython 3.12 wheels for `causal-conv1d==1.7.0` and
`mamba-ssm==2.3.2.post1`, built for CUDA 13, Torch 2.9 and the C++11 ABI.
The two pinned NVIDIA snapshots were provisioned with
`python3 scripts/setup_reuse_runtime.py --download-only`. The original service
picked up the installed runtime on the next recovery request.

## Recovery and evidence

The [validation packet](../../../artifacts/reuse-repair-2026-12-06/README.md)
records the original 0.57 s mixed WAV, the service's recoverable 0.33 s prefix
and the end-to-end generated-speech check. Audio after capture stopped was
unavailable. AURA retains the original spool and detailed evidence on the host.

For a recurrence, use [the recovery guide](../../shared-sessions-2026-09-08.md#recover-transcription-gaps)
and compare the [native spool](../../shared-sessions-2026-09-08.md#durable-delivery)
with the service journal before interpreting an M4A as the complete retained
capture. Provision and check RE-USE on the service host. After recording has
stopped, use `/recover SESSION_ID` and verify `ready`, the exported file and
its duration. Native frames beyond the service cursor can still be preserved
as a separate WAV, using the track order in the native manifest.

## FIRST PRINCIPLE and next check

Reliable recording time and recoverable source audio are the scarce resources.
AURA owns the runtime, recovery procedure and evidence. Planning holds status,
capacity and the normal-use acceptance gate in the
[December 6 day note](https://github.com/JasonLn0711/planning-everything-track/blob/main/weeks/2026-W49/days/2026-12-06.md#aura-reuse-repair-2026-12-06)
and [project locator](https://github.com/JasonLn0711/planning-everything-track/blob/main/data/projects/2026-05-project-aura-refactor.md#aura-reuse-repair-2026-12-06).

Jason owns the next normal microphone or combined-source recording check.
The operator can confirm audible input and a decodable M4A for that run.
The [November 20 display-latency gate](../2026-10-17-live-streaming-reliability/audit-event.md#streaming-display-2026-11-20)
retains its own evaluation scope.

The [December 7 course closeout](../2026-12-07-transcript-archive/audit-event.md)
records the stop, export, and archive checks. The next normal-use check remains
verification of audible physical input and a decodable M4A from the same session.
