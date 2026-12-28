# Definition of done — mandatory release gates

Every gate must have PASS with evidence; if any required gate is not tested or fails, app may be a development build but must not be described as fully release-ready. Platform-specific optional verification can be honestly labelled experimental; primary local 8 GB Mac target must be tested if claimed. Phone mode is an advanced supported workflow, requires secure setup proof to advertise.

| ID | Gate | Evidence |
|---|---|---|
| R01 | Clean setup from README; pairing and missing prerequisite help | clean-install logs + UI check |
| R02 | Free local-only inference, no auth/API key/cloud, offline after setup | disconnected run + outbound audit |
| R03 | Local model selection, sequential memory handling, one-model fallback | adapter tests + real run |
| R04 | Fast/Balanced/Deep actual bounded stages, cancel, retry, errors | mode integration + real matrix |
| R05 | Real static files from prompt; verified browser rendering/test feedback | successful real generated fixture + functional tests |
| R06 | Modify same project preserving working features, edit/save, conflict detection | follow-up + manual edit E2E |
| R07 | Project create/open/rename/search/delete, durable saves/restart, history/restore | persistence E2E and crash/restart tests |
| R08 | Bundled skill recommendations/install/selection, import/disable/remove, exact provenance | skill tests + E2E |
| R09 | Interactive isolated preview (click/type/scroll/resize) and responsive UI | browser E2E + desktop/mobile screenshot review |
| R10 | Export valid offline static ZIP; no project/private metadata; user can run independently | zip inspect + independent fixture open |
| R11 | Auth, CSRF, host, request size, unsafe paths/output/skill, no generated native execution | adversarial suite |
| R12 | Preview containment, external request/popup/websocket/file access blocked, timeout handling | isolated browser adversarial tests |
| R13 | Disk failure, timeout, invalid JSON, model missing, interrupted/cancelled jobs preserve prior revision | fault tests |
| R14 | Accessibility and basic mobile usability; all controls functional and errors actionable | keyboard/manual review + E2E |
| R15 | Document/private Tailscale mode with pairing/strict origin; actual private phone check before advertising | integration/security proof or clearly blocked claim |
| R16 | Performance and real benchmark report on target hardware; accurate compatibility | TESTING_BENCHMARKS matrix + measured device evidence |
| R17 | Full user/runbook/troubleshooting, privacy/security/contribution docs, licensing/third-party notices, changelog | repo audit |
| R18 | Fresh checkout reproducibility, complete deterministic release test, no placeholders/secrets/generated user data in Git | clean CI/local check + status |

## Required commands in implemented repo
Provide cross-platform instructions and actual scripts for:
```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python app.py --diagnostics
python -m unittest discover -s tests -v
python scripts/test_browser.py
python scripts/test_real_models.py --mode all --report docs/REAL_MODEL_REPORT.md
python scripts/check_release.py
python app.py
```
Implement these named entrypoints or document tested equivalents, with nonzero failure codes and honest skip reporting; check_release must refuse READY if mandatory evidence is missing/stale/failed. CI should run deterministic+browser tests with fixture model, not claim real-model evidence in CI. Use local hardware for real gates.

## Repository release artifacts
README accurate, docs/USER_GUIDE.md, docs/IMPLEMENTATION_STATUS.md, docs/REAL_MODEL_REPORT.md, docs/RELEASE_REPORT.md, SECURITY.md, PRIVACY.md, CONTRIBUTING.md, CHANGELOG.md, LICENSE, THIRD_PARTY_NOTICES.md, appropriate .gitignore, requirements, all scripts and tests. No model weights, .venv, databases, user files, skill imports, logs, credentials, or screenshot personal data committed. Include sanitized product screenshots and an example generated project only if validated and clearly labelled. MIT is proposed; owner confirms copyright holder/license. Record licenses and model provider terms rather than assuming all model licenses are MIT. Do not redistribute weights.

## Deliverable and GitHub
Prepare local repository release v1.0.0 with concise description of tested functionality, install instructions, limitations, supported hardware and release evidence. Run Git diff/status and test gate. Do not auto-push/tag/publish; give owner safe step-by-step commands to create a repo and tag only after authorization/verification. Never overwrite remote contents. Distinguish 'implemented' from 'release ready'. No misleading claims such as unlimited capability, zero hardware costs, or bigger-model parity.
