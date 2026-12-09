# Deployment

The panel manages local configuration and should run under a dedicated operating-system account with access only to the intended cc-switch database, CLI and Codex configuration. Bind Uvicorn to loopback and place it behind HTTPS termination and authentication. Protect every path, including `/`, `/api/`, and `/static/`, at the reverse proxy.

Examples are provided in `deploy/systemd/ccswitch-panel.service.example` and `deploy/nginx/ccswitch-panel.conf.example`. They are templates, not installation scripts. Replace service user/group, source and state directories, environment-file path, hostname, TLS certificates and authentication configuration for your host. Do not copy them over host configuration without reviewing permissions and paths.

Create an external environment file based on `.env.example`. Set `HOME`, `CODEX_HOME`, `CC_SWITCH_BIN`, `CC_SWITCH_DB`, `CC_SWITCH_CODEX_CONFIG`, and a state directory consistent with the dedicated service account. Restrict the environment file and database/backups so only that account and administrators can read them. Use filesystem mounts and systemd writable paths that permit only the external state directories.

The systemd example uses `ProtectSystem=strict` and grants write access only to the state and Codex configuration directories. It leaves `ProtectHome` unset because a read-only home sandbox conflicts with Codex save/apply writes. Keep a dedicated service account, restrict other users' home permissions, and adjust `ReadWritePaths` to the actual configured database, backup and Codex paths.

### Dedicated service account on an existing installation

If the existing cc-switch database and Codex home live under an administrator account such as `/root`, you can keep the data in place and run the panel under a dedicated service account:

1. Create the system account, for example `useradd --system --home-dir /var/lib/ccswitch --create-home --shell /usr/sbin/nologin ccswitch`.
2. Transfer ownership of the existing cc-switch and Codex directories to that account, for example `chown -R ccswitch:ccswitch /root/.cc-switch /root/.codex`. Root retains access, and the panel and CLI continue to use the same installation.
3. Ensure the backup directory is owned by the service account with mode `0700`, and that its parent directories are not group- or other-writable. The panel rejects unsafe backup parents; a mode such as `0770` on a parent is not accepted.
4. Create `/etc/ccswitch-panel/panel.env` as `root:root` with mode `0600`. Set `HOME`, `CC_SWITCH_BIN`, `CC_SWITCH_DB`, `CODEX_HOME`, `CC_SWITCH_CODEX_CONFIG`, `CC_SWITCH_CODEX_MODELS_JSON`, `CC_SWITCH_CODEX_MODEL_OWNERSHIP`, `XDG_STATE_HOME`, `CC_SWITCH_BACKUPS`, and `CC_SWITCH_PUBLIC_ORIGINS` explicitly.
5. Validate before switching the live unit: run `make doctor` through `runuser -u ccswitch -- env -i ...`, then start a temporary Uvicorn instance on another port and query `/api/runtime` and `/api/state`.
6. Set `User=` and `Group=` in the systemd unit, keep `EnvironmentFile=`, and apply hardening such as `NoNewPrivileges=true`, `PrivateTmp=true`, `ProtectSystem=full`, `ProtectKernelTunables=true`, `ProtectKernelModules=true`, `ProtectControlGroups=true`, `RestrictSUIDSGID=true`, and `LockPersonality=true`.
7. Restart and verify runtime/state. Keep a unit backup and the previous data-ownership manifest for rollback.

Do not run two panel instances against the same database. If an administrator continues to use the CLI directly, run it as the same service account or ensure files it creates remain accessible to that account.

The example Uvicorn configuration intentionally uses one worker. In-process write locks, device-login jobs, model validation receipts, and temporary model discovery state are not shared across workers. Do not increase the worker count or run multiple instances against one configuration database.

The reverse-proxy template enables basic authentication as an example. Configure a strong unique account through your deployment's secret-management process; never put a password in this repository. Keep TLS certificate management and external access control current. If a deployment uses cross-origin writes, set only the exact trusted origin in `CC_SWITCH_PUBLIC_ORIGINS`; same-origin deployments should leave it empty.

## Verify an installation

Run `make check` before installing. Once the external environment is in place, run `make doctor` as the same account used by the service. Start or restart the service through the host's own service manager, inspect its status, then query `GET /api/runtime` and `GET /api/state?app=codex` through the authenticated proxy. Confirm expected existing connections without printing credentials or raw settings. Perform browser/mobile acceptance on the deployed URL. Restarting a process and proving it loaded new backend code are deployment tasks; a passing unit test does not prove either.

For slower upstream checks, set a suitable reverse-proxy read timeout. Do not expose the unauthenticated loopback service directly on a public interface.
