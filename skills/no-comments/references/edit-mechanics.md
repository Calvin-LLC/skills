# Edit mechanics

## Resolve scope per repo

A workspace can be a thin tree of junctions or symlinks over other repos. `git status` at its root may say "not a git repository". The real history lives in each linked repo, and each has its own base branch.

- Find every repo the scope touches (`git -C <dir> rev-parse --show-toplevel`).
- Per repo, diff against its base branch, including the working tree.
- Unpushed commits put the comments in both `origin/main..HEAD` and the working tree. `git diff <base>..HEAD` shows committed history only. It cannot prove a deletion landed. Prove it with `git diff <base>` (working tree).
- An untracked-only working tree (fresh repo, empty initial commit, everything new) is invisible to `git diff` and appears only as untracked paths in `git status`. Back the files up to a scratch dir before editing, then verify with `git diff --no-index <backup>/<file> <file>` and confirm every added `+` line is a comment you meant to keep.

## The swallowed-opener bug

Deleting a comment block with a search-and-replace edit eats live code when the match covers the comment plus the first line of the construct below it, and the replacement drops that line's opener (`try {`, `{`, `if`, a decorator, a guard).

- End the match at the last comment line. Never include the line below.
- A comment directly above an opener: replace only the comment lines. Keep the opener.
- A bad edit: restore the opener alone. Do not re-add the comment.
- Re-read the edited region after every edit. A missing `{` is invisible in a diff summary.

## Finding and stripping by syntax node

A regex cannot tell a comment from a string that contains `//` or `#`. A parser can. For any language tree-sitter has a grammar for, take the comment list from the syntax tree.

- **Inventory.** `ast-grep run -k comment <path>` in `bash` prints every comment node as `file:line:text`: full-line, trailing and block comments, and nothing inside a string literal. Some grammars split the node: Rust and Java need `-k 'line_comment, block_comment'`. A kind the grammar does not have is an error, not an empty result, so a wrong name cannot pass as "no comments". Add `-l <lang>` when the extension is ambiguous. `--json=stream` gives one object per comment with `file`, `text` and a 0-indexed `range.start.line` and `range.end.line`. For a diff-scoped pass, add 1 to each before intersecting with the 1-indexed `git diff -U0` hunks. An OMP build whose `ast-grep` builtin has no `-k` exits 2 as unsupported: use a standalone `ast-grep` there, or the regex guards under "Batch mechanics".
- **One comment, many copies.** `ast_edit` with the comment's exact text as `pat` and an empty `out`, over the scope's `paths`, previews every copy in every file and changes nothing. `resolve <reason>` applies them and `reject <reason>` drops the proposal. The apply is not atomic: a failure partway leaves the earlier files changed and names only the file that failed, so check `git diff` afterwards. A string holding the same text is left alone. With `astGrep.enabled` on, `ast_grep` with the same `pat` lists the copies first.
- **What it leaves behind.** `ast_edit` removes the node and nothing else: a full-line comment becomes an empty line and a trailing comment leaves its spaces. Delete those with `edit` or the project's formatter, then run the proof below. Until then the diff shows changed lines, not deleted ones.
- **One-offs and trims** go through `edit`, under the opener rule above.
- **Python docstrings** are string expressions, not comment nodes. They stay with `scripts/docstring_inventory.py` and `scripts/docstring_apply.py`.
- **No grammar** (a template language, an embedded `<style>` block the host grammar treats as text): the regex guards under "Batch mechanics" and "Bulk full-line strips" apply.

## Verification commands

Each check has a POSIX form and a PowerShell form (Windows PowerShell; `rg` also works in both shells if installed).

```
# no added comment survives in the working tree (adjust the comment syntax per language)
POSIX:      git diff <base> | grep -nE '^\+.*(//|/\*|\*/)'            # C-family
POSIX:      git diff <base> -- <path> | grep -nE '^\+.*(#|//)'        # shell, PowerShell, Python
PowerShell: git diff <base> | Select-String -Pattern '^\+.*(//|/\*|\*/)'
PowerShell: git diff <base> -- <path> | Select-String -Pattern '^\+.*(#|//)'

# every non-comment line in the diff is expected code, not collateral damage
POSIX:      git diff <base> | grep -E '^[+-]' | grep -vE '^(\+\+\+|---)' | grep -vE '^[+-]\s*(//|/\*|\*|#)'
PowerShell: git diff <base> | Select-String -Pattern '^[+-]' | Select-String -NotMatch -Pattern '^(\+\+\+|---)' | Select-String -NotMatch -Pattern '^[+-]\s*(//|/\*|\*|#)'
```

The second command should print nothing for a pure comment pass.

## Proving only comments changed

