# Reorganizing after the defects

Run this only when the operator asks for a reorganization by name. A reorganization that lands before the proven defects turns every later trace into guesswork, since nobody can tell a model finding from a move artifact. So it starts after the defects and boundaries are settled and the full rerun has passed.

Before the first slice, write down what each move is for and the current line count of every file it touches, so the after-state can be measured against a written claim.

## Rules that hold everywhere

- Apply the organization in behavior-preserving slices. One slice moves one responsibility and changes no behavior. Unrelated moves stay in separate slices.
- Wrap every owned resource in a scope-bound owner (RAII or the language's equivalent): handles, remote allocations, mounts, locks, and suspend or reference counts. The failure-path fixes become structural here, so a new early return cannot reintroduce them.
- Preserve hard constraints while splitting: binary interfaces, freestanding or no-allocation rules, and wire formats stay byte-identical unless a fix already changed them on purpose.
- Build and test after each slice. Measure line counts per file before and after, and report the difference beside the written claim. Line counts measure the move, not correctness. A split that only moves lines without an owner per responsibility is churn. Say so and stop.

## Layout conventions

These are the operator's defaults, not measured results. Where the repository already has its own layout, that layout wins.

- Keep the top-level subsystem folders. Split by responsibility inside them. A dispatch file becomes one file group per concern: session and auth, memory, device or table operations, diagnostics, telemetry.
- Make the entry file orchestration only. Move parsing into its own component, install or request state into one named session object, and selection or manufacture into separate components.
- Split a server or agent into transport, dispatch, handler groups, adapters, and console or presentation.
- Separate a client into argument parsing, a shared connection client, command handlers, and output formatting. Delete duplicated protocol or client logic wherever a shared library already owns it.
- Parse configuration once into typed objects. Shared interface definitions live in the owning header or module. Private tuning constants stay beside their implementation. Never grow a global mega-configuration file that everything includes.
