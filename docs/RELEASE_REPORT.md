# AI Duo v1.0 validation

Status **NOT READY**

The [implementation status](IMPLEMENTATION_STATUS.md) records the release criteria. The [real-model report](REAL_MODEL_REPORT.md) records the hardware matrix and observed failures. Only the combination of current code and dated passing evidence can produce `READY` from the release checker.

## Reproduce

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python app.py --diagnostics
python -m unittest discover -s tests -v
python scripts/test_browser.py
python scripts/test_real_models.py --mode all --report docs/REAL_MODEL_REPORT.md
python scripts/check_release.py
```

The real-model script uses the documented defaults when their weights are present. Use `--critic qwen3:4b` for one installed Qwen model. On macOS `--mac-isolate-ollama` launches a separate cloud-disabled Ollama process with OS-level outbound networking limited to loopback. To prove end-to-end offline behavior, use an isolated or disconnected test device, leave loopback available and audit its outbound traffic while repeating the UI build, edit, browser test and export workflow.

## Prepare a repository for GitHub

Commit reviewed files locally. Check staged contents and run the release checker before publishing a release. Create an empty remote repository that you control. Substitute its actual URL in the commands below.

```sh
git status --short --branch
git add .github .gitignore AGENTS.md START_HERE.md README.md LICENSE THIRD_PARTY_NOTICES.md CONTRIBUTING.md SECURITY.md PRIVACY.md CHANGELOG.md app.py aiduo docs requirements.txt scripts skills tests web
git diff --cached --check
git diff --cached --stat
git commit -m "Implement AI Duo local workspace"
git remote add origin YOUR_EMPTY_REPOSITORY_URL
git push -u origin main
```

After all release gates pass and you approve the repository and license, tag the verified commit and push the tag explicitly.

```sh
git tag -a v1.0.0 -m "AI Duo 1.0.0"
git push origin v1.0.0
```
