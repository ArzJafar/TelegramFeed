# TelegramFeed — Security Policy

## Supported versions

Only the latest release is actively supported. Security patches are applied to the current mainline; older versions are not guaranteed to receive patches.

## Reporting a vulnerability

Please do **not** open a public GitHub issue for security vulnerabilities.

Email security concerns to the repository owner or use GitHub's private vulnerability reporting (Security advisories) if available. Include:

- A clear description of the issue.
- Steps to reproduce.
- Affected versions/components.
- Suggested remediation (optional).

We will acknowledge receipt and work with you on a fix and coordinated disclosure.

## Security best practices for operators

- Never commit `.env`, Telegram session files, or database files.
- Treat the Telegram session file (`/data/session`) as a secret — restrict file permissions and backups.
- Use HTTPS when exposing TelegramFeed, especially for iframe embedding.
- Set `TRUSTED_EMBED_ORIGINS` explicitly; never use wildcards in production.
- Rotate Telegram API ID/Hash and regenerate the session if credentials are compromised.
- Keep Docker base images and dependencies updated; watch Dependabot alerts.
- Restrict access to backup files (they contain the session file and database).

## Disclosure

Confirmed vulnerabilities will be addressed in a new release and noted in CHANGELOG.md. Credit will be offered to the reporter unless they wish to remain anonymous.
