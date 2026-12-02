# Security model

Trust boundaries are browser, app, database/object storage, worker, provider and optional inference. Use Django CSRF and escaped templates, parameterized ORM, POST mutations, scoped lookups and validated forms. Enforce HTTPS/HSTS, Secure and HttpOnly cookies, appropriate SameSite, host/proxy validation, CSP, nosniff and Referrer-Policy. Rotate sessions on login and invalidate on recovery/deletion. Use Argon2id with measured costs, bounded shared account/network throttling, generic auth responses and expiring one-use email credentials. Require recent reauthentication for deletion and exports, administrator MFA, least-privilege credentials and audited actions.

Account mail expires after 24 hours for verification and 30 minutes for recovery. Follow-up requires a CSRF-protected form submission. The outbox stores a digest and account generation; the worker derives the token only for the trusted public origin. Recovery advances the generation and replaces the password hash. Auth responses use no-store and suppress referrers. Production access logs must omit token-bearing URLs. Login budgets use hashed account and connection-address keys. A reverse proxy must establish a trusted client address before public release. Expired throttle rows and used mail need bounded retention cleanup as part of operations.

Provider clients use explicit hosts and endpoints, bounded time and bytes, restricted redirects and public-address validation through connection time. Ignore user-supplied arbitrary image fetch targets. Quarantine uploads, inspect signatures, cap bytes/pixels/frames, re-encode with Pillow and strip EXIF/GPS. Reject active formats. Treat import content as data, cap nesting/archive expansion and neutralize spreadsheet-formula cells in CSV exports. Redact provider credentials, tokens, private content and email addresses from logs. Review dependency vulnerabilities and exercise cross-user authorization across every indirect surface.

Production HTML uses a same-origin script and form policy with no objects
or framing. Image sources are limited to the site's own responses and
reviewed public provider hosts. The map tile host is conditional on the
existing opt-in. Inline styles support Leaflet. Authentication forms use
an origin-only referrer policy so browser POSTs preserve normal CSRF
origin validation without sharing token paths. Password fields and
authenticator codes are marked sensitive in Django diagnostics.
