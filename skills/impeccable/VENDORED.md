# Vendored copy of impeccable

- Source: [pbakaus/impeccable](https://github.com/pbakaus/impeccable) by Paul Bakaus, at commit `df119e7`: the build under upstream's `.omp/skills/impeccable/` with the script path written as `.agents/skills/impeccable/`, plus the one-line Windows `certutil.exe` path fix from upstream commit `4290013a3` (`#2236`) in `scripts/impeccable.cmd`. Those commits are the only record of which upstream this is. The launcher reads the engine it downloads from `scripts/VERSION` and `scripts/engine-checksums.txt`; both come from upstream and are never edited by hand.
- License: Apache License 2.0. `LICENSE` and `NOTICE.md` are copied unchanged from the root of the upstream repository at commit `df119e7`. The two files `NOTICE.md` calls `skill/reference/ios.md` and `skill/reference/android.md` are `reference/ios.md` and `reference/android.md` here.
- Re-vendored by a three-way merge of the old and new upstream commits with the local changes below on top.
- Not copied: the six files in upstream's `.agents/skills/impeccable/agents/` directory (five `.toml` agent definitions and `openai.yaml`; absent from upstream's `.omp/skills/impeccable/`).
- To upgrade: fetch upstream's newest promoted stable skill release, diff its `.omp/skills/impeccable/` at the commit above against the new one, apply that with the local changes below kept, re-copy `LICENSE` and `NOTICE.md`, and write the new commit above.

## Local modifications

Changed by Calvin-LLC so the skill reads the same in every harness and on Windows:

- `SKILL.md`: shorter description, no frontmatter version, POSIX and Windows launcher instructions with retry-on-timeout handling, `Named structure is delivered.`, and the command table and launcher details moved into the two added files below.
- `reference/doctor.md`, `reference/hooks.md`: commands written as `<launcher> <verb>` referencing `reference/launcher.md`. `reference/hooks.md` also drops the Hermes plugin path and adds the PowerShell `$env:IMPECCABLE_HOOK_DISABLED='1'` form.
- `reference/new-work.md`: keeps the screenshot-fixtures sentence for when the app cannot run.
- `scripts/impeccable.cmd`: applies upstream commit `4290013a3` (`#2236`) calling `"%SystemRoot%\System32\certutil.exe"` by full path instead of bare `certutil`.

Command path only: every other reference file that invokes the launcher matches upstream's `.omp/skills/impeccable/` build with `.omp/skills/impeccable/` written as `.agents/skills/impeccable/`.

Added here, not from upstream:

- `reference/commands.md`, `reference/launcher.md`, and this file.
