### Pause safely

**You own a clean stop. Leave a checkpoint a cold-start agent can resume from.** For "pause safely", "I need to go offline", "restart", or "board my flight", and when context is about to compact or summarize. This is explicit only. On "keep going", "going to bed, keep going", or "don't stop", do not pause. Those mean continue, and Autonomous run already checkpoints per iteration.

1. Stop at a safe boundary. Finish the current atomic step or back out of it. Never stop mid-edit in a known-broken state. Start nothing new, and cancel any nested subagents.
2. Don't cross an irreversible line to pause. No PR and no push unless you already had one out. A pause commit stays on the current `main` checkout.
3. Make the work durable. Commit uncommitted edits as one clear `wip:` commit on the current branch so nothing is lost. If the tree is broken, say so in the subject line and in the reply.
4. Write the resume note off-context. Start with the current date and time plus a staleness warning: every claim was true when written, so verify live git, PR, and issue state before acting. Capture intent, what you were doing, progress and what's verified, current state, next steps, key files, gotchas, and a **Suggested skills / playbook** section so the cold-start agent loads the right workflow immediately. Redact any API keys, tokens, passwords, or PII before writing. Point at existing artifacts (plans, ADRs, commits, or a show-me-your-work trail) instead of duplicating them. Write outside the repo (`<scratch>/<slug>-resume.md`); note that the OS temp directory can be cleared across reboots or harnesses, so use a durable off-repo scratch path for multi-hour, reboot, or cross-harness handoffs. The same off-context resume note also serves mid-phase side-task forks or cross-harness handoffs without stopping the current session.

#### Choosing a context move at a phase boundary

At the gap between two phases (never mid-phase, where compaction loses the thread), walk this ordered tree top to bottom and take the first **yes** (every move after Continue trades full primary context for a lossy summary):

1. **Continue.** Stay in the current session when the next phase needs this phase verbatim (for example, grilling into implementation) and enough context window remains.
2. **Clear.** Start a fresh empty session when the prior context (exploration, dead ends) is disposable and irrelevant to what comes next.
3. **Handoff.** Write the step 4 resume note when context must travel: switching harnesses, moving to another repo/directory, handing off to a person, or forking a side task mid-phase.
4. **Subagent.** Delegate to a fresh-context subagent when the next step is tightly scoped enough to run unattended (such as review or verification).
5. **Compact.** Compress context with a focus hint when context is relevant, stays in the same harness and repo, and needs ongoing steering.

**Reply:** where you are in the loop, what's on disk versus still in your head (paths, no diff dumps), the commits you made and whether the tree is clean, and the first action on resume. This is a pause, not a final report.