- Python: compare `ast.dump` of `git show HEAD:<path>` and the working file with docstring `Expr` nodes stripped from both; equal for every file.
- C/C++: compare the token lists of both versions per file. `clang -cc1 -dump-raw-tokens <file>` prints each token as a kind and a quoted spelling; drop the `comment` tokens, the `unknown` tokens whose spelling is only whitespace, and everything after the spelling, then compare the lists. This proves the code is token-identical without a build, and it catches a swallowed opener that a diff summary hides. Do not compare with all whitespace deleted: that calls `a +/* c */+b` and `a ++b` equal, and they are different tokens.
- A firmware image is not a valid byte-hash proof. Deleting comment lines shifts the debug line table, so the image keeps its size and section usage but differs by a few dozen bytes (the embedded ELF digests). Use the token comparison plus an unchanged size report, and state that the hash moved.
- Shell: `bash -n` (on Windows run it under Git Bash, not the bare `bash` that can resolve to WSL), and shellcheck finding counts equal before (`git show HEAD:<path> | shellcheck -`) and after. Config files: parse both versions (configparser, yaml) and compare the dicts. A file feeding a generated artifact: regenerate from old and new text and compare hashes.

PowerShell scripts (`.ps1`) only: parse check, run in PowerShell on any OS (initialize `$errs` first or the `[ref]` binding fails):

```powershell
$errs=$null
[System.Management.Automation.Language.Parser]::ParseFile($path,[ref]$null,[ref]$errs) > $null
if($errs){$errs|%{$_.Message}}else{'PARSE_OK'}
```

## Large passes

For a codebase-wide pass, work in batches.

- Hash data and resource files before and after every batch. Any change fails the batch.
- Run the full test matrix against the baseline counts on a consistent tree. Never report results from a half-edited tree.
- If the project keeps an audit ledger or receipts file, append the batch entry (batch id, files, deletion count, test tallies, data files untouched) before you commit.

## Batch mechanics

When a scripted pass deletes and trims hundreds of comments across files, the mechanics decide whether it corrupts code:

- **Derive diff-scoped spans via zero-context hunks.** For passes limited to diff additions, running `git diff -U0 <base> -- <file>` gives exact 1-indexed line intervals (`@@ -old,count +new,count @@`) of introduced lines in the working tree. This prevents accidental deletion of pre-existing comments or collateral non-comment lines. Untracked files treat all lines as in-scope. If a file's hunks span the whole file, check for a line-ending-only commit: re-derive spans with `git diff -U0 --ignore-cr-at-eol` and state the choice in the report.
- **Anchor by text, never by worklist line numbers.** A worklist captured before the first edit is stale after it; every batch shifts line numbers. Locate each block by a unique first-line substring and re-derive the span at edit time.
- **Consume the comment span dynamically.** Comment blocks vary in length, and a fixed N-line replacement overreaches into live code as soon as one block differs. Walk consecutive comment lines from the anchor, assert every consumed line is a comment, and stop at the first code line. An assertion failure at the span edge is the guard working: shrink the span, never weaken the guard.
- **Comment-pattern regexes lie in markup and CSS.** CSS id selectors (`#top_bar {`) match `#`-comment patterns inside `<style>` blocks; shape-guard (`#`-line ending in `{` or `,` is a selector). In standalone CSS files, universal selectors (`* {`) or attribute selectors mimic comment syntax (`/*`, `* `). Always require full delimiters (`/* ... */`). Do NOT apply selector shape guards to `.py`/`.js` comment prose.
- **Embedded documentation in string literals.** Scripts that generate files or sanitize trees often embed markdown docs (`## Heading`) inside multiline string literals or docstrings. Naive line-prefix checks treat these as `#` comments. Verify tokens are outside string constants before stripping.
- **Replicated blocks need multi-hit trims.** The same comment copied at every handler call site must be trimmed identically at every copy; a single-hit assert fails halfway and strands the rest. Replace-all, bottom-up, then report the site count.

## Bulk full-line strips

Where tree-sitter has a grammar, the comment list comes from the parser ("Finding and stripping by syntax node"), block comments included, and the first rule below does not apply. The other two hold either way.

For a whole-tree pass where the user wants every comment gone, script only the subset that is mechanically safe:

- **Full-line `//` only. Never handle `/* */` without a lexer.** A block-comment branch enters block mode on any `/*`, including one inside a string literal, and eats live code until the next `*/`. Do block comments by hand or skip them. A partial strip that builds beats a complete strip that deleted a declaration.
- **Preserve each file's line endings.** Splitting on a detected newline and rejoining converts LF files to CRLF and buries the real change under phantom lines. Compare each file's CRLF count against `HEAD` and restore what it had. A pure comment pass shows deletions only in `git diff --stat`. A large insertion count means the endings moved.
- **The build is the only proof.** Run the project's build (and a cheap test binary if one exists) after the strip and before committing. This check should print only `+++`/`---` and submodule pointer noise: POSIX `git diff -U0 | grep '^[+-]' | grep -v '^[+-]\s*//'`; PowerShell `git diff -U0 | Select-String -Pattern '^[+-]' | Select-String -NotMatch -Pattern '^[+-]\s*//'`.
