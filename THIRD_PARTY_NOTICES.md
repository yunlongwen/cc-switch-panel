# Third-party notices

This application source distribution does not bundle the optional development workflow tools used by some contributors.

## Python dependencies

Runtime and development dependency versions are pinned in `requirements.txt` and `requirements-dev.txt`. Each dependency is distributed under its own license; consult its installed distribution metadata and upstream license before creating a binary or bundled release.

The source archive does not vendor Python packages. Direct dependency licenses, as declared by the installed distribution metadata, are:

| Package | Pinned version | License |
| --- | --- | --- |
| fastapi | 0.139.0 | MIT |
| uvicorn | 0.50.0 | BSD-3-Clause |
| pydantic | 2.13.4 | MIT |
| httpx | 0.28.1 | BSD-3-Clause |
| PyYAML | 6.0.1 | MIT |
| pytest | 9.1.1 | MIT |

Transitive dependencies are installed by pip and keep their own licenses; consult the installed metadata before distributing a bundled environment.
