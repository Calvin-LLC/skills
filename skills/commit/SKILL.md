---
name: commit
description: "Use before making any git commit: one major feature per commit on main, a one-line message with no body, never push without explicit user approval."
---

# Commit

Git is source tracking and a restore point. Work on `main`, in the folder the user has open. Create no feature branch, pull request, or `git worktree` unless the user named one: a side worktree hides changes from the folder the user watches. Run `git worktree list` first; if cwd is a linked worktree, work in the primary folder (a read-only baseline worktree for before/after receipts is the one exception).

## When to commit

One commit is one major feature, one bug fix, or one coherent restore point. Do not mix unrelated work or sprinkle micro-commits through an unfinished change. Finish the unit, prove it locally, then commit.

## Steps

1. Infer paths or extra instructions from the prompt.
2. Inspect changes (`git status` and `git diff` on target paths; read untracked files). Leave unrelated scratch, log, or report files out of the commit, and delete them only if you made them.
3. Confirm the set is one feature; split if not. If `git status` is clean and `HEAD` already holds the work, make no commit: name the commit and offer a split.
4. Confirm local proof exists for this unit: the project's real tests run on a fresh build of this tree. If not, test first.
5. **OMP sessions (`eval` with `commit.enabled`, default on):** use the `eval` `commit` prelude (`d = await commit.draft()`, or `await commit.draft("self")` / `await commit.draft("SubagentName")`, and `repo="../other"` for another checkout). It attributes changed lines from `HEAD` to the agent that wrote them and preselects only in-scope edits, leaving other agents' staged and unstaged work untouched. Run `await d.show()` when the summary lists partial or review (`?`) items; use `await d.take(...)` for unrecorded edits from formatters or codegen you ran, `await d.drop(...)` or `await d.only(*globs)` to keep one feature per commit, and `await d.diff()` to inspect the candidate patch. Commit with `await d.commit("<subject>")` passing only the one-line subject (no `body`, no `fixes`, and never `no_verify=True` / `noVerify: true` unless explicitly asked). Users can also invoke `/commit [instructions]` to pre-draft this agent's edits. `commit.draft()` refuses during merge, rebase, cherry-pick, revert, `git am`, or unresolved conflicts: use Step 6 there.
6. **Non-OMP agents (such as Antigravity) or when `commit.enabled` is off / in a git operation:** stage only this unit by explicit path; never `git add -A` or `git add .` at repo root (`git add -A -- <explicit paths>` is fine). Ask if extra files are ambiguous. Never `git add` a file with uncommitted work that is not yours (see Mixed worktrees). After `stash pop` or a merge, run `git reset -q` before staging. Read `git diff --cached --name-only` as its own call to verify only this unit is staged, then run `git commit -m "<subject>"` as a separate call with one `-m` and no body. Never chain add, commit, and push.
7. If a hook rejects the commit, nothing landed: fix the cause, restage or redraft, and commit again. Never bypass hooks with `--no-verify`.
8. Do not push here; Push below says when pushing is allowed.

## Message

`<type>(<scope>): <overview>`

- `type` required: `feat`, `fix`, `docs`, `refactor`, `chore`, `test`, `perf`.
- `scope` optional: short noun (`api`, `ui`, `nav`).
- Overview required: one line, imperative, <= 72 chars, no trailing period.
- No body: no second line, paragraph, bullet list, or recap. Write a body only when the user asks for one in so many words.
- No breaking-change markers, footers, `Fixes`, or `Signed-off-by`. No decorative emoji. Apply the **unslop** skill.
- Assert only what the diff proves: name what landed, not claims or touched files.

Good: `feat(nav): load spot HTML from the summary endpoint`
Bad: a paragraph of what you thought about, or a list of every file.

## Mixed worktrees

In OMP sessions, `commit.draft()` isolates your hunks in a private index automatically (use `d.show()` and `d.take()`/`d.drop()` on review units). In non-OMP harnesses or when unrecorded hunks mix in one file, never `git add <file>`: review the staged diff hunk by hunk and read `references/mixed-worktree.md` to split by `-U0` hunk or rebuild the staged blob from `HEAD`.

Whenever uncommitted work stays behind, prove the staged tree, not the worktree: clone `HEAD` to a scratch dir outside the repo, apply `git diff --cached`, and run the project's gate there. CI builds the committed tree.

## Checkpoint on order

When the user orders the whole dirty tree committed (hard stop, "make a clean tree", pre-restart checkpoint), commit rather than refuse or re-ask, whoever wrote the changes. Never as one mixed commit: land verified unit(s) as normal feature commits first, then remaining paths in one `chore(wip): ...` commit labeling unreviewed parallel state. Take the checkpoint BEFORE the window starts.

A dirty submodule gets its remainder committed as `chore(wip)` in the child, leaf pushed first, then the gitlink bumped (`references/submodules.md`). A stash is not a checkpoint.

An explicit order for one simple commit of the whole tree overrides the split: make one single-line commit without re-asking, then name in the report what unrelated work it swept in.

## Push

**Hard rule: push only work the user approved for pushing.** Approval is asking for the push ("push it", "push and babysit", "make sure it's live") or a yes to your question. One approval covers every fast-forward push of that work until done, follow-up fixes included, in this session and in any subagent whose brief quotes the user's words. Invoking the **babysit** skill is approval for the branch it watches. Ask first for a force-push, history rewrite, different work, or work that grew past approval. "Commit it", "merge it", "keep it", "remove it", and "revert it" are not approval to push. Without approval, commit locally, show what is ready, and ask. Never push while a plan is under discussion or before real tests pass locally.

Hooks block an unmarked push. Prefix the user's words: `PUSH_APPROVED="push it" git push origin main` (PowerShell: `$env:PUSH_APPROVED="push it"; git push origin main`). Subagents quote them from their brief; never mark an unapproved push.

Before any push, read `.github/workflows/*.yml` (or equivalent) for a trigger on the target branch. If a push deploys, publishes, or runs against production:

- Unless the user said "push", state the coupling in one line first: "this branch auto-deploys on push, so committing is local but pushing is live. Say the word."
- A red gate job on the same branch is not a safety mechanism: it vanishes when someone fixes the unrelated job.
- Propose weakening the pipeline to an explicit dispatch-triggered deploy.

## Read when the case applies

- Hundreds of dirty paths, squashing/re-grouping commits, or undoing a push: `references/history.md`.
- Submodules or gitlinks (leaf repos push first): `references/submodules.md`.
- Credentials, sessions, or databases (even in a private repo): `references/shared-data.md`.
- Removing worktrees or replaying side branches: `references/worktrees.md`.
- Proof resting on build logs, prebuilt binaries, or `.ps1` files: `references/local-proof.md`.
- Consolidating a folder into a standalone pushable repo: `references/standalone-repo-consolidation.md`.
