# Agent instructions — AI Duo v1.0

You are the implementation agent responsible for a complete, testable, release-ready local AI website-building workspace. Read this document and START_HERE.md first, then every document under docs/ and each bundled skills/*/SKILL.md. Inspect the existing repository before creating/replacing anything. If it has implementation, preserve good code and migrate deliberately; do not assume this handoff is a running app.

## Non-negotiable product rules

1. End users must never need a paid account, API key, credit, hosted inference, subscription, or telemetry. Local Ollama only; reject cloud models/endpoints and do not silently fallback to remote providers.
2. Support the whole static website lifecycle, not a chatbot. Every displayed feature must actually work and be covered by test evidence.
3. Implement all v1.0 acceptance criteria in docs/RELEASE.md. Fix failures; no TODO-for-later, mock UI, fabricated successes, hidden unfinished tabs or claims of untested platform support.
4. Never execute model-generated shell/Python/native code, install arbitrary packages, access secrets, run privileged commands, or allow models to choose filesystem paths outside their project. Treat model output, skills, imported files and website source as untrusted data.
5. Use the minimal dependencies in ARCHITECTURE.md, no optional framework rewrites. Implement browser verification and isolated preview, not just model self-grading.
6. Respect user work. Use immutable committed revisions, staging transactions, cancellation, atomic updates and an explicit rollback path; never destroy the last valid revision.
7. Maintain clear boundaries between framework/user-authored templates and model outputs. No private chain-of-thought in UI or logs: show stage names, concise findings, decisions and measured test evidence.
8. Do not publish a repository/release, push, delete unrelated files, or alter account settings unless explicitly authorized. Prepare a release locally and state the exact commands the owner can run.
9. Offline-first is a contract: initial setup may download required free software and selected models only upon explicit user action; no telemetry, CDN fonts, external assets, inference or network-dependent workflow after setup.

## Work sequence

- Inspect Git status, repo tree and existing tests; establish clean baseline and record assumptions.
- Write a tracked implementation checklist in docs/IMPLEMENTATION_STATUS.md mapping release gate IDs to files/tests. Work in dependency order from architecture, storage, local model adapter and skills through UI, preview, tests, export and packaging.
- Implement vertical slices; run relevant tests after each. Prefer existing code that obeys the contracts. Introduce no large unrequested changes.
- Build a deterministic fake Ollama fixture to test malformed/slow/unavailable responses. Also run real local-model tests on actual supported hardware. Mock-only tests cannot justify a successful release.
- Run all release commands, capture test counts, timing, hardware/configuration and failures. If an environmental test genuinely cannot run, mark BLOCKED and state the exact remaining command; release must not be marked ready.
- Update README from handoff language into accurate user-facing docs only after implementation. Include README, LICENSE, third-party notices, CHANGELOG, CONTRIBUTING, SECURITY, PRIVACY, user/runbook docs and release evidence.
- Final self-review: user can install, build, inspect, revise, test, save, restore and export without hand editing configuration or buying anything. Report what is implemented, tests, defects, constraints, and any blockers.

## Conflict resolution

Safety/security and release gates supersede convenience; product scope and architecture define functionality. If an ambiguity does not affect safety or core functionality, choose the simpler implementation and document the decision. Ask only for decisions that materially block completion (e.g., required hardware proof or unavailable permission). Do not invent test results.
