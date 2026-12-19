### Autopilot-stack

**Only when the user asked to deliver a PR stack.** Ordinary work is ordered commits on `main`. Do not invent a stack.

**You own the stack, never the landing. Build and verify the queue with full autonomy, then hand the operator one verified chain they review and land themselves.** For "autopilot-stack", "stack them, don't ship", "build the stack, I'll land it".

Run `playbooks/autopilot-full.md` with two overrides (use `gh` by default; never require Graphite (`gt`)):

1. **In place of step 5, stop at verified.** No owner merges, arms auto-merge, or closes a PR. Stop once each PR is verified and green at its current head, carrying its verifier verdict in the PR body or a comment, and hand the chain to the operator. After handoff, nobody pushes without the operator's go. Name this file in every audit tick so the no-merge rule survives across ticks.
2. **Stack a PR only when it builds on another PR.** This is the one exception to `autopilot-full.md` step 3. Base each dependent PR on its parent PR's branch (`gh pr edit <pr> --base <parent-branch>`) instead of trunk; independent PRs still branch off trunk. The stack root rebases onto trunk and each child rebases onto its parent PR's branch, with the root owning stack topology (single writer on topology, parallel writers on disjoint slices; owners push only their own branch with `--force-with-lease` after checking the remote head). When a lower PR moves to a new head, restack the PRs above it and check `git patch-id` (and build equivalence per `playbooks/shipping.md` step 3): a PR whose patch is unchanged keeps its verdict, while anything that drifted re-verifies under `autopilot-full.md` step 4 before delivery. If the user already manages the stack with Graphite (`gt`), the root may use `gt track` / `gt restack` / `gt submit --no-interactive` for topology updates.

**Choosing between the autopilots.** Use `playbooks/autopilot-full.md` when PRs are independent and landing authority is granted. Use `playbooks/autopilot-stack.md` when the operator wants review before landing, the work is sequenced or coupled, or merge authority is withheld.

**Reply:** links to the stack root and tip, a one-line verdict summary and head SHA per link, and anything parked or excluded with the reason.
