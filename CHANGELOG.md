# Changelog

## Unreleased

- Added a Codex MCP editor with credential preservation, per-server sync, file readback and retry after a saved edit.
- Added Codex Skills management with CLI capability detection, separate installation and enablement status, manifest checks and source-aware lifecycle actions.

- Added a Codex workspace for model discovery, connection validation, manual model IDs, revision-checked edits and server-file diagnostics. Save feedback identifies database, apply and file verification stages.
- A partial Codex save can be retried against the saved revision. The panel reapplies the saved connection and verifies the server file without resubmitting credentials or overwriting newer edits.
- Added support for BigModel Responses payloads and slug-based catalogues. Users can push discovered model IDs to the Codex `/model` picker.
- Fixed deletion of pre-existing manual entries when a provider advertised the same model ID. Cleanup preserves shared entries, user edits and entries with ambiguous legacy ownership. The UI reports incomplete cleanup.
- Added portable runtime settings, read-only diagnostics and a self-contained UI build. Source archives include the model manager and both READMEs. CI runs the project checks again from the extracted archive.
