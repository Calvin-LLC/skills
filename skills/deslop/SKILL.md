---
name: deslop
description: Use for a code hygiene or cleanup audit that measures complexity, nesting, length, duplicates, dead code, type escapes, and formatter drift against numeric ceilings, and to format source files or fix their layout (lines that wrap too early, types scattered between functions); not for naming or design taste, and moving files is tidy.
license: MIT
---

# Deslop

Quantitative hygiene audit for C, C++, PHP, JavaScript, TypeScript, Python, and Go, measured the same way in each. Default is audit and report; change code only when the user asks.

## Ceilings and metrics

| Metric | Ceiling | Over the ceiling | Target |
|---|---|---|---|
| **Cyclomatic complexity (CCN)** | < 15 per function | FAIL | Control-flow branching |
| **Cognitive complexity** | <= 15 per function | REVIEW | Nested logic; a flat dispatcher scores low here and high on CCN |
| **Nesting depth** | < 4 levels | REVIEW | Conditionals and loops |
| **Parameters per function** | < 5 | REVIEW | Long signatures |
| **Lines of code per file** | < 500 | REVIEW | Broad modules |
| **Function length** | <= 200 lines; list the ten longest | REVIEW | Functions that do several jobs |
| **Redundant code** | 0 exact duplicate clusters at a stated minimum clone size | FAIL | Pasted clones |
| **Near-miss clones** | None; list the clusters | REVIEW | Copies with renamed identifiers, changed literals, or a few edited lines |
| **Dead code** | 0 unused functions, exports, and files | FAIL | Exported or private dead paths |
| **Dependencies** | 0 declared but unused, 0 imported but undeclared | FAIL | Manifest and imports that disagree |
| **Silent error handlers** | 0 empty handlers, 0 discarded errors | REVIEW | Failures dropped unreported |
| **Checker escapes** | 0 type escapes, 0 suppression comments | REVIEW | Opt-outs from the type system or a checking tool |
| **Formatter drift** | 0 files the formatter would change under the repo's own config | FAIL | "no standard" when the repo has no formatter config |
| **Line wrapping** | 0 early wraps, 0 lines over the repo's width | REVIEW | A signature or call split across lines that fits on one |
| **File layout** | 0 declarations outside their section | REVIEW | Imports, constants, and types scattered between functions |
| **Dense control flow** | 0 nested conditional operators, 0 unbraced bodies on their own line | REVIEW | Branches a reader can miss |
| **Test coverage** | The repo's own coverage gate when it defines one; otherwise N/A | FAIL | Paths the gate covers |

Code that runs at file scope (a PHP page, a script body) is one function named `<file scope>` and meets the same ceilings.

REVIEW marks a convention with no measured cutoff, or a finding that needs a person to judge intent. List the offenders. A REVIEW finding alone is never a reason to change code.

Deslop counts and does not judge risk. Whether a silent handler loses an error that matters, or a dependency is safe to pull, is for the **harden** skill.

## Behavior

Needs a shell: run the measurement yourself. Never delegate it to a read-only subagent; it cannot run the tools and can only hand-count.

- Measure every file in those languages, the repo's own scripts included. Another language is "not measured" unless the repo's own linter covers it.
- Exclude vendor directories (`node_modules/`, `vendor/`, `dist/`, `build/`) and generated, embedded-data, and third-party files. Decide by content, not name, and list the excluded files in the report.
- A metric that reports 0 is not PASS until you confirm the tool ran and its column is populated; otherwise report "not measured".
- With no coverage gate, recommend no tests to raise coverage.
- Report duplicates as clusters above a minimum clone size, production code apart from tests and fixtures. Search the whole repo for uses of an exported symbol before calling it dead.
- Order each metric's worst offenders by commits to the file in the last six months, most first.
- Record the version of every tool that ran.

## Format and layout

- **The repo's standard wins.** Measure against its formatter config and its coding-standard doc, and pass its line width to the script. Never move a repo that has a width or style to another one.
- **No formatter config:** report "no standard" and propose the baseline in `references/languages.md`: the language's formatter at width 120. Write the config only when the user asks. `gofmt` has no config, so Go drift is always measured.
- **Formatters keep early wraps:** `gofmt` and PHP-CS-Fixer never rejoin lines and the others keep some, so take that count from the script.
- **One order per file:** imports, constants, types, then functions. Declarations of one kind sit together. File-scope code never sits between two functions.
- **What bends the order:** a declaration follows what it depends on; a type's methods and constructor stay with it; a constant or type only one function uses may sit inside that function. Each rule per language: `references/languages.md`.
- **Comments** belong to the **no-comments** skill. Count none here; run that skill when the user asks for a full cleanup.

## Fixing on request

- Do not refactor a dispatcher or table-driven function for the complexity number alone.
- Do not split a function, wrap parameters in an object, or split a file only to clear a REVIEW ceiling. Split where the code has a second job you can name, leaf helpers first.
- Five or more parameters that form one concept become one value passed by name, on internal functions only. Public signatures stay.
- Flatten nesting with early-return guards only where every exit keeps the same cleanup, locks, and side effects.
- Before deleting code a tool calls dead, search strings, config files, dynamic imports, reflection, and framework registration for its name. When one of them might reach it, report it and leave it.
- Merge clones only when they must change together, production clones before test repetition.
- A format pass is its own change: formatter output and joined early wraps, nothing else. A layout pass moves declarations and edits none.
- Remove a suppression by fixing the code under it. Keep one only where the platform forces it, naming the single rule it silences.
- A fix adds no feature, no fallback, and no changed return type.
- After each fix, run the tests that cover it. Revert the fix when they fail.

## Tools

- **Every row a parser can measure:** `python <skill folder>/scripts/measure.py <first-party paths> --width <the repo's line width>`. It prints each count over its ceiling with offenders ordered by commits, the ten longest functions, a count per rule in `references/languages.md`, and the names and files nothing else mentions. `--json <file>` writes every function and finding; `--top <n>` lists more; `--exclude <text>` skips paths. Exit code 2 means "not measured". Files under `parse errors` are approximate.
- **Duplicates:** `jscpd` (`npx jscpd`), limited to the repo's languages with `--format`, `--min-lines`/`--min-tokens` stated in the report. Run it twice with `--reporters json`: plain for the exact clusters, then with `--ignore-identifiers --ignore-literals --max-gap-lines 3 --similarity`, where every clone whose `kind` is not `exact` is a near-miss.
- **Dead code, dependencies, formatter drift:** one command per language in `references/languages.md`. Where a prerequisite is missing (no manifest, no entry points), report that tool "not measured" and the script's unreferenced names and files as candidates.

A tool that is missing, or that fails to run, gives "not measured" for its metrics, with the install command in the report. Never replace it with a hand count or an estimate presented as a measurement.

## Report

One table: metric, ceiling, measured, verdict (PASS, FAIL, REVIEW, "no standard", or "not measured"), worst offenders (file:line). Below it, the standard each format and layout verdict was measured against, the tool versions, and the excluded files.
