# Engineering standard

Single source of truth for code quality, physical structure, resource safety, data design, and predictability across languages. Skills that audit or design code (`tidy`, `deslop`, `harden`, `architect`, `init`) enforce these rules against `file:line` evidence.

## 1. Physical and module architecture

- **Acyclic, levelized domain/subsystem folders.** Organize by domain or subsystem with a strict acyclic dependency graph from leaves to entrypoints. Reject flat file dumps and pure technical-layer soup (`utils/`, `helpers/`, `managers/` collecting unrelated concerns).
- **Thin entrypoints.** Entry files wire dependencies, parse top-level args/config, and dispatch; domain logic, parsing, and state live in dedicated components.
- **Deep modules over shallow wrappers.** Prefer a small, stable interface that hides substantial policy and invariants. Delete pass-through methods and single-caller forwarding layers that hide nothing.
- **No temporal decomposition.** Group code around the knowledge, representation, and invariants it owns, not execution stages (`load/`, `validate/`, `transform/`, `save/` repeating the same schema across boundaries).
- **Quarantine platform and framework edges.** Isolate OS headers (`<windows.h>`, POSIX syscalls), drivers, DB clients, HTTP/transport types, and UI frameworks behind thin adapters. Core domain code never includes or re-exports transport, storage, or platform types.

## 2. Resource ownership and scope-bound lifetimes

- **One explicit owner per resource.** Every allocated buffer, file descriptor, OS handle, lock, socket, transaction, mount, or reference count has one clear owner that releases it deterministically on every exit path, including early returns and exceptions:
  - C++: RAII, `std::unique_ptr`, `std::lock_guard`/`std::scoped_lock`, custom handle wrappers, Rule of Zero (no manual `new`/`delete` or raw handle cleanup in business logic).
  - Go: `defer` immediately after acquisition; explicit `Close()` error handling where durability matters.
  - PHP: `try`/`finally` or scope-bound RAII wrappers for locks, streams, and transactions.
  - JS/TS: `using` / `Symbol.dispose` or `try`/`finally`.
  - Python: `with` / `contextlib.ExitStack`.
- **Explicit owning vs non-owning handles in signatures.** APIs make ownership transfer and borrowing obvious (e.g., C++ `std::unique_ptr<T>` vs `T&`/`std::span<T>`/`std::string_view`, never ambiguous raw owning pointers).
- **No hidden mutable globals.** Pass state and collaborators explicitly through constructors, context structs, or session objects. Mutable process-wide singletons create hidden coupling, races, and test bleed.

## 3. Pragmatic OOP, composition, and data design

- **Composition over inheritance.** Assemble behavior from small collaborating types rather than deep inheritance trees, fragile base classes, or subclass explosions.
- **Simplest thing first, using what exists.** Add complexity only when a measurement shows it pays. Look for a mature tool or an existing function before building one.
- **One adapter is indirection.** Introduce an abstract interface or port only when two or more concrete implementations vary across it (or at a true remote/external boundary). One implementation behind an interface is dead ceremony.
- **Parse, don't validate.** Parse untrusted external input once at the boundary into typed domain values and closed state enums/unions. Replace scattered boolean flags with explicit state machines that make illegal states unrepresentable.
- **Contiguous, flat hot-path data.** Keep frequently scanned data contiguous and value-oriented. Eliminate pointer-chasing graphs, per-iteration heap allocations, `O(N^2)` nested scans where a map/index/sort fits, and N+1 database/RPC/filesystem I/O inside loops.

## 4. Predictability and explicit limits

- **Explicit upper bounds everywhere.** Every loop, queue, buffer, batch, page size, upload, retry count, timeout, and recursion depth has a concrete, stated upper bound. Prefer bounded iteration over unbounded recursion.
- **Assert invariants and fail fast.** Check critical preconditions, postconditions, and state invariants at runtime so corrupt state halts loudly at the fault site rather than propagating silently.
- **Zero silent error swallowing or dead fallbacks.** Every error is handled, propagated with context, or explicitly documented as bounded best-effort (never empty `catch`/`except: pass`, discarded return values, or unmeasured "just in case" fallback branches). Delete bad code, commented-out copies, unused shims, and dead fallbacks outright; git is the backup.
- **Same result on every machine.** Wait on the event or state itself (page element, readiness signal, file state) instead of a polling loop or fixed sleep; if no signal exists, change the design so one does. A race that only loses on a slow machine is a bug; fix the race itself.
- **Interactive UI responds within 300 ms.** Everything a user touches in an interactive UI reacts in some way inside 300 ms. Scripts, batch jobs, and agent work carry no such limit.
- **Validate end to end on the real path.** Measure each step along the real path instead of pinning current code with unit, mock, or source-reading tests; replace those with end-to-end runs or delete them.

## Executable boundary enforcement by stack

Prose architecture rules drift unless a build or lint step rejects violations. Recommend and wire the native enforcer for the repo's stack:

| Stack | Executable boundary enforcer | Key rules to enforce |
|---|---|---|
| **C++ / MSVC** | Split subsystems into separate CMake/MSBuild static/interface library targets with `target_include_directories(... PUBLIC include/ PRIVATE src/)`. Parse `cl.exe /sourceDependencies` JSON (or Chromium-style `DEPS` / `cpp-dependencies`) in CI to fail builds on forbidden cross-layer includes, `../` escapes, or `<windows.h>` leaks into core headers. Adopt C++20 named modules incrementally on leaf/core subsystems. Run `/W4 /permissive- /analyze`, `clang-tidy --driver-mode=cl`, and `cppcheck` (avoid IWYU on Win32 macro-heavy trees). | Core targets cannot depend on platform/UI/adapter targets; private headers stay under `src/`; no `<windows.h>` in public core headers; clean `/W4 /permissive-` and static analysis. |
| **Go** | Compiler-enforced `internal/` package trees + `depguard` in `golangci-lint`. | Deny cross-domain `internal/` leaks; restrict platform/driver imports to adapter packages. |
| **PHP** | `Deptrac` (`deptrac.yaml` in CI). | Enforce domain -> application -> infrastructure direction; block framework/ORM types inside domain layer. |
| **JS / TS** | `dependency-cruiser` or `eslint-plugin-boundaries`. | Forbid circular dependencies, cross-feature private imports, and UI/transport imports in core domain modules. |
| **Python** | `import-linter` (contracts in `pyproject.toml`). | Enforce layered/acyclic package contracts and forbid core modules importing CLI/web/storage adapters. |

## Audit rubric

Every finding reported against this standard must satisfy all three:

1. **Concrete violation signal:** name the exact rule family (1-4) and the observable defect (e.g., raw handle acquired without RAII release on early return; `<windows.h>` included in core domain header; `O(N^2)` linear scan inside request loop; mutable global mutated across handlers; two files re-implementing the same retry/parsing logic; unbounded queue or retry loop; empty `catch`).
2. **Verified `file:line` proof:** quote or cite the live symbol, call site, and path after reading the file directly. Never report a violation from filename heuristics or grep hits without reading surrounding context.
3. **Behavior-preserving fix contract:** pin existing behavior first (test, snapshot, or equivalence check), apply fixes in small revertable slices (delete dead weight -> fix ownership/bounds -> consolidate duplicates/reshape boundaries), migrate all callers and delete old paths in the same wave with no compatibility shims, and re-verify the pin after each slice.
