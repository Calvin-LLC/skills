# Languages

What each row counts in C, C++, PHP, JavaScript, TypeScript, Python, and Go, what differs from one language to the next, and the one tool per language for the rows a parser cannot measure. The repo's own formatter config, lint config, and coding-standard doc win over everything here.

## The script

`python <skill folder>/scripts/measure.py <first-party paths>` parses every file with tree-sitter. Install once:

```text
python -m pip install tree-sitter tree-sitter-c tree-sitter-cpp tree-sitter-go tree-sitter-javascript tree-sitter-php tree-sitter-python tree-sitter-typescript
```

`--width` carries the repo's line width: `--width 100` for every language, or one per language as `--width js=100 --width python=99`. The keys are `c` (C and C++), `go`, `js` (JavaScript and TypeScript), `php`, and `python`. A language the repo sets no width for keeps its default from "By language".

What it treats as one function:

- A named function or method. In JavaScript and TypeScript a callback with a block body is also one, named after the call that takes it (`describe('router') callback`). In the other languages an anonymous function counts toward the function that contains it.
- `<file scope>`: the statements a PHP, JavaScript, TypeScript, or Python file runs when it loads. Imports, definitions, and data tables are not part of it.
- A line counts when it has code on it. Blank lines and comment-only lines do not; PHP template markup does.

How it counts:

| Number | Counts |
|---|---|
| Cyclomatic | 1, plus each `if`, `else if`, loop, `case`, `catch`, conditional operator, `&&`, and `\|\|` |
| Cognitive | The Sonar rules: each branch costs 1 plus its nesting level; `else`, a run of one boolean operator, a `goto`, and a function that calls itself cost 1 |
| Nesting | `if`, loops, `switch`, and `try` inside one another; an `else if` chain stays on one level |
| Parameters | Declared parameters. Python `self` and `cls` and a Go receiver are left out; a variadic is one |

The cyclomatic numbers equal the ones `gocyclo` and PHPMD report. Other tools differ by rule, not by error: ESLint `complexity` also counts `??`, `?.`, and default values, `radon` adds 1 per `assert` and `with`, `lizard` adds 1 per `#if`, SonarJS leaves `||` out of cognitive complexity, and `clang-tidy` can skip macro arguments.

## Rules

| Rule | Counts |
|---|---|
| `import-after-function` | An import below the file's first function or class |
| `import-in-function` | An import inside a function body |
| `wildcard-import` | An import that pours a whole namespace into the file |
| `constant-after-function` | A constant or file-scope variable below the first function that uses nothing defined after that function |
| `type-after-function` | A data type below the first free function, with the same test |
| `code-between-functions` | Statements that run at load time and sit between two definitions; one finding per run of statements |
| `extra-anonymous-namespace` | C++ only: a second anonymous namespace in one file |
| `early-wrap` | A parameter list or argument list split across lines whose one-line form fits the width |
| `wide-line` | A line of code longer than the width |
| `silent-handler` | A `catch` or `except` whose body is empty or holds only `pass`, `continue`, or a comment |
| `discarded-error` | An error thrown away without a handler |
| `suppression` | A comment or pragma that switches a linter, type checker, formatter, or coverage tool off |
| `type-escape` | A use of the language's untyped type or unchecked cast |
| `nested-ternary` | A conditional operator inside another |
| `unbraced-body` | An `if`, `else`, or loop body on its own line with no braces |

File layout is the sum of the first seven. The script prints each count split by language.

## By language

