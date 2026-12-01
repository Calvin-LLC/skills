@../SOUL.md

Follow these shared rules when older personal instructions conflict. Keep non-conflicting personal preferences.

The skills name OMP tools. Use Claude Code's native tools for equivalent operations. Report a limitation when no equivalent exists.

Resolve `skill://<name>` to `skills/<name>/SKILL.md` in this repository. Resolve `skill://<name>/<path>` beneath that skill's directory. Read these local files instead of passing the URI to Claude's tools.

The native hooks read this repository's `rules/*.md`. They check tool calls before execution and the final assistant reply before stopping. Pushes and commit-body exceptions request explicit approval. Other matching tool calls are denied with the rule's explanation. Reply checks request a corrected response. These are conditional reminders, not evidence that the described operation happened.
