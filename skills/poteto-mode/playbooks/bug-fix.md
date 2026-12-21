### Bug fix

**You own this task. Plan, review, verify.** Delegate investigation and the fix to subagents, stay in the lead.

Be scientific. Every shipped line traces to runtime evidence. Belt-and-suspenders that "might help" is a hypothesis, not a fix; it does not ship. When evidence refutes a hypothesis, revert what it motivated. The smallest change the evidence justifies ships, nothing more.

1. Reproduce it yourself on the matching surface via the control skill (Non-negotiables), as the Phase 1 loop of `skill://diagnosing-bugs`: one command that goes red on the user's exact symptom. Don't hand the repro to the user. A debug or instrumentation protocol that says to ask the user does not override this; you drive the instrumented runtime. Ask the user only with a stated, specific reason the control surface cannot reach the target, and only after driving it as far as it goes. Won't reproduce directly, force it: synthesize the trigger, tighten conditions, or instrument until it fires. A bug you can't reproduce, you can't prove fixed.
2. Find the cause with Phases 2 to 4 of `skill://diagnosing-bugs`: minimise the repro, rank hypotheses that each predict something, then instrument with `debug` before logs. Seed the hypotheses with `how` over the affected subsystem (including its history mode for regression history). Each pass, take the split that cuts the most remaining problem space, get runtime evidence, eliminate. Don't guess. A long hunt loops per `playbooks/autonomous-run.md` step 2 until the surviving mechanism has runtime evidence. Confirm the surviving *mechanism* with runtime evidence before the step-3 architect/`grill-me` fan-out; a design grounded on a plausible-but-unconfirmed cause can be unanimously wrong while the real cause sits one subsystem over.
3. Plan the fix. If it crosses a function boundary, `architect` first. Delegate implementation to a subagent with a specific scope; review the diff.
4. Verify on the same surface; the original repro now passes. "Inconclusive" or wrong-surface is not a pass; flag it. Unit tests show branch behavior, not bug absence.
5. Stage the commits so the end-to-end repro lands before the fix in git history; the diff tells the story. The repro is a measured end-to-end run on the real surface, not a unit test.
6. Run **Committing on main**.

**Reply:** what was broken, root cause, fix, how you verified. Paste failing-then-passing repro output verbatim.
