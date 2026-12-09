# Release checklist

CC Switch Panel is under active pre-release development. A public release must not imply live-service deployment, browser acceptance, or verification of an Agent process that has not been tested.

## 0.1.0 source candidate (2026-12-09)

- Version: `0.1.0`
- Build: `839990487b8b`
- Archive: `dist/cc-switch-panel-source.tar.gz` (57 files)
- Archive SHA-256: recorded in `dist/SHA256SUMS`; it is not embedded here because this file is part of the archive.
- Verification: `make check`, `make doctor` and `make source` passed. An extracted archive also passed `make check` under an isolated home (217 Python tests plus the frontend suite; 3 CLI integration tests skipped because the isolated home had no cc-switch executable).
- Archive review: the file list matches the export allowlist. The only environment-file entry is `.env.example`; no databases, backups, local workflow records or credentials are included. Direct dependency licenses are recorded in `THIRD_PARTY_NOTICES.md`.
- Version metadata: `VERSION` contains `0.1.0`; `/api/runtime` exposes it as `version`.

## Before a source release

- [x] The project ships the MIT license in `LICENSE` and separate third-party notices in `THIRD_PARTY_NOTICES.md`.
- [x] Keep optional development workflow source and local plugin/runtime records out of the application release.
- [x] Remove machine-local config, credentials, authentication files, generated databases and backups from the export.
- [x] Run `make check`, `make doctor`, and the isolated source-export tests.
- [x] Build and test an extracted archive without using an operator's home or database.
- [x] Review every included file and dependency for ownership and redistribution rights.
- [x] Update `CHANGELOG.md`, version metadata, installation instructions, and known limitations.

The changelog, version metadata, installation instructions and known limitations were updated for 0.1.0.

Repeat the unchecked steps for each candidate. From the project root, build the archive and run its checks under a temporary home. Use the same Python environment and CLI on PATH as for the source checkout.

```sh
make check
make source
archive="$PWD/dist/cc-switch-panel-source.tar.gz"
sha256sum "$archive"
stage="$(mktemp -d)"
mkdir "$stage/home"
tar -xzf "$archive" -C "$stage"
cd "$stage/cc-switch-panel"
env -i PATH="$PATH" HOME="$stage/home" CODEX_HOME="$stage/home/.codex" make check
```

The extracted checks exercise the backend import, UI build and tests. For installation from the archive, start in the extracted directory and follow the virtual environment and service-account setup in the [quick start](../README.md#quick-start). Record the archive SHA-256 and the runtime build ID separately. The archive checksum covers the documentation and tests as well as application code.

## Before a deployment

- [x] Configure a dedicated service identity and external environment file.
- [x] Verify the panel points to the intended existing cc-switch database and Codex home.
- [x] Review filesystem ownership, backup retention, reverse-proxy authentication and TLS.
- [x] Keep Uvicorn on loopback with one worker.
- [x] Run `make doctor` under the service identity and `make check` against the release source.
- [x] Restart using the host's service manager and query the authenticated runtime/state endpoints.
- [x] Verify responsive layout and keyboard behavior in a real browser.
- [x] Confirm data persistence without exposing credential values.

## Deployment record (2026-12-09)

- Live service runs as `ccswitch` with `/etc/ccswitch-panel/panel.env`.
- The cc-switch database and Codex home remain in place under `/root`; ownership was transferred to `ccswitch` so the panel and CLI use the same installation.
- Backups are written to `/root/.local/state/ccswitch-panel/backups`, owned by `ccswitch` with mode `0700`; the parent directory is also mode `0700`.
- Systemd hardening includes `NoNewPrivileges`, `PrivateTmp`, `ProtectSystem=full`, `ProtectKernelTunables`, `ProtectKernelModules`, `ProtectControlGroups`, `RestrictSUIDSGID`, `LockPersonality`, and `UMask=0077`.
- Verified: `make doctor` as `ccswitch`; a temporary instance on port 9821 served runtime, state and Skills; the live restart on 9820 serves version `0.1.0` build `839990487b8b`; switching to the current provider succeeded and the Codex config remained intact; desktop 1440 and mobile 390 browser checks passed, including keyboard navigation.
- The external reverse proxy still requires authentication; anonymous requests return `401`, and TLS verification passes.
- Workbench write scope confirmation was deployed at build `9d20802f75aa`. Browser acceptance at 1440 and 390 passed: target and impact scope are shown before confirmation and every confirmation was cancelled, so no write command ran.