| | C, C++ | PHP | JavaScript, TypeScript | Python | Go |
|---|---|---|---|---|---|
| Width when the repo sets none | 120 | 120 | 80 | 88 | 120 |
| Import | `#include` | `use`, `require_once`, `include_once` | `import`, top-level `require()` | `import`, also inside a top-level `try` or `if` | `import` |
| Import in a function | `#include`, `using namespace` | `require_once`, `include_once` | `require()` | `import` | cannot happen |
| Accepted reason for one | A literals namespace, which is not counted | A file that must load in that function's scope | Loading a costly module on demand | An import cycle, a costly module, an optional dependency | none |
| Wildcard import | `using namespace` in a header | none | none | `from x import *` | `import . "x"` |
| Constant | `#define` with no later `#undef`; file-scope variable | `const`, `define()` | `const`, `let`, `var` | Module-level assignment | `const`, `var` |
| Data type | struct, class, enum, union, typedef, alias | interface, enum | interface, type alias, enum | Class with no methods | `type` |
| Silent handler | `catch`, `__except` | `catch` | `catch`, `.catch(() => {})` | `except` | `if err != nil {}` |
| Discarded error | none | `@` operator | none | `contextlib.suppress` | Call result assigned to `_` in last place |
| Type escape | C-style cast, `reinterpret_cast`, `const_cast`; nothing in C | `mixed` | `any`, `@ts-ignore`, `@ts-nocheck` | `Any`, `cast()` | `any`, `interface{}`, `unsafe.Pointer` |
| Type escape verdict | REVIEW | REVIEW | FAIL | REVIEW | REVIEW |
| Repo setting that makes it FAIL | A cast check in `.clang-tidy`, or `-Wold-style-cast` as an error | PHPStan level 9 or higher; Psalm error level 1 | always | mypy `disallow_any_explicit`; ruff `ANN401` | none |
| Unbraced body | Only when the repo's guide or lint asks for braces | counted | counted | none | none |
| Brace fixer | `clang-tidy --fix` with `readability-braces-around-statements` | PHP-CS-Fixer `control_structure_braces` | `eslint --fix` with `curly` | none | none |

Why the verdicts differ: typescript-eslint's `recommended` preset reports `any`, `@ts-ignore`, and `@ts-nocheck` as errors, so TypeScript's own default tooling already fails them. No default tool fails the others: `mypy --strict` leaves explicit `Any` alone, PHPStan reports `mixed` only from level 9, no Go linter flags `any`, and the C++ guides that ban C-style casts are enforced by opt-in checks. Braces split the same way: PSR-12 says "MUST", the Google and Airbnb JavaScript guides ask for them on any body that takes its own line, and the C and C++ guides disagree (Google, CERT, and MISRA for; LLVM and the Linux kernel against).

What bends the rules:

- **A type's own functions sit with it.** A class with methods counts as a function, not a data type. Go methods and a `New…` constructor do not start the function section.
- **A declaration follows what it depends on.** A table that names functions defined above it stays below them and is not counted.
- **Export lists pass:** `module.exports = {…}`, `exports.name = name`, and Go `var _ Interface = (*Type)(nil)`.
- **A wrapper is read from inside.** When a JavaScript file's whole body is one callback (an immediately invoked function, `$(function () {…})`), layout is measured in that callback.
- **PHP `require` and `include` without `_once` count as code,** because they usually render a template.
- **C++ `using namespace` inside a function** is allowed by the Core Guidelines and forbidden by Google. It is counted; the repo's guide clears it. A type alias inside a function is fine in both and is not counted.
- **A `.h` file is read as C** unless the tree also holds C++ sources.
- **C and C++:** a header is guard, includes, macros, forward declarations, then one namespace. A source file is its own header, the other includes, one anonymous namespace (`static` in C), then the public definitions in header order. Operating system and SDK includes keep the order they were written in, and fields keep theirs.
- **Class members:** public before protected before private, constructors before other methods. The repo's own lint decides the rest.

Published guides back the import rules in every language (PEP 8, PSR-12, the Airbnb guide, C++ Core Guidelines SF.4 and SF.7, Go Code Review Comments) and `code-between-functions` in two (PSR-1 section 2.3, the Google Python guide). Only the Uber Go guide states "declarations before functions". It is this skill's default, so a repo doc that orders files another way wins.

## Lint findings

Run the repo's own linter when it has a config (`.clang-tidy`, `phpstan.neon`, `eslint.config.*`, a `[tool.ruff]` table, `.golangci.yml`) and count what it reports. With no config:

| Language | Command | Needs |
|---|---|---|
| C, C++ | `clang-tidy -p <build dir> <files>` with its default checks | `compile_commands.json`; without one the row is "not measured" |
| PHP | `php -l <file>` on every file, then `phpstan analyse --level 0 <paths>` | PHPStan; no `composer.json`. Pass the whole tree, or it reports the repo's own classes as unknown |
| JavaScript, TypeScript | None: ESLint stops without a config, so the row is "no standard". With a `tsconfig.json`, `npx tsc --noEmit` | A config |
| Python | `ruff check <paths>` | Nothing |
| Go | `go vet ./...`, then `staticcheck ./...` | `go.mod` |

