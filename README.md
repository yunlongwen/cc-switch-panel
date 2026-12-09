# CC Switch Panel

English | [简体中文](README_ZH.md)

A self-hosted web panel for managing cc-switch configuration. Codex has a dedicated model workspace, MCP editor and Skills manager backed by the existing configuration database. Other Agents retain their CLI-backed workflows.

> **Version:** 0.1.0 (source pre-release) · **License:** MIT — see [LICENSE](LICENSE). Built on top of [CC Switch](https://github.com/farion1231/cc-switch) (MIT); third-party components keep their own licenses, see [third-party notices](THIRD_PARTY_NOTICES.md).

## Features

- Model catalog and connection details, with a side drawer for model, connection/authentication and change preview.
- Save-only and save-and-apply flows with revision checks, file readback where supported, and clear partial-failure feedback.
- Manual model entry remains available if upstream model discovery fails. Discovery never fabricates a model list.
- New Codex connections can fetch real model IDs and validate one selected model before saving when the backend advertises those capabilities.
- Configuration diagnostics compare saved values with the server's Codex file. They do not inspect or claim to verify an already-running Codex session.
- CLI-backed provider, resource and Agent workflows, constrained by the installed cc-switch CLI's actual capabilities.
- Codex MCP editing with masked credentials, per-server synchronization and configuration-file readback. The Skills view distinguishes installation, Codex enablement and local file status, and uses the installed CLI's advertised operations. See the [tools inventory](docs/CODEX_TOOLS.md).
- Search the skills.sh marketplace in the Codex Skills view, inspect the source repository and install a selected result.
- The advanced workbench discovers command groups from the installed cc-switch CLI. Skills commands show whether they are read-only, Codex-only or shared and preserve input on validation errors; a timed-out workbench write stays locked until a read-only state check succeeds.
- Self-contained frontend build without external CSS or JavaScript CDN dependencies.
- Zhipu (BigModel) Responses compatibility: success payloads carrying a null `error` field, slug-based `/models` catalogs, and upstream error bodies surfaced verbatim on failure.
- Push a connection's synced model catalog into the Codex `/model` picker (`models.json`) with per-connection ownership tracking; deleting a connection removes its sole-owned entries while shared ones are kept.
- Interactive cc-switch prompts (e.g. provider delete) run under a pseudo-terminal with automatic confirmation so headless deployments can execute them safely.

Current limitations include process-local coordination, one-worker deployment, no multi-user authorization model, no arbitrary shell, and differing feature support between Agents. See [roadmap](docs/ROADMAP.md) and [architecture](docs/ARCHITECTURE.md).

## Quick start

For a source archive, extract `cc-switch-panel-source.tar.gz` and run the commands below from its `cc-switch-panel/` directory.

Requirements: Python 3.11 or newer, Node.js 22 or newer, and a compatible cc-switch CLI with an existing user database.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
make check
```

Configure the process environment for the account that owns the existing cc-switch database and Codex configuration, then start the single-worker development server:

```bash
export CC_SWITCH_BIN="$(command -v cc-switch)"
export CC_SWITCH_DB="$HOME/.cc-switch/cc-switch.db"
export CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
export CC_SWITCH_CODEX_CONFIG="$CODEX_HOME/config.toml"
make build
python -m uvicorn app:app --host 127.0.0.1 --port 9820 --workers 1
```

Open `http://127.0.0.1:9820/`. The app expects an existing database and does not initialize cc-switch's database. It does not configure credentials or write user/provider secrets during startup. Do not expose the development server to an untrusted network. For a hosted setup, use the [deployment guide](docs/DEPLOYMENT.md) and protect every route with an authenticated reverse proxy.

Copy `.env.example` to a private file outside the source tree and customize it for the service account. Environment files can contain sensitive paths and must not be committed. Store provider API keys in cc-switch rather than the panel environment.

## Development

`make check` builds the self-contained page, runs backend tests using temporary databases and isolated CLI homes, runs the frontend event suite, checks JavaScript syntax, and compiles Python modules. CI runs this on Python 3.11–3.13 and Node 22.

```bash
make build       # Regenerate index.html and runtime-build.json
make test        # Python and Node test suites
make check       # Build plus tests and syntax checks
make doctor      # Read-only local environment and data-file diagnostics
make source      # License-gated, allowlisted source archive
```

Override executable names with `make PYTHON=/path/to/python NODE=/path/to/node check`. See [contributing](CONTRIBUTING.md), [configuration](docs/CONFIGURATION.md), and [architecture](docs/ARCHITECTURE.md).

Tests must use temporary databases and a separate CLI home. They must never edit the operator's actual model/provider config to demonstrate behavior. A passing unit suite does not prove that a deployed service loaded the latest backend code. Local source work also does not imply that a production service was restarted or visually verified in a real browser.

## Configuration and data safety

The panel reads cc-switch's existing database. Before editing supported records it creates a SQLite backup outside the source tree. The backup directory must belong to the service account and be private to it (mode `0700`); backup files use mode `0600`. A pre-existing directory with broader permissions is left unchanged and rejected, as are symlinked path components and paths under a writable parent owned by an untrusted account. Sticky parents are accepted only when owned by root or the service account. Backups may contain credentials and must be protected like the database itself. Existing backups in a previous deployment location are left untouched; see [configuration and migration](docs/CONFIGURATION.md).

Use the same service account and `CODEX_HOME` for the panel and cc-switch CLI when editing Codex settings. Setting a panel file path alone does not change the CLI's environment. Keep the server bound to loopback behind authentication. Consult the [security policy](SECURITY.md) before reporting vulnerabilities.

## Project docs

- [Configuration](docs/CONFIGURATION.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Architecture and support boundaries](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Release checklist](docs/RELEASING.md)
- [Change log](CHANGELOG.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [Security policy](SECURITY.md)

## Contributing and licensing

Contribution guidance is in [CONTRIBUTING.md](CONTRIBUTING.md). The project is in pre-release development and is published under the MIT license; redistribution must retain the license and third-party notices.
