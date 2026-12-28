# Privacy

AI Duo stores prompts, project source, versions, installed skill text, preferences and validation in the local data directory. The interface shows that path, storage size and technical diagnostics. Pairing codes, browser sessions and CSRF tokens are temporary memory state. Unsaved prompts and edits are kept in tab-scoped browser storage.

AI Duo contacts a configured loopback Ollama server to discover installed models and run inference. It includes no hosted inference, analytics, telemetry, remote assets or account registration. The application leaves initial dependency and model downloads to the operator. Those commands contact the respective providers. Run Ollama with `OLLAMA_NO_CLOUD=1`. If you explicitly configure private remote access, Tailscale and your tailnet manage that connection.

ZIP exports include the three website files. Inspect them before sharing because your site content may itself include personal text you supplied. Publishing or sending an export discloses the files to the chosen recipient or host.

Use project deletion to remove data attached to a project and Settings → Diagnostics to clear recent technical events. Backup copies, uninstalled workspaces and exported files remain under your control. [Backup and uninstall](docs/USER_GUIDE.md#data-backup-and-uninstall)
