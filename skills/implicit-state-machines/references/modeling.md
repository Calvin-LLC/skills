# Modeling one machine

You model exactly one machine. Read its owning code in full before writing any spec. Edit no product code. Commands, exit codes, and probes are in `references/checker.md`.

1. Model the steps, not the code. One variable per piece of state that matters. One action per step that can interleave with others.
2. Respect atomicity. What the model treats as one step must be one indivisible step in the code. A read followed by a write is two actions unless a lock or a transaction makes it one. When in doubt, split the step.
3. Include the failures. Lost messages, timeouts, crashes, retries, partial writes, stale devices, and target exit all get actions. So do a duplicate delivery, a late reply from an earlier attempt, a crash between an effect and its acknowledgment, and a restart from saved state. A model with only the happy path proves the happy path.
4. Use the code's names, and check the mapping both ways. Put a comment on each action naming the function it stands for. Then walk the code: every place that writes modeled state is covered by an action, or by a simplification written in the spec header.
5. Bound it small. Two or three actors, two targets, three retries. Then check that each promise has the smallest size at which its failure can exist: enough nodes for two quorums to overlap, a counter that can wrap, a queue that can fill, an identity that can be reused. Grow one constant at a time and record the values you left out. A failing trace can be long even with two actors, so do not cap depth to save time. When the state count passes a few million, do not shrink below the size the failure needs. Run a seeded simulation and report it as not exhaustive.
6. State a type invariant first. It catches modeling mistakes before they read as code bugs. Then state the promise as an invariant ("never bad"). Check a property ("eventually good") only after safety is clean, one config per property. Every fairness term names the code that guarantees it: a FIFO queue, a timer, a retransmit loop. With no such code, drop the term and report the starvation trace. Rerun without each fairness term and record what it was excluding. Never put `SYMMETRY` in a config that has a `PROPERTY`: symmetry is sound for invariants only, and the checker does not warn.
7. Run the checker. On a violation, retell the trace as a short story in the code's words, then check the trace against the code line by line. A counterexample is a code defect only when the whole trace is feasible from one starting state: every step maps to a real code transition, and the values carried between steps, the locks held, and what survives a crash all agree with the code. When the model allowed a step the code cannot take, the model is wrong. Say which.
8. See it fail, and see it fire. Break the model the way the code could break: remove the guard, reorder two steps, drop the cleanup. The mutation counts only when the named property fails with exit 12 or 13. A parse error or a different invariant failing proves nothing. Keep the broken variant as a second config or a clearly named buggy spec. Then run the reachability probe and the action list from `references/checker.md`. A check that has never failed, or a property that can never fire, proves nothing.
9. Report honestly. State what was checked, at which bounds, under which assumptions, what the probes showed, and what the model leaves out. A pass covers the model at those bounds. It does not cover the whole system.

Never weaken an invariant, narrow the model, or edit product code to reach a pass. A counterexample on current code is a finding. It goes in the return, not in a fix.

## Return

- verdict per invariant and property, with the exit code and state counts
- the shortest failing trace retold in code words, and the code lines each step maps to
- probe results: which triggers are reachable, which actions fired, which mutation each property killed
- bounds, fairness terms with the code behind each, and simplifications
