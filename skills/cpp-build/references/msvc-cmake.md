# MSVC and CMake Recipes for Zero-Token C++ Boundaries

Copy-paste-ready patterns for enforcing module boundaries, strict warnings, and single-command verification in C++/MSVC repositories.

## 1. CMake Multi-Target Isolation

Split each subsystem into its own `STATIC` or `OBJECT` library. Expose only `include/` as `PUBLIC` and keep `src/` `PRIVATE` so callers cannot include internal headers across subsystems.

```cmake
add_library(app_core STATIC
    src/core/engine.cpp
    src/core/math.cpp
)
target_include_directories(app_core
    PUBLIC  ${CMAKE_CURRENT_SOURCE_DIR}/src/core/include
    PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src/core
)

add_library(app_platform STATIC
    src/platform/win32_file.cpp
)
target_include_directories(app_platform
    PUBLIC  ${CMAKE_CURRENT_SOURCE_DIR}/src/platform/include
    PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src/platform
)
target_link_libraries(app_platform PUBLIC app_core)
```

## 2. MSVC Strict Compiler and Analysis Flags

Enable strict conformance, high warnings, native static analysis, and `/sourceDependencies` JSON output inside an MSVC guard:

```cmake
if(MSVC)
    add_compile_options(
        /W4
        /permissive-
        /Zc:__cplusplus
        /analyze
        /sourceDependencies ${CMAKE_CURRENT_BINARY_DIR}/deps/
    )
endif()
```

Note on `/sourceDependencies`: MSVC writes one `.json` file per translation unit with schema `{"Data": {"Source": "...", "Includes": [...]}}`. Create `${CMAKE_CURRENT_BINARY_DIR}/deps/` during configure (`file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/deps")`).

For legacy repos with existing warnings, ratchet `/WX` gradually:
1. Turn on `/WX` for new targets first via `target_compile_options(<new_target> PRIVATE /WX)`.
2. Silence known legacy warnings per target with `/wdXXXX` and burn them down over time rather than disabling `/WX` globally.

## 3. Single Unified Check Entrypoint

Give agents one command to run instead of five separate tools. Wire it into `CMakePresets.json` or a single repository verify script.

Example `CMakePresets.json` excerpt:

```json
{
  "version": 6,
  "configurePresets": [
    {
      "name": "check",
      "generator": "Ninja",
      "binaryDir": "${sourceDir}/build/check",
      "cacheVariables": {
        "CMAKE_BUILD_TYPE": "Debug",
        "ENABLE_ANALYZE": "ON"
      }
    }
  ],
  "buildPresets": [
    {
      "name": "check",
      "configurePreset": "check"
    }
  ],
  "testPresets": [
    {
      "name": "check",
      "configurePreset": "check",
      "output": { "outputOnFailure": true }
    }
  ]
}
```

Example PowerShell verify script (`scripts/verify.ps1`):

```powershell
$ErrorActionPreference = "Stop"
cmake --preset check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
cmake --build --preset check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
ctest --preset check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python "$env:USERPROFILE/.agents/calvin-skills/skills/cpp-build/scripts/check_includes.py" `
    --root . --deps-dir build/check/deps
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

Optional additions when installed in the repo:
- `clang-tidy --driver-mode=cl -p build/check`
- `cppcheck --project=build/check/compile_commands.json`

Never vendor `check_includes.py` into the target repository. Run it from the skill installation directory or CI checkout.

## 4. Incremental C++20 Named Modules Recipe

For clean leaf or core subsystems on MSVC 19.34+ with CMake 3.28+, isolate legacy platform headers in the Global Module Fragment so macros like `min`, `max`, and `ERROR` do not leak into callers:

```cpp
module;
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

export module app.platform.file;

export namespace app::platform {
    bool file_exists(const wchar_t* path);
}
```

In `CMakeLists.txt`:

```cmake
target_sources(app_platform
    PUBLIC FILE_SET CXX_MODULES FILES
        src/platform/file.ixx
)
```

## 5. Starter `cpp-boundaries.json`

Run `python <skill-dir>/scripts/check_includes.py --init-example` to print this starter config without mutating files:

```json
{
  "ban_parent_escape": true,
  "layers": {
    "core": ["src/core"],
    "domain": ["src/domain"],
    "app": ["src/app"],
    "platform": ["src/platform"]
  },
  "forbidden": [
    ["core", "app"],
    ["core", "platform"],
    ["domain", "app"],
    ["domain", "platform"]
  ],
  "quarantined_headers": [
    {
      "headers": [
        "windows.h",
        "winsock2.h",
        "winbase.h",
        "ntddk.h",
        "d3d11.h"
      ],
      "allowed_dirs": ["src/platform"]
    }
  ],
  "exclude_dirs": [
    ".git",
    ".vs",
    "Debug",
    "Release",
    "build",
    "cmake-build-debug",
    "cmake-build-release",
    "node_modules",
    "out",
    "vcpkg_installed",
    "x64"
  ]
}
```
