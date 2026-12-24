---
name: verification-skill
description: "Manual only. Load it when the user names this skill or types /verification-skill: generate a project-local verification skill and feature map that drives the app as a user does, or audit and maintain an existing one against the live app."
disable-model-invocation: true
---

# Verification skill

Every serious project needs a scripted way to drive the real app and prove behavior: launch it, exercise each feature the way a user would, and capture evidence. Project verification skills live in the target repo at `.omp/skills/<name>/`, or `.agents/skills/<name>/` when the repo already keeps skills there. Never write generated skills into the shared user-level skill library.

## Choose mode

- **Create** (no project-local verification skill exists yet): read `references/create.md` and `references/feature-map-example/README.md`.
- **Maintain** (audit and update an existing project-local verification skill and feature map): read `references/maintain.md`.

## Surface drivers

Pick existing harnesses first (Playwright/Cypress specs, expect scripts, PTY helpers, curl-able endpoints, or a debug port the app exposes). Otherwise pick the system module by surface:

| Surface | Driver |
|---|---|
| Web UI | `browser` in `eval` (`browser.open`, then act and observe on the page) |
| CLI or TUI | `bash` with its native PTY (`pty: true`, which needs an interactive session; a headless run falls back to no terminal) |
| Server under test | Named `bash` service with a readiness check, driven over HTTP |
| Desktop app | `computer` only when `computer.enabled` is on (off by default), otherwise the app's own CLI or test callbacks; a feature with neither is recorded in its feature file as not machine-verifiable |

## Shared invariants

- **Proof standards:** map expected behavior first with the **architect** skill, then exercise the real user path with every step measured rather than internal setters or test-only endpoints. Capture the action and the resulting state, not just the final screen, and verify side effects (files written, rows inserted, messages sent) alongside what is visible. A unit test, mock test, or source-reading test pins whatever the code does today and misleads later agents: replace those with an end-to-end run or delete them, and propose the same when asked about a suite. Use mocks only where a production boundary already isolates an external system, and keep a check only when it would fail if the behavior broke.
- **Health and cleanup:** never drive an instance that has not passed its doctor check since it last behaved unexpectedly; never kill by process name (kill only instances you started); cleanup removes instances and scratch state, never proof artifacts.
- **Helpers:** any script the verification skill ships is executable and its invocation is documented in the skill body.
