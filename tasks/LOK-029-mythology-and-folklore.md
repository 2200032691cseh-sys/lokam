# LOK-029 Mythology and folklore

**Status** Complete locally. See [progress](../docs/progress.md) for verification.

## Problem being solved

Deliver and verify mythology and folklore for [brief sections 5.11](../docs/requirements.md).

## Purpose

Folklore, religion and documented history are clearly differentiated.

## Dependencies

[LOK-024](LOK-024-history.md), [LOK-025](LOK-025-culture-and-heritage.md)

## Prerequisites

Read the approved [architecture](../docs/architecture.md) and [requirements](../docs/requirements.md). Inspect the existing entry points and verify completed dependency evidence. Confirm the required local or staging services are reachable.

## Scope

Type myths, legends, traditions, creatures and figures; connect places and media with qualified labels.

## Explicitly excluded scope

Adjacent capabilities assigned to other tasks, unrelated refactors and new services outside approved architecture.

## Relevant architecture decisions

See [decision register](../docs/decisions/README.md) for ADR-001 through ADR-004 on module boundaries, data, authorization and background work.

## Files to create or modify

The catalogue stores tradition detail and relationship predicates. The
library and profile reuse their scoped editor and filters. Shared tradition
details use `templates/catalogue/mythology_details.html`.

## Database changes

Add or revise MythologicalEntity using the [schema contract](../docs/database.md). Verify constraints against PostgreSQL.

## Implementation instructions

1. Verify the named dependencies and identify the affected model, service, route or operator workflow.
2. Type myths, legends, traditions, creatures and figures; connect places and media with qualified labels.
3. Verify the workflow through its normal entry point and record the evidence.

Operators use `curate_mythology` with a stable UUID and a citation. Optional
place, history, culture and work references stage evidence for the existing
review command. Historical links are labelled as context.

## Security considerations

Validate inputs, scope mutations to authorized actors, and redact secrets and personal content from diagnostic output.

## Privacy considerations

Apply profile, page, container and item policy to any personal data handled by this task. Exercise owner and unrelated-member cases.

## Accessibility considerations

Keep affected controls operable by keyboard with readable labels and error states; expose job or operator status as text. Evaluate affected UI at narrow widths and without JavaScript for core workflows.

## Failure handling

Handle the first unavailable dependency with a clear safe error or fallback. Keep writes atomic or retryable and verify that retries preserve user data.

## Required tests

Verify the mythology and folklore workflow, its applicable unauthorized or invalid path, and any stated fallback. Test constraints, migration and applicable transaction or retry behavior.

## Acceptance criteria

- Folklore, religion and documented history are clearly differentiated.
- Verification evidence is recorded against this task.

## Verification commands

Run `uv run ruff check .` and `uv run pytest -k lok_029` after naming the task's verification tests with that selector. Confirm tests are collected and run relevant integration or operational drills described above.

## Documentation updates

Update [requirements](../docs/requirements.md) with task decisions, verified behavior or measured limitations.

## Definition of done

Acceptance checks pass, actual evidence is recorded, and status is updated. Stop before the next unapproved task.

## Rollback considerations

Keep reads compatible during migration. Use the recovery runbook for irreversible data changes and verify linked references.