## Formatter

| Language | Check | Joins an early wrap | Baseline for a repo with no config |
|---|---|---|---|
| C, C++ | `clang-format --dry-run --Werror <files>` | Yes | `.clang-format` below |
| PHP | `php-cs-fixer check`; exit code 8 means files need fixing, `list-files` names them | No, it has no line-width rule | `.php-cs-fixer.dist.php` with the `@PER-CS` rule set |
| JavaScript, TypeScript | `npx prettier --check .` | Yes, except an object literal written across lines | `.prettierrc` with `{"objectWrap": "collapse"}` |
| Python | `ruff format --check .` | Yes, except a list that ends in a trailing comma | `ruff.toml` with `skip-magic-trailing-comma = true` under `[format]` |
| Go | `gofmt -l <first-party paths>`; count the files it prints, the exit code stays 0 | Never, and it has no width | None: `gofmt` is the standard |

- Formatter drift is the number of files the check would change. Line wrapping comes from the script, because a file can pass its formatter and still hold early wraps.
- The widths in "By language" are each ecosystem's own: Prettier's and ruff's defaults, the PSR-12 soft limit, and for Go the `lll` linter's default, because the Go guides set no limit. The C and C++ guides say 80; 120 is this skill's choice there, and what the baseline below sets.
- Join by hand the early wraps the formatter keeps. In a format pass that is the only hand edit.
- Pass first-party paths. `gofmt` and `clang-format` format whatever they are given, `vendor/` included.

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

In every baseline, set the indent width and pointer or quote style to what most of the tree already uses. Leave `InsertBraces` off: the clang-format documentation warns it can produce incorrect code.

## Duplicates

`jscpd` (`npx jscpd`), limited to the repo's languages with `--format`. State `--min-lines` and `--min-tokens` in the report. Run it twice with `--reporters json`: plain for the exact clusters, then with `--ignore-identifiers --ignore-literals --max-gap-lines 3 --similarity`, where every clone whose `kind` is not `exact` is a near-miss.

## Dead code and dependencies

| Language | Dead code | Dependencies | Needs |
|---|---|---|---|
| C, C++ | `cppcheck --enable=unusedFunction <paths>` | `clang-tidy` check `misc-include-cleaner` | `compile_commands.json` for `clang-tidy` |
| PHP | PHPStan with `shipmonk/dead-code-detector`, or Psalm `--find-unused-code` | `composer-unused`, `composer-require-checker` | `composer.json` and an installed `vendor/` |
| JavaScript, TypeScript | `npx knip --reporter json` | The same run | `package.json` and the repo's entry points |
| Python | `vulture <paths> --min-confidence 80`; `ruff check --select F401,F811,F841` | `deptry .` | A dependency manifest for `deptry` |
| Go | `deadcode ./...`; `staticcheck -checks U1000 ./...`, which never reports an exported name | `go mod tidy -diff` | `go.mod` |

The script's `unreferenced names` are file-scope functions and classes whose name appears nowhere else in the tree. Its `unreferenced files` are source files and assets whose file name appears nowhere else. Both are text searches and know nothing about dynamic use: a hook name built from a string, a page reached by URL, reflection. Report them as candidates, apart from what a tool above confirms.

## Release check

Only when the user is about to share or publish the code. It is not a row of the audit.

| Language | Check | Proves |
|---|---|---|
| C, C++ | Declare public headers in a CMake `FILE_SET HEADERS`, configure with `-DCMAKE_VERIFY_INTERFACE_HEADER_SETS=ON`, build `all_verify_interface_header_sets` | Every public header compiles on its own |
| PHP | `composer validate --strict`; `vendor/bin/roave-backward-compatibility-check` | The manifest is valid and the lock file current; no API break since the last tag |
| JavaScript, TypeScript | `npm pack --dry-run`; `npx publint`; `npx @arethetypeswrong/cli --pack .` | What the package ships; its entry points and types resolve |
| Python | `python -m build`; `twine check --strict dist/*`; install the wheel in a clean virtual environment and import it | Both distributions build, the metadata renders, the package imports |
| Go | `gorelease -base=<last tag>` | The API changes since that tag fit the version bump |
