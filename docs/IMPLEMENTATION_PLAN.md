# Dependency-ordered build plan

Execute the whole plan in the current implementation task. These are engineering milestones, not deferred product releases.

1. **Baseline**: inspect existing source and tests, preserve local changes, choose Python version, map release gate IDs, establish project structure, gitignore. Verify official local Ollama API and Playwright compatibility and licenses. Create IMPLEMENTATION_STATUS.md.
2. **Core services**: config/security/session/router, DB migrations, projects/revision transaction, file policy, errors/diagnostics, fake local model test server. Unit tests now.
3. **Skill and model plumbing**: catalog parser, installation/import and provenance, context budgeting, local-only Ollama adapter/capabilities/timeouts, sequential call scheduler. Unit and integration tests.
4. **Reasoning loop**: actual mode state machines, strict contracts, retry/repair caps, cancellation, transparent events and stage summaries, last-good preservation. Test valid/malformed/timeout streams.
5. **Validation and preview**: deterministic policy checks; isolated browser runner with blocked routes and process timeout; screenshot/input controls; real smoke checks, candidate quarantine. Test malicious examples, stale/cancelled commit.
6. **Complete frontend**: pairing, guided setup, project home, workspace, model/mode/skills, preview, editor, history, export, settings/help, dark/mobile/accessibility, errors and unsaved changes. Wire real APIs. Visual inspection and UI E2E.
7. **Export/recovery/help**: ZIP, restore/restart/delete, fault handling, documented private phone setup, offline verification, setup and release checker scripts, full user docs.
8. **Release quality loop**: deterministic tests then browser tests then real model matrix on supported hardware; manually use clean setup, preview/edit/export; fix issues and rerun affected suite. Record actual counts, results/versions, latency/memory, platform limits. Complete release report, README accuracy and Git hygiene. Never claim readiness on blocked evidence.

## Status template
Use each R01–R18 as a row in IMPLEMENTATION_STATUS.md:
| Gate | Status (NOT STARTED/IN PROGRESS/PASS/FAIL/BLOCKED) | Files | Test/evidence | Last verified |
Only mark PASS after observed test. A blocker describes why, exact reproduce command, owner action if needed. Remove implementation placeholders from shipped product, not from the historical report.

## Source control safety
No force pushes, destructive resets, deleting unrelated files or public publication. Review diff; preserve approved existing source. Commit in logical local units if requested; otherwise report changes and commands. User controls final release.
