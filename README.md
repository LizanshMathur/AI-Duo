# AI Duo

Build, inspect and edit a static website with models running on your own computer. AI Duo uses local Ollama, Chromium and a Python workspace. Generation requires no account, API key, credits or subscription.

**Release status:** development build. The release checklist and measured hardware results are available in the [implementation status](docs/IMPLEMENTATION_STATUS.md), [release report](docs/RELEASE_REPORT.md) and [real-model report](docs/REAL_MODEL_REPORT.md).

## Start on macOS

Use Python 3.12 and [Ollama](https://ollama.com/download). The app uses the sandboxed Chromium installed by Playwright. Allow space for the virtual environment, Chromium, model weights and your projects. The commands to install Python dependencies, Chromium and model weights download free software. Skip model pulls for tags already listed by `ollama list`.

In a terminal in the extracted project directory:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Start Ollama with cloud features disabled. If it is already running, stop it using its own interface before starting a new instance. This command stays running in its own terminal.

```sh
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve
```

In the AI Duo terminal:

```sh
ollama list
ollama pull qwen3:4b
python app.py --diagnostics
python app.py
```

Open the address printed by AI Duo and enter the terminal pairing code. Choose the same installed model for both roles to run with one model. To try two roles, explicitly install `gemma3:4b` or choose another verified installed local model for review. On an 8 GB Mac start with the 4096-token profile and immediate unload. Model behavior, memory use and elapsed time depend on the selected profile and task.

See the [user guide](docs/USER_GUIDE.md) for the website workflow, troubleshooting, platform commands, backup and export instructions.

## Build a website

Create a project and describe what it should do. Pick Fast, Balanced or Deep. Review and select relevant skills if you want to include them. A successful build saves three editable files and records Chromium checks at desktop and mobile widths. Preview opens a screenshot of the contained browser. Click the image and use the separate text, key and scroll controls to interact with the generated site.

Open **Files** to edit and validate a manual save. Open **History** to inspect or restore older revisions. **Download ZIP** exports only `index.html`, `styles.css` and `app.js` from a verified revision. Review the exported files before running or publishing them.

AI Duo supports offline, single-page HTML, CSS and JavaScript sites such as portfolios, flashcards and calculators. The scope excludes backends, logins, payment processing, network APIs, external assets and automated publication. [Product scope](docs/PRODUCT.md)

## Development and validation

```sh
python -m unittest discover -s tests -v
python scripts/test_browser.py
python scripts/test_real_models.py --mode all --report docs/REAL_MODEL_REPORT.md
python scripts/check_release.py
```

The default real-model command uses `qwen3:4b` and `gemma3:4b` if already installed. Add `--critic qwen3:4b` for the one-model profile. The release checker exits nonzero if evidence is missing, stale or failing. [Contribution guide](CONTRIBUTING.md)

[Privacy](PRIVACY.md) · [Security](SECURITY.md) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [MIT license](LICENSE)
