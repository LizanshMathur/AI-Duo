# Contributing

Read [AGENTS.md](AGENTS.md), the [architecture](docs/ARCHITECTURE.md) and [release gates](docs/RELEASE.md) before making changes. Keep the workflow offline, preserve immutable revisions and exercise the feature through its normal API or UI. The deterministic fixture lives in `tests/fixture.py`. It is used by tests only.

Use the README setup, then run the deterministic and browser suites. Add a focused regression test for changes to storage, input boundaries, browser isolation or state transitions. For a real run, record the model digests, mode, profile, test observations and memory method in the real-model report. Avoid committing private content, weights, virtual environments, test screenshots containing personal data, or runtime state.

## Author a skill

Copy the manifest shape in a bundled `SKILL.md`. Use a unique lowercase slug, a dotted three-part integer version, a short name and description, comma-separated slug tags, and plain author and license values. Write guidance for the model in the Markdown body. Files must be UTF-8 and no larger than 64 KiB. Change the version when you change the contents.

Review the license before importing someone else's skill. Use **Skills → Import Markdown**, inspect the manifest and exact text, then install. Enablement makes it available for selection. Select a reviewed installed version to use it in a run. Skills are advisory project text. The application treats incoming instructions as untrusted data and retains checksums on job records. [Manifest specification](docs/SKILL_SYSTEM.md)
