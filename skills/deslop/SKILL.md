---
name: deslop
description: Use for a code hygiene or cleanup audit that measures complexity, nesting, length, duplicates, dead code, type escapes, formatter drift, and semantic code quality (ownership, efficiency, bounds) against numeric ceilings and the engineering standard, and to format source files or fix their layout; moving files, sprawl cleanup, and pre-commit diff sweeps are tidy.
license: MIT
---

# Deslop

Quantitative and AI-semantic code-quality audit for C, C++, PHP, JavaScript, TypeScript, Python, and Go, measured consistently across each. `references/languages.md` holds per-language commands and defaults. Default is audit and report; change code only when asked.

## Ceilings and metrics

| Metric | Ceiling | Over ceiling | Target |
|---|---|---|---|
| **Cyclomatic (CCN)** | < 15 / fn | FAIL | Control-flow branching |
| **Cognitive** | <= 15 / fn | REVIEW | Nested logic (flat dispatchers score low) |
| **Nesting depth** | < 4 levels | REVIEW | Conditionals and loops |
| **Parameters** | < 5 / fn | REVIEW | Long signatures |
| **File LOC** | < 500 | REVIEW | Broad modules |
| **Function length** | <= 200; list top 10 | REVIEW | Multi-job functions |
| **Exact clones** | 0 clusters (stated min size) | FAIL | Pasted clones |
| **Near-miss clones** | None; list clusters | REVIEW | Renamed/edited copies |
| **Dead code** | 0 unused fns, exports, files | FAIL | Exported or private dead paths |
| **Dependencies** | 0 unused or undeclared | FAIL | Manifest vs imports mismatch |
| **Silent errors** | 0 empty catches / discarded errors | REVIEW | Failures dropped unreported |
| **Type escapes** | 0 | FAIL in TS or strict repo config; else REVIEW | Untyped type or unchecked cast |
| **Suppressions** | 0 checker-disabling comments | REVIEW | Findings hidden, not fixed |
| **Lint findings** | 0 (repo or zero-config linter) | FAIL | "no standard" when neither exists |
| **Formatter drift** | 0 files changed by formatter | FAIL | "no standard" without formatter config |
| **Line wrapping** | 0 early wraps, 0 wide lines | REVIEW | Call/signature split that fits on one line |
| **File layout** | 0 out-of-section declarations | REVIEW | Scattered imports, constants, types |
| **Dense control flow** | 0 nested ternaries, 0 unbraced bodies | REVIEW | Missable branches; braces by language |
| **Test coverage** | Repo's own gate, else N/A | FAIL | Gated paths |

File-scope code (PHP page, script body) is one function named `<file scope>` under the same ceilings. REVIEW marks judgment calls; REVIEW alone never mandates code edits.

## AI-semantic code-quality audit

After the mechanical pass, `read skill://tidy/references/engineering-standard.md` and read the highest-churn and hottest first-party files directly to audit:

- **Semantic duplicates:** distinct functions/modules re-implementing the same rule, parser, retry, or validation that clone matchers miss.
- **Hot-path efficiency:** `O(N^2)` nested scans replaceable by a map/index/sort, N+1 I/O in loops, avoidable loop allocations, pointer-chasing layouts.
- **Ownership, RAII, and globals:** resources (memory, files, locks, sockets, transactions, OS handles) lacking scope-bound release on every exit path, ambiguous raw owning handles, hidden mutable globals.
- **Composition and boundaries:** deep inheritance over composition, single-implementation interfaces, scattered booleans instead of closed state enums, platform/transport/ORM types leaking into core logic.
- **Explicit bounds and errors:** unbounded loops, queues, buffers, retries, or recursion; silent error swallowing and dead "just in case" fallbacks.

Report semantic findings in their own table (`file:line`, rule family, observed proof, minimal fix). Security risk assessment belongs to the **harden** skill.

## Behavior

Needs a shell: run measurements yourself; never delegate tool runs to a read-only subagent.

- Run native linters, formatters, typecheckers, dead-code tools, and dependency checkers as the primary mechanical pass; use `scripts/measure.py` to fill cross-language complexity, nesting, early-wrap, and layout rows.
- Measure every first-party file in those languages, repo scripts included. Other languages are "not measured" unless a repo linter covers them.
- Exclude vendor dirs (`node_modules/`, `vendor/`, `dist/`, `build/`) and generated, embedded-data, and third-party files by content, not name; list exclusions.
- Confirm a tool actually ran before reporting 0 as PASS; else report "not measured". Recommend no tests when no coverage gate exists.
- Separate production duplicate clusters from tests/fixtures. Search the whole repo for uses before calling an export dead.
- Sort worst offenders by 6-month commit churn (most first) and record tool versions.

## Format and layout

- **Repo standard wins.** Measure against its formatter config and coding-standard doc, passing its width to `measure.py`. Never move a repo off its existing style.
- **No formatter config:** report "no standard" and propose the baseline/width from `references/languages.md` (write only when asked). `gofmt` drift is always measured.
- **Early wraps:** take the count from `measure.py`, since `gofmt` and PHP-CS-Fixer never rejoin lines.
- **Canonical file order:** imports, constants, types, then functions (no file-scope code between functions). Exceptions per language: `references/languages.md`.
- **Handoffs:** repo sprawl, folder moves, boundary enforcers, and pre-commit diff sweeps -> **tidy**; multi-candidate boundary redesign -> **architect**; comments/docstrings -> **no-comments**.

## Fixing on request

- Do not refactor dispatchers/tables for CCN alone, or split only to clear REVIEW (split where a second nameable job exists, leaf helpers first).
- Group >=5 related params into one named value on internal functions only; keep public signatures.
- Flatten nesting with early returns only where every exit preserves cleanup, locks, and side effects.
- Search strings, configs, dynamic imports, reflection, and registrations before deleting dead code.
- Merge clones only when they must change together (production before tests). Keep format passes (formatter + joined early wraps) and layout passes (pure moves) separate.
- Fix the code under a suppression; keep one only when platform-forced, naming the single rule.
- Add no feature, fallback, or return-type change. Run covering tests after each fix; revert on failure.

## Tools

- **Primary (native linters, formatters, typecheckers, clones, dead code, deps):** `references/languages.md` lists commands. Report missing prerequisites as "not measured" and list `measure.py` unreferenced names/files as candidates.
- **Supplemental parser metrics:** `python <skill folder>/scripts/measure.py <first-party paths>` (`--width`, `--json <file>` in the OS temp directory, `--top <n>`, `--exclude <text>`). Exit 2 = "not measured". Missing/failed tools -> "not measured" + install command, never hand-counts.

## Report

Mechanical table (`metric | ceiling | measured | verdict | worst offenders (file:line)`), AI-semantic findings table, format/layout standard used, tool versions, and excluded files.
