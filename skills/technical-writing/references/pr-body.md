# PR body layout and visual choices

Skip preambles and keep prose tight. Use the project's domain language (`GLOSSARY.md` if present). Link long logs, SHA lists, and metric tables instead of pasting them.

## Template

```markdown
## Summary

<diagram, diff-sketch, or tree>

## Evidence

- **Before:** <screenshot, command output, or failing end-to-end run>
- **After:** <screenshot, command output, or passing end-to-end run>

## Merge Danger

**Door:** <one-way or two-way>

<optional: why reversal is cheap or costly>

**Blast Radius:** <one-word or short scope>

<optional: what breaks if this change regresses>
```

## Summary: pick the smallest clear visual

Pick the view that makes the core change obvious at a glance. Use one or a few; rarely use all of them. Place each visual right next to the short sentence it supports, and omit calls, files, props, or states that do not matter to the review.

- **Logic or algorithm** -> pseudocode:

```text
on(save)
  if content is unchanged
    return cached result
  write new content
  return fresh result
```

- **Runtime control flow** -> call tree:

```text
submitForm
  createSession
    persistPrompt
    launchAgent
  navigateToSession
```

- **UI structure, state, and module boundaries** -> component tree:

```text
<SessionPage> (apps/example/src/routes/session.tsx)
  useSessionEvents()
  <SessionToolbar>
    <RunSkillButton> (packages/ui)
```

- **File responsibility or broad refactor** -> shallow file tree:

```text
src/
├── commands/       # parses user actions
├── sessions/       # owns session state
└── transport/      # sends API requests
```

- **Component interaction, control flow, or state transitions** -> Mermaid (`sequenceDiagram`, `flowchart`, or `stateDiagram-v2`):

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant Daemon
    User->>UI: choose command
    UI->>Daemon: send expanded prompt
    Daemon-->>UI: stream result
```

- **Focused edit to an existing shape** -> unified `diff` matching the topic (component tree, file layout, call tree, or control flow):

```diff
 on(save)
-  write content
+  if content is unchanged
+    return cached result
+  write new content
+  invalidate cache
```

```diff
 src/
 ├── commands/
+│   └── show-me.ts       # expands the slash command
 ├── sessions/
-└── transport.ts
+└── transport/
+    ├── client.ts
+    └── stream.ts
```

- **Mostly new code or a copyable target shape** -> one short complete block when omitted context would hide ownership or order.

## Evidence

Show concrete before and after proof that the change works on the real path:

- **Visual changes:** screenshots first whenever the environment supports capture.
- **Behavioral changes:** real execution output (the failing command or end-to-end run before, and the passing run after). State the exact command that reproduces it.

## Merge Danger

- **Door (`one-way` vs `two-way`):** two-way doors are cheap to roll back cleanly. One-way doors include destructive migrations, irreversible external side effects, or public API and schema contracts callers lock onto.
- **Blast radius:** name the realistic scope of a regression (consumer breakages, data corruption, layout shift, mobile responsiveness, startup latency).

---

*Adapted from Humanlayer's `show-me` skill (Dex Horthy, Humanlayer, MIT License).*
