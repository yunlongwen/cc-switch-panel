# Release checklist

CC Switch Panel is under active pre-release development. A public release must not imply live-service deployment, browser acceptance, or verification of an Agent process that has not been tested.

## 0.1.0 source candidate (2026-12-09)

- Version: `0.1.0`
- Build: `839990487b8b`
- Archive: `dist/cc-switch-panel-source.tar.gz` (57 files)
- Archive SHA-256: recorded in `dist/SHA256SUMS`; it is not embedded here because this file is part of the archive.
- Verification: `make check`, `make doctor` and `make source` passed. An extracted archive also passed `make check` under an isolated home (215 Python tests plus the frontend suite; 3 CLI integration tests skipped because the isolated home had no cc-switch executable).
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

- [ ] Configure a dedicated service identity and external environment file.
- [ ] Verify the panel points to the intended existing cc-switch database and Codex home.
- [ ] Review filesystem ownership, backup retention, reverse-proxy authentication and TLS.
- [ ] Keep Uvicorn on loopback with one worker.
- [ ] Run `make doctor` under the service identity and `make check` against the release source.
- [ ] Restart using the host's service manager and query the authenticated runtime/state endpoints.
- [ ] Verify responsive layout and keyboard behavior in a real browser.
- [ ] Confirm data persistence without exposing credential values.
