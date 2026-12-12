---
name: deslop
description: Use for a code hygiene or cleanup audit that measures complexity, nesting, length, duplicates, dead code, type escapes, and formatter drift against numeric ceilings, and to format source files or fix their layout (lines that wrap too early, types scattered between functions); not for naming or design taste, and moving files is tidy.
license: MIT
---

# Deslop

Quantitative hygiene audit. Measures the tree against numeric ceilings and the repo's own format and layout standard, then ranks violations. Default is audit and report; change code only when the user asks.

## Ceilings and metrics

| Metric | Ceiling | Over the ceiling | Target |
|---|---|---|---|
| **Cyclomatic complexity (CCN)** | < 15 per function | FAIL | Control-flow branching |
| **Cognitive complexity** | <= 15 per function | REVIEW | Nested logic; a flat dispatcher scores low here and high on CCN |
| **Nesting depth** | < 4 levels | REVIEW | Conditionals and loops |
| **Parameters per function** | < 5 parameters | REVIEW | Long signatures |
| **Lines of code per file** | < 500 LOC | REVIEW | Broad modules |
| **Function length** | <= 200 NLOC; also list the ten longest | REVIEW | Functions that do several jobs |
| **Redundant code** | 0 exact duplicate clusters at a stated minimum clone size | FAIL | Pasted clones |
| **Near-miss clones** | None; list the clusters | REVIEW | Copies with renamed identifiers, changed literals, or a few edited lines |
| **Dead code** | 0 unused functions, exports, and files | FAIL | Exported or private dead paths |
| **Dependencies** | 0 declared but unused, 0 imported but undeclared | FAIL | Manifest and imports that disagree |
| **Silent error handlers** | 0 handlers that are empty or only `pass` or `continue` | REVIEW | Failures discarded unreported |
| **Type escapes** | 0 `any` and untyped casts | FAIL | Typed languages only, else N/A; TypeScript `unknown` is the safe type, not an escape |
| **Formatter drift** | 0 files the formatter would change under the repo's own config | FAIL | "no standard" when the repo has no formatter config |
| **File layout** | 0 declarations outside their section | REVIEW | Types, macros, and aliases scattered between functions |
| **Test coverage** | The repo's own coverage gate when it defines one; otherwise N/A | FAIL | Paths the gate covers |

REVIEW marks a convention with no measured cutoff, or a finding that needs a person to judge intent. List the offenders. A REVIEW finding alone is never a reason to change code.

Deslop counts and does not judge risk. Whether a silent handler loses an error that matters, or a dependency is safe to pull, is for the **harden** skill.

## Behavior

Needs a shell: run the measurement yourself. Never delegate it to a read-only subagent; it cannot run the tools and can only hand-count.

- Measure every language in the tree, the repo's own scripts included.
- Exclude vendor directories (`node_modules/`, `vendor/`, `dist/`, `build/`) and generated, embedded-data, and third-party files. Decide by content, not name, and list the excluded files in the report.
- A metric that reports 0 is not PASS until you confirm the tool ran and its column is populated; otherwise report "not measured".
- With no coverage gate, recommend no tests to raise coverage.
- Report duplicates as clusters above a minimum clone size, production code apart from tests and fixtures. Search the whole repo for uses of an exported symbol before calling it dead.
- Order each metric's worst offenders by commits to the file in the last six months, most first.
- Record the version of every tool that ran.

## Format and layout

- **The repo's standard wins.** Measure drift against its formatter config and its coding-standard doc. Never move a repo that has a width or style to another one.
- **No formatter config:** report "no standard" and propose one: the language's dominant formatter at its default width, or for C and C++ the baseline in `references/cpp.md`. Write the config only when the user asks.
- **One order per file:** imports, constants, types, private helpers, then the public interface in the order its header or export list declares it. Declarations of one kind sit together. A declaration only one function uses may sit inside that function. A file skips the sections it does not need.
- **C or C++ in the tree:** read `references/cpp.md` for the section order, the layout counter, the `clang-tidy` counts, and the public-header check. Another language's layout is "not measured" unless the repo has its own layout lint.
- **Comments** belong to the **no-comments** skill. Count none here; run that skill when the user asks for a full cleanup.

## Fixing on request

- Do not refactor a dispatcher or table-driven function for the complexity number alone.
- Do not split a function, wrap parameters in an object, or split a file only to clear a REVIEW ceiling. Split where the code has a second job you can name, leaf helpers first.
- Flatten nesting with early-return guards only where every exit keeps the same cleanup, locks, and side effects.
- Before deleting code a tool calls dead, search strings, config files, dynamic imports, reflection, and framework registration for its name. When one of them might reach it, report it and leave it.
- Merge clones only when they must change together, production clones before test repetition.
- A format pass is its own change: formatter output and nothing else. A layout pass moves declarations and edits none.
- A fix adds no feature, no fallback, and no changed return type.
- After each fix, run the tests that cover it. Revert the fix when they fail.

## Tools

Defaults; use the repo's own equivalent when it has one.

- **Complexity, nesting, parameters, file and function length:** `lizard` (`python -m pip install lizard`) with the `-C`, `-a`, `-End`, and `-Ecognitive` options. Its NLOC columns give file length, function length, and the ten longest functions. A `lizard` that rejects `-Ecognitive` is too old.
- **Duplicates:** `jscpd` (`npx jscpd`), limited to the repo's languages with `--format`, `--min-lines`/`--min-tokens` stated in the report. Run it twice with `--reporters json`: plain for the exact clusters, then with `--ignore-identifiers --ignore-literals --max-gap-lines 3 --similarity`, where every clone whose `kind` is not `exact` is a near-miss.
- **Dead code and type escapes:** the language's own linter or compiler (for example `tsc --noUnusedLocals`, ESLint, `ruff`, `vulture`, `staticcheck`, `cargo clippy`).
- **Unused exports, files, and dependencies:** `knip` for JavaScript and TypeScript (`npx knip --reporter json`), `deptry` for Python. `knip` needs the repo's entry points and `deptry` a dependency manifest; without them report "not measured".
- **Silent error handlers:** the linter rule for an empty or pass-only handler (for example `ruff check --select S110,S112,E722`, ESLint `no-empty`, Go `errcheck`). Count broad catches (ruff `BLE001`) in a separate line; a broad catch that logs or re-raises is not silent.
- **Formatter drift:** the formatter's check mode under the repo's config (`clang-format --dry-run --Werror`, `ruff format --check`, `prettier --check`, `cargo fmt --check`, `gofmt -l`). Count the files it would change.
- **Change frequency:** `git log --since="6 months ago" --no-merges --name-only --pretty=format:`, counted per file. Keep only the files `git ls-files` still lists.

A tool that is missing, or that fails to run, gives "not measured" for its metrics, with the install command in the report. Never replace it with a hand count or an estimate presented as a measurement.

## Report

One table: metric, ceiling, measured, verdict (PASS, FAIL, REVIEW, "no standard", or "not measured"), worst offenders (file:line). Below it, the standard each format and layout verdict was measured against, the tool versions, and the excluded files.
