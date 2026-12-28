# Implementer runbook and user documentation requirements

## Installation and local launch
Document tested individual steps for macOS, Windows and Linux: Python, local Ollama setup, model pulls, venv activation, dependencies/Chromium, launch and terminal pairing. Use copyable OS-appropriate commands and verify prerequisites before download. Describe free software sources, storage, memory and expected waits. Setup must be explicit rather than silently installing commands or downloading models. Provide troubleshooting for Ollama not running, missing tag, offline before download, low disk/RAM, bad model JSON/context, timeout, port collision, expired pairing, browser dependency failure, test/preview error and corrupted/interrupted state. Include smaller installed model workflow and one-model role fallback. Never recommend cloud fallback.

## Use
Create a project; try one sample prompt; select mode; review/install skills; build; inspect actual preview and tests; request a change; manually edit/save; restore; export. Provide screenshots from the actual app (no stock or fabricated UI screenshots) with brief captions, shortcuts and mobile use. Explain screenshot-based interactive preview vs exported normal site; what validation proves and does not prove. No code execution except contained browser JS. Teach user to inspect generated source before publishing.

## Private phone access (advanced opt-in)
Verify current Tailscale Serve CLI in official documentation before writing commands. Only same trusted private tailnet with appropriate ACLs. Keep app listening on loopback; set exact trusted HTTPS host/origin explicitly in private mode; Tailscale terminates HTTPS and proxies to loopback. Pair phone in browser with fresh short-lived code; never put token in URL. Document revocation/re-pair and stopping Serve; do not use Funnel/public ingress or share account. Test origin/Host handling, CSRF, secure cookies, non-tailnet denial and raw Ollama unreachable. The user must install/configure Tailscale independently; app itself does not require it or depend on any paid plan. If not verified, describe it as unverified advanced setup, not supported release feature.

## Data
Show actual data directory and size. Backup: stop app, copy entire data directory, store privately; restore only trusted backup with app stopped, validate schema/checksums on startup. Export a website to share without private prompts. Delete projects explicitly; optional remove app data instructions with irreversible warning, never automatic on uninstall. Clear diagnostic files and explain retention. No personal data transmission.

## GitHub Pages manual publication
Export ZIP, inspect extracted index.html/styles.css/app.js and tests, create a repository the user controls, add only exported website files to root, configure branch publication using current official GitHub Pages documentation, verify URL. Do not ask for credentials, automate deployment, assume account or promise hosting availability/pricing. Explain generated sites may behave differently outside sandbox and must be reviewed, and publication shares files publicly if repo/site is public.

## Release doc construction
Turn this runbook into accurate docs/USER_GUIDE.md, troubleshooting, actual readme setup, privacy policy (local/no telemetry), security limitations, contribution/skill authoring guide and changelog. Include tested version matrix and exact commands. Separate planned vs verified behavior; update after every final check. If the developer lacks hardware, deliver implementation + precise blocked gates, not fictional evidence.
