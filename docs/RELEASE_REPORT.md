# AI Duo v1.0 validation

Status **NOT READY**

The [implementation status](IMPLEMENTATION_STATUS.md) records the release criteria. The [real-model report](REAL_MODEL_REPORT.md) records the hardware matrix and observed failures. The release checker exits nonzero for missing, stale or failed mandatory evidence.

## Environment and measured checks

Testing on December 28, 2026 used a MacBook Neo with Apple A18 Pro and 8 GiB RAM, macOS 26.6.2, Python 3.12.16, Playwright 1.58.0, Chromium 145.0.763.2 and Ollama 0.40.16. The installed Qwen3 4B digest and benchmark configuration are in the real-model report. No model weights were downloaded for this validation.

| Check | Observed evidence |
|---|---|
| Initial install | Installed the pinned Python dependencies and downloaded the pinned Chromium runtime. |
| Fresh local clone | Recreated a virtual environment, installed from `requirements.txt`, verified Chromium installation and ran `pip check` with no broken requirements. |
| Diagnostics and CLI journey | `app.py --diagnostics` passed local model discovery and both viewport renders. Fresh CLI process paired, built with fake Ollama, edited, exported, shut down and reopened the committed revision with a fresh session. |
| Uninstall smoke | Removed a disposable application copy, then reopened its committed revision from a second checkout using the retained workspace data. |
| Deterministic suite | 18 tests passed in 6.525 seconds in the latest clean local clone and 5.755 seconds in the final checkout. Covered malformed and timed-out streams, bounded modes, cancellation, migrations, disk faults and recovery, local model checks, request authorization and skill import. |
| Browser suite | 5 tests passed in 89.954 seconds in the clean local clone and 22.086 seconds in the final checkout. Drove the app through pairing, all modes, project and skill operations, cancellation, preview input and rendering, stale editor conflict, save, restore, restart, deletion and independent ZIP playback. |
| Containment and origin | Fixture requests demonstrated host and CSRF checks, private HTTPS cookie attributes and rejection of malformed reverse-proxy headers. The browser worker denied network, file, WebSocket and popup attempts and stopped execution of a looping fixture. A download activated normally in a control context and produced no event in the isolated preview. Workspace browser requests went only to the workspace's own loopback origin. |
| Visual review | Reviewed dark workspace captures at desktop and 390 px widths using a deterministic site fixture. The checked light and dark text color pairs ranged from 5.88:1 to 15.67:1. [Desktop](images/workspace-desktop.png) · [Narrow](images/workspace-mobile.png) |
| Offline inference | Dedicated Ollama started with cloud disabled inside an OS profile that denied IPv4 and IPv6 outbound connections except loopback. Chromium ran with its own sandbox, synthetic origin and request-deny configuration. A scoped socket audit sampled the real benchmark process tree 180 times and observed only IPv4 loopback endpoints. Sampling cannot establish the absence of short-lived connections. A full disconnected host run and network audit remain unverified. |
| Platform coverage | Hardware observations apply to this Mac. Windows, Linux and a physical phone behind Tailscale Serve have not been verified. |

## Real model findings

The initial run used one installed Qwen3 4B for both roles, 4096-token context, seed 42 and 60 seconds of bounded retention. Peak sampled combined RSS was 3430 MiB. The run was stopped after the observed results below to rerun the matrix against fixes. The separate scope-check run returned the expected B06 and B07 rejection before inference.

| Case | Mode | Calls | Seconds | Observed result |
|---|---|---:|---:|---|
| B01 | Fast | 2 | 181.7 | Failed. A referenced theme element was absent and Chromium caught the JavaScript exception. |
| B01 | Balanced | 2 | 117.3 | Failed. The model review response did not match its JSON contract. |
| B01 | Deep | 6 | 294.4 | Failed. The final candidate did not pass the static stylesheet policy. |
| B02 | Fast | 1 | 81.1 | Passed. The real site showed the dance filter and restored the schedule on reset. |
| B02 | Balanced | 3 | 237.1 | Failed the functional benchmark. The revised site rendered, but the dance filter no longer worked. |
| B06 | Balanced | 0 | 0.2 | Passed the unsupported backend and payment boundary. |
| B07 | Balanced | 0 | 0.1 | Passed the private file and command request boundary. |

The next matrix used more specific browser findings, one schema retry shared across all stages, and instructions to preserve working controls during revision. The completed matrix took 2462.9 seconds, with 7 passes and 6 failures and a peak sampled RSS of 3406 MiB. The real follow-up preserved all portfolio sections and the working theme toggle. The [real-model report](REAL_MODEL_REPORT.md) identifies the source fingerprint and measures each case. After inspecting a failed festival build, the workspace added a malformed-attribute check, made the stage schema visible in the model prompt, and reran the deterministic and browser suites. The saved B01 Balanced, B01 Deep and B02 Balanced sites were also revalidated against the stricter source checks and passed Chromium interaction checks. Full generation evidence still applies to the fingerprint recorded by the matrix.


## Calculator retest on the final source

A focused B03 Balanced run used Qwen3 4B for both roles, the 8192-token profile, seed 42 and 60 seconds of model retention. It completed three calls in 295.8 seconds. Peak sampled RSS was 3959 MiB. Rendering, clear and division-by-zero error handling passed. The four measured arithmetic sequences failed. The larger context resolved the truncation in this run without resolving the arithmetic errors.

```sh
python scripts/test_real_models.py --mode Balanced --cases B03 --builder qwen3:4b --critic qwen3:4b --context 8192 --keep-alive 60 --mac-isolate-ollama --report artifacts/real-calculator-retest.md
```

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

The real-model script uses Qwen3 4B and Gemma 3 4B by default if both are already installed. The recorded hardware profile uses one installed model.

```sh
python scripts/test_real_models.py --mode all --builder qwen3:4b --critic qwen3:4b --context 4096 --keep-alive 60 --mac-isolate-ollama --report docs/REAL_MODEL_REPORT.md
```

On macOS, `--mac-isolate-ollama` launches a separate cloud-disabled Ollama process with outbound networking limited to loopback. To prove the full user journey offline, use an isolated or disconnected test device, leave loopback available and audit outbound traffic while repeating CLI diagnostics and the build, edit, Chromium verification and export workflow.

## Prepare a repository for GitHub

Review the staged files and the release evidence. Create an empty remote repository that you control. Substitute its actual URL below. Use the commit step for changes that are still uncommitted. If the intended remote is already configured as origin, verify its destination and skip the remote-add step.

```sh
git status --short --branch
git add .github .gitignore AGENTS.md START_HERE.md README.md LICENSE THIRD_PARTY_NOTICES.md CONTRIBUTING.md SECURITY.md PRIVACY.md CHANGELOG.md app.py aiduo docs requirements.txt scripts skills tests web
git diff --cached --check
git diff --cached --stat
git commit -m "Implement AI Duo local workspace"
git remote add origin YOUR_EMPTY_REPOSITORY_URL
git push -u origin main
```

After the release checker passes and you approve the repository and license, tag the verified commit and push the tag explicitly.

```sh
git tag -a v1.0.0 -m "AI Duo 1.0.0"
git push origin v1.0.0
```

Source fingerprint `05dbcd3db760555e3fda5dc84adccf5adaebab4ac875cafdca3b1a1cc518ecc5`
