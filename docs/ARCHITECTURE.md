# Architecture and repository map

## Decisions
- Backend: Python 3.11+, standard-library HTTP server (ThreadingHTTPServer with explicit router, limits and auth middleware), urllib/http.client or equivalent bounded local transport, pathlib, sqlite3, zipfile, unittest. No heavy framework.
- Frontend: vanilla HTML/CSS/JS, static local assets, no CDN or build tool. Browser serves same-origin app API; polling job events with sequence IDs is sufficient and must be nonblocking. No Node dependency.
- Browser validation: Playwright Python + free Chromium; one required local setup dependency for real rendering tests (distinct from model calls). Pin/test versions; use the lock/requirements file. Do not disable Chromium security sandbox to make tests pass. If rendering is unavailable, mark checks unavailable; full supported release is blocked until the setup path fixes it.
- Storage: SQLite (WAL where appropriate) for metadata, preferences, jobs/events, projects, skill registry and revision pointers; immutable revision folders for source snapshots. Use schema migrations, transactions, checksums, atomic replace and startup consistency checks.
- Models: Ollama on loopback only; no remotely hosted inference. Models loaded sequentially with unload/keepalive guidance and a process-wide queue; no multiple expensive jobs running on 8 GB.
- No model tool calls or shell. Model returns structured content only; deterministic Python orchestrator owns actions and validation.

```
Browser UI -> auth/router -> project service -> SQLite + committed files
                         -> one-job scheduler -> reasoning engine
                           -> skill selector/context builder
                           -> Ollama HTTP adapter (loopback only)
                           -> staging tree -> static policy checks
                           -> isolated Chromium runner -> findings
                           -> atomic commit -> preview / export
```

## Suggested final repo (adapt existing paths, keep boundaries)
```
app.py                        # Python entrypoint, CLI flags/config, lifecycle
aiduo/
  config.py                   # bounds and environment variables
  server.py                   # routing, JSON size limits, static UI
  security.py                 # host/auth/CSRF/origin/path validation
  db.py                       # migrations and transactional metadata
  projects.py                 # project/revision/content operations
  jobs.py                     # state machine, queue, cancellation, recovery
  ollama.py                   # local model discovery and bounded streaming
  reasoning.py                # mode stages, retry rules and validation
  contracts.py                # JSON schema equivalents and typed parsing
  context.py                  # bounded selection/summary
  skills.py                   # manifest, import, selector, registry
  validation.py               # deterministic static checks and outcomes
  browser_runner.py           # separate isolated worker, timeout, screenshots
  preview.py                  # safe preview serving and capability lifetime
  export.py                   # portable deterministic ZIP
  prompts/                    # versioned stage templates (not freeform tool calls)
web/
  index.html
  css/app.css
  js/{app,api,workspace,projects,skills,settings,preview}.js
skills/<id>/SKILL.md          # shipped Markdown skills
tests/                        # unit, integration, browser, real-model harness, fixtures
scripts/                      # setup, tests, diagnostics, release checks
docs/                         # specs, runbook, release evidence and status
requirements.txt              # pinned Playwright dependency and transitive guidance
LICENSE
THIRD_PARTY_NOTICES.md
CONTRIBUTING.md
SECURITY.md
PRIVACY.md
CHANGELOG.md
.gitignore
```

## Interfaces and config
Default app listener 127.0.0.1:8000; optionally port 0/other approved loopback port. OLLAMA_URL default http://127.0.0.1:11434; accept only http loopback literals or explicitly normalized localhost resolving to loopback, reject credentials/redirects/remote URLs/paths/query. BUILDER, CRITIC, PORT, AIDUO_DATA_DIR and bounded runtime settings. Private remote mode additionally requires explicit exact trusted host/origin and pairing. Do not write secrets to repo or logs. Validate config on startup; actual health distinguishes app ready vs model missing.

## Reliability
Expose health/setup state without disclosing local paths or secrets to unauthenticated callers. All project and job APIs require authenticated session. Commit source via staging + atomic rename and a DB transaction; orphan revisions detected/quarantined without deleting validated data. DB pointers must never reference nonexistent snapshots. Return conflicts for stale base revisions. Enforce one active global job (or clear single-item queue) and one write mutation per project; reject concurrent updates/reservations. Limit request bodies, ZIP size, path depth, file count, output, wall time, idle time and job queue. Cancel by closing model stream and terminating browser worker on stop/deadline. Prevent cancelled/old jobs from committing via state check under lock.

## Sources for implementation
Verify exact compatible Ollama version and API details before writing integration; official references: https://docs.ollama.com/api and https://docs.ollama.com/capabilities/streaming. Browser isolation/network control: https://playwright.dev/python/docs/api/class-browsercontext . Inkling inspiration only: https://thinkingmachines.ai/news/inkling-2-mini/ . No dependency on those hosted resources at runtime.
