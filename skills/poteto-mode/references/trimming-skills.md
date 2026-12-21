# Trimming skill tokens

For "reduce tokens in the skills" or removing a behavior from a skill. **Delegate pruning, pointer mechanics, and blinded ablation rules to `read skill://writing-for-agents/SKILL.md` and `read skill://writing-for-agents/references/ablation-audit.md`.**

Poteto-mode checks for token trims:

- Remove a behavior by deleting the sentence that asks for it; do not replace it with a "never X" negation.
- Measure UTF-8 bytes and words before and after over every touched file and report both.
- Prove each cut on one real task before and after; revert any cut that changes behavior.
- Port cuts by hand on local skills that diverged from upstream instead of re-importing wholesale.
