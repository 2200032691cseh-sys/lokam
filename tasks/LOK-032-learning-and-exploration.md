# LOK-032 Learning and exploration

**Status** Complete locally. See [progress](../docs/progress.md) for verification.

## Problem being solved

Deliver and verify learning and exploration for [brief sections 5.14, 8.1](../docs/requirements.md).

## Purpose

Podcast, lecture and educational video all live under Learning.

## Dependencies

[LOK-028](LOK-028-languages.md), [LOK-030](LOK-030-philosophy-and-psychology.md)

## Prerequisites

Read the approved [architecture](../docs/architecture.md) and [requirements](../docs/requirements.md). Inspect the existing entry points and verify completed dependency evidence. Confirm the required local or staging services are reachable.

## Scope

Add resource subtypes, saved notes and legitimate provider/feed links.

## Explicitly excluded scope

Adjacent capabilities assigned to other tasks, unrelated refactors and new services outside approved architecture.

## Relevant architecture decisions

See [decision register](../docs/decisions/README.md) for ADR-001 through ADR-004 on module boundaries, data, authorization and background work.

## Files to create or modify

Catalogue resources and reviewed relationships, the owner-scoped library
editor, shared learning links and profile filters, and PostgreSQL and browser
verification.

## Database changes

Add or revise LearningResource using the [schema contract](../docs/database.md). Verify constraints against PostgreSQL.

## Implementation instructions

1. Verify the named dependencies and identify the affected model, service, route or operator workflow.
2. Add resource subtypes, saved notes and legitimate provider/feed links.
3. Verify the workflow through its normal entry point and record the evidence.

Use `curate_learning` with a citation, optional resource and feed URLs, and
optional related public IDs. The command stages graph links for review. Feed
URLs are browsable references. Catalogue ingestion and provider recommendations
remain in the later candidate-source tasks.

## Security considerations

Validate inputs, scope mutations to authorized actors, and redact secrets and personal content from diagnostic output.

## Privacy considerations

Apply profile, page, container and item policy to any personal data handled by this task. Exercise owner and unrelated-member cases.

## Accessibility considerations

Keep affected controls operable by keyboard with readable labels and error states; expose job or operator status as text. Evaluate affected UI at narrow widths and without JavaScript for core workflows.

## Failure handling

Handle the first unavailable dependency with a clear safe error or fallback. Keep writes atomic or retryable and verify that retries preserve user data.

## Required tests

Verify the learning and exploration workflow, its applicable unauthorized or invalid path, and any stated fallback. Test constraints, migration and applicable transaction or retry behavior.

## Acceptance criteria

- Podcast, lecture and educational video all live under Learning.
- Verification evidence is recorded against this task.

## Verification commands

Run `uv run ruff check .` and `uv run pytest -k lok_032` after naming the task's verification tests with that selector. Confirm tests are collected and run relevant integration or operational drills described above.

## Documentation updates

Update [requirements](../docs/requirements.md) with task decisions, verified behavior or measured limitations.

## Definition of done

Acceptance checks pass, actual evidence is recorded, and status is updated. Stop before the next unapproved task.

## Rollback considerations

Keep reads compatible during migration. Use the recovery runbook for irreversible data changes and verify linked references.
