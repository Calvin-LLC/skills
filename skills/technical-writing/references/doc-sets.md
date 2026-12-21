# Doc sets: directories, file lists, "all docs"

## Directory mode

Every `README.md` under the directory gets one pass, in the Workflow order from `references/readme-audit.md`. Shared facts that repeat across files (install, usage) get inventoried once and checked per file. Report one row per file: files changed, lines before/after, facts preserved/dropped.

## Tiers when the scope is every doc

Tier the set by reader and intent before rewriting:

- Reader-facing topical docs (README, `docs/*.md`, package READMEs): the full workflow.
- Dated plans, evidence logs, and working briefs: one tell sweep only. Em dashes become commas or periods, curly quotes become straight, and every number survives untouched. These are records. Their register is facts with timestamps, and polish beyond the tells is scope creep.
- Agent identity cards, scratch reports under dot-directories, and data tables: out of scope. A data table is not prose and a persona card's voice is deliberate.

State the tiers and the per-tier treatment in the final report, so the user can hand back the parts treated lighter.

## Scripted tell sweeps

Tell sweeps across many files are scripted, not hand-edited. Rules that keep the script safe:

- Read and write bytes (`open(f,'rb').read().decode('utf-8')`) so CRLF files keep their endings, then confirm `git diff --stat` shows equal insertions and deletions.
- Toggle on lines starting with three backticks and skip everything inside fences. Code and shell comments keep their punctuation.
- Replace in order: a lone em dash in a table cell becomes a hyphen, an em dash at end of line becomes a comma, one before a capital becomes a period, the rest become commas.
- Headings need their own pass (an em dash surrounded by spaces becomes `: `) because the sentence rules read wrong in a title. List heading hits separately before editing.
- Re-scan afterwards outside fences and print any survivor with file and line.

After each rewrite run `python3 <skill dir>/scripts/doc_sweep.py --root <repo> README.md docs/*.md`. It flags dashes, curly quotes, semicolons, banned words, sentences over 34 words, repeated words, table rows whose column count differs from the header, and backtick paths that exist nowhere in the repo. Fix every hit, or confirm it is a false alarm (a generic filename such as `manifest.json`, or a gitignored file). Then read the prose itself, because the sweep cannot judge clarity. Cross-doc citations by section name (`docs/vpn.md` "Hard rule") must survive: grep the other docs for `("` citations and keep those headings verbatim. When a worker rewrites a doc, steer it with additions the moment you remove content elsewhere that the worker's doc now has to carry (a state table dropped from the status doc goes into the doc that owns the subsystem).


## Extra verification checks

- Look for a duplicated or truncated tail left by an earlier bad edit (a closing section pasted twice, a fragment starting mid-word) before rewriting. Script it: split each paragraph into sentences and flag repeats with a seen-set, list paragraphs over about 600 characters, and check that every table's rows are contiguous (rows after a later heading or list are stray). A section grown by appended sentences becomes one wall of text that hides the duplicates; restructure it into headed sections with one rule per bullet, and re-check each moved fact against the code.
- A bare filename in backticks (`accounts.py`, `store.py`) is relative to some subdirectory. Resolve it with a search that excludes `references/`, `node_modules/` and `.venv/`, because an unfiltered name search matches vendored third-party files and hides the real miss. A name that resolves to two project files (`events.py` in two packages) needs its prefix written in the doc.
- When two files state the same rule (a layer order, a program count), check both against the config that enforces it (`.importlinter`, `supervisord.conf`, the lint baseline). If an agent or persona file such as `AGENTS.md` disagrees, report it and leave it unedited.
