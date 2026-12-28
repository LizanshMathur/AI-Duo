# Product requirements — complete v1.0

## Mission
Remove the paid AI barrier for someone who can describe an idea but cannot write code. Optimize for learning, tangible working projects, ownership of files and local privacy, not for benchmark competition with large proprietary models.

## Persona and main flow
A student with a modest laptop installs free prerequisites. On first launch, pairing and setup explain what is missing and show model choices. They create a project, describe a site, choose a mode, inspect suggested skills and accept/decline them. The app generates editable files, verifies them, shows the preview and concise findings. The user can request changes, edit code manually, cancel, retry, restore an older revision, reopen tomorrow, and download a standalone ZIP. A first useful result must not require understanding a terminal after setup.

## Mandatory surfaces
- Onboarding: local connection status, installed model list and model availability, setup help, recommended settings, hardware warnings, offline explanation. No paid upsell.
- Project home: create/name/search/open/rename/delete (confirmation), recent projects, persistent last project and selected settings.
- Workspace: natural-language idea/change input, mode selector, optional skill recommendations/selection, model selector, build/stop/retry, visible stage timeline, preview and desktop/mobile width controls, files/tree, plain text code editor with unsaved-change warning, validation/results panel, history and restore, download ZIP. Accessible keyboard navigation.
- Skills: built-in library, search, read content/metadata, install/disable/remove user skills, explicit local Markdown import and guidance to download user-selected skills manually; no code execution or silent downloads.
- Settings: local model selection, data path explained, runtime limits, diagnostics, theme, privacy info and model setup links. A one-model fallback is explicitly labelled. No external provider input.
- Help: examples, troubleshooting and manual GitHub Pages workflow; no automated publication or credential entry.

## Acceptance behavior
- New project can generate a complete, unattributed static website from a concrete prompt.
- Follow-up request uses the last committed files + compact project requirements and preserves unrelated functionality.
- Preview is isolated and separate from app privilege. User sees test findings and status: passed, failed, unavailable, or cancelled; never mislabel a critic opinion as a test.
- Invalid output cannot overwrite a working revision; candidate preview only after required security/static checks. A failed candidate remains inspectable as plain text if safely stored; retry starts from the last valid revision unless the user explicitly chooses the candidate.
- Manual edits go through the same validation path, cannot silently overwrite newer work, and persist only after explicit save.
- Restore creates a new revision (non-destructive). Export selected committed revision as flat ZIP with index.html at root; exact contents available before download.
- Restart preserves projects, preferences (not pairing credentials), revisions, skill state, and interrupted-run status. An interrupted run never automatically resumes.
- Accessibility: no tiny text, keyboard access, labelled actions/inputs, focus states, visible errors, sensible contrast and reduced-motion support.

## Scope boundary
Only standalone HTML/CSS/plain JavaScript single-page projects, no npm build, backend/auth/payments/API integrations, external fonts/CDNs/assets, remote calls, arbitrary file uploads beyond Markdown skills, hosted multi-user service, or model training/fine-tuning. No image generation; CSS visuals and user-authored text are enough for initial sites. If a request exceeds scope, explain the limit and offer an honest static prototype; never silently fake a backend or login.

## Non-goals are not unfinished work
All of the above supported journeys must work in v1.0. Future improvements can expand scope only after release; unsupported capabilities must not have placeholder controls or claims.
