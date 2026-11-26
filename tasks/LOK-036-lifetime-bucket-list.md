# LOK-036 Lifetime bucket list

**Status** Complete locally. See [progress](../docs/progress.md) for verification.

## Problem being solved

Deliver and verify lifetime bucket list for [brief sections 5.18](../docs/requirements.md).

## Purpose

All target kinds work without deadlines, score or completion percent.

## Dependencies

[LOK-019](LOK-019-home-and-profile-settings.md), [LOK-034](LOK-034-cross-domain-collections.md)

## Prerequisites

Read the approved [architecture](../docs/architecture.md) and [requirements](../docs/requirements.md). Inspect the existing entry points and verify completed dependency evidence. Confirm the required local or staging services are reachable.

## Scope

Build ordered custom or catalogue aspirations and optional fulfilled state.

## Explicitly excluded scope

Adjacent capabilities assigned to other tasks, unrelated refactors and new services outside approved architecture.

## Relevant architecture decisions

See [decision register](../docs/decisions/README.md) for ADR-001 through ADR-004 on module boundaries, data, authorization and background work.

## Files to create or modify

apps/collections/, templates/profiles/bucket.html. Add task-specific verification in the closest appropriate suite when code is in scope.

## Database changes

Add or revise BucketListItem using the [schema contract](../docs/database.md). Verify constraints against PostgreSQL.

Each aspiration has either a custom title or a public catalogue target.
Positions order the list with a stable secondary sort. Fulfilment is
optional and stores no dates or progress metrics.

## Implementation instructions

1. Verify the named dependencies and identify the affected model, service, route or operator workflow.
2. Build ordered custom or catalogue aspirations and optional fulfilled state.
3. Verify the workflow through its normal entry point and record the evidence.

## Security considerations

Validate inputs, scope mutations to authorized actors, and redact secrets and personal content from diagnostic output.

## Privacy considerations

Apply profile, page, container and item policy to any personal data handled by this task. Exercise owner and unrelated-member cases.

## Accessibility considerations

Keep affected controls operable by keyboard with readable labels and error states; expose job or operator status as text. Evaluate affected UI at narrow widths and without JavaScript for core workflows.

## Failure handling

Handle the first unavailable dependency with a clear safe error or fallback. Keep writes atomic or retryable and verify that retries preserve user data.

## Required tests

Verify the lifetime bucket list workflow, its applicable unauthorized or invalid path, and any stated fallback. Test constraints, migration and applicable transaction or retry behavior.

## Acceptance criteria

- All target kinds work without deadlines, score or completion percent.
- Verification evidence is recorded against this task.

## Verification commands

Run `uv run ruff check .` and `uv run pytest -k lok_036` after naming the task's verification tests with that selector. Confirm tests are collected and run relevant integration or operational drills described above.

## Documentation updates

Update [requirements](../docs/requirements.md) with task decisions, verified behavior or measured limitations.

## Definition of done

Acceptance checks pass, actual evidence is recorded, and status is updated. Stop before the next unapproved task.

## Rollback considerations

Keep reads compatible during migration. Use the recovery runbook for irreversible data changes and verify linked references.
