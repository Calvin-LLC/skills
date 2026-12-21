### Committing on main

Invoked at the end of every other playbook that produces code. **Delegate commit, staging, message format, mixed-worktree, and push-approval rules to `read skill://commit/SKILL.md`.**

Poteto-mode additions:

- **Isolation.** Parallel workers write to their own scratch dirs, not to git branches. Land accepted work onto `main` as sequential commits. Handoff worktrees created by an orchestration tool are spawn plumbing, not feature branches, and do not get PRs.
- **After an approved push, watch CI if `.github/workflows/` exists.** Follow the no-PR push-to-`main` watch in `read skill://babysit/SKILL.md`.
- **Subagent handback.** A subagent that finishes code runs `grill-me` review when the design is contested, **unslop**, and **no-comments**, returns the commit SHAs, and does not open a PR.
