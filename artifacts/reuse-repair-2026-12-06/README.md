# RE-USE runtime repair evidence — December 6, 2026

The December 6 repair was verified on the local Ubuntu service host with an
NVIDIA GeForce RTX 4090 Laptop GPU and driver `580.178.04`. AURA v1.18.0 used
Breeze, Nemotron and the isolated `reuse-v1` environment with PyTorch
`2.9.1+cu130`. The recorded validation mode is `availability_validation`.

| Check | Input | Observed result |
| --- | --- | --- |
| Real-time RE-USE | Generated speech fixture, 122,160 samples | One GPU run emitted audio before end of input and returned exactly 122,160 samples. Model revision `4c0c186272ca853cd18d832fc5c28777b62f32d1`. |
| Offline RE-USE | Same WAV fixture | One GPU run returned exactly 122,160 samples. Model revision `0ee310117ef0ae1e652654c821cf140bdcdc8415`. |
| AURA service | Same fixture padded to 255 native 30 ms frames | The Rust helper delivered all 122,400 samples. Live enhancement processed all samples with `speech-guard-v1`. Breeze produced one nonempty segment, Nemotron completed, and the service committed a decodable M4A and reached `ready`. |
| Original session | Audio retained at the time of failure | The native spool held 9,120 mixed samples (0.57 s), including the 5,280 samples (0.33 s) received by the service. A byte comparison verified the service journal as the native mixed prefix. The separately exported original WAV preserved all 9,120 samples. After `/recover`, the existing session reached `ready` and its committed 0.33 s M4A decoded successfully. |

Both standalone model checks and the service fixture support
`LIVE_MINIMUM_COMPLETED` and `valid_target_runtime`. The service test used
generated input and the Rust transport, so the next normal recording remains
the physical microphone and combined-source acceptance check. Accuracy,
endpoint-to-display latency and denoising quality remain `not_evaluated`.
The original session evidence establishes audio custody and recovery of the
received prefix.

The host-local evidence under `runtime/reuse-repair.p9oKfi/` includes
`model-check/receipt.json`, `model-check/stream-events.json`,
`service-receipt.json` and `recovery-receipt.json`. The native spool and
recovered media remain in private AURA session storage. This aggregate is
the shareable evidence for the [incident and operator route](../../docs/audit-events/2026-12-06-reuse-runtime-repair/audit-event.md).
