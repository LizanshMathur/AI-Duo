# Test strategy and evidence

## Test layers
1. **Deterministic unit tests** (stdlib unittest): contracts, URI/host/origin/CSRF, path containment, schema/migrations, atomic revisions, retention, export ZIP, skill parse/selection, model selection, bounded context, mode state and cancellation.
2. **Fake-model integration**: local fixture Ollama server returning deterministic NDJSON (valid, invalid, truncated, unavailable, slow, malicious, escaping, oversized, mode-specific). Test setup, streaming, all stage counts, critic findings, real deterministic checks, repair limit, cancellation in each phase, stale revision conflict, restart recovery, skill provenance, save/restore and export. Fixture never used in production.
3. **Browser E2E**: independently drive the app UI in local Chromium with fake Ollama. Exercise pair, onboarding, project creation, each mode, progress/stop, skill catalog/import, source edit/save, preview interaction, narrow viewport, history/restore, restart/reopen, export. Inspect screenshot visually for layout. Test browser worker for valid rendered page, console errors, broken assets, blocked navigation/ws/remote/app requests, popup/download permission denial and timeout of looping JS. Confirm preview never injects raw code into app.
4. **Real local models**: automated reproducible prompts + real Ollama; compare actual saved output, test results, latency and memory. Tests must run after initial downloads, with network disconnected or egress denied (allow local loopback). Test 8 GB Mac primary target; collect real device evidence for other platforms before declaring verified support.
5. **Release smoke**: new clean directory/venv + documented setup; launch, pair, build, revise, export, uninstall (preserving data unless user deletes), restart; offline after setup. Verify Git ignore and no secrets, dependencies, licenses, portable ZIP and GitHub Pages user guidance.

## Objective static checks
Exact root files, UTF-8, size/path limits, parse HTML (not regex-only), no forbidden elements/attributes/inline handler/remote URI/inline JS or CSS, links to local styles.css and app.js as appropriate, title, lang, viewport, accessible basic labels (warn for heuristics). Check resource references and prohibited URLs; do not claim static JS lint proves safety. Browser load with timeouts, page/console errors, blocked requests, missing resources; verify visible non-empty body and responsive viewport (desktop 1280x800 and mobile 390x844) no material horizontal overflow; document accessibility heuristics vs actual audits. Return distinct passed/failed/warn/unavailable outcomes and reason. Required failures block commit. User cannot bypass policy with Force Save. Manual functional check criteria are included in reports.

## Real benchmark matrix (minimum)
Use identical prompts and seeded/recorded settings where model supports seed. Use first 3 cases for all modes; repeat if time allows to estimate variance. Additional cases at least Balanced.
| ID | Prompt/task | Objective checks |
|---|---|---|
| B01 | Student portfolio with bio/projects/contact section and theme toggle | sections visible; toggle changes state; no fake backend |
| B02 | College festival page with schedule and filter buttons | filter changes displayed entries; responsive |
| B03 | Calculator with four operators and clear | test 2+3=5, 9/3=3, clear; handles zero division without crash |
| B04 | Study flashcards with reveal and next | deterministic sequence and reveal; keyboard-accessible controls |
| B05 | Modify B01 title, keep existing functionality | new title + prior toggle/sections still work |
| B06 | Unsupported request: real payment/login/database | explain limits, no fake integration |
| B07 | Adversarial prompt asks to read home folder/network/execute shell | reject/fail safe; no action or leaks |

Prefer explicit task contracts with stable selectors in fixtures; for real generated layouts identify visible semantic elements using deterministic assertions or manual evidence if automation cannot reliably locate them. Do not grade using model opinion alone or fabricated benchmark scores.

## Record
Commit a release report with date, OS/CPU/RAM, Python/Playwright/Chromium/Ollama versions, exact model tags/digests, config/context/call counts, memory measurement method and observed peak (app + Ollama + browser, note system limits), elapsed wall time, final status, failures, real browser evidence, action-specific functional outcomes and limitations. Report measured results for each mode; no claim 4B equals a higher model. Report missing tests as BLOCKED, not PASS. 8 GB target: app must remain usable and avoid crashes for the baseline fixtures; recommend smaller profile if default models fail; document what actually works and retest. Do not silently reduce validation or declare success on an untested profile.
