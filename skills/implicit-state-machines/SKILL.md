---
name: implicit-state-machines
description: "Manual only. Load it when the user names this skill or types /implicit-state-machines: find a codebase's implicit state machines, model-check each with its own subagent, report the full breadth before any edit, then fix proven defects; or recheck models after code changed."
license: MIT
disable-model-invocation: true
---

# Implicit state machines

Use this to find the implicit state machines in an app, to hunt race, ordering, lease, retry, or teardown bugs, or to run a broad correctness pass. It answers one question: can these steps happen in an order that breaks a promise?

Do not use it for:

- a single known bug with a known cause. Fix that bug.
- a pure function that must be right for every input. Use property-based tests or a fuzzer.
- a promise one database owns, such as uniqueness. Use a constraint.
- one actor moving through a fixed lifecycle. Encode the states in types.
- a data race on raw memory or atomics. Use the language's race detector or schedule explorer.

The method has a hard order. Model first. Report the full breadth. Get approval. Fix proven defects. Settle boundaries. Rerun everything on one build. A later phase never borrows credit from an earlier one.

## Setup

Everystate is a TLA+ model checker with TLC output and exit codes, in one binary, no Java. Install it and confirm it runs before any modeling.

```sh
npm install -g everystate
everystate -workers auto -json Spec.tla
```

Read `references/checker.md` before the first run: exit codes, probes, simulation, trace conformance. Exit 0 from an exhaustive run is the only pass. A simulation, a conformance run that gave up, and a parse error are "no verdict".

Give the work a home next to the code: `formal/<machine-name>/` per machine, `formal/README.md` as the ledger, `formal/SYNTHESIS.md`. Every spec header names the code files and functions each action stands for. One config checks one promise, since the checker reports only the first invariant that fails.

## Phase 1. Inventory the machines

List every state machine the code already has, named or not: state that changes over time under more than one actor or call site. Search first for the signs: status or phase enums, clusters of boolean lifecycle flags, locks and atomics, retry loops, timers and expiry, multi-step transactions, callbacks, and empty or catch-all error handlers. Then read for these kinds:

- sessions, leases, claims, ownership, and reclaim after exit or expiry
- install, provision, publish, and completion reporting
- queues, retries, timeouts, generations, and quarantine
- reference counts, suspend counts, and borrowed-resource hand-off
- caches, residency windows, and dual views of the same bytes
- approval, payment, and upload flows with a partial-failure path
- membership, failover, and reconfiguration
- restart and recovery from saved state after a crash
- two versions of the code or the data format running at once

For each machine write one line: the actors, the state it owns, the files that own it, and the promise in one sentence, such as "a card is charged at most once". Take the promise from what was intended: the docs, the API contract, the tests, and what callers rely on. Then record what the code does. When the two disagree, or nothing states the intent, the code does not define the promise: record a decision for the operator.

Stop at machines with a real promise and a real interleaving. A counter with one writer is not worth modeling. List the candidates you rejected, one line each.

## Phase 2. One subagent per machine

Spawn one subagent per machine (the `task` tool), in batches; with no subagent tool, model them yourself in sequence. Each models exactly one machine, edits no product code, and follows `references/modeling.md`. The lead keeps the inventory, the ledger, and every decision. Give each subagent the machine, its owning files, its promise, the output directory, and the return shape from that file.

A subagent never weakens an invariant, narrows the model, or edits product code to reach a pass. A counterexample is a finding to return, not to fix.

## Phase 3. Synthesize and report the full breadth

After every machine returns, one synthesis pass reads every result in full. No new modeling happens here. It produces four things.

1. A verdict ledger, one row per machine and invariant, with three separate answers. Did the model pass (state counts, or trace depth)? Does the model match the code (every action cited, every writer accounted for, any conformance run)? Was the defect reproduced in the real code? A yes to one is not a yes to the others. Rank each counterexample:
   - Rank A, proven code defect. The whole trace is feasible in the code from one starting state. A fix is justified.
   - Rank B, design boundary. The behavior is intended or needs an operator decision. Document it.
   - Rank C, model-fidelity gap. The model allowed something the system cannot do. Record it.
2. A breadth map: per machine the actors, owned state, and couplings to other machines. A promise that spans two machines gets one owner and its own composed model.
3. An honest split of checked, written-not-run, and not-yet-modeled, with the owning code of each unmodeled candidate. Nothing unmodeled becomes a claim.
4. The smallest implementation order: Rank A fixes in dependency order, then boundary decisions.

Report all four with the `ask` tool and wait. Editing product code before this breaks the method.

## Phase 4. Fix proven defects, one subagent each

One Rank A item, one subagent, one outcome. Coupled fixes that share a file or a lock stay with one agent in sequence. Each follows `references/fixes.md`. These rules gate the phase:

- Before the fix, write a test in the real code that drives the counterexample's schedule and fails. After the fix it passes. A defect with no such test stays a model finding, not a proven one.
- Fix the code and the model in the same change. The invariant stays. Keep the pre-fix trace and the broken-variant config as pins.
- The lead reviews every diff and reruns the checker, the build, and the tests itself. It also diffs every invariant, property, fairness term, and constant against the spec approved in Phase 3. A change to any of them needs the operator's approval.

## Phase 5. Settle the boundaries

Each Rank B item gets a decision, a document line, and two configs: one states the settled behavior and passes, one keeps the stronger promise and stays as an expected-failure pin. `references/boundaries.md` has the recurring shapes and the rule for a leak that cannot be closed.

## Phase 6. Rerun everything on one build

One regression pass over one source revision.

1. Rerun every config. Fixed and boundary configs pass. Each strict or buggy pin still fails with the exit code and property its header names. A pin that starts passing means the model drifted.
2. Run the builds and the full test suite for every touched area, the new regression tests included.
3. Run every target, operating system version, and configuration the product claims. Reuse one binary across compatible targets; build once per incompatible target and record its artifact hash. A combination that did not run is unverified.
4. Record failures as failures. A failing leg keeps the item open and goes back to its phase.

## Reorganization, only when asked

Reorganizing is a separate job the operator asks for by name. It starts after Phase 6 has passed, follows `references/reorganize.md`, and ends with Phase 6 again.

## Leaving it for the next change

Commit the specs, configs, ledger, and synthesis next to the code. The ledger records per machine: the run command, the checker version, which files and functions each action stands for, the bounds, the result in one line, and the commit at which the model was last confirmed against the code. Then write the project's verify skill per `references/upkeep.md`. That file also holds the upkeep pass: run it instead of the phases when modeled code changed without a recheck.

Counts in the final report come from checker output and test runs the lead saw. A verdict the evidence does not settle is a hypothesis.
