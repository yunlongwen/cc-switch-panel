# Changelog

## Unreleased

- Workbench write commands now show the target and impact scope (current Agent, shared, or unknown) before confirmation. Timed-out writes stay locked until a read-only state check succeeds for all command groups.

## 0.1.0 - 2026-12-09

Initial source pre-release.

- Added a Codex MCP editor with credential preservation, per-server sync, file readback and retry after a saved edit.
- Added Codex Skills management with CLI capability detection, separate installation and enablement status, manifest checks and source-aware lifecycle actions.
- Added skills.sh marketplace search and install for Codex.
- The advanced workbench discovers command groups from the installed cc-switch CLI, so unavailable groups are not shown.
- Workbench Skills commands show operation scope and affected Agents and preserve input on validation errors. A timed-out workbench write stays locked until a read-only state check succeeds.

- Added a Codex workspace for model discovery, connection validation, manual model IDs, revision-checked edits and server-file diagnostics. Save feedback identifies database, apply and file verification stages.
- A partial Codex save can be retried against the saved revision. The panel reapplies the saved connection and verifies the server file without resubmitting credentials or overwriting newer edits.
- Added support for BigModel Responses payloads and slug-based catalogues. Users can push discovered model IDs to the Codex `/model` picker.
- Fixed deletion of pre-existing manual entries when a provider advertised the same model ID. Cleanup preserves shared entries, user edits and entries with ambiguous legacy ownership. The UI reports incomplete cleanup.
- Added portable runtime settings, read-only diagnostics and a self-contained UI build. Source archives include the model manager and both READMEs. CI runs the project checks again from the extracted archive.
