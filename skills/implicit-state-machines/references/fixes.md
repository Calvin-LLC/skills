# Fixing a proven defect

One Rank A item, one outcome.

1. Reproduce it in the real code first. Write a test that drives the counterexample's schedule, with barriers, a controllable clock, or fault hooks, and watch it fail. Assert the good outcome too, so a fix that blocks all work cannot pass.
2. Fix the code and the model in the same change. The invariant stays. The model now passes for the reason the code is right, and the test passes.
3. Keep the pre-fix failing trace in the spec header as a regression pin, with its depth and code citations. Keep the broken-variant config. Both prove the check can still catch the bug.
4. Fix at the owning transition, not at one call site. When the same raw pattern appears elsewhere, add the shared helper or the check that rejects the raw pattern, so the next copy fails loudly.
5. Change no invariant, property, fairness term, or constant. When the fix seems to need that, stop and return the question to the lead.
6. Commit per outcome with a one-line message that names the area and the result.

The lead reviews the diff and reruns the checker, the build, and the tests itself. A subagent's green is a claim until the lead sees it.

## Standing fix patterns

These recur across codebases. Check each one against the trace in front of you. They are designs to consider, not rules to apply blind.

- Consistent publication. A reader must never accept a mix of old and new state. Name the mechanism that guarantees it, and model the reader's rule as well as the writer's. With a sequence counter, one writer at a time bumps it to odd, writes, then bumps it to even, and a reader retries unless it read the same even value before and after. A bump before the write alone protects nobody. A counter does not protect a pointer the writer can free.
- Fencing at the resource. A lease does not stop an old owner that was paused and woke up late. Each grant carries a number that only grows, and the resource itself rejects a write that carries an older number. A check at admission that is not repeated at the write is not a fence.
- Full detach on stale and exit paths. Clearing an "installed" flag while the registration, handle, or generation stays published leaves a stale live object. Zero the handle, remove the registration, and clear the generation, or refuse the transition. Detaching is not draining: show separately that work already in flight cannot touch what was reclaimed.
- No fake success. Pending is its own status, on the wire and in the API. A bare ok must never cover unfinished work. A reset or forget runs only on proven completion, never on partial residue. Assert what the caller may conclude from each reply, the timeout included.
- Drain or refuse on retarget. Never overwrite an owner, target, or session while dependents from the old one are still live. Drain them first, refuse until they are gone, or fence them at the resource.
- Idempotent retry. A retried request carries a key, and the effect and the record of that key commit together. Model the effect landing, the reply being lost, the caller retrying, and the late reply from the first attempt arriving after.
- Effect and announcement together. A state change and the message that announces it commit in one transaction, or a crash between them leaves one without the other. Write the message to a table in the same transaction and send it from there.
- Clamp untrusted counts. A callback, peer, or device that reports how much it consumed gets clamped to what was sent or allocated before the number is used as a size or an index. An impossible count is also a protocol error: fail the operation or mark its outcome unknown. A clamped count never stands as success. Model the lie even when the current peer never tells it.
- Symmetric failure paths. Every branch that acquired something frees it and restores what it replaced: allocations, mounts, original files, suspend counts, and reference counts. Verify before overwrite. Restore on copy failure. A scope-bound owner covers an early return. It does not cover a crash, so for work that outlives the process, model who records ownership and who recovers it.
- Fail closed to baseline. A failed install or transaction frees every resource it took and returns the books to the starting numbers. A baseline check the operator can run is part of the fix. When an effect outside the system cannot be undone, model committed, compensated, and unresolved as separate states. A compensating action does not erase the original.
