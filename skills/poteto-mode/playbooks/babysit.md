### Babysit

**Delegate to `read skill://babysit/SKILL.md`.** That skill owns the complete babysit workflow (no-PR push-to-`main` watch, named PR or stack modes `drive`/`background`/`threads-only`/`check`, frontier rules, CI classification, Bugbot triage via `skill://babysit/references/bugbot-triage.md`, and merge-queue stacks via `skill://babysit/references/stacks.md`).

Poteto-mode routing boundaries:

- Ordinary work ships as commits on `main` via `playbooks/committing-on-main.md`; never open a PR just to babysit it.
- Driving a PR or stack ends at merge-ready; landing or merging an approved PR or stack routes to `playbooks/shipping.md`.
- Keep the turn alive per `playbooks/autonomous-run.md` step 2 during `drive` and `background` modes.

**Reply:** the mode, the frontier and its state with stack status as a table (PR, merge state, checks, verdict), what you fixed versus dismissed with reasons, what is pending, and what needs the human.
