# C and C++

Extra counts, the section order, and the formatter baseline for C and C++ trees. The repo's own `.clang-format`, `.clang-tidy`, and coding-standard doc win over everything here.

## Counts

| Metric | Ceiling | Over the ceiling | Tool |
|---|---|---|---|
| **Layout scatter** | 0 | REVIEW | `scripts/cpp_layout.py` |
| **Nested conditional operators** | 0 | REVIEW | `clang-tidy` `readability-avoid-nested-conditional-operator` |
| **Unbraced statement bodies** | 0 | REVIEW | `clang-tidy` `readability-braces-around-statements` |
| **Silent error handlers** | 0 | REVIEW | `clang-tidy` `bugprone-empty-catch` |
| **Correctness lints** | 0 | FAIL | `clang-tidy` `bugprone-implicit-widening-of-multiplication-result`, `bugprone-throwing-static-initialization`, `bugprone-exception-escape`, `misc-redundant-expression`, `misc-unused-using-decls` |
| **Public headers that do not compile alone** | 0 | FAIL | CMake header-set verification; only when the repo ships public headers |

## Layout counter

`python <skill folder>/scripts/cpp_layout.py <first-party paths>` needs `ast-grep-py` (`python -m pip install ast-grep-py`). It prints one `file:line: rule` per finding, then `files N` and a total for each rule:

- `type-after-function`: a struct, class, enum, or union defined at file scope after the file's first function.
- `define-after-function`: a `#define` after the first function whose name has no later `#undef`.
- `extra-anonymous-namespace`: a second anonymous namespace in one file.
- `using-namespace-in-header`: `using namespace` in a header, at any scope.
- `using-in-function`: a type alias or `using namespace` inside a function body. A using-declaration (`using std::swap;`), `using enum`, and a literals namespace pass.

Layout scatter is the sum. Exit code 2 means "not measured". Pass first-party paths only; `--exclude <text>` skips paths that contain the text.

The counter finds scatter. It does not check the order inside the top block, class member order, or that definitions follow header order. Apply those from the section order below in a layout pass.

## Section order

Header:

1. `#pragma once`, or the repo's include guard.
2. Defines that must come before an include.
3. Includes in groups: standard library, OS and SDK, project, local.
4. Macros.
5. Forward declarations.
6. One namespace: constants, aliases, enums and structs each with its `static_assert` directly after, classes and function declarations, then `detail`.

Source:

1. Its own header.
2. Defines that must come before an include, then the include groups.
3. Macros.
4. One anonymous namespace: constants, aliases, types, leaf helpers. C uses `static` instead.
5. Public definitions in header order, written as `ns::fn(...)` when the file opens no namespace block.

Class body: public, protected, private. Inside each: types, constants, constructors with assignment and destructor, methods, fields.

What bends the order:

- A declaration follows what it depends on: a constant typed by an enum comes after the enum.
- A constant or type only one function uses may be declared inside that function.
- A `#define` sits mid-file only when its `#undef` follows the last use, as in an X-macro.
- OS and SDK includes keep the order they were written in. Many depend on an earlier include or define.
- Fields keep their order. Moving a field changes initialization order, layout, and ABI.

One pair to copy the shape from:

```cpp
#pragma once

#include <cstdint>

namespace sdk {

struct timeout_options {
    std::uint32_t milliseconds;
};

/// Rounds up to whole ticks. Returns zero for zero milliseconds.
std::uint32_t timeout_ticks(timeout_options options) noexcept;

}
```

```cpp
#include <sdk/timeout.h>

namespace {

constexpr std::uint32_t milliseconds_per_tick = 10;

}

std::uint32_t sdk::timeout_ticks(timeout_options options) noexcept {
    const std::uint32_t whole = options.milliseconds / milliseconds_per_tick;
    return options.milliseconds % milliseconds_per_tick == 0 ? whole : whole + 1;
}
```

## Formatter baseline

Propose this only for a repo with no `.clang-format`:

```yaml
BasedOnStyle: LLVM
ColumnLimit: 120
SortIncludes: Never
DerivePointerAlignment: false
PointerAlignment: Left
AlignAfterOpenBracket: DontAlign
AlignOperands: DontAlign
ContinuationIndentWidth: 4
NamespaceIndentation: None
MaxEmptyLinesToKeep: 1
FixNamespaceComments: false
AllowShortIfStatementsOnASingleLine: Never
AllowShortLoopsOnASingleLine: false
InsertBraces: false
```

- Set `IndentWidth` and `PointerAlignment` to what most of the tree already uses.
- A signature or condition that fits the limit stays on one line. The two `DontAlign` keys stop continuation lines from indenting under the previous line's operand or bracket.
- `SortIncludes: Never` protects OS and SDK include order.
- `FixNamespaceComments: false` stops the formatter from writing a comment after each namespace's closing brace.
- Run `clang-format --dump-config` after writing the file. An error names a key the installed version rejects; a key printed in another spelling is fine.

## Fixes

- **Braces:** `run-clang-tidy -fix -checks='-*,readability-braces-around-statements'`, which applies each header edit once however many sources include it. Never set `InsertBraces: true`: the clang-format documentation warns it can produce incorrect code. Review the edits next to macros and `#if` lines, format the touched files, then build.
- **Nested conditional operators:** rewrite as `if` / `else if` or a named helper. Keep the evaluation order and the result type.
- **Parameters:** five or more that form one concept become an options struct passed with designated initializers, `fn({.field = value})`, on internal functions only. Public and C ABI signatures stay. In a target built without the C runtime, an aggregate initializer, `{}`, or a struct copy can make the compiler call `memset` or `memcpy`: build and link that target after the change.
- **Guards:** no early return in a function that frees resources by hand at one exit, and none inside a `__try` block.
- **Lint findings:** fix the code. Suppress only a site the compiler or an ABI forces, with `// NOLINT(<check>)` naming the one check, after verifying the constraint.

## Running clang-tidy

- It needs `compile_commands.json`: configure CMake with `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON` under the Ninja or a Makefile generator. No compile database gives "not measured".
- Count unique `file:line:column` and check pairs. A header's finding repeats once per source that includes it.
- Vendored code: pass first-party paths to `clang-format` and `clang-tidy`. A `.clang-format` with `DisableFormat: true` in the vendored folder covers editors. Do not add a `.clang-tidy` with `Checks: '-*'` there: `clang-tidy` stops with "no checks enabled".

## Public headers

Only when the repo ships headers to other projects:

- Declare them in a CMake `FILE_SET HEADERS`, configure with `-DCMAKE_VERIFY_INTERFACE_HEADER_SETS=ON`, and build the `all_verify_interface_header_sets` target. Each public header is compiled alone; count the failures.
- That does not prove the installed package works. When the user is about to share the tree, also install to an empty prefix and build a small consumer with `find_package` from outside the source tree.
