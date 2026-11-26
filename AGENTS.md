# Lokam local working instructions

## Implementation workflow

Resume from [verified progress](docs/progress.md), [contracts](docs/contracts.md)
and the [task index](tasks/README.md). Inspect the branch and preserve existing
worktree changes. Link requirements to verification before implementation.

Before modifying code:

1. Read relevant project documentation.
2. Inspect existing repository state.
3. Identify the approved task.
4. Verify dependencies.
5. Identify affected files.
6. Explain significant architectural decisions.
7. Identify risks and assumptions.

During implementation:

- Follow the approved scope.
- Preserve existing functionality.
- Avoid unrelated refactoring.
- Avoid unnecessary dependencies.
- Use readable, maintainable code.
- Do not hardcode secrets.
- Do not invent API responses.
- Do not fabricate completed integrations.
- Do not bypass security checks.
- Do not silently weaken tests.
- Do not suppress errors to make tests pass.
- Do not use placeholder implementations while claiming completion.
- Do not commit generated secrets or personal data.

After implementation:

1. Run relevant tests.
2. Run regression checks.
3. Run formatting and linting.
4. Review security implications.
5. Update documentation.
6. Report changed files.
7. Report actual verification results.
8. Disclose incomplete work and limitations.
9. Update task status.
10. Continue through approved work. Stop at the next unapproved task.

Review the diff against [invariants](docs/invariants.md) and run the
[quality gates](docs/testing.md). Record commands and actual outcomes as work
progresses. Pause on mandatory verification failures until resolved. Report
unverified behaviour, remaining edits and the next dependency in progress.
Obtain approval before creating each verification-backed Git commit and before
changing approved architecture.

Do not claim that production deployment, external integrations or performance targets have been verified unless they were actually tested.
