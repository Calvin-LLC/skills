# Repo-hygiene skill template

Standard 6-part architecture for every skill that inspects, audits, organizes, or cleans a repository. Follow `skill://writing-for-agents/SKILL.md` and `skill://writing-for-agents/references/skill-mechanics.md` alongside this template.

## 1. Zero repo-local scratch

- Write all intermediate outputs (inventories, packets, ledgers, traces, transcripts, draft briefs) to the OS temp directory (`tempfile.gettempdir()` / `os.tmpdir()`) or an out-of-repo user state directory (`~/.agents/state/<skill>/<repo-slug>/`).
- Never create `.arch/`, `.tmp/`, `.audit/`, or root scratch files inside the target repository, and never instruct agents to edit a target repo's `.gitignore` to hide skill artifacts.
- Never hardcode a POSIX-only temp path in skill markdown; say "the OS temp directory".

## 2. Never vendor checker scripts into target repos

- Execute skill-owned scripts read-only directly from the skill installation (`python <skill-dir>/scripts/<tool>.py --root <repo>`).
- Do not copy helper scripts or baseline JSON files (such as `sprawl.py` or `.sprawl-baseline.json`) into target repositories.
- When durable enforcement belongs in the target repo, wire the target stack's native compiler, linter, formatter, or boundary checker (`skill://tidy/references/engineering-standard.md`) into its existing CI/hook runner instead.

## 3. Layer-1 silent mechanical pre-flight

- Run deterministic, read-only native tools first (git status/history, repo linter/typechecker/formatter, plus global read-only helpers like `sprawl.py` or `hotspots.py`).
- Capture raw command output in the OS temp directory so noisy inventories never pollute the repo or flood context.
- Never treat an `ERROR` or missing tool as a pass; report `"not measured"` with the exact cause or install command.

## 4. Layer-2 parallel AI-semantic passes

- Follow mechanical pre-flight with focused, disjoint read-only semantic passes (parallel subagents when available) grounded in `skill://tidy/references/engineering-standard.md`.
- Give each pass a strict JSON output contract requiring live `file:line` citations read directly from source, never guesses from filenames or grep counts alone.
- The coordinator spot-verifies cited files, deduplicates across passes, and drops weak or speculative findings before reporting.

## 5. Prevention through `init` and native gates

- Durable layout, placement, and verification rules belong in the repo's `AGENTS.md` (via `/init`) and native executable checks (compiler warnings, boundary linters, pre-commit/CI), not recurring manual cleanup runs.
- Keep one source of truth per rule: point skills at `skill://tidy/references/engineering-standard.md` and `skill://tidy/references/layout-standard.md` instead of copying checklists across skills.

## 6. Read-only audit to ordered, pinned apply waves

- Default mode is read-only audit and a single ranked plan table in the reply; edit nothing until the user approves (or explicitly requests apply mode).
- Before moving or refactoring code, pin behavior with an existing test suite, snapshot, or equivalence check (lint/typecheck alone is not a pin).
- Apply approved changes in small, behavior-preserving, revertable waves: (1) safe deletions and dead weight, (2) ownership/bounds/bug-free local fixes, (3) semantic consolidations and layout moves (`git mv` + caller updates in the same wave, zero compatibility shims). Never delete untracked user work without explicit approval.
- Keep `SKILL.md` <= 8,000 UTF-8 bytes, push detailed rubrics into `references/*.md`, use `skill://<name>/<path>` for cross-skill links, and pass `python scripts/check_skills.py`.
