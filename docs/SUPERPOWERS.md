# Local development tooling

The application, frontend build, and test suite do not require Codex CLI or the optional Superpowers workflow tool. The local `tools/superpowers/` directory and its launcher are development-only and are not part of the application source distribution.

A development environment that supplies the workflow tool may use a local launcher and an ignored `.superpowers-codex/` runtime directory. That runtime directory can reference an existing Codex configuration through local symlinks; it must not copy authentication data into the repository. Neither is required to build or run the application.

The local workflow tool is supplied by the development environment rather than by the application. This project does not fetch or update it automatically, and a clone does not need it to run or test the panel.

Run the launcher only in a development environment where Codex is installed and configured. It is not a prerequisite for `make check`, deployment, or use of the panel.
