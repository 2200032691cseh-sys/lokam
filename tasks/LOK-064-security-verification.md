# LOK-064 Security verification

**Status** Local security tests and hosted password gate, headers and login CSRF checks passed. [Hosted cross-account checks](../docs/progress.md#lok-064-hosted-cross-account-access-checks) verified import previews and media listings. Hosted media processing, broader visibility checks and staff MFA remain open.

## Problem being solved

Deliver and verify security verification for [brief sections 18–21, 24](../docs/requirements.md).

## Purpose

No critical access leak; optional inference tested before enablement.

## Dependencies

[LOK-052](LOK-052-blocking-and-reporting.md), [LOK-054](LOK-054-essential-notifications.md), [LOK-057](LOK-057-account-erasure.md), [LOK-060](LOK-060-staging-infrastructure.md)

## Prerequisites

Read the approved [architecture](../docs/architecture.md) and [testing](../docs/testing.md). Inspect the existing entry points and verify completed dependency evidence. Confirm the required local or staging services are reachable.

## Scope

Exercise auth, cross-user policies, imports, media and admin permissions on staging.

## Explicitly excluded scope

Adjacent capabilities assigned to other tasks, unrelated refactors and new services outside approved architecture.

## Relevant architecture decisions

See [decision register](../docs/decisions/README.md) for ADR-006 and launch evidence.

## Files to create or modify

tests/security/, docs/security.md. Add task-specific verification in the closest appropriate suite when code is in scope.

## Database changes

No additional tables planned. Review existing constraints and indexes.

## Implementation instructions

1. Verify the named dependencies and identify the affected model, service, route or operator workflow.
2. Exercise auth, cross-user policies, imports, media and admin permissions on staging.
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

Verify the security verification workflow, its applicable unauthorized or invalid path, and any stated fallback.

## Acceptance criteria

- No critical access leak; optional inference tested before enablement.
- Verification evidence is recorded against this task.

## Verification commands

Run `uv run ruff check .` and `uv run pytest -k lok_064` after naming the task's verification tests with that selector. Confirm tests are collected and run relevant integration or operational drills described above.

## Documentation updates

Update [testing](../docs/testing.md) with task decisions, verified behavior or measured limitations.

## Definition of done

Acceptance checks pass, actual evidence is recorded, and status is updated. Stop before the next unapproved task.

## Rollback considerations

Revert the scoped change or restore prior configuration. Verify the affected entry point after rollback.
