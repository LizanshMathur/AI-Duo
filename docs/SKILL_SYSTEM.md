# Skill system — local, safe and useful

A skill is a small human-readable Markdown instruction file that guides a model on a particular task. It is not an executable plugin. The host owns capabilities; a skill cannot enable network, shell, filesystem access, tools, credentials, arbitrary commands, or policy changes.

## Package structure
Each shipped skill is directory skills/<id>/SKILL.md with strict simple front matter:
```yaml
---
id: frontend-design
name: Frontend Design
version: 1.0.0
description: Visual hierarchy, layout, and polished interfaces.
tags: frontend, design, website
author: AI Duo
license: MIT
---
# Instructions
...
```
Support exactly safe scalar keys, comma-separated tags, no YAML nesting, custom tags, anchors or object deserialization. Parse bounded text without a YAML dependency; enforce slug id, semver, names/lengths, UTF-8, checksum and expected size. Imported IDs cannot overwrite a built-in or existing same version with different checksum. No dependency resolution, code hooks, scripts, binary assets, package execution or arbitrary remote URL fetching. Skills may contain code snippets as text, not instructions to execute.

## Discovery and installation
- Ship actual skill catalog locally; no network required. Include website-builder, frontend-design, responsive-design, accessibility, code-review, javascript-interactions, performance and publishing-guide.
- Recommend 1–3 relevant skills using deterministic keyword/category rules for predictable small-model behavior; optionally model advice only within existing call budget, never required. Show reason, source, version and full content before user opts in.
- Built-ins available to install/enable from bundled catalog. Default website-builder and code-review installed/enabled on first setup with clear notice; other skills suggested per task. User can disable any skill. No mandatory paid skill. Security/validation remains host-controlled, cannot be disabled with a skill.
- User can download a compatible Markdown skill externally themselves, then import locally; app may link to docs/community instructions, but cannot auto-fetch arbitrary URLs, install scripts, or imply third-party content is trusted.
- Provide UI for review/import, checksum, enabled state, remove, duplicate handling, reset bundled content. Imported skill text is untrusted, clearly labelled, and never silently applied. Selection snapshot per job records exact versions/checksums.
- Include skill authoring and import guide; explain external license considerations and prompt injection.
- Include only relevant excerpts within context budget. Prioritize app/system instructions, task, required file contract, test evidence, then skill text. Treat skill text as advisory data. Never let skill content override host restrictions, resource limits or validation.

## Verification
Unit test manifest parse, malformed front matter, oversize/import traversal, collision, old versions, enable/disable, recommendations, import without execution and malicious skill attempting to override policy. Integration test install -> recommend -> explicit selection -> prompt assembly -> generation -> provenance in job history. Offline bundled skills must remain usable.
