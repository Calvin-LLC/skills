# Settling a boundary

Each Rank B item gets a decision, a document line, and two configs. The boundary config states the settled behavior and passes. The strict config keeps the stronger promise and stays as an expected-counterexample pin. Nobody edits the strict spec to make it pass.

Name the receipt semantics in the document: what a success report means when the boundary is active. Three boundary shapes recur:

- Expired but live owner. An expired lease whose owner is still alive blocks takeover, or takeover shares a grant path. Pick one. If it blocks, surface owner-alive as an operator-visible fatal, not a silent wait.
- Prospective-only registration. Registration is allowed before a lease exists, and the lease fences later steps only. State that plainly, or require the lease first.
- Diagnostic bypass. A debug flag skips a stage and still reports success. The receipt must say which stage was skipped, and the boundary invariant must encode exactly that.

A leak that cannot be closed gets the same treatment with one addition. Bound the window in the model, make the leaked state evictable at the next safe point, and count every occurrence in telemetry the operator already reads. "Fix the leak, or prove the accepted boundary and count it" is the whole rule. An uncounted boundary is an open defect.
