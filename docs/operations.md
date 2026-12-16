# Operations

Process private image uploads with the job runner. The worker keeps the raw upload in quarantine, generates small and large metadata-free WebP variants, and removes the original. `sweep_staged_media` queues up to 50 interrupted uploads older than one hour. Deleting an image revokes its routes immediately and queues object deletion. Development storage is a private filesystem directory. Configure and verify the S3-compatible deployment backend before staging.

Publish liveness without private details and bounded readiness for DB/config. Track request latency, errors, connection use, quotas, storage, delivery failures, oldest job, terminal retries, backup freshness and auth anomalies. Alert on missed backups, stuck jobs, failed deploys and quota thresholds. Sanitize logs and telemetry. Set access and retention by environment. Rotate keys and rehearse emergency revocation.

Use `uv run --env-file .env python manage.py run_jobs --limit 20 --seconds 60` to process a finite local batch. Jobs contain a registered kind and object identifier. A claimed job runs in a subprocess with a timeout. The database lease is fenced so a stale child cannot publish a final job state. Handlers must check their lease before side effects and make external writes replay-safe. Operators can inspect state and sanitized error codes through the Django shell. Scheduling and dashboards are deployment and monitoring tasks.

Maintain a deploy checklist, reversible schema strategy, post-deploy smoke tests, dependency update cadence and an incident runbook. Assign primary responder, triage scope, timestamp decisions, contain, recover and document follow-up. Record capacity limits and export before nearing suspension. Public readiness requires actual evidence, including restore and rollback drills.

Use `/health/live/` and `/health/ready/` for generic probe responses.
Readiness checks PostgreSQL under a short statement budget. HTTP error
and slow-response events emit only a category, status and elapsed time.

Run `python manage.py monitor_operations --backup SNAPSHOT.age` to sample
job lag, failed jobs, expired claims, provider circuits, authentication
pressure and backup file freshness. Alert conditions exit nonzero.
To rehearse local routing, add `--responder LABEL --alert-file NEW_FILE`
and verify the nominated responder can read the aggregate alert. The
backup file timestamp is a freshness signal. The restore drill verifies
actual snapshot metadata and recovery.

The local drill tested a file sink and verified that rotating a disposable
signing key invalidates old credentials when no fallback is installed.
Live alert routing, acknowledgement, quota thresholds and production
credential rotation still need evidence.

## Private beta

Railway hosts the password-protected staging environment. A private
beta cohort still needs approval and participant consent. Before
inviting participants, record the approved revision, staging origin,
named responder, invite cap, account expiry and recovery drill. Run
one participant's workflow from verification email through save,
cross-domain Discover, visibility changes, report, export and deletion.
Record accessibility and privacy issues without copying private entries
into the issue tracker. Recheck the hosted quota and review blockers
before increasing the cohort.

## Production decision

The recorded decision is **no-go**. Confirm the following evidence against
the revision proposed for release.

| Gate | Evidence still required |
|---|---|
| Hosting and operations | Railway Free operation and quotas, real sender and recovery mail, hosted worker cadence, independently retained backups, and an acknowledged incident drill. |
| Security and accessibility | Hosted access checks, manual NVDA and deployed-state review, and closure of release-blocking findings. |
| Performance and recovery | Representative concurrent staging load, routed cold starts, INP and a timed recovery drill using independently retained backups. |
| Policy and rights | Named policy reviewers, service operator and jurisdiction, rights and support contacts, and approval to publish the draft pages. |
| Private beta | Approved cohort, quota and recovery evidence, and participant feedback with blocking issues resolved. |
| Optional inference | Conversation remains unavailable after the failed candidate benchmark. A separate review is required before changing that state. |

After approval, deploy the approved revision with compatible migrations.
Run the staging preflight against the release environment and verify real
registration, verification and recovery delivery, saving and discovery,
public publication, and withdrawal. Keep the prior compatible revision
available. Stop rollout when private evidence becomes accessible, essential
mail or jobs fail, or recovery cannot be verified. Record the outcome and
any rollback with the release revision. No live deployment or rollout is recorded.

Run `uv run --locked python -m scripts.deployment.public_health APPROVED_ORIGIN`
after deployment to check the landing page, liveness and readiness over
verified HTTPS. This read-only probe has a local fixture test. Complete
the real account and publication smoke before recording a release.
