---
name: deslop
description: Use for a code hygiene or cleanup audit that measures complexity, nesting, file length, duplicates, dead code, type escapes, and coverage against numeric ceilings; not for subjective style review.
license: MIT
---

# Deslop

Quantitative complexity audit. Measures the tree against numeric ceilings and ranks violations. Default is audit and report; change code only when the user asks.

## Ceilings and metrics

| Metric | Ceiling | Over the ceiling | Target |
|---|---|---|---|
| **Cyclomatic complexity (CCN)** | < 15 per function | FAIL | Control-flow branching (if, match, loops, try-catch) |
| **Cognitive complexity** | <= 15 per function | REVIEW | Nested logic that is hard to follow; a flat dispatcher scores low here and high on CCN |
| **Nesting depth** | < 4 levels | REVIEW | Deeply nested conditionals and loops |
| **Parameters per function** | < 5 parameters | REVIEW | Excessive argument signatures |
| **Lines of code per file** | < 500 LOC | REVIEW | Overly broad single-file modules |
| **Function length** | None; list the ten longest | N/A | Functions that do several jobs |
| **Redundant code** | 0 exact duplicate clusters at a stated minimum clone size | FAIL | Cut-and-paste clones |
| **Near-miss clones** | None; list the clusters | REVIEW | Copies with renamed identifiers, changed literals, or a few edited lines |
| **Dead code** | 0 unused functions, exports, and files | FAIL | Exported or private dead paths |
| **Dependencies** | 0 declared but unused, 0 imported but undeclared | FAIL | Packages added and never used, or used and never declared |
| **Silent error handlers** | 0 handlers that are empty or only `pass` or `continue` | REVIEW | Failures discarded without a log, a re-raise, or a returned error |
| **Type escapes** | 0 `any` and untyped casts | FAIL | Typed languages only; TypeScript `unknown` is the safe type, not an escape; N/A where the language has no such escape |
| **Test coverage** | The repo's own coverage gate when it defines one; otherwise N/A | FAIL | Paths that gate requires covered |

REVIEW marks a ceiling that is a convention with no measured cutoff, or a finding that needs a person to judge intent. List the offenders. A REVIEW finding alone is never a reason to change code.

Deslop counts and does not judge risk. Whether a silent handler loses an error that matters, and whether a dependency is safe to pull, are questions for the **harden** skill, which reads the code and runs nothing.

## Behavior

Needs a shell tool: it runs local static tools, ranks findings by severity, and presents clean metrics. Run the measurement yourself in a session that has a shell. Never delegate it to a read-only subagent; it cannot run the tools and can only hand-count.

- Exclude vendor directories (`node_modules/`, `vendor/`, `dist/`, `build/`) and generated, embedded-data, and third-party files (byte-array tables, serialized models or images, minified bundles). Decide by content, not name, and list the excluded files separately in the report.
- A metric that reports 0 is not PASS until you confirm the tool ran and its column is populated; otherwise report "not measured".
- Measure coverage only when the repo defines its own coverage gate (a threshold in its config or CI). With no gate, report coverage as N/A and recommend no tests to raise it.
- Report duplicates as clusters above a minimum clone size, not raw block counts. Search the whole repo for uses of an exported symbol before calling it dead.
- Order each metric's worst offenders by how many commits touched the file in the last six months, most first. Code that changes often costs more to leave as it is.
- Record the version of every tool that ran.

## Fixing on request

- Do not refactor a dispatcher or table-driven function for the complexity number alone.
- Do not split a function, wrap parameters in an object, or split a file only to clear a REVIEW ceiling. Split where the code has a second job.
- Before deleting code a tool calls dead, search strings, config files, dynamic imports, reflection, and framework registration for its name. When one of them might reach it, report it and leave it.
- Merge clones only when they must change together. Two copies that serve different callers and have changed separately stay separate.
- A fix adds no feature, no fallback, and no changed return type.
- After each fix, run the tests that cover it. Revert the fix when they fail.

## Tools

Defaults, in the order of the table. Use the repo's own equivalent when it has one.

- **Complexity, cognitive complexity, nesting, parameters, file and function length:** `lizard` (`pip install lizard`; if `pip` is not on `PATH`, `python -m pip install lizard`). Run `lizard` with the `-C`, `-a`, `-End`, and `-Ecognitive` options for the ceilings above. Its per-file NLOC column covers file length and its per-function NLOC column gives the ten longest functions. A `lizard` that rejects `-Ecognitive` is too old: upgrade it, or report cognitive complexity as "not measured".
- **Duplicates:** `jscpd` (`npx jscpd`, needs Node), limited to the languages the repo actually uses with `--format`, and with `--min-lines`/`--min-tokens` stated in the report. Run it twice and read both JSON reports (`--reporters json`). The first run, with no ignore options, gives the exact clusters. The second adds `--ignore-identifiers --ignore-literals --max-gap-lines 3 --similarity`; every clone in its report whose `kind` is not `exact` is a near-miss clone. A `jscpd` that rejects those options gives "not measured" for near-miss clones.
- **Dead code and type escapes:** the language's own linter or compiler (for example `tsc --noUnusedLocals`, ESLint, `ruff`, `vulture`, `staticcheck`, `cargo clippy`).
- **Unused exports, files, and dependencies:** `knip` for JavaScript and TypeScript (`npx knip --reporter json`), `deptry` for Python (`pip install deptry`, then `deptry .`). `knip` needs the repo's entry points in its config and `deptry` needs a dependency manifest. Without them every file looks unused, so report "not measured".
- **Silent error handlers:** the linter rule for an empty or pass-only handler (for example `ruff check --select S110,S112,E722`, ESLint `no-empty`, Go `errcheck`). Count broad catches (ruff `BLE001`) in a separate line; a broad catch that logs or re-raises is not silent.
- **Change frequency:** `git log --since="6 months ago" --no-merges --name-only --pretty=format:`, counted per file. Keep only the files `git ls-files` still lists.
- **Coverage:** the repo's own coverage command, run only when the repo has a coverage gate.

A tool that is missing, or that fails to run, gives "not measured" for its metrics, with the install command in the report. Never replace it with a hand count or an estimate presented as a measurement.

## Report

One table: metric, ceiling, measured, verdict (PASS, FAIL, REVIEW, or "not measured"), worst offenders (file:line). Below it, the tool versions and the excluded files.
