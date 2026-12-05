# Architecture and support boundaries

## Components

- `app.py` exposes the FastAPI UI, Agent/resource workflows, configuration APIs and CLI orchestration.
- `panel_settings.py` parses environment-backed filesystem and origin settings without creating files or reading credentials.
- `runtime_info.py` produces an API capability snapshot and a build identity from source inputs.
- `model_catalog.py`, `codex_diagnostics.py`, and `codex_connection_validation.py` isolate catalog persistence, read-only configuration checks, and bounded upstream model validation.
- `models_json_manager.py` merges discovered models into the Codex picker. A separate ownership file records which entries the panel can remove after their last owning connection is deleted.
- `ui/shell.html`, `static/app.css`, and `static/app.js` are built into `index.html`; `scripts/build_frontend.py` also updates `runtime-build.json`.
- `scripts/doctor.py` is a read-only local diagnostic. `scripts/export_source.py` packages only an explicit source allowlist after build and license checks.

The existing cc-switch SQLite database and Agent files remain the source of truth. The panel does not own provider credentials. API responses mask secrets, previews exclude them, and backup files are treated as sensitive. Supported in-place edits make a restricted backup first. CLI-driven operations use the installed CLI. Codex save/apply checks compare persisted data with the configured server file where supported.

## Boundaries

Build identity describes packaged source, not a running service's actual model. Diagnostics read the server's Codex file but do not inspect a live Codex process or session. Model discovery displays only upstream-returned IDs. Upstream failures preserve saved configuration and manual entry. The panel does not execute arbitrary shell commands.

Locks and transient validation/login state are process-local, so deployment is single-worker. There is no multi-user identity or authorization model inside this application; deployments must enforce access at a trusted proxy. Cross-process CLI edits cannot participate in the panel's locks; users should not edit the same setting simultaneously through multiple clients.

## Validation

Backend tests inject temporary database and config paths; CLI integration uses an isolated temporary home. The frontend event tests use the Node built-in test runner and simulated DOM boundaries. The source archive is built through an allowlist and excludes local data. These tests do not verify a host service restart, proxy policy, browser layout, or a running Agent session.
