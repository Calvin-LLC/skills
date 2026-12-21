# Vendored copy of Orca's bundled skills

Covers `skills/orca-cli/` and `skills/orchestration/`.

- Source: [stablyai/orca](https://github.com/stablyai/orca) (MIT), the two stubs under `skills/` at commit 5b253d3. Local change: trimmed both frontmatter `description` fields to shrink always-on catalog bytes while preserving the boundary between `orca-cli` (worktrees, terminals, browser, one-way handoffs) and `orchestration` (supervised workers returning results), and replaced one em dash in each body. Re-apply the description trim when upgrading.
- Each `SKILL.md` is a discovery stub. The usage guide is printed by the installed binary (`orca skills get orca-cli`, `orca skills get orchestration`), so it always matches the Orca version that runs the commands. Do not paste that guide into these files.
- Needs the `orca` CLI on `PATH` and the Orca app running. Without Orca the skills do nothing.
- To upgrade: run `orca skills install --skill orca-cli --skill orchestration --local` in a scratch project, diff the result against these two files, and replace them. `orca skills update` only touches copies Orca installed itself, not these.
