---
name: no-prose
description: "Manual only. Load it when the user names this skill or types /no-prose. Audit unstructured agent-facing prose, replace enforceable rules with code, types, lints, or checks, and prune surviving text by blinded ablation."
disable-model-invocation: true
---

# No prose

Audit unstructured agent-facing markdown in scope, replace mechanically enforceable rules with executable code, types, lints, hooks, or end-to-end checks, and keep only prose that proves its value under blinded ablation.

Scope defaults to the repository root, or to the directories and files the caller names. Use the **correct** skill to work bottom-up from repeated mistakes, the **repo-retro** skill to measure session tool-call waste, and `read skill://writing-for-agents/SKILL.md` for authoring levers. This skill audits existing prose top-down, encodes what can be checked first, and ablates what survives.

## 1. Inventory and classify

List every unstructured agent-facing file in scope, including `AGENTS.md`, `SOUL.md`, `rules/`, `skills/`, harness instruction files, and architecture or spec docs. For multi-file audits, record each file's byte size and total bytes before and after edits.

Classify each individual claim, not just whole files, into one of three buckets:

- **Already known or noise:** restates code, types, scripts, configs, existing checks, or model defaults.
- **Mechanically enforceable:** can become architecture, a type, a lint or hook, or an end-to-end check.
- **Irreducible judgment call:** taste, trade-offs, or operational and policy guardrails that no automated check can replace.

## 2. Enforce first and delete dead prose

Apply the **correct** skill before ablating any prose:

1. Delete claims that restate code, types, scripts, configs, or rules an existing linter, hook, or check already enforces.
2. Convert remaining mechanically enforceable claims in scope into architecture, types, typed APIs, lints or hooks whose errors name the replacement, or end-to-end checks. Prove each new check fails on a real violation, then delete the replaced prose completely. Leave no duplicate prose beside the check.
3. Never delete an operational, runtime, or security guardrail based on a speculative sketch for code you did not inspect or edit. Keep operational, risk, and policy guardrails until real enforcing code exists and passes verification.
4. Shrink always-on root files (`AGENTS.md`, `SOUL.md`) to concise survivors that checks cannot catch. Keep task-specific judgment calls in on-demand skills or disclosed references behind pointers instead of always-on root files.

If zero prose survives Step 2, or if you are reviewing a single short file whose only survivors are concise unencodable operational or policy guardrails, stop here and reply concisely without adding an ablation section or byte-count ceremony. When the caller only asked for an audit and pruned files across multiple docs, close with a brief next-step pointer to Step 3 for the surviving prose instead of padding the reply with an unrun plan.

## 3. Run a blinded ablation eval on surviving prose

Read `skill://poteto-mode/playbooks/eval.md` for blinding and grading hygiene whenever surviving prose remains to justify.

1. Pick 1 or 2 representative real tasks from the repository, each with an objective rubric and automated probe or end-to-end checks.
2. Pre-register the prune rule before running any arm. For example, drop the larger prose set unless its median beats the smaller set by at least 2 points with no probe regressions.
3. Run 3 fresh isolated replicates per condition on clean commits (using `task` with `isolated: true` when `task.isolation.enabled` is on, or sanitized scratch workspaces in the OS temp directory at defaults) that differ only in the prose under test:
   - **Condition A:** full current instructions and skills.
   - **Condition B:** domain-only instructions.
   - **Condition C:** minimal root instructions only, with zero skills and zero extra docs.
4. Audit every run's raw transcript via `python skill://recall/scripts/sessions.py list` and `transcript --session <id>` (or `calls --session <id> --children`) for actual file opens and leaks. Distinguish files the agent actually opened from files merely sitting in the system prompt, and flag any cross-condition read of git history, sibling branches, or other runs.
5. Grade blinded diffs and built artifacts only. Strip branch names, commit SHAs, and agent notes before grading. Score with automated probe checks first, plus a separate judge model from another vendor where judgment is needed, counterbalancing order for pairwise comparisons.

## 4. Report, prune by the rule, and encode failures

1. Report the scorecard across Conditions A, B, and C with medians, replicate spreads, probe pass rates, and byte sizes before and after.
2. List every doc and skill that was never opened, every leak or blinding defect found in transcripts or artifacts, and every case where extra prose helped or hurt.
3. Delete every doc, rule, or skill that fails the pre-registered prune rule. Never rationalize keeping prose that missed the bar.
4. Convert every recurring failure mode seen across replicates into a type, lint, hook, or end-to-end check instead of adding new prose.
