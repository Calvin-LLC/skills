## Antigravity tool and path mapping

The skills name OMP tools. Use Antigravity's native tools for equivalent operations: `read_file` for `read`, `write_file` for `write`, `edit_file` for `edit`, `run_command` for `bash`, `invoke_subagent` for `task`, `update_steps` for `todo`, `ask_question` for `ask`, and reactive wakeup (end the turn while async tasks or subagents are still running) for `wait`. Report a limitation when no equivalent exists.

On Windows, `run_command` runs Windows PowerShell 5.1, not bash. Avoid `&&` and POSIX inline env prefixes (`VAR=val cmd`); use `;`, check `$LASTEXITCODE`, and use `$env:PUSH_APPROVED="..."; git push ...` for approved pushes.

Resolve `skill://<name>` to that skill's `SKILL.md` path from your loaded skill list (or `~/.agents/calvin-skills/skills/<name>/SKILL.md`). Resolve `skill://<name>/<path>` beneath that skill's directory. Pass local filesystem paths to Antigravity tools instead of `skill://` URIs.

Native `PreToolUse` and `Stop` hooks in `hooks.json` enforce `rules/*.md` on `run_command`, `write_file`, `edit_file`, and final replies. When a hook denies a tool call or requests a rewrite on stop, fix the cause named in the reason before continuing.
