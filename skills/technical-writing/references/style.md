# Google-style details

- Instructions: no "please". Never "simply", "easy", or "quickly" in a procedure.
- Link with words that say where the link goes: the page title or a short description. Never "click here". Prefer a sentence of context on the page over a link off it.
- Headings carry the point, not just the topic ("Pick the mode first", not "Modes"). Sentence case. A task heading is a bare verb phrase ("Create an instance"). A concept heading is a noun phrase. One h1 per page, no skipped levels.
- UI elements go in bold. Use serial commas. Drop "etc." and say up front that a list is partial.

## Worked example

Before:

> Configuration of the lint warning budget script parameters is performed via warnings.json. Note that it's important to remember that running with --write, which updates the committed budget to reflect the current count, should only be done when lowering it. If exceeded, CI fails.

After:

> `check-warnings` reads the committed budget from `warnings.json` and counts the lint warnings. If the count exceeds the budget, CI fails. Run `check-warnings --write` only to lower the budget.
