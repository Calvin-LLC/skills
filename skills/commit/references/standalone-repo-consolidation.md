# Standalone repo consolidation

Turn a working folder into a repo that clones and pushes clean. The order
matters: each step's gate depends on the previous one.

## Procedure

1. **Inventory and classify.** List every top-level item and decide in/out by
   subject. When a directory's topic is unclear, grep its contents for the
   target's markers instead of trusting the name. Mixed-target trees split by
   content, and foreign-target trees stay where they are. Record what stayed
   out and why, so the boundary is auditable.
2. **Move wholesale, then fix paths.** Keep historical directory names:
   receipts and reports cite them as paths, and a rename silently invalidates
   every recorded reference. After the move, grep the executable files
   (`*.sh`, `*.py`) for the old absolute prefix and repoint them. Make the
   active pipeline self-locating (`$(cd "$(dirname "$0")" && pwd)` roots);
   historical record files keep their original text.
3. **Neutralize nested checkouts.** Rename each nested `.git` to
   `.git.upstream`. Upstream history stays on disk and the parent ignores it.
   Fix nested submodule `.git` pointer FILES (`gitdir: ../../.git/modules/...`)
   the same way. A stale pointer aborts `git add` with `fatal: not a git
   repository`; a live one makes the directory an embedded repo that lands as
   a gitlink, so clones get a pointer with no content.
4. **Ignore policy: bulk stays out, hashes stay in.** Exclude regenerable
   bulk and every file over 90MB (GitHub hard-rejects 100MB). Keep manifests,
   checksums, and receipts that pin each excluded artifact's hash, and track
   pipeline INPUTS even when they sit next to ignored output. Mechanics:
   gitignore negation cannot re-include children of an excluded directory, so
   unignore the directory, then re-exclude its junk by name. An ignore rule
   does not unstage already-staged files; evict them with `git rm --cached`.
5. **Gate the stage set.** Before the initial commit run
   `git ls-files -z | xargs -0 du -b | sort -rn | head` and require zero files
   over the hosting limit, then check tracked file classes
   (`git ls-files | awk -F/ '{print $1}' | sort | uniq -c`) for whole
   categories that should not be there (caches, build trees).
6. **Prove it runs from the new location.** End-to-end smoke into a scratch
   output root before the commit, because the commit message's claim rests on that
   run. Script exec bits ride the commit: `chmod +x` the entry points first,
   `git commit --amend` if the commit already landed without them.
7. **Commit as one restore point.** The consolidation is one commit. No push.

## Pitfalls

- **Never export `GIT_DIR`/`GIT_WORK_TREE` to scope nested-repo commands.** A
  persistent shell keeps the export, so every later git command in the session
  runs against the nested repo: staging and even commits land in the wrong
  repo with no error. Use `git --git-dir=... --work-tree=...` per command and
  assert `git rev-parse --show-toplevel` after nested-repo work.
- Recorded build artifacts (`compile_commands.json`, `link.txt`, IDE caches)
  embed absolute paths from the machine that produced them. After a move,
  remap those paths at use time or rebuild. Never mix objects built from
  different headers: one full TU rebuild from the tracked source is cheaper
  than chasing an ABI crash that only fires at runtime.
