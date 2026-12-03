# Security policy

## Reporting a vulnerability

Do not publish API keys, database contents, auth files, or exploitable details in a public issue. Use the repository host's private vulnerability-reporting feature if it is enabled. If private reporting is unavailable, contact the project maintainer through the repository's verified profile or organization channel. Do not guess an email address or include secrets in a report.

## Deployment model

The panel can read and modify an existing cc-switch database, invoke its CLI, and update the configured Codex file. Treat it as a local administrative application. Bind it to loopback behind TLS termination and authentication, protect all routes, run under a dedicated service account, and restrict database/environment/backup permissions. Do not expose it directly to an untrusted network.

Provider credentials remain in cc-switch and may also appear in SQLite backups. Keep backups outside source control and limit access. Never attach raw database files or environment files to bug reports.

## Security properties and limits

- Provider secrets are masked in application responses and excluded from previews.
- Cross-origin write requests are restricted; optional origins must be explicitly configured.
- Upstream model validation is bounded and rejects private/loopback network targets and redirects.
- The service uses a single worker because coordination and transient receipts are process-local.
- The application has no built-in multi-user authorization and relies on a trusted authenticated proxy.
- The `doctor` command must be read-only and must not disclose database contents.

These measures do not replace timely dependency updates, host hardening, authenticated deployment, or review of proxy configuration.
