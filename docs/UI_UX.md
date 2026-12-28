# UI design and interaction contract

Design for a student on a modest laptop and smaller phone display. Distinct, calm workspace; do not reproduce proprietary AI builder interfaces. Local assets only, system fonts. Palette: near-white #F7F8F3, dark ink #182623, teal #167D72, muted purple #7969C4, amber for warnings. Provide dark theme with tested contrast. Use spacious layout, readable 14–16px UI, semantic headings, accessible native controls and simple CSS icons; no decorative filler badges or redundant explanations.

## Desktop workspace
- Header: AI Duo, project switcher, local status (Ollama/model/browser), settings/help.
- Left: idea/change request, mode selection with relative tradeoffs, recommended skill chips with review/install, selected model roles, Build/Stop/Retry, stage timeline and validation findings.
- Main: Preview / Files tabs; preview viewport controls (mobile/desktop, zoom or fit, refresh); controlled browser screenshot and real click/scroll/type/key input with visible loading/focus indicator. No raw generated-code embedding. Files tab: exact file list, text editor, Save, unsaved status, file diff/changed indicators. History and restore available without losing unsaved edits.
- Bottom/status: concise actual run state, duration, real test status, last saved time, export button only for committed revision.

## Project home
Create with title and optional example prompt, recent list/search/open, rename/delete confirmation. Empty state with examples. Local storage and pairing are explained at the point of action, not marketing.

## Setup
Bootstrap/pair screen + checklist: Python/browser runtime (already installed through setup), Ollama running, selected local model(s) installed. Show safe exact copyable commands for missing prerequisites, no auto command execution/download. Offer one-model fallback and link to free provider source. Explain first model download may be large and that model latency depends on the computer. Model readiness is live, not static.

## Skills and settings
Skill catalog search, source/version/license/content, Install, Enable, Disable, Import Markdown, Remove imported installed skill with clear confirmation. Suggested skills do not silently activate. Settings show selected installed local models, mode defaults, profiles, timeout limits, data location, diagnostics, light/dark and local-only privacy. Never show an unavailable setting as functional.

## Mobile behavior
At narrow widths stack panels and allow tab navigation; preview screenshot scales with correct coordinate mapping; no horizontal overflow except intentional source editor. Provide direct touch/scroll and input tools. Preview output is rasterized for isolation; source and validation are text-based. Explain that exported website opens as normal HTML outside AI Duo, where this containment is absent.

## States and feedback
Loading: stage/elapsed/heartbeat, no fake progress percent. Cancel close prompt only when necessary; toast on save/retry/restore; nontransient inline errors with next action, distinct not-installed/busy/timeout/invalid/cancelled/interrupted/test-failed states. Display all events via safe text; never raw thinking traces. Disable conflicting controls during jobs, but Stop remains available. Preserve unsaved work on conflict, expired pairing, reload (local session draft or explicit save; avoid sharing sensitive draft), and navigation; confirm destructive actions. Keep keyboard focus visible, labels/help and screen reader status updates, reduced-motion preference and contrast tests.
