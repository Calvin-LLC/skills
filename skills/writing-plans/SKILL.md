---
name: writing-plans
description: "Write an implementation plan from a spec or when the user asked for a plan, before touching code. Not for designing types, signatures, or module boundaries; use architect."
---

# Writing plans

Save to `docs/plans/YYYY-MM-DD-<feature-name>.md` unless the user named another path. Named acceptance criteria, or write them. Follow an architecture decision already in the repo. Do not invent `docs/adr/` or a triage ceremony to satisfy this skill.

Stay read-only until the plan is written. Independent subsystems get separate plans.

**Check the brief's premises first.** A pasted brief or another model's reply can name editions, categories, files, or standards that do not exist. Before mapping tasks, grade each factual claim against a primary source (the owning project's own page, the repo at its upstream tip) and put a `claim | verdict | source` table at the top of the plan. Drop or re-scope any task built on a false claim, and tag secondary-only facts `[secondary]`. Grade a reviewer's critique of the plan the same way, against the repo and a throwaway repro, before applying it: apply the true points and say which were wrong.

**Save the plan in the repo that owns the work.** If the target path is a symlink or a gitignored link into another repo, resolve it (`readlink -f`, `git rev-parse --show-toplevel` there) and run `git fetch` plus `git status -sb` in that repo first: a detached or behind checkout hides newer upstream work the plan must start from. Put the plan under that repo's `docs/plans/`.

**Order.** Draw the dependency graph first. Implement bottom-up so later tasks only use things that already exist.

**Slice vertically.** One task is one working path (schema + API + UI for that path), not "all of the database, then all of the API." A restructure that makes the change easy is task 1. A wide refactor (one mechanical change that breaks many call sites at once) cannot land as one slice: add the new form beside the old, migrate callers in batches that each stay green, then delete the old form.

**Map files** before tasks: create / modify, each with a path, plus the end-to-end run that proves each path. Follow the repo's existing file shapes. Copy the spec's project-wide requirements (versions, dependency limits, naming rules) verbatim once at the top; every task inherits them.

**Trace the spec.**

| Requested behavior | Task | Verification (end-to-end run on the real path) |
|---|---|---|
| `/login` is the real entry | Tasks 1-2 | Playwright login |

For a user-facing app, list the real routes. No marketing-page stand-ins.

Verification is an end-to-end run along the real user or runtime path, with each step measured. A plan adds no unit or mock test files; where the repo's only seam is a unit test, name the end-to-end run to build instead.

Each task:

- **Files:** exact paths
- **Acceptance criteria:** observable bullets, each checked on the running system
- **Dependencies:** earlier task numbers, or none
- **Interfaces:** names and signatures it uses from earlier tasks and exposes to later ones, exact
- **Steps:** the actual code or command, ending with the end-to-end run of the real path and the expected result of each step. When an acceptance check runs a script, write its exact command line (arguments, exit codes) in the plan. A check that spans two files (a packet against a ledger) cannot work until the signature says which file each argument names.

When a task adds a validator or gate, its acceptance lists one input per rule that must make it exit non-zero, taken from real data with one field mutated. A gate with only a passing case proves nothing, and a format-only gate passes fabricated content: if the gate guards evidence, quotes, or counts, make it compare them with the source. Derive expected outputs in every end-to-end verifier from an independent source of truth (known-good literals, worked examples, or the spec), never by recomputing them with the same formula or helper as the implementation. When an end-to-end run stands in for a third-party boundary, ground the stand-in in recorded real responses or a contract check so it cannot drift into shapes the real service never emits.

Split a task that touches two subsystems, needs more than one session, or has an "and" in the title.

No placeholders: no TBD, "add validation", "similar to Task N", or "implement the feature." Repeat the code if a later task needs it.

Checkpoints after every 2-3 tasks (build, then the user-visible path run end to end). Before handing over, check that every name and signature matches across tasks. End with risks and open questions, or "None."
