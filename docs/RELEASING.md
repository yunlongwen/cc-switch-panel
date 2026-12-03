# Release checklist

CC Switch Studio is under active pre-release development. A public release must not imply live-service deployment, browser acceptance, or verification of an Agent process that has not been tested.

## Before a source release

- [ ] Project maintainer selects and confirms a license for original project code.
- [ ] Add the corresponding `LICENSE` file and verify that third-party notices remain separate.
- [x] Keep optional development workflow source and local plugin/runtime records out of the application release.
- [ ] Remove machine-local config, credentials, authentication files, generated databases and backups from the export.
- [ ] Run `make check`, `make doctor`, and the isolated source-export tests.
- [ ] Build and test an extracted archive without using an operator's home or database.
- [ ] Review every included file and dependency for ownership and redistribution rights.
- [ ] Update `CHANGELOG.md`, version metadata, installation instructions, and known limitations.

`make source` refuses to generate the distribution archive until the project `LICENSE` exists and the build identity is current. The command creates a local review artifact only; it does not publish, upload, sign, or tag a release.

## Before a deployment

- [ ] Configure a dedicated service identity and external environment file.
- [ ] Verify the panel points to the intended existing cc-switch database and Codex home.
- [ ] Review filesystem ownership, backup retention, reverse-proxy authentication and TLS.
- [ ] Keep Uvicorn on loopback with one worker.
- [ ] Run `make doctor` under the service identity and `make check` against the release source.
- [ ] Restart using the host's service manager and query the authenticated runtime/state endpoints.
- [ ] Verify responsive layout and keyboard behavior in a real browser.
- [ ] Confirm data persistence without exposing credential values.
