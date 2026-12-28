# AI Duo user guide

## Set up the local workspace

Install Python 3.12 from a trusted local distribution and [Ollama](https://ollama.com/download). Use `python3.12 --version` or `py -3.12 --version` to check Python. Check free storage before installing. Chromium and its support files use several hundred megabytes. The tested installations of Qwen3 4B and Llama 3.2 3B occupied about 2.5 GB and 2 GB respectively. Allow room for Ollama, the browser cache, local snapshots and temporary rendering profiles.

The [README](../README.md) contains the macOS commands. Windows and Linux setup paths below are provided for evaluation. The release report identifies observed platforms.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

Run Ollama in a separate terminal after closing any existing instance. The environment variables apply to that terminal.

```powershell
$env:OLLAMA_NO_CLOUD = "1"
$env:OLLAMA_HOST = "127.0.0.1:11434"
ollama serve
```

Use `ollama list` and `ollama pull qwen3:4b` as needed, then run `.\.venv\Scripts\python.exe app.py --diagnostics` and `.\.venv\Scripts\python.exe app.py`.

**Linux**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Install supported browser system libraries from your distribution if they are missing. See [Playwright installation and dependencies](https://playwright.dev/python/docs/browsers#install-system-dependencies). Use a regular user account and preserve the Chromium sandbox. Start Ollama in a separate terminal with `OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve` after stopping any existing service. Run `ollama list`, optionally `ollama pull qwen3:4b`, then `python app.py --diagnostics` and `python app.py`. The [Ollama FAQ](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features) also documents disabling cloud features in the Ollama configuration.

## Build, inspect and revise

1. Open the exact loopback address printed by AI Duo. Pair with the one-use terminal code within ten minutes. A paired browser session lasts eight hours or until AI Duo stops.
2. Check Settings and setup. If only one model is installed, select it as both builder and reviewer. Settings also shows location, size, browser detection, context and timeout. Use diagnostics for a real browser smoke test.
3. Create a project. Try a student portfolio with a bio, projects, contact and a light/dark switch. Select Fast for the shortest call sequence, Balanced for an additional review and revision, or Deep for planning, review and targeted improvement.
4. Use **Suggest skills** or **Choose skills**. Review the Markdown, source, version and checksum. Install or enable a skill as needed and choose **Use in this run**. The project can build without any selected skills.
5. Build. Read the run timeline and **Checks**. Success requires measured source policy and Chromium checks. To stop an active run, select **Stop**. Use **Retry** to start again from saved files. If a failed static-safe draft is available, inspect it as text, discard it or explicitly retry with it. Stored failed drafts are pruned to the latest three per project, at most seven days.
6. In Preview choose a desktop or mobile viewport. Click or tap a target on the screenshot. Use the page-key selector for Tab, Enter and similar keys. Use the text field to send input to the focused page control. The scroll buttons move the page. On desktop, you can scroll the screenshot with the wheel when it has focus. Use Files and Checks for text access to the source and results.
7. Describe a change to the same project. To edit source, use **Files**, choose a file and select **Save files**. Compare shows saved and unsaved versions. After a conflict, inspect the newest revision and reconcile your changes before choosing a current base. Unsaved edits and prompts are tab-session drafts. Review and save important edits before closing the tab.
8. Inspect **History** to view source, reopen a run or restore an earlier snapshot as a new revision. Select **Download ZIP** for the current committed revision or download an earlier revision from History. Reopen projects later using **Projects** and search.
9. Use **Delete project** and confirm to remove the project's workspace data. Copies you exported are independent of the workspace.

Chromium inspects visibility, overflow and runtime failures at 1280 × 800 and 390 × 844. Label checks are heuristics. Use the preview to exercise the site features that matter to you and review source before sharing. The preview uses a separate browser worker and a raster screenshot, so individual website controls are available through preview input and source inspection instead of the workspace accessibility tree.

## Troubleshooting

| Symptom | Action |
|---|---|
| Pairing expired or terminal code already used | Restart AI Duo, then pair using the new one-use code. |
| Port 8000 is already in use | Run `python app.py --port 8001` and use the address it prints. |
| Ollama disconnected | Check `ollama list` and the local server terminal. Ollama should listen on 127.0.0.1:11434. Use an explicit loopback `OLLAMA_URL` to connect to a different local port. |
| No usable model | Install a supported local tag when online, then refresh setup. Choose one installed local model for both roles when needed. |
| Download failed while offline | Finish the initial dependency, browser and model downloads online, then disconnect for local use. |
| Memory warning, slow run or model timeout | Use Fast, a smaller installed model, immediate unload and the 4096-token profile. Close other heavy programs. Settings can increase the per-call timeout within its bounds. |
| Output or context error | Ask for a smaller site or a more focused change. Preserve important edits and choose the larger context only with adequate memory. A failed or stopped run leaves the saved revision available. |
| Chromium missing or unavailable | Run `python -m playwright install chromium` inside the environment and resolve platform dependencies. Use `python app.py --diagnostics` to verify the sandboxed renderer. |
| Layout or browser test failed | Read **Checks**. Inspect an available draft as text or correct the saved files through the editor. |
| Storage damaged or interrupted | Reopen AI Duo to record the interruption. Try restoring another validated revision from History. Stop the app before restoring a trusted workspace backup. |

## Data, backup and uninstall

Find the data folder and reported size in Settings. AI Duo normally uses `~/.aiduo` on macOS/Linux and `%LOCALAPPDATA%\AI Duo` on Windows. You can start with `python app.py --data-dir /path/to/private-directory` to select a different folder. Stop AI Duo before copying the entire folder, including its SQLite and project directories, to a private backup. To restore, stop AI Duo and point it at a separate copy of the trusted backup. Start it and inspect History and your last saved files.

Settings → Diagnostics shows and clears bounded technical error events. To uninstall the app, close it and remove the checkout and its virtual environment. Keeping the data folder preserves projects on reinstall. Deleting the data folder is irreversible without a backup. Ollama and model weights are managed independently through Ollama.

## Publish a site manually

Extract the ZIP and inspect the three files. Exported JavaScript runs with the normal policies of the browser and hosting site. To publish on GitHub Pages, create an appropriate repository you control, add the extracted site files to the repository root, then open **Settings → Pages** and select **Deploy from a branch**. Choose the branch and **/(root)**, save, and verify the displayed Pages URL. Your hosting choices determine who can access the site. [GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## Private phone access

This advanced workflow requires separate verification with a real phone and private tailnet before it can be advertised as supported. Keep the tailnet access rules limited to the intended devices. Consult the current [Tailscale Serve reference](https://tailscale.com/docs/reference/tailscale-cli/serve) before enabling Serve or changing an existing mapping.

With Tailscale installed and authorized separately, find the exact HTTPS host for your machine, such as `machine.your-tailnet.ts.net`. Serve through the app's loopback port only.

```sh
python app.py --private-origin https://machine.your-tailnet.ts.net
tailscale serve --bg --https=443 http://127.0.0.1:8000
tailscale serve status
```

Use the exact HTTPS address shown by Serve on the phone. Enter a fresh one-use code given by the local terminal. Session cookies are scoped to that HTTPS host. Unpair from Settings or restart AI Duo to revoke sessions. Stop the Serve mapping after use, following the current Serve CLI reference (on the default HTTPS port, `tailscale serve --bg --https=443 off`). Keep the raw Ollama port local. Use Serve for private access only.

## Workspace screenshots

These are captures of the running workspace with a deterministic test website. The desktop version shows the project controls and contained preview side by side. At 390 px the same controls stack above the preview. [Desktop workspace](images/workspace-desktop.png) · [Narrow workspace](images/workspace-mobile.png)
