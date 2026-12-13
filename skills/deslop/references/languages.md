# Languages

What each row counts in C, C++, PHP, JavaScript, TypeScript, Python, and Go, and the one tool per language for the rows a parser cannot measure. The repo's own formatter config, lint config, and coding-standard doc win over everything here.

## The script

`python <skill folder>/scripts/measure.py <first-party paths> --width <width>` parses every file with tree-sitter. Install once:

```text
python -m pip install tree-sitter tree-sitter-c tree-sitter-cpp tree-sitter-go tree-sitter-javascript tree-sitter-php tree-sitter-python tree-sitter-typescript
```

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

File layout is the sum of the first seven. What each rule looks for:

| | C, C++ | PHP | JavaScript, TypeScript | Python | Go |
|---|---|---|---|---|---|
| Import | `#include` | `use`, `require_once`, `include_once` | `import`, top-level `require()` | `import`, also inside a top-level `try` or `if` | `import` |
| Wildcard import | `using namespace` in a header | none | none | `from x import *` | `import . "x"` |
| Constant | `#define` with no later `#undef`; file-scope variable | `const`, `define()` | `const`, `let`, `var` | Module-level assignment | `const`, `var` |
| Data type | struct, class, enum, union, typedef, alias | interface, enum | interface, type alias, enum | Class with no methods | `type` |
| Silent handler | `catch`, `__except` | `catch` | `catch`, `.catch(() => {})` | `except` | `if err != nil {}` |
| Discarded error | none | `@` operator | none | `contextlib.suppress` | Call result assigned to `_` in last place |
| Type escape | C-style cast, `reinterpret_cast`, `const_cast` | `mixed` | `any` | `Any`, `cast()` | `any`, `interface{}`, `unsafe.Pointer` |
| Unbraced body | counted | counted | counted | none | none |

What bends the rules:

- **A type's own functions sit with it.** A class with methods counts as a function, not a data type. Go methods and a `New…` constructor do not start the function section.
- **A declaration follows what it depends on.** A table that names functions defined above it stays below them and is not counted.
- **Export lists pass:** `module.exports = {…}`, `exports.name = name`, and Go `var _ Interface = (*Type)(nil)`.
- **A wrapper is read from inside.** When a JavaScript file's whole body is one callback (an immediately invoked function, `$(function () {…})`), layout is measured in that callback.
- **PHP `require` and `include` without `_once` count as code,** because they usually render a template.
- **C and C++:** a header is guard, includes, macros, forward declarations, then one namespace. A source file is its own header, the other includes, one anonymous namespace (`static` in C), then the public definitions in header order. Operating system and SDK includes keep the order they were written in, and fields keep theirs.
- **Class members:** public before protected before private, constructors before other methods. The repo's own lint decides the rest.

Published guides back the import rules in every language (PEP 8, PSR-12, the Airbnb guide, C++ Core Guidelines SF.4 and SF.7, Go Code Review Comments) and `code-between-functions` in two (PSR-1 section 2.3, the Google Python guide). Only the Uber Go guide states "declarations before functions". It is this skill's default, so a repo doc that orders files another way wins.

## Formatter

| Language | Check | Joins an early wrap | Baseline for a repo with no config |
|---|---|---|---|
| C, C++ | `clang-format --dry-run --Werror <files>` | Yes | `.clang-format` below |
| PHP | `php-cs-fixer check`; exit code 8 means files need fixing, `list-files` names them | No, it has no line-width rule | `.php-cs-fixer.dist.php` with the `@PER-CS` rule set |
| JavaScript, TypeScript | `npx prettier --check .` | Yes, except an object literal written across lines | `.prettierrc` with `{"printWidth": 120, "objectWrap": "collapse"}` |
| Python | `ruff format --check .` | Yes, except a list that ends in a trailing comma | `ruff.toml` with `line-length = 120` and, under `[format]`, `skip-magic-trailing-comma = true` |
| Go | `gofmt -l <first-party paths>`; count the files it prints, the exit code stays 0 | Never, and it has no width | None: `gofmt` is the standard |

- Formatter drift is the number of files the check would change. Line wrapping comes from the script, because a file can pass its formatter and still hold early wraps.
- Width 120 is this skill's default for a repo with no standard. Published limits run from 79 (PEP 8) to 120 (the PSR-12 soft limit); Go has none.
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

In every baseline, set the indent width and pointer or quote style to what most of the tree already uses.

## Dead code and dependencies

| Language | Dead code | Dependencies | Needs |
|---|---|---|---|
| C, C++ | `cppcheck --enable=unusedFunction <paths>` | `clang-tidy` check `misc-include-cleaner` | `compile_commands.json` for `clang-tidy` |
| PHP | PHPStan with `shipmonk/dead-code-detector`, or Psalm `--find-unused-code` | `composer-unused`, `composer-require-checker` | `composer.json` and an installed `vendor/` |
| JavaScript, TypeScript | `npx knip --reporter json` | The same run | `package.json` and the repo's entry points |
| Python | `vulture <paths> --min-confidence 80`; `ruff check --select F401,F811,F841` | `deptry .` | A dependency manifest for `deptry` |
| Go | `deadcode ./...`; `staticcheck -checks U1000 ./...`, which never reports an exported name | `go mod tidy -diff` | `go.mod` |

The script's `unreferenced names` are file-scope functions and classes whose name appears nowhere else in the tree. Its `unreferenced files` are source files and assets whose file name appears nowhere else. Both are text searches and know nothing about dynamic use: a hook name built from a string, a page reached by URL, reflection. Report them as candidates, apart from what a tool above confirms.
