# The checker

## Model checking

```sh
everystate -workers auto -json Spec.tla            # reads Spec.cfg next to it
everystate -config Promise.cfg -json Spec.tla      # another config of the same spec
```

| Exit | Meaning | What it gives you |
|---|---|---|
| 0 | every reachable state checked clean | a pass, at these bounds |
| 10 | an `ASSUME` is false | no verdict: the constants or the config are wrong |
| 11 | deadlock, a state with no next step | a finding, unless stopping is a legitimate end (`CHECK_DEADLOCK FALSE`) |
| 12 | an invariant failed | a counterexample |
| 13 | a liveness property failed | a counterexample |
| 14 | a TLA+ `Assert` in the spec failed | a counterexample to that assertion |
| 75 | the checker could not evaluate an expression | no verdict: fix the spec |
| 150, 151 | the spec, or the config, did not parse | no verdict |

The JSON object on the last line carries `status`, the state counts, and on a failure `name` and `trace`: the shortest list of steps that reaches it. The checker stops at the first invariant that fails, so a config that lists two promises can hide one. Record the output of `everystate -version` in the ledger.

## Probes: can the property fire at all

An invariant passes when the state it guards is never reached. Run both probes before trusting a pass.

- Reachability. For a promise shaped "when X happens, Y holds", add a config whose only invariant is `~X`. Exit 12 means X is reachable, so the promise was tested. Exit 0 means X never happens and the promise passed for nothing: fix the model.
- Action list. `everystate -dump dot,actionlabels graph.dot Spec.tla` writes the reachable state graph. Every action of the spec must appear as a label in the file. An action that is missing never fired.

## Simulation

```sh
everystate -simulate num=10000 -seed 1 -json Spec.tla
```

Use it when the model is too large to enumerate. All state is held in memory, and a few million distinct states is the practical ceiling. The same seed repeats the run. A simulation that finds nothing covers only the behaviors it generated: report the seed and the count, and call the result "not exhaustive".

## Trace conformance

A pass says the model keeps the promise. It does not say the code behaves like the model. When the running code can log its steps, record a run and check it:

```sh
everystate conform -trace run.jsonl Spec.tla
```

Log one JSON line per modeled step, at the place in the code where the step takes effect, with the model's action name and the variables the code knows: `{"action": "Handle", "state": {"charges": 1}}`.

| Exit | Meaning |
|---|---|
| 0 | the run is a behavior the spec allows |
| 20 | it is not; the report names the first line the spec cannot match |
| 12 | the spec allows the run, and the run breaks an invariant: the model permits the bug |
| 21, 22 | the trace is malformed, or too many states matched it: no verdict |

- On exit 20, decide against the code which side is wrong, exactly as with a counterexample.
- `-hidden N` allows up to N unlogged steps before each line. When the report says `-hidden` would make the trace match, the log is missing steps. Fix the logging before loosening the check.
- Log what the code can observe cheaply: a message sent, a message handled, a row written. A consistent snapshot of the internals of a multithreaded process is expensive to get and rarely worth it.
- Where the model merges two steps that the code takes separately, traces never match. Split the model's action instead of patching the log.
- A conformance pass covers the runs recorded, on the variables logged. Feed it from an integration test that exercises retries and failures.
