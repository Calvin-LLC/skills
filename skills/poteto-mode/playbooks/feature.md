### Feature

**You own the design. Plan, review, verify.** Delegate implementation; stay in the lead.

1. `how` over the affected subsystem.
2. `architect` for parallel design exploration. Skipping stays as `architect skipped: <reason>`; do not fold the design decision silently into implementation.
3. Write the throughput checkpoint as four todo items. A dimension that genuinely does not apply (single file, no fan-out) keeps its item with `n/a: <reason>` rather than being dropped:
   - **Blocking first steps.** Gates run before fan-out.
   - **Independent workstreams.** Disjoint files, services, or layers parallelize. Shared writes serialize.
   - **Shared mutable state.** Default to splitting the target so no two writers touch one artifact. Serialize only for real invariants.
   - **Smallest safe decomposition.** If one worker is best, name why.
4. Delegate code-writing to a subagent with a specific scope (file paths, named data shape and its organizing structure, and success criteria; choose the structure before the delegate writes logic: a state machine over scattered booleans, a table/registry over branching, a typed model over repeated shape assumptions); review its diff yourself. When the implementation admits multiple valid shapes (error handling, abstraction layer, test structure), fan out parallel design runners instead so the runners surface the alternatives and a read-only judge on a different model family guards the pick. Mandatory: no skip-with-reason escape, and laziness does not override it (the gain is review separation, not lines saved). You can spawn a subagent even though you are one; "the app is small" and "a subagent cannot spawn one" are both wrong. A subagent forbidden to spawn satisfies this by owning the diff directly with the same review separation; no "standing by" reply that waits on a nested agent. Comments per **Comments**. Surgical edits, re-ground against the source for upstream-derived files. Port shared-primitive improvements to all consumers and verify each. Do not commit until the unit is one coherent feature and proven locally.
5. Verify on the matching surface. "Inconclusive" or wrong-surface is not a pass; flag it.
6. One commit per major feature on `main`; follow-ups are later commits, not a PR stack.
   Build, verify, and commit each feature before the next.
7. If the design is contested, `grill-me` review before shipping.
8. Run **Committing on main**.

Code-coupled work (one feature, one migration) goes to a single owner with the checkpoint inline; that owner fans out internally after the blocking phase. Parent-level fan-out is for slices that produce independent artifacts (audits, cross-subsystem investigations, competing experiments). Rewrite the checkpoint at phase boundaries; spawn a fresh owner rather than chaining interrupts.

When the user says "use sub agents then review", design work that crosses a boundary goes to two runners with opposite structural lenses (for example derive-at-read versus react-at-write), and the winning design is written into `docs/plans/` as a contract the build workers are given by path.

**Reply:** what you built, what you chose and why, open decisions. Tables for design alternatives.
