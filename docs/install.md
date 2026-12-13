# Install details

The [README](../README.md#install) has the commands. This page says what each one puts on your machine.

## OMP plugin

`omp plugin install github:Calvin-LLC/skills` installs a copy of this repository's `main`. `omp plugin list` then shows `@calvin-llc/skills`. The copy stays at the commit you installed until you run `omp plugin upgrade @calvin-llc/skills`. Start a new session to see the skills.

The plugin gives OMP every skill in `skills/`. A skill whose description starts "Manual only." loads only when you type `/skill:<skill>`.

The plugin also gives OMP the stream rules in `rules/`. Each one interrupts the agent on one thing:

| Rule | Interrupts |
|---|---|
| `no-unapproved-push` | A push without approval |
| `single-line-commit` | A commit with a body |
| `no-root-git-add` | `git add` of the whole tree |
| `no-sprawl-files` | A throwaway file name |
| `no-code-comments` | A new code comment |
| `no-em-dash` | An em dash in a reply |

To turn a rule off, add its name to the `ttsr.disabledRules` setting.

### Add `SOUL.md` to OMP

The plugin does not install `SOUL.md`, my working rules for every session and subagent. The installer does. It replaces a `~/.omp/agent/RULES.md` that already exists, so back yours up first.

```bash
git clone https://github.com/Calvin-LLC/skills
cd skills
sh install.sh        # Windows: powershell -ExecutionPolicy Bypass -File install.ps1
omp config set skills.enableAgentsUser false
```

The installer links every skill into `~/.agents/skills`, a folder that OMP also reads. The last command turns that folder off in OMP, along with any other skill you keep there. Without it, OMP lists a skill twice when the plugin and the installed copy are at different commits.

## The installer

`install.sh` and `install.ps1` clone this repository to `~/.agents/calvin-skills`, or update the copy there with `git pull --ff-only`. They link every skill into `~/.agents/skills` and `SOUL.md` into `~/.agents`. Then they set up each harness that is installed, which means its config folder already exists. Install a harness later and run the script again.

The installer replaces files without asking. Back up your own copies first.

| Harness | Config folder | Skills | `SOUL.md` and rules |
|---|---|---|---|
| OMP | `~/.omp/agent` | From the plugin. The installer links none. | `SOUL.md` as `~/.omp/agent/RULES.md`, which OMP reads in main sessions and subagents. Every `rules/*.md` into `~/.omp/agent/rules/`. OMP uses the linked copy of a rule in place of the plugin's. |
| Pi | `~/.pi/agent` | Reads `~/.agents/skills` | `SOUL.md` in `~/.pi/agent` |
| Prime Agent | `~/.prime/agent` | Reads `~/.agents/skills` | It has no rules folder, so both scripts write `~/.prime/agent/AGENTS.md` on every install: `SOUL.md`, then each rule's text under a `## <rule name>` heading. The file is replaced, never edited. |
| Claude Code | `~/.claude` | Linked into `~/.claude/skills` | None |
| Codex | `~/.codex` | Linked into `~/.codex/skills` | None |
| Muse Code | `~/.config/muse` | Linked into `~/.config/muse/skills`. When the `muse` CLI is on `PATH`, the scripts also enable every skill. | `SOUL.md` as `~/.config/muse/AGENTS.md` |
| Antigravity CLI | `~/.gemini/config` | No links. The scripts add the installed copy's `skills` folder to `~/.gemini/config/skills.json` and keep every entry already in that file. | `SOUL.md` as `~/.gemini/config/AGENTS.md`. Every `rules/*.md` into `~/.gemini/config/rules/`, each loaded as an always-on rule (`trigger: always_on`). |

More about what the scripts do:

- A file already at one of the `SOUL.md` paths is replaced.
- Both scripts delete any folder that has a skill's name in the skill directories before they link the new one. A Muse Code folder that Muse manages is updated through `muse skills update` and `muse skills install`, never deleted.
- Pi and Prime Agent read `~/.agents/skills` and OMP gets its skills from the plugin, so the scripts remove the links an earlier version made in `~/.pi/agent/skills` and `~/.omp/agent/skills`.
- Antigravity CLI gets no links because on Windows it does not load a skill through a junction, the kind of link `install.ps1` makes.
- In Muse Code, a skill marked `disable-model-invocation: true` stays loadable. Its description starts "Manual only." so the model loads it only when you name it.
- A skill removed from this repository leaves every harness on the next install: both scripts delete its link, and ask Muse Code to uninstall the copy it made from this repository. Antigravity CLI reads the installed copy's `skills` folder, so the skill leaves it when that copy updates.
- A rule removed from this repository loses its link on the next install.
- `install.sh` honors `CLAUDE_CONFIG_DIR`, `MUSE_CONFIG_DIR`, and `CODEX_HOME`. `install.ps1` uses the default paths.

## From a checkout

`install.ps1 -Source .` (`sh install.sh --source .`) updates the installed copy from that checkout's `main` and enables the repository's git hooks. After that, each commit on `main` syncs the installed copy. The installer refuses to update a copy with uncommitted changes. `-Stash` (`--stash`) sets them aside in a git stash first.
