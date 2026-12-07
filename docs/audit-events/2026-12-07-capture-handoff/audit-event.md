# Recording handoff and glossary optimization

On December 7, 2026, AURA separated the next recording's capture from the
previous session's export. The next session can reserve capture during Stop and
start once the producer acknowledges its final durable frame. Export uses the
live RE-USE journal and completed repair ranges. Pending gaps retain the original
audio for recovery. [Operator workflow](../../shared-sessions-2026-09-08.md)
and [RE-USE architecture](../../architecture/reuse-c4.md).

The Rust capture loop reuses frame buffers. A differential check matched all
1,000 synthetic mixed PCM frames byte for byte. The Python capture path removed
a lock acquired only by its writer. The [native handoff test](../../../tests/test_native_capture.py)
covers capture while the preceding export is blocked.

The glossary scan shares candidate windows of the same length and scores each
distinct candidate once per term. All 81 synthetic comparisons matched the
prior result, including correction records and offsets. Median elapsed time
across five runs moved from 328 to 17 ms for 1,080 characters and from 330 to
67 ms for 1,594 characters. The package resource owns the glossary. The
checkout's config path points to it, and the wheel test verifies the packaged
resource outside the checkout. [Glossary guide](../../asr_postprocess_fuzzy_glossary.md).

A future operational check on the service host will measure real microphone
handoff and verify M4A playback. Synthetic timing and parity cover the exercised
fixtures and software paths.
