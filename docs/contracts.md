# Component contracts

| Boundary | Current contract |
|---|---|
| Provider adapters to catalogue | A bounded Candidate carries provider, namespace, exact ID, kind, title and optional metadata. Persistence binds IDs transactionally and records revision and display rights. Incompatible kinds fail validation. |
| Acquisition to personal library | External confirmation is signed, account-scoped and valid for 10 minutes. A successful save reuses the owner/item pair. Manual fallback creates an owner-scoped item. |
| Catalogue graph to discovery | Consumers use reviewed edges with visible evidence. Source withdrawal removes eligibility on the next read. The importer resolves existing exact IDs and stages unreviewed evidence. |
| Profile to library | Page keys select eligible kinds. Profile, page and item scopes apply before pagination. Preview substitutes anonymous access. |
| History to catalogue | HistoricalEntity is a one-to-one detail with optional signed year bounds. Manual entry validates subtype and chronology. Legacy records retain their existing title and year. |
| Worker to handler | The worker passes an object ID, handler kind and current lease token. Completion requires that token. External delivery can repeat after a failure between delivery and acknowledgement. |
| Report intake to moderation | Report intake stores a currently accessible profile or collection target. Staff MFA precedes triage or review. Assignment controls evidence access. A removal changes public visibility through moderation state while preserving member settings and the right to appeal. |

See [invariants](invariants.md) for enforcement and [progress](progress.md) for open gaps.
