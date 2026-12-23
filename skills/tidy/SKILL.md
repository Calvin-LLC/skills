---
name: tidy
description: Use when asked to organize, debloat, clean up the repo, tidy files, fix sprawl, review a diff before commit for duplication/efficiency/ownership/boundaries, or decide where a new file goes. Not numeric complexity/formatter audits (deslop) or README rewrites (technical-writing).
---

# Tidy

Keep repositories clean, acyclic, and free of sprawl, semantic duplication, ownership leaks, and misplaced files. Audits against the canonical engineering standard (`references/engineering-standard.md`) and nested layout standard (`references/layout-standard.md`).

All intermediate outputs go in the OS temp directory (`tempfile.gettempdir()`). Never create `.arch/`, `.tmp/`, or `.audit/` inside the target repo, and never vendor `scripts/sprawl.py` or `.sprawl-baseline.json` into a target repo. Durable enforcement uses the target stack's native compiler, linter, and boundary enforcer (`references/engineering-standard.md`) plus `AGENTS.md` via `/init`.

## Choosing a mode

- **Diff-scoped fast mode:** use when reviewing uncommitted changes, a branch diff, or cleaning up before a commit.
- **Full-repo mode:** use when asked to organize, debloat, clean up file sprawl, audit layout/boundaries, or pay down structural hygiene across the repository.

## Diff-scoped fast mode

1. Collect the changed file list and diff (`git status --short`, `git diff <base> --stat`, `git diff <base>`). If no base is named, default to `HEAD` (working tree) or `main`.
2. Read the changed files in full (not hunk-only) plus direct callers/siblings. Check `references/engineering-standard.md` for:
   - **Duplicate helpers and reuse:** new logic that re-implements an existing utility, parser, or sibling helper.
   - **Efficiency and data flow:** `O(N^2)` nested scans, N+1 I/O in loops, avoidable per-iteration allocations, redundant work.
   - **Ownership, RAII, and bounds:** unclosed handles/locks/transactions on error paths, ambiguous raw owning pointers, new hidden mutable globals, unbounded loops/queues/retries, silent `catch`/discarded errors.
   - **Data contracts:** what each changed line expects against what callers, data files, and docs hold: argument and return shapes, field names, units, limits, and key types (an id stored as text in one file and a number in another never matches).
   - **Boundaries and sprawl:** platform/framework/wire types leaking into core domain code, new `_v2`/`_final`/`_copy`/stray report files, scratch files left in the tree.
3. Run the repo's existing lint, type, and test checks on the touched scope. Then run the changed path end to end on the repo's own data. The first crash hides the ones behind it: patch it in a scratch copy outside the repo and rerun until the path completes, and report every failure on the way.
4. Report verified findings (`file:line`, rule violated, concrete fix). Apply only approved or explicitly requested fixes in behavior-preserving slices, then re-verify the tests.

## Full-repo mode

### Phase 0: Silent mechanical pre-flight

Run read-only tools and write raw outputs to a run folder in the OS temp directory:
- `git status --porcelain` (note uncommitted/untracked operator work; untracked is not junk).
- `python <skill-dir>/scripts/sprawl.py --root <repo> --json` (read-only global run; exit 2 `ERROR` is never a pass).
- `python skill://architect/scripts/hotspots.py --root <repo>` (git churn and co-change pairs).
- The repo's own native linter/typechecker/boundary checker if configured (do not install tools silently).

### Phase 1: Compact repo map

Build a concise map of top-level directories, build targets/manifests, entrypoints, configured linters/boundary tools, and top churn hotspots from Phase 0. Keep it compact so semantic passes focus on real code instead of vendored/generated trees.

### Phase 2: Parallel AI-semantic passes

Read `references/semantic-audit.md` and spawn the three independent read-only passes in parallel (Pass A: semantic duplication & abstractions; Pass B: algorithms, data structures, ownership/RAII & bounds; Pass C: nested layout, entrypoints, boundary enforcement & hygiene triage). Run sequentially only if no subagent tool is available.

### Phase 3: Spot-verify and present one plan

1. Re-read every cited `file:line` from Phase 0 and Phase 2 yourself. Drop unverified, speculative, or style-only claims.
2. Before proposing any delete or move, verify references across code, config, CI, docs, strings, and scripts (`lsp` `references` or `grep`), and check `git log --follow` (or mtime for untracked).
3. Read every file before you call it junk. A name (`_final`, `_v2`, `copy`, `old`, `tmp`) is a reason to look, never a verdict, and "nothing references it" says nothing about a note. Diff version piles. Content that exists nowhere else (a date, decision, contact, rate, or function) makes the file a `keep`, or a `consolidate` into the live file that owns the topic.
4. Present one ranked plan table in the reply: `id | area | paths | evidence | action | risk | pin`. Actions are `delete`, `git mv <dest>`, `consolidate`, `fix-ownership/bounds`, `add-boundary-enforcer`, `ignore`, or `keep`. Group related scratch/probe items into one row.
5. Stop and wait for approval. Make zero edits before the user approves. When the user already waived approval, steps 1 to 3 still apply.

### Phase 4: Ordered, pinned apply waves (on approval)

Act on approved rows only, verifying the pinned test/build check after each wave:
1. **Wave 1 (safe deletions and sprawl):** `git rm` dead/throwaway tracked files. In the reply, list each deleted file with any unique content it held and where that content is now. Never delete untracked operator work without explicit yes; on a yes, move it to a dated folder in the OS temp directory and print that path unless told to delete permanently.
2. **Wave 2 (local ownership, bounds, and efficiency fixes):** fix RAII/scope-bound release, remove hidden mutable globals, add explicit bounds, and replace hot-path inefficiencies without changing behavior.
3. **Wave 3 (semantic consolidation and layout moves):** merge duplicate implementations, collapse pass-through wrappers, and reorganize nested folders with `git mv`, updating every caller, config, and doc reference in the same wave (zero compatibility shims). Measure pre/post LOC and verify equivalence.
4. **Wave 4 (prevention):** wire approved native boundary enforcers (`references/engineering-standard.md`) into existing CI/hooks and refresh `AGENTS.md` placement rules via `read skill://init/SKILL.md`.
5. Re-run `sprawl.py` and the repo's verification command; report before/after counts.

## Placement while working

Follow `references/layout-standard.md`:
- Scratch scripts, probes, traces, and dumps go in the OS temp directory from the first command.
- Edit existing files in place; never write `_v2`, `_final`, `_fixed`, or `_copy` siblings.
- Summaries go in the reply; create a report or notes file only when asked.
- Before creating any tracked file, name who runs or reads it next week; otherwise put it in the OS temp directory.

## Handoffs and skill template

- Numeric ceilings (CCN, cognitive complexity, nesting, formatter drift, per-language linters): use the **deslop** skill.
- Comment/docstring stripping: use the **no-comments** skill.
- Multi-candidate boundary redesign before code: use the **architect** skill.
- Stale README prose: use the **technical-writing** skill.
- Authoring new repo-hygiene or audit skills: follow `references/hygiene-template.md`.
