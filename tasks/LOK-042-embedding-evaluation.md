# LOK-042 Embedding evaluation

**Status** Complete locally. The candidate missed the recorded quality gate and remains disabled.

## Problem being solved

Deliver and verify embedding evaluation for [brief sections 8.5, 13](../docs/requirements.md).

## Purpose

Record candidate model decision, thresholds and repeatable measurements.

## Dependencies

[LOK-041](LOK-041-full-candidate-sources.md)

## Prerequisites

Read the approved [architecture](../docs/architecture.md) and [recommendation-engine](../docs/recommendation-engine.md). Inspect the existing entry points and verify completed dependency evidence. Confirm the required local or staging services are reachable.

## Scope

Benchmark multilingual CPU model licence, quality, memory and latency against baseline.

## Explicitly excluded scope

Adjacent capabilities assigned to other tasks, unrelated refactors and new services outside approved architecture.

## Relevant architecture decisions

See [decision register](../docs/decisions/README.md) for ADR-002 and ADR-005 on catalogue and ranking.

## Files to create or modify

docs/recommendation-engine.md, tests/recommendations/. Add task-specific verification in the closest appropriate suite when code is in scope.

## Database changes

No additional tables planned. Review existing constraints and indexes.

## Implementation instructions

1. Verify the named dependencies and identify the affected model, service, route or operator workflow.
2. Benchmark multilingual CPU model licence, quality, memory and latency against baseline.
3. Verify the workflow through its normal entry point and record the evidence.

The pinned CPU evaluation and acceptance limits are recorded in the
[recommendation engine](../docs/recommendation-engine.md#cpu-embedding-evaluation).
The experiment measured no overall recall improvement and a Telugu regression.
The lexical and reviewed-graph baseline remains active.

## Security considerations

Validate inputs, scope mutations to authorized actors, and redact secrets and personal content from diagnostic output.

## Privacy considerations

Apply profile, page, container and item policy to any personal data handled by this task. Exercise owner and unrelated-member cases.

## Accessibility considerations

Keep affected controls operable by keyboard with readable labels and error states; expose job or operator status as text. Evaluate affected UI at narrow widths and without JavaScript for core workflows.

## Failure handling

Handle the first unavailable dependency with a clear safe error or fallback. Keep writes atomic or retryable and verify that retries preserve user data.

## Required tests

Verify the embedding evaluation workflow, its applicable unauthorized or invalid path, and any stated fallback.

## Acceptance criteria

- Record candidate model decision, thresholds and repeatable measurements.
- Verification evidence is recorded against this task.

## Verification commands

Run `uv run ruff check .` and `uv run pytest -k lok_042` after naming the task's verification tests with that selector. Confirm tests are collected and run relevant integration or operational drills described above.

## Documentation updates

Update [recommendation-engine](../docs/recommendation-engine.md) with task decisions, verified behavior or measured limitations.

## Definition of done

Acceptance checks pass, actual evidence is recorded, and status is updated. Stop before the next unapproved task.

## Rollback considerations

Revert the scoped change or restore prior configuration. Verify the affected entry point after rollback.
