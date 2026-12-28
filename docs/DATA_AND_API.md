# Data, files and API contracts

## Data root
Use a user-private root (default ~/.aiduo on Unix-like systems, suitable local app-data dir on Windows; allow explicit AIDUO_DATA_DIR). Create directories with restrictive permissions. Never store runtime contents in Git.
```
data/
  aiduo.sqlite3
  projects/<uuid>/revisions/<uuid>/{index.html,styles.css,app.js}
  projects/<uuid>/staging/<job-uuid>/
  projects/<uuid>/quarantine/<job-uuid>/  # optional text only, bounded retention
  skills/<id>/<version>/SKILL.md
  logs/                               # redacted, bounded diagnostics
```
Use generated UUIDs, not title/prompt paths. For v1 the generated/exported source allowlist is EXACTLY index.html, styles.css, app.js, root-relative; all are UTF-8 text, required (empty CSS/JS allowed as appropriate), no symlinks, binary, ZIP input, dotfiles, extension tricks or remote assets. Directory tree shows those files. Future scope can extend allowance deliberately, but no extra required files now. Max 128 KiB per text file, 384 KiB snapshot, 32 KiB user prompt, 64 KiB skill and metadata <= 8 KiB; tighter model context limits apply. File name matching must be exact; reject duplicates, absolute, traversal, Windows paths, encoded traversal, NUL, normalization ambiguities and unexpected fields. Recheck containment and symlinks at each read/write/export. Reject unknown files in committed snapshots rather than include in export.

Tables (implementation may normalize):
- projects(id, title, created_at, updated_at, head_revision_id, requirements_summary, settings_json)
- revisions(id, project_id, parent_id, origin=ai|manual|restore, created_at, manifest/checksums, summary, validation_json, source_job_id)
- jobs(id, project_id, base_revision, prompt, mode, settings snapshot, selected_skill versions, status, created/updated_at, error_code/message, candidate_ref)
- job_events(job_id, seq, phase, timestamp, type, safe message, metrics JSON)
- skills(id, version, checksum, source, title, description, enabled, installed_at)
- settings(singleton schema_version, preferences JSON)

All timestamps UTC ISO 8601. Session tokens are memory-only and rotated; never persist them in project records. Logs contain technical event/error code, not full prompts/outputs by default. Provide delete project confirmation (remove data and stale sessions/previews for it). User can inspect retention and data path, clear diagnostics; no telemetry. Quarantine failed drafts bounded (e.g. latest 3 per project, 7 days); explicit discard before release. User files/revisions not auto-pruned; disk pressure warning.

## API (versioned same-origin JSON; implement exact shape or document changes)
- GET /health: minimal unauthenticated app status; no secret or account data.
- POST /api/v1/session/pair {code}: exchange printed short-lived, high-entropy code for session and CSRF; rate limit; return safe session metadata. GET /api/v1/session returns CSRF token and expiry to authenticated UI; POST /api/v1/session/logout invalidates.
- GET /api/v1/setup: Ollama connection, detected installed local models, supported choices, browser runtime availability, warnings and commands.
- GET/PATCH /api/v1/settings: bounded local options only.
- GET/POST /api/v1/projects: list/create {title}; GET/PATCH/DELETE /api/v1/projects/{id}: read/rename/delete (confirmation token/flag and conflict handling).
- GET /api/v1/projects/{id}/revisions: history; GET /api/v1/projects/{id}/revisions/{rev}: safe file manifest/source + validation results.
- POST /api/v1/projects/{id}/jobs {base_revision, prompt, mode, builder, critic, skills:[{id,version}]} -> 202 {job_id}; GET /api/v1/jobs/{id}; GET /api/v1/jobs/{id}/events?after=N (poll with monotonic seq, bounded page); POST /api/v1/jobs/{id}/cancel; POST /api/v1/jobs/{id}/retry (explicit, new job ID).
- POST /api/v1/projects/{id}/manual-save {base_revision, files:[{path,content}]} -> asynchronous validation job and revision only if passed.
- POST /api/v1/projects/{id}/restore {revision_id, expected_head}: safe comparison/restore job, new revision only after checks.
- POST /api/v1/skills/recommend {prompt, project_type}: bundled + installed candidates and reason; GET /api/v1/skills; GET /api/v1/skills/{id}/{version}; POST /api/v1/skills/install {id,version}; POST /api/v1/skills/import {markdown}; PATCH /api/v1/skills/{id}/{version} {enabled}; DELETE imported installed skill with confirmation, no removal from immutable historical records; bundled disable/uninstall keeps catalog.
- POST /api/v1/previews {project_id,revision_id,viewport}: starts controlled preview; GET /api/v1/previews/{id}/frame: PNG screenshot and metadata; POST /api/v1/previews/{id}/input: strictly typed click/tap/scroll/key/type/resize operations at bounded viewport, no arbitrary JS or URL; DELETE closes preview. Automatically expire idle preview.
- GET /api/v1/projects/{id}/revisions/{rev}/export: attachment ZIP only from checksum-verified committed snapshot; exact names. Never include app metadata, user prompt or logs.

Return JSON error envelope {"error":{"code":"...","message":"...","retryable":false}}; correct 400/401/403/404/409/413/429/500/503 distinctions. HTTP GET is read-only except metadata access logs; all mutations POST/PATCH/DELETE need strict CSRF and Origin. Validate content type, explicit request size, known fields, IDs and ownership. No CORS. Avoid stack traces to users. Handle expired pairing/session without losing local drafts (store unsent draft in memory, prompt re-pair).

## Implemented interface details

Installed skill Markdown, staged failure drafts and technical diagnostics are transactionally stored in the private workspace SQLite database. Skill excerpts are bounded inside job snapshots, with exact source checksums and versions retained. Successful revisions are stored as source files in immutable snapshot directories. Startup recovers orphaned source trees under the private `recovered/` directory.

Project rename and deletion both require `expected_head`. `GET /projects/{id}/jobs` lists recent run states. Unsuccessful jobs can expose a bounded text-only draft at `GET /jobs/{id}/candidate`, which can be removed by a confirmed DELETE. Retry accepts the optional boolean `use_candidate`. The settings response contains bounded local model defaults, context and timeout settings, theme and last-project selection. Diagnostics is at `GET /diagnostics`, with a confirmed DELETE to clear events. `POST /skills/inspect` previews a Markdown manifest and checksum without installing it.

Preview creation and input return JSON viewport and finding metadata. The separate frame endpoint returns a PNG with an `X-AIDuo-Viewport` header. Its idle expiry advances on successful preview actions. Preview interactions never change committed source. For v1 there is one Chromium preview allocation globally, revoked when generation, validation or another preview begins. All paths in this section are relative to `/api/v1`.
