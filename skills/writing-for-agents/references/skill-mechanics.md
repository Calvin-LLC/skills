# Skill mechanics

Skill-specific rules supplementing `SKILL.md`: frontmatter, auto-routable versus hidden invocation, cross-skill reachability, and router skills. General writing levers live in `SKILL.md`.

## Frontmatter and size budget

Every skill lives at `skills/<name>/SKILL.md` with valid YAML frontmatter:

- `name` matches the directory name.
- `description` is quoted when it contains `: ` or leading YAML indicator characters.
- Omit `version:` fields; git records history.
- Keep `SKILL.md` at or under 8,000 UTF-8 bytes. Push branch-specific steps, examples, and formats into `references/*.md` or `playbooks/*.md` behind context pointers.

## Invocation: auto-routable vs hidden

Two choices trade the two loads in "The two loads" in SKILL.md:

- **Auto-routable (model-invoked):** omit `disable-model-invocation`. The `description` sits in the agent's catalog on every turn, so the model can invoke the skill on its own and the user can still type `/<name>`. You pay permanent context load for autonomous discovery. Write a model-facing description carrying distinct trigger branches and one anti-trigger where sibling skills could collide, following "Context pointers" in SKILL.md.
- **Hidden (user-invoked):** set `disable-model-invocation: true` and start `description` with `Manual only.`. OMP and Antigravity keep hidden skills out of the model's catalog until the user types `/<name>`; Muse Code still loads hidden skills into its catalog and routes on their description, so the `Manual only.` prefix keeps Muse from auto-invoking them. You pay zero context load in harnesses that hide them, in exchange for human cognitive load (the user must remember the skill exists). Write a brief human-facing summary instead of auto-routing trigger lists.

Pick auto-routable only when the agent must discover the skill without being asked. If the skill only runs when named by the user, make it hidden.

## Cross-skill reachability and shared references

- Reach files in another skill with `read skill://<name>/<path>`. Never climb out of a skill with `../<name>/`: OMP's `skill://` resolver rejects `..`.
- Do not assume a hidden skill (`disable-model-invocation: true`) can be auto-invoked by another skill by name. Across harnesses that omit hidden skills from the model's catalog, a skill that wants another hidden skill's guidance must instruct the agent to `read skill://<name>/SKILL.md` (or the exact `skill://<name>/references/<file>.md`) directly.
- Shared reference needed by two or more skills stays in one source of truth: house it under one owning skill's `references/` directory and point callers at it with `read skill://<owner>/references/<file>.md`, or place it in a repo-level doc outside individual skills. Never duplicate reference text across skills.

## Splitting by invocation and router skills

- **Split by invocation** only when a distinct leading trigger deserves autonomous discovery on its own and justifies permanent catalog context load. Otherwise keep the branch as a disclosed file inside the parent skill.
- **Router skills:** when hidden skills multiply past what a person can easily remember, one hidden router skill (or playbook index) can list them and the condition for each, pointing at `/<name>` or `read skill://<name>/SKILL.md`. That trades many small cognitive-load entries for one entry point while keeping zero always-on catalog bloat.
- **Repo-hygiene and audit skills:** for any skill that inspects, audits, organizes, or cleans a repository, follow `skill://tidy/references/hygiene-template.md`.
