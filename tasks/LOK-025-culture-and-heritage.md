# LOK-025 Culture and heritage

**Status** Complete locally. See [progress](../docs/progress.md) for verification.

## Problem being solved

Deliver and verify culture and heritage for [brief sections 5.7](../docs/requirements.md).

## Purpose

Cultural subjects link across cuisines, languages, history and media without rankings.

## Dependencies

[LOK-024](LOK-024-history.md)

## Prerequisites

Read the approved [architecture](../docs/architecture.md) and [requirements](../docs/requirements.md). Inspect the existing entry points and verify completed dependency evidence. Confirm the required local or staging services are reachable.

## Scope

Model traditions, communities, festivals, crafts, expressions and personal heritage.

## Explicitly excluded scope

Adjacent capabilities assigned to other tasks, unrelated refactors and new services outside approved architecture.

## Relevant architecture decisions

See [decision register](../docs/decisions/README.md) for ADR-001 through ADR-004 on module boundaries, data, authorization and background work.

## Files to create or modify

The catalogue stores cultural detail and reviewed graph links. The library and
profile page reuse shared entry, filter and visibility paths. Cultural detail
uses `templates/catalogue/culture_details.html`.

## Database changes

Add or revise Culture using the [schema contract](../docs/database.md). Verify constraints against PostgreSQL.

The migration adds the optional local name and enforces ownership for personal
heritage subtypes. Existing unclassified culture records remain readable.

## Implementation instructions

1. Verify the named dependencies and identify the affected model, service, route or operator workflow.
2. Model traditions, communities, festivals, crafts, expressions and personal heritage.
3. Verify the workflow through its normal entry point and record the evidence.

Use `curate_culture` with a stable catalogue UUID and citation to create shared
cultural subjects. Use `record_culture_link` to stage an association to an
existing public item, then `verify_catalogue_edge --reviewed` after inspecting
the citation and endpoints. The database stores references only. These commands
do not fetch or reproduce cited content.

## Security considerations

Validate inputs, scope mutations to authorized actors, and redact secrets and personal content from diagnostic output.

## Privacy considerations

Apply profile, page, container and item policy to any personal data handled by this task. Exercise owner and unrelated-member cases.

## Accessibility considerations

Keep affected controls operable by keyboard with readable labels and error states; expose job or operator status as text. Evaluate affected UI at narrow widths and without JavaScript for core workflows.

## Failure handling

Handle the first unavailable dependency with a clear safe error or fallback. Keep writes atomic or retryable and verify that retries preserve user data.

## Required tests

Verify the culture and heritage workflow, its applicable unauthorized or invalid path, and any stated fallback. Test constraints, migration and applicable transaction or retry behavior.

## Acceptance criteria

- Cultural subjects link across cuisines, languages, history and media without rankings.
- Verification evidence is recorded against this task.

## Verification commands

Run `uv run ruff check .` and `uv run pytest -k lok_025` after naming the task's verification tests with that selector. Confirm tests are collected and run relevant integration or operational drills described above.

## Documentation updates

Update [requirements](../docs/requirements.md) with task decisions, verified behavior or measured limitations.

## Definition of done

Acceptance checks pass, actual evidence is recorded, and status is updated. Stop before the next unapproved task.

## Rollback considerations

Keep reads compatible during migration. Use the recovery runbook for irreversible data changes and verify linked references.
