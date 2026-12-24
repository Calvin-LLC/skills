---
name: swarm
description: "Manual only. Coordinate parallel workers on a shared board or fan out isolated slices and races. Use for /swarm, 'swarm this', parallel coverage, model races, or multi-worker implementation."
disable-model-invocation: true
---

# Swarm

Coordinate parallel workers cleanly in one of two shapes: independent fan-out/races or a dependency-driven collaborative swarm on a shared board.

## Choose the shape up front

Before spawning any worker, state a countable done predicate, the concrete output or artifact, and one mode:

- **Mode A: Fan-out / Race.** Independent parallel slices, coverage gauntlets, audits, or racing N workers on identical briefs. Declare the selection rule up front (`first pass`, `rank all`, or `best-of`). When verifying or benchmarking commits, pin the exact SHAs and measurement method (sample count, what one sample is, and order) in every brief.
- **Mode B: Collaborative / Frontier Swarm.** Multi-part implementation with dependencies, shared interfaces, or peer handoffs coordinated on `swarm_board` with `write agent://<name>` wakeups.

**Non-OMP fallback.** When `swarm_board` is absent (such as in Antigravity with its native swarm tool, or OMP without the `swarm` extension), map board calls to that harness's native board. Without a native board, coordinate with `task` and `wait` and track the roster, contracts, and parked questions in `todo` and your digest.

## Isolation, models, and briefs

- **Workspace isolation.** Editing workers running in parallel use `isolated: true` when `task.isolation.enabled` is on so authors never collide on one checkout (at defaults, assign disjoint owned files or run sequential write waves). Readers, researchers, and verifiers use the shared checkout (`workspace: "shared"`). Keep one writer per file.
- **Model selection.** Default `task` workers inherit the active session model. Use per-call `model` when `task.perCallModel` is on (at defaults, use the session model or a bundled role like `scout`, `sonic`, or `reviewer`). Reserve overrides for model races, cross-model cold review or verification, or cheap mechanical exploration. Read `skill://poteto-mode/references/subagents.md` for model-diversity checks and steering rules.
- **Fresh, blank contexts.** Never fork parent conversation history into a worker. Start every worker fresh and carry the full contract in the brief: goal, owned files or slice, constraints and settled decisions, verify command, `board_id` (Mode B), and exact return shape.

## Mode A: Fan-out / Race

Open a `todo` list with four phases: `1. Frame`, `2. Fan out`, `3. Aggregate`, `4. Report`.

1. **Frame.** Define the countable done predicate, slice boundaries or identical race brief, selection rule (`first pass`, `rank all`, or `best-of`), and exact SHAs plus measurement method when verifying or benchmarking.
2. **Fan out.** Launch all N workers in one `task` call (one item per slice or racer). Use `isolated: true` for editing racers when `task.isolation.enabled` is on (at defaults, use disjoint paths or read-only patches). Require every worker to return `PASS`, `ISSUES` (every provable issue, not only the first), or `BLOCKED` with evidence, plus pinned SHAs and method when required.
3. **Aggregate.** Wait reactively with `wait`, never in a polling loop. Drop any result that omits required SHAs or measurement method and respawn that worker once. After a second miss, record a gap (never a pass). Proceed with N-1 on dropouts and note them explicitly. Apply the declared selection rule, using a read-only judge on a different model family for bakeoffs or close ties when available.
4. **Report.** Return one consolidated table, issue one-liners, gaps or dropouts, and the selection rule used. Never paste raw worker dumps.

## Mode B: Collaborative / Frontier Swarm

Open a `todo` list with four phases: `1. Frame and board`, `2. Dispatch frontier`, `3. Coordinate and integrate`, `4. Verify and report`.

1. **Frame and board.** Define the countable done predicate, unit dependency graph, interface contracts, and disjoint file ownership. Initialize or join the shared board with `swarm_board`: call `action: "set_goal"` (`goal`, `title`, `mode: "collaborative"`, or reuse the `board_id` supplied by `/swarm`) and `action: "register"` for each worker (`worker`, `role`, `model`, `workspace: "isolated" | "shared"`, `state`, `slice`). Pass `board_id` verbatim in every worker brief so isolated worktrees share one board.
2. **Dispatch frontier.** Dispatch all currently unblocked units in parallel in one `task` call. Post briefs and interface contracts on `swarm_board` (`action: "post"` with `@name` mentions) and wake mentioned live peers with `write agent://<name>` (`write agent://all` for coordinator broadcasts). Wait reactively with `wait`, never in a polling loop.
3. **Coordinate and integrate.**
   - **Peer messaging and wakeups.** Workers post interface contracts, findings, and handoffs on `swarm_board` (`action: "post"` with `@name`) and wake mentioned live peers with `write agent://<name>`. Check missed traffic with `swarm_board` (`action: "read"` with `since_seq` or `mention`, and `action: "roster"`).
   - **Frontier waves and brakes.** Integrate finished branches or patches one at a time, running real checks on the integrated tree after each merge so the base stays green. Run a cold verification or cross-model review before landing risky or cross-cutting units. Update `register` states (`done`, `parked`, `killed`) and dispatch newly unblocked units as dependencies land.
   - **Digest discipline.** Keep interim status updates to one line per state transition (`<unit> dispatched`, `<unit> landed - green`, `<unit> parked - question queued`). Never dump raw worker transcripts.
   - **Question queue.** When a worker hits an unsettled product decision, do not guess and do not stall independent siblings. Park it with `swarm_board` (`action: "park_question"` with `unit`, `question`, `options`) and mark the worker `parked`. Keep unblocked units moving and batch open questions to the user once through `ask`. Then call `swarm_board` (`action: "resolve_question"` with `question_id`, `answer`) and dispatch a fresh worker with the resolved brief.
4. **Verify and report.** Verify the done predicate end to end on the real surface yourself (a worker done report is a claim). Confirm every worker reached a terminal state (`done` or `killed`) and zero open questions remain on `swarm_board` (`action: "roster"`). Deliver one consolidated summary covering what landed, verification evidence, and any gaps or deferred work.
