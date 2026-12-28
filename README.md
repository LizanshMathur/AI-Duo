# AI Duo

**Build your first website with local AI. No subscription. No API key.**

AI Duo is a free, open-source, offline-first development workspace for students, beginners, and anyone with an idea but without access to paid AI services. It turns ordinary language into editable website files, reviews and tests them, shows a preview, and exports a portable project.

It is an application that orchestrates existing local models, not a newly trained foundation model. Running it uses your computer's memory, processor, storage, and electricity. Internet access is needed for initial downloads and optional support resources, not for ordinary generation once setup is complete.

> **Status of this repository:** implementation handoff, not working software. The commands and interface below are the intended v1.0 release contract. The implementation agent must build, test, and update this status before publishing. Do not claim compatibility or benchmark results without test evidence.

## What a complete v1.0 does

- Guide a non-programmer through installation and local model setup.
- Accept an idea or a requested change in natural language.
- Recommend and install local task-specific Markdown skills with consent.
- Generate real HTML, CSS and JavaScript, not just chat messages.
- Choose Fast, Balanced or Deep reasoning; build, critique, revise and test as applicable.
- Show progress, concise findings, actual validation results and an interactive website preview.
- Save projects and revision history locally; edit files, restore versions, retry and cancel.
- Export a standalone ZIP and guide the user to publish it manually on GitHub Pages or another static host.
- Run without accounts, telemetry, cloud inference or paid APIs.
- Include tested installation, user docs, contribution docs, privacy and security guidance.

## Planned supported scope

Single-page static websites and simple browser-only apps: portfolios, landing pages, study tools, event pages, calculators, local-only trackers, and similar projects. No backend, databases, external dependencies/CDNs, server-side code, arbitrary shell commands or automatic cloud deployment. AI Duo itself is local software; generated sites run in a browser. Generated projects cannot assume persistent data in an isolated preview; exported pages may use browser-local features only when separately tested and documented.

## Requirements and quick start (once built)

- Python 3.11+ (target 3.11–3.13; expand only after tests).
- Ollama installed locally, running at `http://127.0.0.1:11434`.
- Current Chromium-based browser or another supported modern browser for the main UI.
- Free storage for model weights, browser binaries, environment and projects; installer must inspect actual availability and explain estimates.
- Primary target: Apple silicon Mac, including 8 GB configurations. 8 GB performance is a test target, not a guarantee. Windows/Linux support must be tested before advertising it; otherwise document experimental status accurately.

```sh
# In an extracted/checked-out, implemented repository:
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
ollama pull qwen3:4b
ollama pull gemma3:4b
python app.py
```

On Windows use the documented PowerShell equivalent (including the virtual environment activation), and on Linux document any required browser system dependencies. The guided UI detects setup problems, supplies exact copyable fixes and does not download anything without a user's decision.

Launch the address printed by the app (default `http://127.0.0.1:8000`) and enter the local pairing code displayed in the terminal. Pick a project type, describe an idea, choose a reasoning mode, accept recommended skills, and build. No cloud fallback.

## Model defaults

Builder: `qwen3:4b`; critic: `gemma3:4b`. These are initial configurable local model choices; verify tags, licenses, availability and hardware behavior before release. Single-installed-model mode must work with the critic role using that model in a separate call. Offer a smaller installed model when memory or speed is limited, never silently install or call a cloud model.

AI Duo uses application-level repeated generation, critique, revision and validation inspired by the broader idea of extra inference computation. It does not implement Inkling's internal recurrent transformer or claim equivalent results.

## Saved work

Local workspace defaults to `projects/` under a user-selectable data directory (not a shared/public location). Only user-approved workspace directories are accessed. Exports include website files, not prompts, credentials, diagnostic logs or internal app metadata.

## Optional phone access

Local access is the default. Advanced opt-in private access may be configured via Tailscale Serve with explicit host allowlisting and app pairing authentication; see the security and runbook documents. Never use Funnel or expose raw Ollama or app ports publicly. Do not advertise phone access as verified until its integration test is completed.

## Implementation handoff

Start with [AGENTS.md](AGENTS.md) and [START_HERE.md](START_HERE.md). The authoritative release scope and quality gates are in [docs/PRODUCT.md](docs/PRODUCT.md) and [docs/RELEASE.md](docs/RELEASE.md). Everything necessary for this scoped v1.0 is mandatory; do not leave broken buttons, stubs or unfinished steps for future versions.

## License

Proposed application license: MIT. Add copyright holder and the complete license text before release; document third-party licenses separately. Local model weights are downloaded separately from their providers and are not redistributed in this repository.
