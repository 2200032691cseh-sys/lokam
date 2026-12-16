# LOK-027 Food and cuisine

**Status** Complete locally. See [progress](../docs/progress.md) for verification.

## Problem being solved

Deliver and verify food and cuisine for [brief sections 5.9](../docs/requirements.md).

## Purpose

Cuisine links to culture and destinations without nutrition tracking.

## Dependencies

[LOK-025](LOK-025-culture-and-heritage.md), [LOK-026](LOK-026-travel-and-map.md)

## Prerequisites

Read the approved [architecture](../docs/architecture.md) and [requirements](../docs/requirements.md). Inspect the existing entry points and verify completed dependency evidence. Confirm the required local or staging services are reachable.

## Scope

Model dishes, ingredients, textures, flavours, recipes, restaurants and personal experiences.

## Explicitly excluded scope

Adjacent capabilities assigned to other tasks, unrelated refactors and new services outside approved architecture.

## Relevant architecture decisions

See [decision register](../docs/decisions/README.md) for ADR-001 through ADR-004 on module boundaries, data, authorization and background work.

## Files to create or modify

The catalogue stores public dish and cuisine detail. The library and profile
reuse their scoped editor and list. Public food descriptions render through
`templates/catalogue/food_details.html`.

## Database changes

Add or revise Dish and Cuisine using the [schema contract](../docs/database.md). Verify constraints against PostgreSQL.

Food annotations are tied one-to-one to the personal save. Links and notes
remain under owner-only editing.

## Implementation instructions

1. Verify the named dependencies and identify the affected model, service, route or operator workflow.
2. Model dishes, ingredients, textures, flavours, recipes, restaurants and personal experiences.
3. Verify the workflow through its normal entry point and record the evidence.

Operators use `curate_food` with a stable catalogue UUID and citation to add
shared food details. The optional cuisine, culture and region references
stage graph links. Final publication uses the existing evidence review
command. Saved recipe links are private and only navigate on user action.

## Security considerations

Validate inputs, scope mutations to authorized actors, and redact secrets and personal content from diagnostic output.

## Privacy considerations

Apply profile, page, container and item policy to any personal data handled by this task. Exercise owner and unrelated-member cases.

## Accessibility considerations

Keep affected controls operable by keyboard with readable labels and error states; expose job or operator status as text. Evaluate affected UI at narrow widths and without JavaScript for core workflows.

## Failure handling

Handle the first unavailable dependency with a clear safe error or fallback. Keep writes atomic or retryable and verify that retries preserve user data.

## Required tests

Verify the food and cuisine workflow, its applicable unauthorized or invalid path, and any stated fallback. Test constraints, migration and applicable transaction or retry behavior.

## Acceptance criteria

- Cuisine links to culture and destinations without nutrition tracking.
- Verification evidence is recorded against this task.

## Verification commands

Run `uv run ruff check .` and `uv run pytest -k lok_027` after naming the task's verification tests with that selector. Confirm tests are collected and run relevant integration or operational drills described above.

## Documentation updates

Update [requirements](../docs/requirements.md) with task decisions, verified behavior or measured limitations.

## Definition of done

Acceptance checks pass, actual evidence is recorded, and status is updated. Stop before the next unapproved task.

## Rollback considerations

Keep reads compatible during migration. Use the recovery runbook for irreversible data changes and verify linked references.
