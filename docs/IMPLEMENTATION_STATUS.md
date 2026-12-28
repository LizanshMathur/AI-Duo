# Implementation status

The handoff baseline contained specifications and bundled Markdown skills. Python 3.12 is the local validation interpreter. All rows below refer to this development build. The release checker requires dated passing evidence for every gate.

| Gate | Status | Files | Test/evidence | Last verified |
|---|---|---|---|---|
| R01 | PASS | app.py, web/index.html, requirements.txt | Fresh checkout and virtual environment. CLI diagnostics, terminal pairing and missing-prerequisite browser test. | 2026-12-28 |
| R02 | BLOCKED | aiduo/ollama.py, aiduo/worker.py, scripts/test_real_models.py | Ollama sandbox denied outbound IPv4 and IPv6. Browser app requests stayed on loopback in the UI test, and 180 sampled benchmark socket checks found no non-loopback endpoints. Full disconnected host run and outbound audit still required. | 2026-12-28 |
| R03 | PASS | aiduo/ollama.py, aiduo/jobs.py | Real Qwen one-model runs exercised separate role calls. Adapter tests covered local-only metadata, missing weights and explicit unload when switching tags. | 2026-12-28 |
| R04 | PASS | aiduo/jobs.py, aiduo/reasoning.py | Deterministic mode calls, schema repair cap, stop in each model stage, retry with a new run ID, error states and cancellation in validation. Real quality is tracked at R16. | 2026-12-28 |
| R05 | PASS | aiduo/policy.py, aiduo/browser.py, scripts/test_real_models.py | Real B01 Balanced passed portfolio and theme checks in the corrected build. Initial B02 Fast passed filter and reset checks. | 2026-12-28 |
| R06 | PASS | aiduo/store.py, web/app.js, scripts/test_real_models.py | Real B05 changed the title and heading on the same project and preserved three visible sections and the theme toggle. Manual save, conflict handling and browser drafts passed. | 2026-12-28 |
| R07 | PASS | aiduo/store.py, web/app.js | Browser lifecycle covered create, search, open, rename, delete, history, restore and re-pair after restart. Interrupted jobs preserve the saved revision. | 2026-12-28 |
| R08 | PASS | aiduo/skills.py, web/app.js | Browser and deterministic tests exercised recommendation, local import and review, selection, disabling, removal, collisions and checksum provenance. | 2026-12-28 |
| R09 | PASS | aiduo/browser.py, aiduo/worker.py, web/app.js | Real Chromium preview interaction and PNG update tests. Manual inspection of desktop and 390 px workspace screenshots. | 2026-12-28 |
| R10 | PASS | aiduo/store.py, scripts/test_browser.py | Exact flat ZIP inspection, stable archive bytes and independent load with a working theme toggle. | 2026-12-28 |
| R11 | PASS | aiduo/server.py, aiduo/core.py, aiduo/policy.py, aiduo/skills.py | Pairing, CSRF, duplicate/rebound Host, origin, payload limits, unsafe files and skill manifests, local adapter, malformed HTML attributes and source-policy tests. | 2026-12-28 |
| R12 | PASS | aiduo/browser.py, aiduo/worker.py | Sandboxed Chromium checked blocked network, file, WebSocket, popup and download attempts together with process timeout on looping JavaScript. | 2026-12-28 |
| R13 | PASS | aiduo/jobs.py, aiduo/store.py, tests/test_integration.py | Simulated disk/write failures, restart recovery, context and stream failures, unavailable models and cancellation preserve committed revisions. | 2026-12-28 |
| R14 | PASS | web/index.html, web/app.css, scripts/test_browser.py | Keyboard operation, browser accessibility names, narrow-layout checks, manual screenshots and measured light/dark text contrast. Website label checks are heuristics. | 2026-12-28 |
| R15 | BLOCKED | aiduo/server.py, docs/USER_GUIDE.md | Trusted private origin, secure cookie, CSRF and forwarded-host tests passed. Actual Tailscale and phone configuration and non-tailnet access proof unavailable on this workstation. | 2026-12-28 |
| R16 | FAIL | scripts/test_real_models.py, docs/REAL_MODEL_REPORT.md | Completed the 8 GB Mac matrix. Seven of 13 cases passed. Fast portfolio, Fast and Deep festival, and all calculator modes failed at the measured 4096-token profile. The 8192-token retest completed and still failed the four arithmetic checks. Final source also needs fresh full-matrix evidence. | 2026-12-28 |
| R17 | BLOCKED | README.md, docs/USER_GUIDE.md, LICENSE, THIRD_PARTY_NOTICES.md, SECURITY.md, PRIVACY.md, CONTRIBUTING.md, CHANGELOG.md | Documentation present. Owner confirmation of the proposed MIT copyright attribution and a private reporting channel are required before public release. | 2026-12-28 |
| R18 | PASS | scripts/check_release.py, .github/workflows/check.yml, .gitignore | Clean local clone from a disposable commit, fresh virtual environment, passing deterministic and browser suites, clean Git hygiene and a release checker that fails on missing evidence. | 2026-12-28 |

## Remaining validation

- Run a complete build, edit and export while the test host has all outbound networking denied except loopback. Capture outbound audit evidence for AI Duo, Ollama and sandboxed Chromium. The macOS per-process network profile used for Ollama does not support Chromium's nested sandbox.
- Resolve the failed benchmark cases and rerun the entire B01–B07 matrix against the final source, using a tested local profile. See the [real model report](REAL_MODEL_REPORT.md).
- On an authorized private tailnet, repeat the [phone procedure](USER_GUIDE.md#private-phone-access) on a phone. Check non-tailnet denial and confirm that raw Ollama stays unreachable remotely.
- Confirm license attribution and private vulnerability reporting before publication.
