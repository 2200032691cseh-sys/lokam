# Testing strategy

Use pytest/pytest-django for rules, PostgreSQL constraints, migrations and transaction races. Use Factory Boy where fixtures recur and Hypothesis for high-risk invariants. Contract-test recorded permitted provider fixtures alongside credentialed, bounded live smoke tests before releasing adapters. Test provider failure and fallback. Use Playwright/axe for auth, onboarding, metadata save, one-user recommendations, all 20 pages, publishing, follows/blocks, media, import/export/delete and keyboard workflows. Run Ruff, dependency audit and CI on schema changes.

Test cross-user and indirect leaks, block/visibility transitions, private media, sessions, unsafe imports/uploads, scoped admin and optional inference. Validate recommendation quality, provenance, diversity, feedback and sparse/multilingual profiles. Test provider migration, restore and rollback drills.

Measure on target staging with a documented dataset and workload. Initial acceptance targets are p75 LCP ≤2.5s, INP ≤200ms, CLS ≤0.1 and indexed search p95 ≤500ms; compare warm and cold runs separately and report mix. Proposed bounded recommendation API baseline p95 ≤750ms warm on a capped candidate set; record worker backlog and refresh latency separately. Record query counts and missing indexes. Backup daily; drill RPO ≤24h and RTO ≤4h. Record evidence and gaps before release.

## Quality gates

Run `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and
the scripts `check_docs.py`, `check_boundaries.py` and `check_secrets.py` under
`scripts/`. Run Django system checks, `makemigrations --check --dry-run` and
pytest against PostgreSQL. Use the test settings and local environment file.
CI runs the same checks and audits the exported runtime lock.

Ruff enforces class, function and argument naming. Strict typing starts with
the subtype contract and quality scripts. The secret scan checks tracked and
non-ignored new files and reports finding locations only. CI scans the
checked-out commit.

Use property-based tests for state invariants, concurrency tests for contested
writes, fuzzing for untrusted parsers, and fault injection for partial external
failures. Use targeted mutation checks to challenge critical assertions when
the risk warrants it. Track evidence and gaps in the
[traceability matrix](traceability.md) and [progress](progress.md).

The LOK-062 tests cover health failure, aggregate alert routing to a
local file, request-event redaction and signing-key rollover with
disposable secrets. Complete a hosted acknowledgement and rotation drill
before operational release.

LOK-063 checks the local Edge route matrix with axe-core and keyboard
navigation. The browser suite also tests core workflows without JavaScript.
Manual NVDA and staging coverage remain separate acceptance evidence.

LOK-065 measured a local fixture with 1,000 catalogue rows and 40 tagged
items. Indexed search was 320.63 ms on the first request and 185.69 ms
warm p95 across 25 requests. Discover was 221.43 ms initially and 66.85 ms
warm p95. A manual worker claim lagged 16.32 ms. One Edge search navigation
reported LCP 492 ms and zero layout shift. Its interaction observer recorded
no qualifying event, so INP remains unmeasured. Initial queries are the
first calls in the fixture, without a forced server or database restart.
These figures establish a local baseline. Staging cold starts, concurrent
load, INP and scheduler cadence remain open.

## Production regression evidence

The combined local run passed 147 tests, with one pgvector-only skip. It
enabled browser, axe, backup, performance and live read-only provider
checks. An isolated pgvector rerun passed three focused tests. Runtime
deployment and legal evidence remain separate from the local results.

| Requirement in §32 | Local evidence | Release evidence still required |
|---|---|---|
| Independent registration and recovery | LOK-010, LOK-064, LOK-066 | Real sender, verification and recovery delivery. |
| Website management and 20 personal pages | LOK-011, LOK-019–038, LOK-063 | Deployed-state and manual accessibility checks. |
| Provider metadata and images, manual entry and provider failures | LOK-014–018 and domain coverage | Live provider availability, quota and rights checks on the release account. |
| Single-user cross-domain recommendations and accurate explanations | LOK-017, LOK-045, LOK-048, LOK-066 | Private beta relevance feedback with representative data. |
| Visibility, search privacy and social safety | LOK-011, LOK-040, LOK-049–054, LOK-064 | Hosted access and revocation checks. |
| Secure media uploads | LOK-018, LOK-033, LOK-064 | Persistent private storage on the release environment. |
| Import and export | LOK-055, LOK-056 | Real, sanitized Goodreads and Letterboxd export fixtures. |
| Account deletion | LOK-057 and LOK-061 | Erasure replay from an independently retained staging snapshot. |
| Accessibility requirements and critical security | LOK-063, LOK-064 | Manual NVDA, hosted security and deployed accessibility review. |
| Recoverable backups, deployment and rollback | LOK-060 and LOK-061 | Hosted migration, rollback, backup cadence and recovery drill. |
| Operational monitoring | LOK-062 | Hosted alerts, named responder acknowledgement and rotation rehearsal. |
| Licensing, legal approval and documented limitations | LOK-004, LOK-059 and the [operations decision](operations.md#production-decision) | Named reviews and approved rights and support contacts. |
| Optional conversation disabled | LOK-058 and LOK-066 | The feature remains unavailable unless its separate gates pass. |
