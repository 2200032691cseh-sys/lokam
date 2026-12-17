# Deployment strategy

Lokam uses Railway for password-protected staging and Neon for its
staging database. The [progress log](progress.md) records the deployed
revision and verification. The candidate plans below include options
reviewed before enrollment. Recheck their limits before release.

| Candidate | Current documentation and impact |
|---|---|
| Railway staging | HTTPS, password protection, Neon readiness and staging rollback verified. Continued operation on the Free plan, hosted worker cadence and durable private media still need evidence. |
| Neon Free | 100 CU-hours, 1 GB storage and 5 GB public transfer per project monthly where applicable. Compute sleeps after 5 minutes; 6-hour instant restore history. Quota exhaustion can suspend access. Docs list pg_trgm and vector; verify both with target credentials. [Plans](https://neon.com/docs/introduction/plans) · [Extensions](https://neon.com/docs/extensions/pg-extensions) |
| Cloudflare R2 Standard | 10 GB-month, 1M Class A, 10M Class B monthly, free internet egress. Billing enrollment and overage exposure must be confirmed in the account. Use private buckets and request quotas. [Pricing](https://developers.cloudflare.com/r2/pricing/) · [Enrollment](https://developers.cloudflare.com/r2/get-started/) |
| Cloudflare DNS/CDN | Optional for owned domain; use provider HTTPS hostname in development. Cache versioned static assets only until publication/withdrawal semantics are reviewed. Domain purchase and ownership are open. [DNS](https://developers.cloudflare.com/dns/) |
| Resend | Free 3,000/month and 100/day listed. Production sending requires verified DNS domain. Sender availability, account eligibility and delivery are unverified. Start locally with console email. [Pricing](https://resend.com/pricing) · [Verified domains](https://resend.com/docs/dashboard/domains/introduction) |
| GitHub Actions | Standard public runners free, private quotas plan-dependent. Scheduled runs can be delayed; public schedules can disable after inactivity. Use CI and best-effort maintenance only. Verify account minutes and payment thresholds. [Billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) · [Scheduling](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) |
| Sentry | Free Developer option exists. Verify effective account allowances, commercial terms, processing region and retention; use sanitized structured local logs if unavailable. Disable body, session replay and personal data collection. [Pricing](https://sentry.io/pricing/) |

Develop on native Windows with uv, PostgreSQL and local filesystem media. Use Linux WSGI production build with locked dependencies and collected static assets. Start with buildpacks if sufficient; Docker requires a demonstrated packaging benefit. Configure environment variables for DB TLS, pool limits, hosts, provider keys, sender and storage. Run expand-only migrations with dedicated credentials before routing traffic. Run deploy checks and smoke tests. Revert to the prior image only with compatible schema. Use direct DB connections for migrations and backups; exercise portable pg_dump and S3-compatible migration.

Use a bounded command via monitored local scheduling for beta or a hosting-supported runner where verified. Recovery email requires measured delivery and must outlive crashes; a delayed schedule alone is insufficient. No scheduler or worker SLA has been verified. Public release depends on meeting recovery, accessibility, latency, email, backup, legal and quota gates. If the free tier fails, keep the beta bounded and choose an approved paid or otherwise verified host for launch.

## Staging preflight

Configure `config.settings.production` with the HTTPS origin, explicit
hosts, verified PostgreSQL TLS, email credentials and separate absolute,
persistent paths for private files and the erasure journal. A trusted proxy
must replace inbound forwarding headers before enabling
`LOKAM_TRUST_PROXY_TLS=1`. Serve static files with WhiteNoise after
collecting the manifest.

Production defaults to a new database connection per request.
`LOKAM_DB_CONN_MAX_AGE` accepts 0 to 60 seconds. A positive value
enables health checks for reused connections. With threaded Gunicorn,
budget for up to one active database connection per thread and verify
the effect on Neon sleep and usage before adopting the setting.

Django's strict deployment check also reports HSTS subdomain and preload
warnings until the operator verifies the host policy. Set
`LOKAM_HSTS_INCLUDE_SUBDOMAINS=1` only when all affected subdomains use
HTTPS. Set `LOKAM_HSTS_PRELOAD=1` only when preload is approved for the
host. The setting emits a header directive. Registry submission is a
separate operation.

```text
uv sync --locked --no-dev
uv run --locked python manage.py check --deploy --fail-level WARNING
uv run --locked python manage.py migrate --plan
uv run --locked python manage.py collectstatic --noinput
uv run --locked gunicorn config.wsgi:application
uv run --locked python scripts/deployment/preflight.py --smtp --enqueue-worker
uv run --locked python scripts/deployment/preflight.py --worker-id <probe-uuid>
```

Apply migrations with the staging migration role before running the
preflight. The script checks PostgreSQL 17, current migrations, TLS,
`pg_trgm`, the Django landing response and a private write/read/delete
roundtrip for each storage alias. The optional SMTP step authenticates
without delivering a message. The worker probe proves a claim executed
when a configured runner handles it. Run an account verification and
recovery delivery test with an approved recipient, verify provider quotas
in the enrolled accounts, measure worker cadence, and record rollback
evidence before calling staging verified.

### Railway account email

Railway disables outbound SMTP on Trial and Free. Use
`LOKAM_EMAIL_TRANSPORT=mailersend` with `LOKAM_MAILERSEND_API_TOKEN`
and a `LOKAM_DEFAULT_FROM_EMAIL` on the Sandbox sending domain.
Keep the API token in the staging secret store. The Sandbox can send
to two recipients before account approval. [Railway email delivery](https://docs.railway.com/networking/outbound-networking) · [MailerSend Sandbox](https://www.mailersend.com/help/sandbox-mode-and-the-professional-trial)

Use the bounded job runner to send queued verification and recovery
messages. Check that an authorized inbox receives each link and that
the link works on the staging origin. Provider acceptance is only
queueing evidence. The `--smtp` preflight option applies to SMTP
environments.

No external staging accounts, sender, domain or storage were provisioned
for this check. Persistent mount independence, real SMTP delivery, quotas,
provider capability and service rollback remain unverified.
