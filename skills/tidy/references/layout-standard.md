# Nested project layout standard

Concrete folder-structure, entrypoint, and configuration conventions for organizing repositories. Where a repository already has a clear, working convention, that convention wins.

## Core organization rules

- **Domain/subsystem folders first.** Group files by feature or subsystem (e.g., `auth/`, `billing/`, `storage/`, `cli/`), not into a flat root dump or pure technical-layer soup (`utils/`, `helpers/`, `common/`, `managers/`).
- **Acyclic dependency direction.** Leaf domain and shared data-model modules never import higher-level orchestration, CLI, HTTP, or UI packages. Quarantine platform, OS, database, and framework adapters in dedicated adapter folders.
- **Keep top-level subsystem roots stable.** Split by responsibility inside existing subsystem folders (for example, a monolithic dispatch file splits into session/auth, memory, device/table operations, diagnostics, and telemetry inside the same subsystem folder).
- **Thin entrypoints.** The entry file (`main.*`, `index.*`, `cli.*`, server bootstrap) wires configuration, constructs dependencies, and dispatches. Move argument/input parsing, named session or request state objects, and resource construction into dedicated modules.
- **Server / agent split.** Separate transport, dispatch, handler groups, platform/storage adapters, and console or presentation formatting.
- **Client / CLI split.** Separate argument parsing, a shared connection/API client, command handlers, and output formatting. Delete duplicated protocol or client logic whenever a shared library already owns it.
- **Typed configuration parsed once.** Parse env vars, flags, and config files once at startup into typed structs/objects. Keep shared interface definitions in their owning header or module, and keep private tuning constants beside their implementation. Never grow a global mega-config file that every module includes.
- **Domain vocabulary and ADRs.** Keep a single bounded context's glossary at root `GLOSSARY.md` and ADRs under `docs/adr/NNNN-slug.md` (multi-context repos use root `GLOSSARY-MAP.md` plus per-context `src/<context>/GLOSSARY.md` and `docs/adr/`). Create both lazily, only when a term settles or a decision meets the 3-part ADR bar (hard to reverse, surprising without context, real trade-off).
- **One home for each fact.** Keep version numbers, dates, and counts where git or a command already keeps them instead of duplicating them across docs.

## When NOT to over-nest

- Do not create a directory for a single short file unless it owns a distinct public contract, build target, or independent toolchain (`AGENTS.md` boundary).
- Do not split a cohesive module solely to hit an arbitrary file-size number. A move that redistributes lines without creating a clear owner per responsibility is churn; stop and revert.
- Do not mix structural moves with defect fixes or feature work. Settle proven defects first, then move in small behavior-preserving slices with a pre-move LOC and contract baseline (`git mv` + import/build check per slice).

## Placement while working

- Scratch scripts, probes, traces, logs, and audit packets go in the OS temp directory (`tempfile.gettempdir()` / `os.tmpdir()`), never inside `.arch/`, `.tmp/`, `.audit/`, or repo root.
- Edit existing files in place; never create `_v2`, `_final`, `_fixed`, `_copy`, or `.bak` siblings.
- Put analysis summaries in the reply unless the user explicitly asks for a committed doc. Durable facts belong in the doc that already owns the topic.
- Before creating any new tracked file, name who executes or reads it next week; if nobody does, write it to the OS temp directory.
- Leave the user's untracked work where it is; list it and ask before moving or deleting it.
