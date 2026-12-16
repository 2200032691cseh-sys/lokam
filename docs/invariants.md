# Implementation invariants

| Invariant | Enforcement and evidence |
|---|---|
| Personal records stay out of the public catalogue. | Owner/public database check and LOK-012/015 tests. |
| Public reads compose profile, page and saved-item visibility. Notes remain owner-only. | Shared policy, scoped edit queries and LOK-011/015/019/024 tests. |
| An exact external ID binds to one canonical record. | Namespace/value uniqueness, normalization and LOK-013 tests. |
| Public relationships require public canonical endpoints, visible evidence and explicit review. | Shared graph queryset and LOK-016/017/024 tests. |
| Job completion requires the current lease. | Conditional update and LOK-009 PostgreSQL race tests. Handler-side risks are tracked in [progress](progress.md). |
| Provider egress uses the approved gateway. Core has no business-app imports. | Static import check and LOK-014 provider contract tests. Dynamic calls and other network libraries require review. |
| Historical date ranges are chronological when both bounds exist. | History form, database constraint and LOK-024 tests. |
| Personal heritage records require an owner and cannot enter the public catalogue. | PostgreSQL ownership and publication checks, scoped library reads and LOK-025 tests. |
| A destination stores both coordinates within Earth bounds or neither. Personal travel maps use only coordinates from the authorized page and make no third-party tile requests. | PostgreSQL constraint, scoped profile query, explicit public-only tile control and LOK-026 tests. |
| Moderation evidence is available only to the assigned reviewer after staff MFA. | Separate triage and review permissions, assignment checks and LOK-053 integration and browser coverage. |

See the [schema review](database.md#schema-review-invariants) for concurrency rules governing later features.
