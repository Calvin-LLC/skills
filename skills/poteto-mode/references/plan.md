# Plan

Produce a phased implementation plan grounded in the **Non-negotiables** section of `SKILL.md`. The plan is the deliverable; do not implement. **Delegate plan structure, premise verification, vertical slicing, spec tracing, and task acceptance criteria to `read skill://writing-plans/SKILL.md`.**

Open a `todo` list with one item per step below:

1. **Triage.** Skip the plan when the change is one or two files with an obvious approach; say so and stop. Plan when the change spans three or more files, introduces architecture, has competing approaches or unclear scope, or the user asked for one.
2. **Re-read Non-negotiables.** Read `SKILL.md` (Non-negotiables, Autonomy, Playbooks) and `read skill://writing-plans/SKILL.md`.
3. **Scope and constraints.** State scope and constraints in one paragraph. Settle empirical forks by prototype first (`playbooks/prototype.md`); ask through the **grill-me** skill only for product or preference calls no run can settle.
4. **Explore in subagents.** Delegate codebase exploration to default-model subagents so raw dumps stay out of the main thread; collect file pointers, conventions, dependencies, and entry points.
5. **Write the plan.** Follow `skill://writing-plans/SKILL.md`. For runtime verification of UI/visual changes, include `read skill://gemini-vision/SKILL.md` alongside live surface checks; for performance targets, cite the **benchmark-checklist** skill. For phases that edit a skill, point at `playbooks/authoring-a-skill.md`. In implementation guidance, name the applicable poteto-mode skills (**how**, **grill-me**, **unslop**, `read skill://show-me-your-work/SKILL.md` for large auditable runs, and `playbooks/committing-on-main.md`).
6. **Hand back.** Summarize phases, scope boundaries, applicable skills, and verification, then stop so the user decides when implementation starts.
