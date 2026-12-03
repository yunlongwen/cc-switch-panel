# Contributing

Thanks for helping improve CC Switch Studio. The project prioritizes Codex and expands to other Agents gradually while preserving their existing configurations.

## Local setup

Use Python 3.11+, Node.js 22+, a virtual environment, and an existing cc-switch installation for manual use. Install development requirements with `python -m pip install -r requirements-dev.txt`, then run `make check`. CI uses temporary databases and isolated CLI homes; tests must do the same.

Do not point tests at a personal or production database, replace real provider/model values, commit credentials, or invoke service-management commands. Behavioral changes need regression tests. Frontend source edits require `make build` before bundle validation.

## Pull requests

Keep changes focused and document configuration or support-boundary changes. Include reproduction and validation details, note migration risks, and distinguish tests from live deployment verification. Preserve unknown TOML/JSON fields, credentials, and other Agents' data. Do not fabricate models when discovery fails.

The issue and pull-request templates provide a checklist. Remove secrets, authorization headers, raw database content, and identifying paths before sharing logs.

## License status

The maintainer has not selected the license for the original project. Until a `LICENSE` is added, contributors should not assume that their changes may be redistributed under a particular license. Third-party notices remain separately applicable to those components.
