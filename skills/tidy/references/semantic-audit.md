# Parallel AI-semantic audit passes

Companion to Phase 2 in SKILL.md. After Phase 0 (silent pre-flight) and Phase 1 (compact repo map), spawn three independent read-only subagents in parallel (one `task` call with three items; run sequentially only if no subagent tool exists).

Each subagent receives:
- The repo root path and Phase 1 repo map.
- The Phase 0 summary artifact path in the OS temp directory.
- Its exact pass brief below and the required JSON return schema.

Every subagent is strictly read-only: it edits no files and returns ONLY a JSON object matching the schema below.

## Shared JSON return contract

```json
{
  "pass": "A | B | C",
  "scope_read": ["path/to/file"],
  "findings": [
    {
      "id": "TIDY-A-001",
      "category": "semantic-duplicate | shallow-wrapper | temporal-split | info-leak | ownership-raii | mutable-global | algorithmic | unbounded | silent-error | layout | entrypoint | boundary-enforcer | sprawl",
      "severity": "high | medium | low",
      "rule_ref": "engineering-standard#1..4 | layout-standard | design-red-flags",
      "paths": ["src/a.py:12-45", "src/b.py:80-110"],
      "evidence": "Verbatim symbol/pattern observed after reading the file",
      "why": "Concrete cost (duplicated edits, leak risk, O(N^2), missing release on error)",
      "proposed_fix": "Smallest behavior-preserving move or consolidation",
      "pin_needed": "Existing test/check or characterization harness required before editing"
    }
  ],
  "boundary_enforcer": {
    "stack": "C++/MSVC | Go | PHP | JS/TS | Python | other",
    "present": ["existing tool/config"],
    "recommended": "Exact native enforcer from engineering-standard.md, or none"
  },
  "skipped": ["Paths or subsystems not inspected and why"]
}
```

## Pass A: Semantic duplication and abstractions

Read `skill://tidy/references/engineering-standard.md` (sections 1 and 3) and `skill://architect/references/design-red-flags.md` first.

Inspect the high-churn and core modules from the repo map to find defects that exact hash or token matchers miss:
- **Semantic duplicates:** two or more functions/files implementing the same parsing, retry, formatting, validation, or business rule with different names or minor variations.
- **Shallow modules and pass-through wrappers:** one-caller wrappers, forwarding layers, and interfaces with only one concrete implementation (apply the deletion test).
- **Information leakage and temporal decomposition:** transport/DB/OS types leaking across domain boundaries; `load`/`validate`/`transform`/`save` splits duplicating one schema.
- **Inheritance over composition:** fragile base classes or subclass explosions where composition simplifies ownership.
- **Scattered booleans:** boolean flag combinations representing implicit states that belong in a closed enum/state machine.

Drop speculative style nitpicks. Every finding must name concrete `file:line` sites read directly.

## Pass B: Algorithms, data structures, ownership/RAII, and bounds

Read `skill://tidy/references/engineering-standard.md` (sections 2, 3, and 4) and `skill://poteto-mode/playbooks/perf-issue.md` (the 8 strategy families) first.

Inspect hot paths, I/O loops, resource lifetimes, and error paths:
- **Ownership and RAII:** memory, files, locks, sockets, transactions, or OS handles acquired without deterministic scope-bound release on every exit path (missing RAII/`unique_ptr`/`lock_guard`/`defer`/`try-finally`/`with`/`using`), ambiguous raw owning pointers in signatures, or hidden mutable globals.
- **Algorithmic and data-layout waste:** `O(N^2)` nested scans replaceable by a hash map/index/sort, N+1 DB/RPC/filesystem I/O inside loops, per-iteration allocations or pointer-chasing in hot loops, repeated redundant work (Elimination, Caching, Batching, Lazy evaluation, Scheduling).
- **Explicit bounds and fail-fast invariants:** unbounded loops, queues, buffers, retries, uploads, or recursion without concrete upper limits; missing precondition/invariant checks; silent error swallowing (`catch {}`, `except: pass`, discarded error returns) or dead "just in case" fallbacks.

Verify every hot-path or leak claim against the full function body before emitting it.

## Pass C: Nested layout, entrypoints, boundary enforcement, and hygiene triage

Read `skill://tidy/references/layout-standard.md` and `skill://tidy/references/engineering-standard.md` (section 1 and executable boundary enforcers) first.

Inspect the repository tree, Phase 0 sprawl/hotspot outputs, entrypoints, and build/lint configs:
- **Hygiene triage:** classify Phase 0 sprawl findings (scratch dirs, throwaway names, stray reports, duplicates, untracked files) with reference checks (`grep`/`lsp`) so safe deletes, moves, ignores, and operator-owned untracked work are cleanly separated.
- **Nested layout and entrypoints:** flag flat file dumps, technical-layer junk drawers (`utils/`, `helpers/`), bloated entrypoints mixing wiring with domain logic, global mega-config files, and duplicated client/protocol code. Apply the "do not over-nest" check before proposing any move.
- **Executable boundary enforcement:** inspect CMake/MSBuild, `go.mod`/`.golangci.yml`, `deptrac.yaml`, `dependency-cruiser`/ESLint, or `import-linter` configs and identify missing enforceable layer/include boundaries (including C++/MSVC `<windows.h>` isolation and `cl.exe /sourceDependencies` or library target visibility).
