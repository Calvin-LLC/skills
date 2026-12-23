---
name: cpp-build
disable-model-invocation: true
description: Manual only. Audit or wire zero-token C++ and MSVC build guardrails (CMake target isolation, /W4 /analyze /sourceDependencies, unified check entrypoint, and include boundary checks) into a repository.
---

# C++ Build and Boundary Guardrails

Audit or wire C++/MSVC build guardrails and include boundary checks into a repository. "Zero-token" means the build enforces the rule, so no agent spends tokens on it. Use `references/msvc-cmake.md` for copy-paste CMake, MSVC, C++20 module, and JSON recipes, alongside `skill://tidy/references/engineering-standard.md` and `skill://tidy/references/layout-standard.md`.

Never write scratch logs or temporary outputs inside the target repo; write them to the OS temp directory. Never vendor `scripts/check_includes.py` into target repos; run it directly from this skill directory or a CI checkout.

## Phase 1: Inspect the Build System

Read the repository read-only before proposing changes:
1. Locate build files (`CMakeLists.txt`, `CMakePresets.json`, `.vcxproj`, `.sln`, `vcpkg.json`) and CI workflows.
2. Record the current compiler flags, warning level, static analysis flags, and whether `target_include_directories` splits `PUBLIC` and `PRIVATE`.
3. Map the source directory layout into subsystems/layers (for example `src/core`, `src/domain`, `src/platform`, `src/app`).
4. Run a read-only baseline check with `scripts/check_includes.py` if a `cpp-boundaries.json` already exists, capturing noisy output in the OS temp directory.

## Phase 2: Propose a Concrete Plan

Stay read-only until the user approves edits. Present a short plan covering:
1. **Boundary config (`cpp-boundaries.json`)**: proposed `layers`, `forbidden` (or `allowed`) pairs, `ban_parent_escape`, and `quarantined_headers` (for example `windows.h`, `winsock2.h`, `ntddk.h`, `d3d11.h` restricted to `src/platform`).
2. **CMake/target split**: which subsystems should become separate `STATIC` or `OBJECT` libraries with `PUBLIC include/` and `PRIVATE src/`.
3. **MSVC flags**: `/W4 /permissive- /Zc:__cplusplus`, `/analyze`, `/sourceDependencies <build-dir>/deps/`, and a `/WX` ratchet plan for legacy targets.
4. **Unified check entrypoint**: one command (`CMakePresets.json` `check` preset or a repo verify script) running configure, build, `/analyze`, `ctest`, `scripts/check_includes.py`, and optional `clang-tidy --driver-mode=cl` or `cppcheck`.
5. **Optional C++20 Named Modules**: flag leaf/core subsystems suitable for `.ixx` modules with a Global Module Fragment (`module; #include <windows.h>`).

## Phase 3: Apply and Prove

After approval:
1. Apply the approved `cpp-boundaries.json`, CMake/flag updates, and unified check entrypoint.
2. Run the real build and test suite.
3. Run the boundary checker in static mode (and `--deps-dir <build-dir>/deps` when MSVC `/sourceDependencies` JSON is generated):
   ```powershell
   python <skill-dir>/scripts/check_includes.py --root . --config cpp-boundaries.json --deps-dir build/check/deps
   ```
4. Prove the gate actually catches violations: verify a planted forbidden `#include` or quarantined header fails with exit code `1` (`FAIL cpp-build: ...`), remove it, and confirm the clean tree exits `0` (`PASS cpp-build: ...`).
5. Report exact commands run, pass/fail output, and any unverified checks (for example missing `clang-tidy` or `cppcheck`).
