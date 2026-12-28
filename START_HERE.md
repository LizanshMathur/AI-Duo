# Paste this instruction into your VS Code coding agent

Read AGENTS.md, README.md, every file in docs/, and the bundled skills directory. Build AI Duo v1.0 completely in this repository from the supplied specifications. Inspect the existing files and Git status before making changes. Treat docs/RELEASE.md as the definition of done.

Implement the actual Python local workspace, browser UI, Ollama adapter, adaptive reasoning engine, safe skills installation, static website generation, validation, browser preview, local project history, file editor, export, cancellation, recovery, secure setup and complete documentation. Preserve the zero-paid-services requirement. Use only the local models and bounded operations described in the specifications. Do not add unfinished features or defer any mandatory gate. Do not fabricate output, tests, screenshots or compatibility.

Proceed in the order described in docs/IMPLEMENTATION_PLAN.md; keep IMPLEMENTATION_STATUS.md updated as you work. Run the deterministic suite first, then the real-model and hardware tests, then offline and security acceptance tests. Repair failures and rerun. If access to the real models, hardware or dependencies is unavailable, implement everything else, report the exact blocker and commands, and do not declare a release-ready build.

Return the complete repository, test report, user documentation, exact run commands, and release-readiness checklist. Do not automatically push or publish to GitHub. Ask me only when a materially blocking issue requires my input.

## Owner instructions

1. Extract the handoff into the root of a new or existing AI Duo repository. Do not overwrite useful code; compare/merge conflicting docs first.
2. Open that folder in VS Code. Paste the prompt above into your agent.
3. Allow install of the documented free dependencies and local model downloads when appropriate.
4. Verify the actual app and real-hardware test report. Only publish once all applicable release gates pass.
