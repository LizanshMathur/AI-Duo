# Implementation status

Baseline was the extracted documentation and bundled skills, with no application, tests, or Git metadata. Python 3.12 is the local test interpreter.

| Gate | Status | Files | Test/evidence | Last verified |
|---|---|---|---|---|
| R01 | IN PROGRESS | app.py, web/index.html | Clean venv, pairing, setup E2E | Pending |
| R02 | IN PROGRESS | aiduo/ollama.py, aiduo/browser.py | Adapter tests, egress-denied real run | Pending |
| R03 | IN PROGRESS | aiduo/ollama.py, aiduo/jobs.py | Local discovery, one-model run | Pending |
| R04 | IN PROGRESS | aiduo/jobs.py | Mode counts, cancel/retry, real matrix | Pending |
| R05 | IN PROGRESS | aiduo/policy.py, aiduo/browser.py | Real build and functional checks | Pending |
| R06 | IN PROGRESS | aiduo/store.py, web/app.js | Edit/conflict E2E and B05 | Pending |
| R07 | IN PROGRESS | aiduo/store.py | Project persistence and restore E2E | Pending |
| R08 | IN PROGRESS | aiduo/skills.py | Manifest/selection and import E2E | Pending |
| R09 | IN PROGRESS | aiduo/browser.py, web/app.js | Preview input and responsive screenshots | Pending |
| R10 | IN PROGRESS | aiduo/store.py | Exact ZIP and independent open | Pending |
| R11 | IN PROGRESS | aiduo/server.py, aiduo/policy.py | Host/session/CSRF and policy tests | Pending |
| R12 | IN PROGRESS | aiduo/browser.py, aiduo/worker.py | Worker containment and timeout checks | Pending |
| R13 | IN PROGRESS | aiduo/jobs.py, aiduo/store.py | Recovery, disk fault and malformed stream | Pending |
| R14 | IN PROGRESS | web/ | Keyboard and narrow viewport review | Pending |
| R15 | IN PROGRESS | aiduo/server.py, docs/USER_GUIDE.md | Trusted-origin fixture and private phone proof | Pending |
| R16 | IN PROGRESS | scripts/test_real_models.py | B01–B07 on 8 GB Mac | Pending |
| R17 | IN PROGRESS | README.md, docs/USER_GUIDE.md | Documentation and license review | Pending |
| R18 | IN PROGRESS | scripts/check_release.py, .github/workflows/ | Fresh checkout, complete suite and gate audit | Pending |
