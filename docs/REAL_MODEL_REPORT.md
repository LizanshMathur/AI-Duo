# Real local model report

Status **IN PROGRESS**

- Observed 2026-12-28T12:49:53.727+00:00
- Platform macOS-26.6.2-arm64-arm-64bit, Python 3.12.16
- Playwright 1.58.0
- Builder qwen3:4b, reviewer qwen3:4b
- Context 4096 tokens, temperature 0.15, seed 42, keep-alive 60 seconds.
- Memory samples aggregate resident set size every 0.8 seconds for the benchmark, AI Duo, Chromium, and the dedicated Ollama process tree when launched by this script. Shared pages may be counted more than once. GPU and kernel allocations are outside the RSS measurement.
- Hardware Apple A18 Pro, 8 GiB RAM.
- Ollama ran with cloud disabled under macOS per-process IPv4/IPv6 egress denial. The browser used AI Duo's separate network-deny controls. Host-wide disconnect was not verified.
- Ollama 0.40.16. qwen3:4b digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7
- Peak sampled RSS 3430 MiB. Elapsed 912.9 seconds.

| Case | Mode | Outcome | Calls | Seconds | Measured evidence |
|---|---|---|---:|---:|---|
| B01 | Fast | FAIL | 2 | 181.7 | test_failed; JavaScript raised an uncaught page error.; output tokens 868/818 |
| B01 | Balanced | FAIL | 2 | 117.3 | invalid_model_json; Remove network, dynamic code, or unsupported resource APIs.; output tokens 868 |
| B01 | Deep | FAIL | 6 | 294.4 | test_failed; Load CSS through styles.css only.; output tokens 193/620/169/669/702/673 |
| B02 | Fast | PASS | 1 | 81.1 | Pass Dance filter changes the visible schedule; Pass All restores the schedule; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest e9cc67ca33c532a3; output tokens 1042 |
| B02 | Balanced | FAIL | 3 | 237.1 | Fail Dance filter changes the visible schedule; Pass All restores the schedule; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest b6e633421037b0fb; output tokens 1042/336/1179 |
