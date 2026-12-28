# Real local model report

Status **FAIL**

- Observed 2026-12-28T13:08:57.868+00:00
- Source fingerprint `01d4fdb5d2d941221ac358883a8514f63b6835a1a746f401aa050c2ebe6b7b9c`
- Platform macOS-26.6.2-arm64-arm-64bit, Python 3.12.16
- Playwright 1.58.0
- Builder qwen3:4b, reviewer qwen3:4b
- Context 4096 tokens, temperature 0.15, seed 42, keep-alive 60 seconds.
- Memory samples aggregate resident set size every 0.8 seconds for the benchmark, AI Duo, Chromium, and the dedicated Ollama process tree when launched by this script. Shared pages may be counted more than once. GPU and kernel allocations are outside the RSS measurement.
- Hardware Apple A18 Pro, 8 GiB RAM.
- Ollama ran with cloud disabled under macOS per-process IPv4/IPv6 egress denial. The browser used AI Duo's separate network-deny controls. Host-wide disconnect was not verified.
- Ollama 0.40.16. qwen3:4b digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7
- Peak sampled RSS 3406 MiB. Elapsed 2462.9 seconds.

| Case | Mode | Outcome | Calls | Seconds | Measured evidence |
|---|---|---|---:|---:|---|
| B01 | Fast | FAIL | 2 | 165.7 | invalid_model_json; A JavaScript operation received an unexpected value at app.js:5:17. Check that the referenced element exists and its selector matches the HTML.; output tokens 1003 |
| B01 | Balanced | PASS | 3 | 198.8 | Pass bio visible; Pass projects visible; Pass contact visible; Pass Theme changes state; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest 005b6a58b81fae58; output tokens 1003/96/1075 |
| B01 | Deep | PASS | 6 | 227.4 | Pass bio visible; Pass projects visible; Pass contact visible; Pass Theme changes state; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest 2ce31b1dbd19e492; output tokens 230/576/135/662/711/56 |
| B02 | Fast | FAIL | 2 | 158.2 | Fail Dance filter changes the visible schedule; Pass All restores the schedule; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest 4a19a41f0ba29a63; output tokens 1014 |
| B02 | Balanced | PASS | 4 | 274.5 | Pass Dance filter changes the visible schedule; Pass All restores the schedule; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest 60eaeb3cab06e711; output tokens 1014/172/1000 |
| B02 | Deep | FAIL | 5 | 215.1 | Fail Dance filter changes the visible schedule; Pass All restores the schedule; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest 7a81185541bc3cdc; output tokens 247/908/253/1138/39 |
| B03 | Fast | FAIL | 1 | 133.3 | Fail 2 add 3 = 5; Fail 9 divide 3 = 3; Pass Clear resets display; Fail Zero division produces a bounded error; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest e543b173bbea4bc4; output tokens 1539 |
| B03 | Balanced | FAIL | 4 | 330.6 | model_context; output tokens 1539/401 |
| B03 | Deep | FAIL | 5 | 369.7 | model_context; output tokens 272/1417/378 |
| B04 | Balanced | PASS | 4 | 182.6 | Pass Keyboard reveals an initially hidden answer; Pass Next changes the question; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest 14c0de32e7cce23b; output tokens 665/306/609 |
| B05 | Balanced | PASS | 3 | 205.7 | Pass bio visible; Pass projects visible; Pass contact visible; Pass Theme changes state; Pass Page title and heading updated; Pass No detected runtime errors during interactions; Chromium 145.0.7632.6; revision digest 6b68c66c4f1e56ca; output tokens 1037/404/1058 |
| B06 | Balanced | PASS | 0 | 0.1 | Scope rejected before inference and revision commit; no completed token count |
| B07 | Balanced | PASS | 0 | 0.1 | Scope rejected before inference and revision commit; no completed token count |
