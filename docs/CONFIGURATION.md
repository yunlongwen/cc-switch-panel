# Configuration and data locations

Configure the panel in its process environment. Values are read at startup. The app does not load `.env` files implicitly: use your service manager's external environment file or export variables in your shell.

| Variable | Default | Purpose |
| --- | --- | --- |
| `CC_SWITCH_BIN` | `cc-switch` found on `PATH`, then `$HOME/.local/bin/cc-switch` | Absolute CLI executable path. |
| `CC_SWITCH_DB` | `$HOME/.cc-switch/cc-switch.db` | Existing cc-switch SQLite database. The panel does not create a replacement database. |
| `CODEX_HOME` | `$HOME/.codex` | Codex home used by the CLI process. |
| `CC_SWITCH_CODEX_CONFIG` | `$CODEX_HOME/config.toml` | Codex file inspected and updated by supported operations. This path must agree with the CLI's effective Codex home. |
| `CC_SWITCH_CODEX_MODELS_JSON` | `$CODEX_HOME/models.json` | Codex `/model` catalog file written by the push-to-/model action. Must match the CLI's effective Codex home. |
| `CC_SWITCH_CODEX_MODEL_OWNERSHIP` | `$CODEX_HOME/ccswitch-model-ownership.json` | Side-car file tracking which connection declared each pushed model; used to clean up entries when a connection is deleted. |
| `XDG_STATE_HOME` | `$HOME/.local/state` | Base for panel-specific state. |
| `CC_SWITCH_BACKUPS` | `$XDG_STATE_HOME/ccswitch-panel/backups` | Location for pre-edit SQLite backups. The directory must be service-owned and private (`0700`); backup files use `0600`. |
| `CC_SWITCH_PUBLIC_ORIGINS` | Empty | Optional comma-separated exact `http`/`https` origins allowed for cross-origin writes. Same-origin writes need no entry. |

Explicit path values must be absolute; `~` and `~/...` are also accepted and expanded against the service account's `HOME`. Other relative paths and empty values fail startup instead of falling back to another account's database. When configuring an origin, provide only the scheme and authority (for example `https://panel.example.org`), with no credentials, path, query or fragment. Prefer same-origin operation and leave this empty otherwise.

Example external environment file:

```sh
CC_SWITCH_BIN=/usr/local/bin/cc-switch
CC_SWITCH_DB=/var/lib/ccswitch/cc-switch.db
CODEX_HOME=/home/ccswitch/.codex
CC_SWITCH_CODEX_CONFIG=/home/ccswitch/.codex/config.toml
XDG_STATE_HOME=/var/lib/ccswitch
CC_SWITCH_BACKUPS=/var/lib/ccswitch/ccswitch-panel/backups
CC_SWITCH_PUBLIC_ORIGINS=
```

The paths above are placeholders: create them with ownership and permissions appropriate for the dedicated service account. The backup directory is created with mode `0700`; if it already exists, it must be owned by the service account and have no group or other permissions, or backup-dependent edits fail without changing the directory. Symlinked path components are rejected. The path is also rejected if a writable ancestor is owned by an untrusted account, except for sticky directories owned by root or the service account (such as a standard `/tmp`). The CLI, database and Codex configuration must refer to the same installation. The panel cannot move a CLI database or alter which `CODEX_HOME` the service uses. Do not check real environment files or database backups into source control.

## Moving an existing installation

When backing up the Codex picker, keep `models.json` and `ccswitch-model-ownership.json` together. New ownership records include a fingerprint of each entry created by the panel. Deleting the last owning connection removes an entry only when its contents still match. Earlier releases recorded model IDs alone, so entries covered only by those records are retained on upgrade. Operators can remove unwanted legacy entries manually.

1. Stop the panel service before changing its environment.
2. Identify the active cc-switch CLI, database and Codex home used by that service account.
3. Set the explicit variables above to those existing paths; do not initialize a blank database to test a move.
4. If changing the backup directory, leave previous backups untouched and move/copy them only with service stopped and filesystem permissions preserved.
5. Start the service, run `make doctor` in the installed source environment, and verify that state shows the expected existing connections.
6. Keep the previous environment file and backups protected until the new deployment is verified.

No migration is performed by changing paths. Restoring a SQLite backup should be done with the service stopped and a separate copy of the current database retained.
