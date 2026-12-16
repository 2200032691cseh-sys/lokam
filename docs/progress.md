# Verified development progress

See the [launch checklist](../tasks/README.md#what-is-pending-before-launch)
for remaining work and the decisions that require the project owner.

## LOK-065 first-page catalogue query

Combined the first catalogue page and exact result count into one
PostgreSQL statement. Other pages retain the existing pagination path.
A focused regression test verifies one query for the first page and
the empty case, plus exact totals and second-page results. Five search
and public sharing tests passed, along with Ruff and both GitHub checks.

The patched staging deployment
`1141425b-e24b-4048-a4fc-c171d19a8db6` returned the expected title in
all 20 warm requests at four-way concurrency. The initial request
took 1,016 ms, warm p95 was 2,921 ms, and the maximum was 8,207 ms.
The previous run's p95 was 2,272 ms. This retest did not improve the
end-to-end p95.

A same-connection Neon comparison alternated both SQL paths against
the same 1,000 synthetic books. Median time fell from 168 ms to 100 ms
with identical totals and ordered results. Retained the query reduction
and removed the synthetic fixtures. The 500 ms release target remains open.

## LOK-061 hosted recovery and retention gate

The linked Railway staging app has no persistent media volume.
A read-only Neon inventory returned zero media asset records and
zero ready records. Staging therefore has no existing media objects
to recover. The retained workstation archive covers synthetic
media only.

Mounted a disposable Railway Trial volume and wrote a synthetic
image. The initial attempt looked for the volume instance before
its deployment created it. The retry found the instance after the
seed deployment succeeded. Railway's API rejected the daily
backup schedule request, so no native backup or restore was run.
Railway support documents native volume backups as a Pro feature.
The disposable services were removed and their volumes were
marked for deletion. Ordinary staging passed liveness, password
protection and authenticated Neon readiness.

The production recovery gate requires a durable private media
store, a separately retained erasure journal, and authorized
backup storage and scheduling that can be exercised together.
No paid plan was enrolled.

## LOK-065 search query latency breakdown

Instrumented the standard Django search view in Railway using a
1,000-book synthetic catalogue and a query with a verified match.
Each session type made one request after closing its database
connection and then four warm requests. Times exclude browser and
public HTTP transit.

| Session | First request | Warm median | Warm SQL median | SQL statements |
|---|---:|---:|---:|---|
| Anonymous | 1,864 ms | 383 ms | 365 ms | Result count and page read |
| Signed in | 2,007 ms | 728 ms | 709 ms | Session, user, result count and page read |

The signed-in median was dominated by four separate database round
trips. Session lookup took 171 ms, user lookup 169 ms, result count
174 ms, and the page read 185 ms at their individual medians. The
earlier no-match probe used one fewer query because no result page
needed fetching. The 500 ms target remains open. The synthetic data
and the temporary deployment hook were removed.
Ordinary staging deployment `1a76bb98-6313-4f02-981d-f072fb5b6fde`
passed liveness, password protection and database readiness.

## LOK-061 retained synthetic media backup and restore

Created and retained an age-encrypted backup of a quiesced synthetic
PostgreSQL database and two WebP files. Removed the source database
and original files before restoring into an isolated database and
media directory. The retained image matched its SHA-256 checksum.
Replaying the separate erasure journal removed the second account
and image. Snapshot age was 14.04 seconds and restore took 11.42
seconds. Deleted the disposable restore database and retained the
encrypted archive, verification record and synthetic erasure journal
under the workstation's Lokam backup-drill directory. The drill
identity is stored in a separate directory.

This verifies recovery from a locally retained synthetic backup.
Production-like retention scheduling, independent storage failure
domains, and recovery of real hosted media remain open.

## LOK-056 Railway export verification

A synthetic member requested an export through the staging HTTPS form
using their password. A bounded workstation worker processed the
Neon staging job. The member reauthenticated and downloaded the
version 1 JSON attachment. A second member received 404 for the
export detail and could not download it. After setting the synthetic
export's expiry in the past, the owner could no longer download it
and the stored payload was cleared. Both synthetic accounts, their
sessions and the export records were removed.

The focused local export and Edge browser tests both passed.

## Additional staging release drills

The temporary Railway Trial worker ran the bounded command on a
five-minute cron schedule. The deployment log showed two successful
synthetic jobs at 19:40:22 IST and 19:45:13 IST on December 16, 2026.
Railway reused the same deployment ID for scheduled runs, so the
deployment-list poll missed the executions. The job log confirmed both.
The temporary worker was removed. Railway Free excludes cron jobs and
a recurring runner for that plan remains open.

A disposable Singapore service was configured to measure access to
the Singapore Neon database. The build exceeded the drill timeout and
produced no latency measurement. The temporary service was removed.
A second deployment with only Python, psycopg and certifi stalled
while Railway loaded its build images. It timed out after six
minutes. Removed the retry service and restored the local CLI link
to ordinary staging.
The Amsterdam staging site passed liveness, password protection and
authenticated readiness after the drills. Its search target remains
unmet.

The workstation execution policy rejected the command to download and
set up portable NVDA 2026.3.2. Manual NVDA review remains open.
External incident delivery still requires a configured alert
destination and acknowledgement from a named responder.

## LOK-061 Railway volume persistence drill

A temporary Railway service mounted a 500 MB private volume. One
deployment wrote a synthetic WebP with owner-only file permissions.
A second deployment read it from the same mount and verified both
its SHA-256 digest and image dimensions. The temporary service was
removed. Railway detached the synthetic volume and marked it pending
deletion.

This verifies persistence across redeploys on the Trial. A retained
off-host media backup, erasure journal independence and recovery of
the complete staging media store still need evidence.

## LOK-062 Railway incident drill

The Railway pre-deploy drill `5161df9f-77c0-40ed-bf9f-a1d2b018af09`
ran the operational monitor against Neon. A simulated missing backup
raised the expected alert. The temporary file sink contained only the
responder label, aggregate metrics and alert codes. The hook and
temporary output were removed afterward. Both local operations tests
passed. The ordinary redeployment passed liveness, password
protection and Neon readiness. External alert delivery and acknowledgement by a named
responder remain open.

The MusicBrainz rerun passed two local checks. The live lookup again
returned a provider retry-delay response, so live acceptance remains open.

## LOK-064 hosted profile visibility

Two synthetic members tested profile visibility on Railway. The
unrelated member received 404 for the private home and continued
to receive 404 after the profile went public while its Home page
was disabled. Enabling Home made it visible with a no-store response.
Books remained hidden. Returning the profile to private immediately
restored the 404 for the other member, and the owner retained access.

The first drill requested the page settings POST endpoint with GET.
The retry used the CSRF token from the profile settings form and
passed. Both runs removed their synthetic accounts and sessions.
The focused local profiles and memories suite passed six tests.

## LOK-064 hosted private media processing

Railway pre-deploy drill `9b17f252-7c71-4831-9448-f1cbd19339fb`
processed a synthetic JPEG using the staging worker. The original
was removed and the owner received a 480 × 240 WebP without EXIF,
with a private no-store response. An unrelated synthetic account
received 404. A second worker job deleted the database asset and
both variants. The synthetic accounts and the temporary hook were
removed after the drill.
Ordinary deployment `574c5575-fc0d-4bc4-a483-12283bd5826d` then
passed liveness, password protection and Neon readiness.

The drill used temporary container storage. Verification of durable
hosted media recovery remains open.

## LOK-064 hosted staff MFA

A synthetic staff reviewer signed in to Railway staging over HTTPS.
The moderation queue redirected to MFA after password sign-in and
after an incorrect authenticator code. A valid TOTP rotated the
session, opened the moderation queue, and recorded an audit event.
Removed the synthetic reviewer, device, sessions and audit fixture.
The local moderation browser and release boundary suite passed three
tests.

## LOK-065 bounded database connection reuse

Added an opt-in connection lifetime with health checks and retained
the per-request default. Railway staging uses a 30-second lifetime.
Deployment `5bb76d91-4bb8-44a6-9345-c319aa3f8568` passed liveness,
password protection and authenticated readiness.

With four Gunicorn threads and 12 warm requests on the same small
catalogue, search median fell from 1,748 ms to 734 ms. The maximum
fell from 2,456 ms to 2,356 ms. Five focused tests passed, as did Ruff,
formatting and both GitHub checks on the tuning revision.

With the 1,000-book and 40-tag fixture, four concurrent clients completed
20 warm requests per route. Search p95 fell from 3,080 ms to 2,272 ms.
Discover p95 fell from 5,761 ms to 3,888 ms. All requests returned 200
and search returned the fixture title. The test account, session and
fixture were removed. Search still exceeds the 500 ms target. The
effect on Neon usage remains open.

## LOK-065 hosted database timing

Railway staging runs in Amsterdam, while its Neon database is in
Singapore. Six paired probes from a Railway pre-deploy container
measured a median of 1,512.5 ms for a fresh hostname-verified TLS
connection plus `SELECT 1`, and 186 ms for `SELECT 1` on the same
connection. The measurements cover connection and query overhead,
with no search workload.

The initial probe attempted to render the search page before static
collection and failed. The existing deployment stayed live. The
database-only retry passed and its temporary pre-deploy hook was
cleared. The ordinary redeployment passed liveness, password protection,
authenticated home and readiness. Search acceptance remains open. A nearby database and bounded
connection reuse are candidates for a separate measured trial.

## LOK-065 staging Gunicorn tuning

Kept four request threads on one Gunicorn worker after a controlled
Railway test. Twelve warm catalogue search requests with four concurrent
clients dropped from 6,872 ms median and 9,672 ms maximum to 1,748 ms
median and 2,456 ms maximum. Both runs used the same small catalogue and
verified HTTPS. The workstation used the public DNS answer after its
local resolver failed.

Deployment `ece0fd07-8aa8-4449-8fa9-f1938d433525` passed liveness,
anonymous access protection and authenticated database readiness. The
small-catalogue timings do not verify the 500 ms indexed-search target.
The 1,000-book fixture was then rerun on this configuration with one
initial request and 20 warm requests per route at four-way concurrency.
All requests returned 200 and search returned the expected title.

| Route | Initial request | Warm p95 | Warm maximum |
|---|---:|---:|---:|
| Search | 2,216 ms | 3,080 ms | 3,153 ms |
| Discover | 3,990 ms | 5,761 ms | 5,997 ms |

Compared with the synchronous worker, warm p95 fell by 62% for search
and 61% for Discover. Search still exceeded 500 ms. Railway's observed
upstream times also exceeded 500 ms. Removed the account, session,
catalogue records, tags and vocabulary term after the run.

## LOK-065 representative staging load

Ran the 1,000-book and 40-tag synthetic fixture against Railway staging.
An authenticated member with one favourite exercised catalogue search
and Discover. Each route had one initial request and 20 warm requests
with four concurrent clients. All requests returned 200, and search
returned the expected title.

| Route | Initial request | Warm p95 | Warm maximum |
|---|---:|---:|---:|
| Search | 2,498 ms | 8,198 ms | 8,353 ms |
| Discover | 4,023 ms | 14,880 ms | 14,912 ms |

These are end-to-end workstation timings. Railway also reported
multi-second upstream times. Staging uses one Gunicorn worker with its
default synchronous configuration. Search exceeded the 500 ms
acceptance target, and cold-start and browser INP acceptance remain open.

Fixture cleanup first hit the protected tag reference. Removed the
40 matching tags before deleting the 1,000 exact-title fixture records
and the fixture vocabulary term. The synthetic member and session
were also removed.

## LOK-060 hosted worker execution

A temporary Railway pre-deploy command enqueued one synthetic
`ops-smoke` job against Neon and ran the bounded worker inside Railway.
The job reached succeeded and deployment
`f4c0eb35-bd1c-4272-a2ef-0bde9fe6ce46` logged completion. The
temporary command was cleared from the service settings.
The subsequent ordinary deployment
`e5ee6e41-7371-42df-b466-a6e06f3d2f88` succeeded with the hook
cleared. Liveness and authenticated readiness returned 200, and
anonymous home returned 401.

[Railway Free](https://docs.railway.com/pricing/free-plan) excludes
cron jobs. This verifies one hosted worker execution. Recurring
cadence and worker access to durable private media remain open.

## LOK-060 Railway rollback drill

Deployed a second copy of the patched staging application and verified
HTTPS liveness, password protection and Neon readiness. Railway rolled
back to the previous Django 5.2.20 deployment
`7bf3f935-275a-48d0-9b46-4583fd16b1e1`. The resulting deployment
`a204eb2e-a5c6-494a-a014-3cbf2a7c28ea` reported success with reason
`rollback`. Liveness, authenticated home and readiness returned 200,
and anonymous home returned 401. The current staging password worked
after rollback. Production rollback remains a separate release check.

## LOK-055 staging import processing

A synthetic member submitted and confirmed a plain-text import through
Railway HTTPS. The confirmation queued one job in Neon. A bounded
worker on the development workstation claimed it and recorded success.
The imported title appeared in the owner's preview and was saved to
their library. The synthetic account and session were removed.
Hosted scheduling and real third-party import fixtures remain open.

## LOK-064 hosted cross-account access checks

Two synthetic members signed in over Railway HTTPS. The owner submitted
a plain-text import through the normal form and could open its preview.
The other member received 404 for the same preview URL, with no title
in the response. The owner could see a synthetic image record in their
media list, and the other member's list omitted it. This checked media
metadata isolation. Hosted image processing and file recovery still
need verification. Removed the accounts, sessions and fixtures.

The focused media, memories and browser import suite passed seven
tests, with one live provider test skipped. It covered local private
image processing and browser import confirmation.

## Django security update

The dependency audit found seven advisories in Django 5.2.19. Updated
the lockfile to 5.2.20 in `5038eb2`. The repeat audit reported no known
vulnerabilities and both checks passed on
[draft PR #21](https://github.com/2200032691cseh-sys/lokam/pull/21).
The default test suite passed 116 tests with 36 skips. Ruff passed and
Django detected no migration changes.
The expanded suite on Django 5.2.20 passed 145 tests with seven skips.
It enabled Edge, axe, encrypted restore and the performance fixture.
The six live provider cases and isolated pgvector case were outside
that run.

Railway marked staging deployment `7bf3f935-275a-48d0-9b46-4583fd16b1e1`
successful. HTTPS liveness, authenticated home and database readiness
returned 200. Anonymous home returned 401.

After the update, a synthetic member signed in through staging HTTPS.
Edge and axe reported zero WCAG A/AA violations on Import, Export,
Saved and Discover. The synthetic account and session were removed
afterward. Manual NVDA and the rest of the hosted signed-in workflows
remain open.

## Email and beta verification resumed

Railway returned 200 for public liveness, 401 for the anonymous home
page, and 200 for authenticated database readiness. After restarting
local PostgreSQL, the focused account, discovery and provider suite
passed 21 tests. The local flows covered sign-up, verification, recovery
and session revocation using the in-memory mail backend. Five of six
live provider checks passed on rerun. MusicBrainz requested a retry
delay, so the live provider gate remains open.

MailerSend Sandbox is the candidate for a real delivery drill within
the zero-cost constraint. It still needs an authenticated sender and a
designated test inbox. Beta acceptance still needs participant consent
and feedback. The production decision remains no-go.

## LOK-061 Neon database restore drill

Created an age-encrypted snapshot from Neon staging over verified TLS
and restored it into a disposable PostgreSQL 17 database on the
development workstation. The restore verified the migration history,
`pg_trgm`, and the completed synthetic worker record. Restore time was
17.44 seconds, and snapshot plus restore took 36.49 seconds. Removed the
disposable database, archive and drill key after verification.

The drill used an empty media directory and journal. Hosted private
media, journal replay against hosted data, independently retained
backups and scheduled recovery-point evidence remain open.

The Railway SSH attempt produced no hosted worker completion evidence.
The temporary access key was revoked and removed locally. Hosted job
scheduling remains open. The older rollback candidates predate the
staging password rotation. Railway rollback restores deployment
variables, so a credential-safe candidate is still needed for the drill.

## LOK-064 and LOK-065 staging checks

Hosted import, export, erase and moderation redirected signed-out
visitors to Lokam sign-in after they passed the staging gate. One
synthetic verified member signed in through the HTTPS form using its
email and a CSRF token. Import and export returned 200, and moderation
returned 403. Removed the synthetic account and its session afterward.
Cross-user visibility, private media, import processing and staff MFA
still need hosted coverage.

Four concurrent clients sent 12 requests to hosted catalogue search
after one warm-up. All returned 200. End-to-end time from the
development workstation was 5,555 ms median and 6,279 ms maximum.
One desktop Edge search navigation measured LCP at 1,380 ms and CLS
at 0. The sampled search-field interactions reported 16 ms event
durations. This sample does not establish INP or the indexed-search
acceptance target. The representative dataset, cold starts and Discover
load remain open.

## Independent release checks

The locked local regression run with Edge, axe, encrypted database and
media restore, and the performance fixture enabled passed 145 tests.
Six live provider tests and one pgvector-only test were skipped in this
run and exercised separately below.

All three semantic retrieval tests passed in the isolated PostgreSQL
17 pgvector lab. The documentation, dependency boundaries, secret scan,
typing, Django system, migration and Ruff checks also passed.

The separate opt-in live provider run passed two of six tests.
Open Library edition enrichment and the Wikidata lookup in the
television test timed out. MusicBrainz requested a retry delay.
The single-user acquisition test did not receive external book search
results. Live provider acceptance remains open.

## LOK-065 and LOK-069 staging verification

Twelve warm HTTPS search requests on Railway returned 200, with a
1,807 ms median and 2,331 ms maximum from the development workstation.
The staging query was a smoke check without the representative
1,000-row fixture, so the indexed-search acceptance target remains open.

The LOK-069 probe fixture passed with `pytest -q -k lok_069`.
Against Railway staging, the uncredentialed release probe passed
liveness and reported failures for the protected landing and readiness
routes as expected. With staging credentials, both routes returned 200
over verified HTTPS. Public registration, recovery, publication,
discovery and rollback still require release evidence.

## Hosted staging follow-up

A bounded worker on the development workstation connected to Neon
staging with hostname-verified TLS, enqueued one ownerless
`ops-smoke` job on an idle queue, and ran
`python manage.py run_jobs --limit 1 --seconds 30`. The staging database
recorded the job as succeeded. A hosted scheduler and its cadence
remain unverified.

Rotated the staging gate password and verified authenticated HTTPS access
with the replacement. The home, catalogue, sign-in and readiness routes
returned 200 with private, non-cacheable responses. The checked HTML
routes sent frame protection via CSP and the nosniff header. Sign-in
without a CSRF token returned 403 and an incorrect staging password
returned 401.

Edge passed the hosted landing keyboard skip link and reflow checks at
320 and 1280 CSS pixels with JavaScript disabled. Hosted axe checks for
WCAG 2.0 through 2.2 A/AA found no violations on the landing, catalogue,
sign-in, sign-up and recovery pages. Manual NVDA and the authenticated
accessibility matrix remain open.

Twelve sequential warm requests from the development workstation gave a
1,733 ms median and 2,707 ms maximum for the catalogue, and a 2,553 ms
median and 3,397 ms maximum for database readiness. Indexed search,
browser performance metrics and worker cadence still need measurement.

Ruff passed. The initial focused test run hit a local PostgreSQL timeout.
After restarting the existing PostgreSQL 17 instance, all four tests in
`tests/integration/test_staging_access.py` and
`tests/security/test_release_boundaries.py` passed with the locked
environment and local `.env`. The default regression suite passed 116
tests with 36 skips, including opt-in checks. Hosted security acceptance
still requires cross-user policy, media, import and staff checks.
Staging backup/restore, external incident acknowledgement, verified mail
delivery, cohort feedback and policy and rights sign-offs remain open.

## LOK-060 Railway staging smoke

Deployed `43f5cb0` to the `lokam-staging` Railway project on its
no-card Trial. Railway marked deployment `85b03892-a198-41b7-9daf-3410701c92fa`
successful. The service uses the existing Neon staging database. Its start
command sets `LOKAM_DB_SSLROOTCERT` to `python -m certifi` before collecting
static files and starting `config.staging_wsgi:application` with Gunicorn.
The bundled CA certificates resolved the hosted TLS verification failure
while preserving PostgreSQL hostname verification.

HTTPS checks returned 200 for public liveness, 401 for anonymous home,
readiness and CSS, and 401 for an incorrect password. The authenticated
home, readiness, catalogue and CSS returned 200. Home and readiness used
`Cache-Control: private, no-store`. The local staging access suite passed
both tests. Credentials are in the ignored `.env.staging`.

The Trial must transition to Railway Free and be redeployed to continue
after the trial ends. Free-plan operation, mail delivery, worker cadence,
durable private storage and rollback remain open. The staging deployment
uses temporary storage and is intended for synthetic test data.

## Render staging preparation

Prepared a staging-only password gate and verified locally that
anonymous requests cannot reach the app, readiness or static assets.
Only the generic liveness response is public. Authenticated responses
are marked private and non-cacheable.

With approval, pushed `feat/history` through `0cee0d6` to the public
GitHub repository. Render's owners and services API requests returned
HTTP 200. The create-service request explicitly selected the Free plan
and returned HTTP 402 because the workspace requires payment information.
A follow-up services request confirmed that Render created no service.
Hosted HTTPS, password protection, database readiness, SMTP, durable
private storage and worker execution remain unverified. Resuming on
Render requires payment information on the workspace.

## LOK-060 Hosted Neon database

Connected to the new Neon staging database on PostgreSQL 17 with
hostname-verified client TLS. Applied 78 Django migrations to the empty
database, confirmed no pending migrations, and verified that `pg_trgm`
is installed. The staging connection string is kept in the ignored
`.env.staging` file. Render application hosting, mail and hosted worker
execution remain open.

## LOK-060 Isolated TLS Staging Drill

Applied migrations to a fresh local PostgreSQL 17 database over
hostname-verified TLS. The first static collection failed on Leaflet's
missing source map. Removed the stale directive and verified the
WhiteNoise manifest with a regression test.

The second run passed strict Django deploy checks, the in-process HTTPS
landing probe, schema verification, and write/read/delete for both
storage aliases. The real worker command executed one leased probe and
preflight confirmed completion. The database and both storage roots were
isolated from development data.

GitHub lists no staging environment or Actions secrets for this repository.
Hosted staging, mail delivery, independent storage durability, and
rollback remain unverified.

## LOK-067–069 Beta and Release

Recorded the private-beta workflow, production no-go decision and
read-only release health check. The local LOK-069 probe test passed.
No hosted staging or live release has been verified.

Remaining external evidence includes staging credentials and hosted
quota, sender and worker checks, independent backup and incident drills,
real sanitized import fixtures, manual NVDA review, named policy and
rights sign-offs, and a consented beta cohort. Public deployment follows
the separate release approval and successful hosted smoke checks.

## LOK-066 Full Local Regression

The combined suite passed 147 tests with one pgvector-only skip. It
included the Edge browser suite, axe route matrix, live read-only provider
checks, encrypted backup restore and performance collection. The
separate PostgreSQL/pgvector run passed three checks, including the one
skipped by the combined suite. The local registration-to-recommendation
flow passed with semantic retrieval disabled.

Local schema, formatting, lint, typing, documentation, boundary and
secret checks passed. Django's strict deploy check passed against
disposable configuration with explicit HSTS settings. Section 32
release evidence is tracked in [testing](testing.md#production-regression-evidence).

## LOK-065 Performance Baseline

The opt-in local workload passed with warm p95 of 185.69 ms for search and
66.85 ms for Discover. One Edge search navigation yielded LCP 492 ms and
CLS 0. INP, hosted cold starts, concurrency and job cadence remain unmeasured.

## LOK-064 Security Verification

Added production content security policy and protected password and OTP
diagnostics. Local tests passed for the browser policy, sensitive POST
CSRF requirements and staff authorization. Edge completed a real local
login without JavaScript using the origin-only form referrer policy.
Hosted security verification remains open. Optional inference stays unavailable.

## LOK-063 Accessibility Verification

The local Edge axe check passed across 40 routes, including the 20 profile
pages. Added the missing Home heading and verified one top-level heading
per tested route, 320px reflow, keyboard skip navigation and simulated
200% zoom on the landing page. The earlier full local browser run passed
26 tests. Manual NVDA and deployed-state review remain open.

## LOK-062 Operational Monitoring

Added generic health routes, redacted request signals and aggregate
job, provider, authentication and backup alerts. The local drill wrote
an incident to a fixture responder's file without private payloads and
tested signing-key rollover. Live routing and acknowledgement remain open.

Two focused tests and 109 standard tests passed, with 33 opt-in cases
skipped. Local lint, format, typing, docs, boundary, secret, Django and
migration drift checks passed.

## LOK-061 Backup and Restore Drill

Added encrypted PostgreSQL/media bundles, verified manifests and fresh
database restore with erasure replay. The local age v1.3.2 drill verified
the retained object's hash and removed the erased fixture account and
object. Snapshot age was 5.40 seconds and restore took 4.88 seconds.

Both focused checks passed. The standard suite passed 107 tests with 33
opt-in cases skipped. Documentation, formatting, lint, boundary, secret
and Django checks passed. Staging RPO/RTO and independent retention remain open.

## LOK-060 Staging Preflight

Prepared production-like HTTPS, database TLS, SMTP and storage settings
and a staging probe for app response, schema, private storage and a real
worker claim. The two focused checks passed against local fixtures, including
rejection of a nested journal path. Standard regression passed 106 tests
with 32 opt-in cases skipped. Local quality gates passed and the runtime
lock audit found no known vulnerabilities.

Hosted credentials, billing/quota evidence, live mail delivery, persistent
storage independence and staging rollback remain open. The local fixture
preflight does not verify hosted staging.

## LOK-059 Help and Policy Drafts

Added staff-only draft Help, About, privacy, terms, community guidelines,
copyright and credits routes. Anonymous and non-staff requests cannot
retrieve drafts. The support links use existing product workflows.

The standard suite passed 104 tests with 32 opt-in cases skipped. The
focused checks passed for scope, no-store responses and keyboard-only
navigation in Edge at 320px and 1280px. Local quality gates passed.
Named reviewer sign-off and serviced support and rights contacts remain open.

## LOK-058 Optional Conversation Admission Check

The pinned local SmolLM2 135M trial missed all five synthetic cases and
returned unsupported citation content. Cold CPU completion ranged from
1.05 to 1.66 seconds with a peak working set of 162.6 MiB. The route
absence test passed. Conversation stays unavailable while the model,
Ollama comparison and authorization evidence remain open.

## LOK-057 Account Erasure

Implemented password-confirmed deletion, immediate authentication and job
revocation, private media cleanup, and a stable UUID journal for restore
replay. A disposable-account test interrupted object deletion, retried the
job, preserved the shared catalogue and an unrelated member's data, and
replayed the journal against a simulated restored account.

The standard suite passed 102 tests with 31 opt-in cases skipped.
Two focused tests passed, including Edge keyboard confirmation without
JavaScript and layout at 320px and 1280px. Lint, format, typing,
documentation, boundary, secret, Django and migration drift checks passed.
Independent backup storage and real restore timing remain deployment checks.

## LOK-056 Exports

Implemented versioned JSON generation, password reauthentication at request
and download, and 24-hour expiry. The artifact includes scoped owned records
and references. Download checks current media ownership and readiness.

The standard PostgreSQL suite passed 101 tests with 30 opt-in cases skipped.
The focused run passed two tests covering owner authorization, expiry,
rights filtering, library roundtrip and keyboard-only export requests in
Edge at 320px and 1280px. Lint, format, typing, documentation, boundary,
secret, Django and migration drift checks passed.

## LOK-055 Imports

Implemented owner-only preview and a durable, row-atomic import worker for
text, Lokam CSV and JSON, with adapters for Goodreads CSV and selected
Letterboxd ZIP members. An interrupted run preserved its completed row and
replayed only pending work. New saves stayed private and existing ratings
were preserved. Personal activity dates and raw files were discarded.

The standard suite passed 100 tests with 29 opt-in cases skipped.
All three focused checks passed, including interruption recovery and
keyboard-only preview and confirmation in Edge at 320px and 1280px.
Lint, formatting, typing, boundaries, secrets, docs, Django and migration
drift checks passed. The external adapters were exercised with synthetic
formats only. Real sanitized Goodreads and Letterboxd fixtures remain open.

## LOK-054 Essential Notifications

Added an authenticated, paginated inbox with transactional follow and
moderation events. Unique recipient keys prevent duplicate notices.
Revocation and blocks suppress affected rows. Moderation notices display
generic text without case evidence or staff identities.

The standard PostgreSQL suite passed 98 tests with 28 opt-in cases skipped.
The focused run passed two tests, including keyboard navigation without
JavaScript in Edge at 320px and 1280px. Lint, formatting, typing, boundary,
documentation, secret, Django and migration drift checks passed.

## LOK-053 Moderator and Administrator Tools

Implemented staff TOTP verification, separate triage and review permissions,
assigned case evidence, audit records, public removal, and appeals decided by
a different reviewer. Profile and collection publication settings survive
removal and restoration.

Ran the repository quality gates with locked dependencies. PostgreSQL
regression passed 97 tests with 28 opt-in cases skipped after restoring
the stopped local PostgreSQL service. The strict runtime dependency audit
reported no known vulnerabilities. Formatting, lint, typing, secret scan,
boundary, documentation, Django and migration drift checks passed.
The focused LOK-053 rerun passed two tests, including authenticator
selection and keyboard submission in Edge with JavaScript disabled.
The moderation screen fit at 320px and 1280px.

## LOK-052 Blocking and Reporting

Added bilateral access suppression for signed-in members and transactional
cancellation of follows and requests. Members can block and unblock in
Connections, or file a scoped report for an accessible profile or
collection. Identical report retries reuse confirmation and distinct
reports are limited to five per member in 24 hours.
The standard suite passed 96 tests with 27 opt-in cases skipped. Focused
integration and Edge checks passed, including keyboard block and unblock
with JavaScript disabled at 320px and 1280px. Lint, formatting,
documentation, boundary and migration drift checks passed.

## LOK-051 Shared Interests

Added an opt-in Home setting and a bounded intersection of public saves
with public originating pages. The integration test verified that private
overlap never appears and that hiding an origin removes the section.
The PostgreSQL regression passed 95 tests with 27 opt-in cases skipped.
Focused integration and Edge checks passed, including keyboard-only setup
and reflow at 320px and 1280px. Documentation, lint, formatting, boundary
and migration drift checks passed.

## LOK-050 Public Discovery and Sharing

Public profile results and suggestions now require an enabled public Home.
Public collection search checks anonymous eligibility. Eligible detail
pages expose absolute links governed by the same publication policy.
Five focused sharing and search checks passed, including the opt-in Edge
search check. The first full run passed all existing cases and found a
new test fixture using travel scope. The corrected fixture passed the
focused rerun with general collection scope.

## LOK-049 Follows and Requests

Added owner-only Connections lists with request, approval, rejection,
removal and mutual following. Accepted follow relationships feed the
composed visibility policy. The integration test covered repeat requests,
unrelated-member denial, pending access, mutual state and revocation.
The standard regression run passed 93 tests with 26 opt-in cases skipped.
The focused Edge check passed keyboard submission and reflow at 320px and
1280px without JavaScript. Lint, formatting, Django and migration drift
checks passed.

## LOK-048 Recommendation Evaluation

Measured the current ranker against labelled English and Telugu fixtures.
Precision@3 was 0.778 and recall@3 was 1.000 across three nonempty cases.
The run found zero private results or unsupported factual explanations and
used at most 12 database queries per profile.

## LOK-047 Feedback and Reset

Added member-scoped dismissal, lower ranking for “Not interested”, and
reset with a choice of starting fresh or rebuilding from existing saves.
The focused suite verified idempotent feedback, unrelated-member denial,
stale forms, and preservation of saved items.

The focused integration and Edge checks passed, including feedback and
reset submission without JavaScript at 320px and 1280px. Migration drift,
formatting, lint and the batched Windows secret scan passed.
The standard regression suite passed 91 tests with 26 opt-in cases skipped.

## LOK-046 Discover and Onboarding

Added optional theme selection and profile setup links, starter titles from
the credited public catalogue, type and category filters, and a separate
owner-only Rediscovery view. Theme replacement checks current public
eligibility and preserves a single preference on repeat submission.

The standard suite passed 90 tests with 26 opt-in cases skipped. Local
documentation, lint, format, typing, boundary, secret, Django and migration
drift checks passed. The onboarding form uses a same-origin referrer
policy so Chromium sends an Origin header on keyboard form submission
and Django can apply its normal CSRF checks. The focused integration and
Edge tests passed after that correction, including keyboard-only submission
with JavaScript disabled at 320px and 1280px.

## LOK-045 Explanations

Discover labels reviewed relationships, catalogue credits and subjects,
provider suggestions, computed similarities and exploration. Direct and
two-hop recommendations show the direction and eligible citation for each
verified relationship. Withdrawing the first source's relationship field
removed both paths in the authenticated integration test.

The focused explanation, ranking, source and graph regression run passed
five tests and skipped two opt-in cases. The standard suite passed 89
tests and skipped 25 opt-in cases. The existing Discover keyboard and
reflow check passed in Edge without JavaScript at 320px and 1280px.
Lint, format, documentation, typing, boundary, secret, Django and
migration drift checks passed.

## LOK-044 Ranking and Diversity

Applied the normalized component blend, canonical deduplication, stable
ordering, creator and kind caps, and an exploration slot for independently
sourced public titles. Explicit filters keep their scope. The mixed fixture
verified an eight-book cap, a three-credit cap, one film and one explorer,
with equal scores for single and repeated tag evidence.

The focused mixed-ranking, reviewed-graph and pgvector suite passed five
tests on PostgreSQL 17.12. The graph withdrawal regression passed when the
adaptation's only source described the relationship.

The standard suite passed 88 tests and skipped 25 opt-in cases. Local
lint, format, documentation, typing, boundary, secret, Django and migration
drift checks passed.

## LOK-043 Semantic Retrieval

Implemented offline, checksum-pinned E5 precomputation and exact pgvector
retrieval for current public catalogue text. Discover falls back to title
trigrams when the semantic path yields no usable result. The experimental
flag defaults off because the benchmark missed its multilingual quality gate.

Three focused tests passed on isolated PostgreSQL 17.12 with pgvector 0.6.2,
including stale and private catalogue exclusions and a database timeout
that left the connection usable. The real ONNX command wrote one synthetic
catalogue vector and wrote zero on immediate retry.

The standard suite passed 87 tests and skipped 25 opt-in cases. Local
documentation, lint, format, typing, boundary, secret, Django and migration
drift checks passed.

## LOK-042 Embedding Evaluation

Benchmarked the pinned E5-small ONNX model on a Windows CPU against a
deterministic graph, tag and lexical fixture. Overall recall@3 stayed at
0.80. Telugu recall fell from 0.83 to 0.67. The warm p95 of 21.65 ms and
peak working set of 1,130.10 MiB passed their limits. Semantic suggestions
stay disabled under the predeclared quality gate.

Five focused evaluator tests and 85 standard tests passed. Twenty-four
opt-in cases were skipped. Local documentation, lint, format, typing,
boundary, secret and whitespace checks passed. The model files were
checksum-verified and remain outside Git. The fixture and exact repeat
command are in the [recommendation plan](recommendation-engine.md).

## LOK-041 Full Candidate Sources

Completed typed discovery categories, credited-creator evidence, bounded
exploration, reviewed feed import and expiring provider suggestion storage.
Provider suggestions are displayed separately from reviewed graph facts.
TMDB display defaults off pending live data and attribution approval.

The standard suite passed 80 tests with 24 opt-in cases skipped. Three
focused cases passed with Edge enabled. Local documentation, lint, format,
typing, boundary, secrets, Django and migration drift checks passed. TMDB
and feed verification used fixtures.

## LOK-040 Global Multilingual Search

Completed exact identifier and title search, prefix ordering, trigrams,
full-text and Telugu substring search. Results and suggestions apply
current catalogue, library, profile or collection access. Provider
fallback requires an explicit action.

The standard suite passed 78 tests with 23 opt-in cases skipped. Four
focused cases passed with Edge enabled. PostgreSQL EXPLAIN showed both
title indexes on an analyzed 20,001-item fixture with flushed pending
index entries. Staging latency remains unverified. Local documentation,
lint, formatting, typing, boundaries, secrets, Django and migration
drift checks passed.

## LOK-039 Entity Deduplication and Merges

Completed staff-reviewed secondary matching, transactional dry runs,
provenance-preserving merges and access-checked redirects. Stable saved IDs
and their annotations survive when a merge can proceed. Identifier,
annotation, active-worker and other lossless-transfer conflicts leave both
records separate.

The standard PostgreSQL suite passed 75 tests with 22 opt-in cases skipped.
Tests exercised dry-run rollback, same-namespace conflicts, rewritten
editions, saves and graph evidence, and two concurrent merge requests.
Documentation, lint, format, typing, boundaries, secret scanning, Django
and migration drift checks passed.

## LOK-038 Personal Timeline

Completed manually ordered chapters and milestones with optional dates.
Milestones can link to a saved interest or memory, and the visitor view
reauthorizes each target before returning the milestone or its note.

The standard suite passed 72 tests with 22 opt-in cases skipped. Both
focused cases passed with Edge enabled. Local documentation, lint, format,
typing, boundaries, secret, Django and migration drift checks passed.

## LOK-037 Statistics

Completed descriptive, authorization-scoped interest tables. Each table
explains its source. Creator and relationship counts deduplicate multiple
credits or evidence for the same visible record.

The standard suite passed 71 tests with 21 opt-in cases skipped. Both
focused cases passed with Edge enabled, including accessible counts and
reflow. Documentation, Ruff, mypy, boundary, secrets, Django and migration
drift checks passed locally.

## LOK-036 Lifetime Bucket List

Completed ordered custom and catalogue aspirations, optional fulfilment, and
per-item visibility. Public display requires the profile and origin page,
and withdrawn canonical targets disappear on the next request.

The standard suite passed 70 tests with 20 opt-in cases skipped. Two focused
cases passed with Edge enabled. Local documentation, Ruff, typing,
boundaries, secret scanning, Django and migration drift checks passed.

## LOK-035 Favourites

Completed unified cross-domain favourites with title, type and Home
selection filters plus alphabetical organization. The list and Home use
current item and origin-page visibility for visitors.

The standard suite passed 69 tests with 19 opt-in cases skipped. Both
focused cases passed with Edge enabled after adjusting the test locator to
match the rendered field label. Local documentation, Ruff, typing,
boundaries, secrets, Django and migration drift checks passed.

## LOK-034 Cross-domain Collections

Completed ordered collection editing, covers, public preview, bookmarks and
related discovery. Public pages show explicitly selected canonical entries.
Personal save references remain owner-only. Existing travel collections
retain their private workflow.

The standard suite passed 68 tests with 18 opt-in cases skipped. Three
focused cases passed with Edge enabled, including reauthorization for
bookmarks, discovery and covers, ordered display and no-script keyboard
reflow. Local documentation, Ruff, typing, boundaries, secrets, Django and
migration drift checks passed.

## LOK-033 Photography & Memories

Completed private albums, editable photo captions and descriptions, manual
ordering, optional dates, stories and owner-scoped links to saved interests.
Memory sharing composes profile, page and memory access. Photos require a
separate opt-in. Upload, download and asset deletion reuse the private media
pipeline. Removing an attachment preserves its source asset.

The standard suite passed 66 tests with 17 opt-in cases skipped. Three
focused cases passed with Edge enabled, covering media processing and
download, edits, deletion, revocation and no-script reflow. Local
documentation, lint, format, type, boundary, secret, Django and migration
drift checks passed.

## LOK-032 Learning & Exploration

Completed typed learning formats, cited resource and feed links, private
links and notes, favourites and reviewed connections to other interests.
Links are followed by the user. Server-side feed ingestion is part of the
later candidate-source work.

The standard suite passed 64 tests with 16 opt-in cases skipped. Three
focused cases passed with Edge enabled. Documentation, Ruff, mypy, boundary,
secret scanning, Django and migration drift checks passed locally.

## LOK-031 Activities & Experiences

Completed typed activities and experiences, private memories and favourites,
and reviewed links to destinations and learning resources. An activity save
needs neither a date nor a score.

The standard suite passed 62 tests with 15 opt-in cases skipped. Three
focused cases passed with Edge enabled, including keyboard reflow without
JavaScript. Documentation, Ruff, typing, boundaries, secret scanning,
Django and migration drift checks passed locally.

## LOK-030 Philosophy & Psychology

Completed concept and thinker types, private reflections, cited public
context and review-gated resource links. Discovery recommends related works
from existing graph evidence and explicit saves. Reflections remain private.

The standard PostgreSQL suite passed 60 tests with 14 opt-in cases skipped.
Two focused cases passed with Edge enabled, including keyboard and no-script
reflow at 320px and 1280px. Local documentation, Ruff, typing, boundary,
secrets, Django and migration drift checks passed.

## LOK-029 Mythology & Folklore

Completed typed traditions and stories, private notes, public source
citations and qualified links to associated places, culture, works and
documented historical context. Existing review and visibility checks govern
link publication. Coverage depends on curated records.

The full PostgreSQL and Edge suite passed 66 tests with six opt-in provider
tests skipped. The new cases exercised invalid-link rollback, idempotent
evidence staging, qualified labels, private notes and no-script keyboard
reflow. Documentation, Ruff, mypy, boundary, secret, Django and migration
drift checks passed locally.

## LOK-028 Languages

Completed cited writing-system and script detail, known and interest states,
and a private library for favourite words, phrases, dictionaries and learning
links. The database checks entry kind and URL presence. Owner checks protect
views and mutations. The existing reviewed graph handles shared connections
when identifiers and evidence are available.

Two focused PostgreSQL checks passed. The full PostgreSQL and Edge suite
passed 63 tests with six opt-in legacy provider tests skipped. Edge verified
Unicode detail rendering and keyboard reflow at 320px and 1280px without
JavaScript. Documentation, Ruff, mypy, boundary, secret, Django and migration
drift checks passed locally.

## LOK-027 Food & Cuisine

Completed dish and cuisine details, private food annotations and recipe
links, restaurant filtering and review-gated context links. The existing
library note supports personal food experiences. Shared content requires a
source citation, and coverage depends on curation.

The focused PostgreSQL checks passed. The full suite with Playwright and Edge
passed 60 tests with six opt-in legacy provider tests skipped. Edge verified
food detail at 320px and 1280px with JavaScript disabled. Documentation,
Ruff, mypy, import boundaries, secret scanning, Django and migration drift
checks passed locally.

## LOK-026 Travel and Map

Completed the destination list, optional validated coordinates, typed Wikidata
acquisition, visit states and private travel collections. The list is the
primary interface without JavaScript. Leaflet is served locally. A deployment
setting and visitor opt-in govern external tiles on public canonical pages.
Personal map markers come from the current authorized page and stay local.

Four focused checks passed with Edge enabled. The full PostgreSQL and Edge
suite passed 57 tests with six opt-in legacy provider tests skipped. A live
Wikidata destination lookup passed after class coverage and retry checks.
The browser intercepted tile requests to verify opt-in, attribution and the
fallback without depending on provider availability. Live tile capacity
remains unverified. Django, migration drift, lint, format, mypy, boundary,
secret and documentation checks passed locally.

## LOK-025 Culture & Heritage

Completed on `feat/history` after the LOK-024 and engineering safeguards
commits. Culture uses a typed catalogue detail, the existing private library
and reviewed evidence links. Related items on public cultural detail pages are
alphabetical. Operators curate shared records and links through Django
commands. Personal heritage records require an owner at the database level.
Linked subject coverage depends on catalogue holdings and reviewed citations.

The focused PostgreSQL run passed two integration tests. The full suite with
`LOKAM_BROWSER_TESTS=1`, Playwright and Edge passed 53 tests with six opt-in
provider tests skipped. The browser check verified public culture detail at
320px and 1280px with JavaScript disabled. Documentation, Ruff, mypy, import
boundaries, secret scanning, Django checks and migration drift passed locally.
Independent review and hosted CI remain pending.

## November 26, 2026

Resumed on `feat/history` at `c6a250d`. The worktree already contained an uncommitted history model and adapter plus a new subtype module. The [task index](../tasks/README.md) records earlier completion evidence through LOK-023. The resumed baseline passed 47 PostgreSQL-backed and standalone tests, with six opt-in provider checks skipped. Historical CI and provider runs in the index are prior evidence.

LOK-024 connects subtype and year-range storage, library acquisition and notes, the personal History page, public catalogue details and reviewed discovery. Its migration preserves existing history years and leaves unknown subtypes unclassified. Provider coverage is limited to explicit supported classes and a human with a recorded death statement. All historical types can be added privately. Graph import links only already-known exact endpoints and requires review before publication. Full destination acquisition and maps remain in LOK-026.

| Verification | Actual result |
|---|---|
| Full pytest suite with `LOKAM_BROWSER_TESTS=1` and Playwright | 50 passed, six live-provider tests skipped in this run. |
| Full pytest suite with both browser and live-provider tests enabled | 54 passed, two failed. The LOK-017 Wikidata entity read timed out, and MusicBrainz requested a retry delay. The Open Library edition, Commons, film and TV live checks passed. |
| `LOKAM_LIVE_TESTS=1` with `uv run --locked --env-file .env pytest -q -k lok_017_live --tb=short` | The corrected single-user acquisition and adaptation test passed on isolated retry. |
| `uv run --locked --env-file .env pytest -q -k lok_024` | Two focused integration tests passed. |
| `LOKAM_BROWSER_TESTS=1` with `uv run --locked --with playwright --env-file .env pytest -q -k lok_024` | Three passed, including Edge keyboard and reflow checks at 320px and 1280px with JavaScript disabled. |
| `uv run --locked --env-file .env python manage.py check_catalogue_provider history` | Live Wikidata read passed after an initial DNS failure. The command verifies a read without importing metadata. |
| `uv run --locked --env-file .env python manage.py makemigrations --check --dry-run --settings=config.settings.test` and Django check | No migration drift or system check issues. The test suite applies migrations to its test database. |
| Ruff, mypy, import-boundary checks and repository secret scan | Passed locally. Strict typing covers three modules. The scanner uses narrow exceptions for synthetic test credentials. |
| `uv export --locked --no-dev --no-hashes --no-emit-project` and `pip-audit --strict` | No known vulnerabilities found in the locked runtime export. |

## Audit findings and proposed work

| Evidence | Risk and proposed action |
|---|---|
| `apps/catalogue/music.py` imports integrations while integrations import catalogue models and services. Profiles also imports a media view. | The dependency cycle makes a complete import-direction gate premature. Approve moving listening-link presentation and shared media responses to explicit interfaces, then tighten the static check. Existing boundary gates cover Core and supported HTTP clients. |
| Enrichment handlers check `active_lease().exists()` before writes. `send_account_mail` sends before updating `sent_at`. | Lease checks can become stale during writes, and delivery can repeat after a crash. Specify transaction-level fencing for database writes and delivery reconciliation where the eventual email provider supports it. Add a deterministic contested-lease test and delivery fault tests under LOK-009/060 follow-up. |
| Graph import stages reviewed-source candidates through exact entity bindings. Existing type checks generally inspect the broad kind and some predicates accept any historical entity. | A broad kind cannot distinguish an event from a historical figure. Write down the predicate/subtype matrix, plan compatibility for existing reviewed edges and add invalid-endpoint tests before tightening rules. |
| Catalogue import retains existing canonical fields while recording newer source revisions. | Provider revisions may differ from displayed metadata. Define refresh and editorial precedence before LOK-039, with tests for repeat import and conflicting updates. |
| Local title matching uses substring queries and discovery uses bounded edge sets ordered by ID. | Query cost and high-degree recommendation coverage remain unmeasured. Add realistic PostgreSQL query and ranking evidence under LOK-040/048/065. |

The audit was a repository review and local verification run. Pending work includes independent review and hosted CI verification, wider type coverage and higher-risk property, fuzz, mutation and failure-injection checks. Existing PostgreSQL concurrency and retry tests ran in the default suite. Staging, production deployment, operating costs, backup restoration and performance remain unverified.

The first legacy live-suite run exposed a LOK-017 test setup defect. Importing the film queued enrichment before the test tried to process account mail, so the worker could claim enrichment first. The test now verifies the account before importing the film and checks the claimed job kind. The corrected workflow passed on isolated retry after a Wikidata timeout in the full run. MusicBrainz live verification remains open after upstream timeout and backoff signals.

## Resume

The owner approved local commits for LOK-024 and the engineering safeguards. The history changes span catalogue, integrations, library, profiles, templates and tests. The safeguards span `AGENTS.md`, documentation, quality scripts, GitHub CI and the development dependency lock. Use `git log -2 --oneline` and `git status --short` to locate the commits and check the worktree.

Repeat the legacy live checks when providers recover. Independent review and hosted CI verification remain pending. The proposed architecture changes above require separate approval.

## Commit verification

The final review ran documentation, formatting, lint, type, boundary, repository secret, Django, migration drift and whitespace checks. All passed locally. The live History read passed again. A full suite with all browser and live-provider tests enabled reproduced the legacy Wikidata discovery timeout and MusicBrainz backoff, with 54 tests passing. These opt-in provider checks remain release verification gaps.
