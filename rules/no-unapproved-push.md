---
description: A push carries the operator's approval or waits for it
condition: '(?<!\bPUSH_APPROVED=\\?["'']?[^\s"''\\][^\n;&|]*|\$env:PUSH_APPROVED\s*=\s*(?:\\?"[^"\n;&|]*[^\s"''\\;&|][^"\n;&|]*\\?"|''[^''\n;&|]*[^\s"''\\;&|][^''\n;&|]*''|[^\s"''\\;&|]+)\s*;\s*)\bgit(?:\s+(?:-[cC]\s+(?:\\?"[^"]*"|''[^'']*''|\S+)|--[\w-]+(?:=\S+)?))*\s+push\b'
scope: "tool:bash"
interruptMode: tool-only
repeatMode: always
---

This push carries no approval, so it was cancelled. The operator approves a push by asking for it ("push it", "push and babysit", "make sure it's live") or by a yes to your question. One approval covers every fast-forward push of that piece of work, in this session and in any subagent whose brief quotes it; the operator invoking `skill://babysit` is such an approval. A force push, or a push of other work, needs its own.

- Approved: run the push again with the operator's words in front: `PUSH_APPROVED="push it" git push origin main` (PowerShell: `$env:PUSH_APPROVED="push it"; git push origin main`). A marked push is not interrupted. Keep `;`, `&` and `|` out of the quote.
- Not approved: do not push. Show the commits that are ready and ask.
- The command does not push (the words sit in a search pattern or a message): run it again unchanged.

`skill://commit` holds the full rule.
