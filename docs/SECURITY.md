# TelegramFeed — Security

## 1. Threat Model

**Assets:** user credentials, Telegram API ID/Hash, Telegram session file, synced messages/media, application settings, audit log.

**Threat actors:**
- Unauthenticated network attacker.
- Authenticated but unprivileged user (MVP: only admin exists; future: reader role).
- Compromised host / container escape.
- Malicious Telegram channel content (XSS via message HTML, oversized media, malicious file names).

**Assumptions:**
- The server runs Linux and is administered by a trusted operator.
- PostgreSQL and media/session volumes are on the same host or trusted network storage.
- Telegram MTProto access is rate-limited by Telegram; TelegramFeed must not amplify abuse.

---

## 2. Security Controls

| Control | Implementation |
|---------|----------------|
| Password storage | bcrypt or argon2id; never plaintext; no password recovery by email (MVP) |
| Sessions | server-side, HttpOnly cookie, random session id, expiry, logout invalidates |
| Session fixation | new session id on login |
| Authentication brute force | rate limit on `/auth/login` |
| Authorization | role-based route protection; admin-only endpoints |
| Telegram credentials | API_ID/API_HASH via env only; never logged, never returned by API |
| Telegram session file | stored in a Docker volume (`/data/session`), file mode `600`, never committed, never exposed to frontend |
| Input validation | Pydantic schemas on every endpoint; type + length + format checks |
| XSS | web/tgfeed HTML is allow-list sanitized server-side before storage and rendered through a client allowlist (`RichText.vue`) that unwraps unknown tags; CSP |
| SQL injection | SQLAlchemy ORM / parameterized queries only; no raw string interpolation |
| SSRF | user-supplied URLs are not fetched directly; tgfeed is internal-only; web photo downloads allow only HTTPS Telegram CDN hosts (`*.telesco.pe`, `*.telegram-cdn.org`, `*.cdn-telegram.org`), validate every redirect, enforce size limits while streaming, and verify image magic bytes |
| File upload | MIME validation, extension check, size limit, no executable MIME, unique stored names, path traversal blocked |
| Path traversal | media `file_id` maps to a controlled relative path under the media root |
| Rate limiting | per-endpoint rate limits on auth and sync-trigger endpoints |
| Security headers | CSP, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `X-Frame-Options`/`frame-ancestors` |
| Iframe embedding | `TRUSTED_EMBED_ORIGINS` allowlist (no wildcards in production); CSP `frame-ancestors` mirrors it |
| Secrets in images | none; `.env` not committed; secrets injected at runtime |
| Logging | structured logs; never log credentials, tokens, phone numbers, session data, or auth codes |
| Container security | non-root user where practical (tgfeed runs as `65534:65534`), no published tgfeed port, read-only root filesystem where feasible, resource limits, no privileged mode |
| Backup security | encrypted or access-restricted backup storage; backup includes session file (treat as secret) |
| Dependency vulnerabilities | Dependabot + `pip-audit`/`safety` in CI; pinned or controlled dependency versions |

---

## 3. Iframe Embedding Security

TelegramFeed supports embedding via iframe **without disabling authentication**.

- `PUBLIC_BASE_URL`, `APP_BASE_PATH`, `TRUSTED_EMBED_ORIGINS` are configurable.
- CSP header `frame-ancestors 'self' <trusted origins>`; `frame-ancestors 'none'` when embedding disabled.
- Cookies: `SameSite=Lax` for same-site; `SameSite=None; Secure` only over HTTPS for cross-site iframe (operator must use HTTPS).
- Authentication is still required inside the iframe; the embedding application is responsible for sign-in flow or same-origin proxy.
- **Limitations:** third-party cookies are blocked by some browsers (Safari ITP, Chrome). Cross-site iframe auth may require the parent and TelegramFeed on the same registrable domain or a reverse proxy that forwards cookies. Wildcard trusted origins are prohibited in production.

---

## 4. Security Review Checklist

- [ ] No secrets, API_ID, API_HASH, session files, or `.env` committed to Git.
- [ ] `.env.example` contains only placeholder values.
- [ ] Passwords hashed with bcrypt/argon2; work factor adequate.
- [ ] Session cookie: HttpOnly, Secure (HTTPS), SameSite configured.
- [ ] Login endpoint rate-limited.
- [ ] All admin routes require admin role; 403 otherwise.
- [ ] CSP set; `frame-ancestors` matches `TRUSTED_EMBED_ORIGINS`.
- [ ] CORS allowlist explicit (no `*` with credentials).
- [ ] All request bodies validated by Pydantic; 400 on schema violation.
- [ ] Message content sanitized before rendering; no `v-html` on raw Telegram HTML.
- [ ] Media MIME-type and size validated; no executable types; unique stored filenames.
- [ ] Media file path resolved against a fixed root; path traversal impossible.
- [ ] Logs redact credentials/tokens/phone numbers.
- [ ] Telegram session file mode `600`; stored outside the image in a volume.
- [ ] Docker containers run as non-root where practical; resource limits set.
- [ ] Health endpoints do not expose sensitive data.
- [ ] OpenAPI docs (`/docs`) disabled or restricted in production.
- [ ] Database backups access-restricted; session file treated as a secret.
- [ ] Dependency scan (pip-audit/safety) in CI; Dependabot enabled.
- [ ] Migrations reviewed before applying to production.

---

## 5. Operational Responsibilities

- Operator rotates Telegram API credentials if compromised and regenerates the session file.
- Operator applies security patches to the base images and dependencies.
- Operator monitors audit events and sync errors.
- Operator verifies backup/restore quarterly; backups include the session file and are stored off-host.
