---
name: unslop
description: "Use when writing or editing non-doc human prose (replies, cover letters, release notes, messages to people, product and landing-page copy): cuts AI tells (puffery, filler, em dashes, jargon) and adds a human voice. Not for technical docs or README audits (use technical-writing), nor for fiction or quoted text."
---

# Unslop

Edit text to remove AI patterns and add human voice.

## Process

1. Pick the mode below (assistant reply vs copy-editing an author draft).
2. Scan for the patterns below.
3. Rewrite, preserving meaning and intended tone.
4. Self-audit: "What makes this obviously AI generated?" Fix remaining tells.

Applies to anything you write: replies, docs, comments, commit messages. In a bulk sweep, list the hits and rewrite each sentence rather than substituting a character.

## Two modes: assistant replies vs copy-editing

- **Assistant and technical replies:** Write clean, direct technical English; never mirror prompt typos or casual slang. Use full human names for projects and boards, never internal slugs or short codes. Keep most sentences short, one point per sentence, with plain verbs (`is`, `has`, `fix`, `add`, `run`, `check`). Pick the smallest format that fits: plain prose by default; recommendation first with verb-led numbered steps for plans; Symptom -> Evidence -> Cause -> Fix -> Verification for debugging; skip empty sections in briefs or digests. Use light markdown only where it helps scanning (never bold every bullet or force a table for two or three facts). Skip throat clearing and closing wrap-ups; end on the last fact or next action, and keep reports shorter than the work.
- **Copy-editing author-written drafts:** Preserve the author's voice: keep natural casual rhythm, intentional contractions or lowercase style, short constraint-then-action clauses (and brief parenthetical tradeoffs like "keep the batch small (memory is tight on worker nodes), then flush"), and concrete technical terms. Cut repetition, hedging, and AI filler without turning a casual draft into stiff corporate prose.

## Adding soul

Removing patterns is half the job. Sterile, voiceless writing is just as obvious.

- **Have opinions.** React to facts instead of neutrally listing pros and cons.
- **Vary rhythm.** Short sentences, then longer ones that take their time.
- **Acknowledge complexity.** "Impressive but also kind of unsettling" beats "impressive."
- **Use "I" when it fits.** First person isn't unprofessional.
- **Let some mess in.** Perfect structure looks machine-made.
- **Be specific.** Not "this is concerning" but "there's something unsettling about agents churning away at 3am."

Voice comes from the source or the author. Never invent an opinion, anecdote, number, or mistake to sound human.

## Patterns to detect and fix

### Content

1. **Puffery.** "pivotal moment", "testament to", "evolving landscape", "setting the stage for", "indelible mark", "deeply rooted". State what happened.
2. **Name-dropping.** Listing media outlets without context. Pick one, say what was said.
3. **Superficial -ing phrases.** "highlighting...", "ensuring...", "reflecting...", "showcasing...", "fostering...". Delete or expand with real sources.
4. **Promotional language.** "nestled", "vibrant", "breathtaking", "groundbreaking", "renowned", "stunning", "must-visit", "seamless", "comprehensive". Use neutral descriptions.
5. **Vague attributions.** "Experts believe", "Industry reports suggest", "Some critics argue". Name the source or delete.
6. **Formulaic challenges.** "Despite challenges... continues to thrive." Replace with specific facts.

### Language

7. **AI vocabulary.** Additionally, crucial, delve, enduring, enhance, fostering, garner, highlights, interplay, intricate, landscape (abstract), leverage, pivotal, showcase, tapestry (abstract), testament, underscore, vibrant. Replace with plain words.
8. **Fancy ways to say "is".** "serves as", "stands as", "boasts", "features". Say "is" or "has".
9. **"Not just X, but Y."** State the point directly.
10. **Rule of three.** Don't force ideas into groups of three; use the natural number.
11. **Synonym cycling.** Pick one term per concept and repeat it.
12. **False ranges.** "from X to Y" where X and Y aren't on a scale. List topics directly.

### Style

13. **Em dashes.** Use none. End the sentence or use a comma. No en dashes or hyphen-as-dash substitutes. Parentheses for code (`fn()`), units, ranges, and brief author-written tradeoffs during copy-editing are fine.
14. **Colon overuse.** Colons introduce a list or example, not mid-sentence clauses. Drop "If you're coming from X: Y" framing and state the point directly.
15. **Boldface and table overuse.** Don't bold every proper noun, acronym, or bullet, and don't force a table for two or three facts.
16. **Inline-header lists.** Convert "**Performance:** Performance improved..." to prose. A bold lead-in ending in a period with new detail ("**Retries.** Failed calls retry three times.") is fine.
17. **Title case headings.** Use sentence case.
18. **Decorative emoji.** Ban in skills, agent files, replies, commits, comments, and CLI chrome. Keep only informational assets/icons; write `ok` / `fail` / `warn` instead of decorative checks or warnings.
19. **Curly quotes.** Replace with straight quotes.

### Communication artifacts

20. **Chatbot phrases.** "I hope this helps!", "Let me know if...", "Of course!", "Certainly!", "Found the smoking gun!" Remove.
21. **Cutoff disclaimers.** "While specific details are limited..." Find sources or remove.
22. **Sycophantic tone.** "Great question! You're absolutely right!" Respond directly.

### Filler

23. **Filler phrases.** "In order to" -> "To", "Due to the fact that" -> "Because"; delete "It is important to note that".
24. **Excessive hedging.** "could potentially possibly be argued that it might" -> "may".
25. **Generic conclusions and wrap-ups.** Cut "The future looks bright." and closing summaries that repeat the reply; end on the last fact or next action.

### Jargon

26. **Abstract metaphor nouns.** Replace metaphorical uses with concrete words: substrate -> base, wedge in -> add, vector -> way/method, locus/vantage/nexus/primitive/harness/surface/bedrock/scaffolding/modality/paradigm/north star/flywheel -> plain mechanism, gold-plating -> more than the job needs, ratchet -> a limit that only tightens, evacuate -> move out, endgame -> last phase. Literal technical uses are fine.

### Plain speech

27. **Say what it does, not how it feels.** Replace feelings ("types that follow your schema") with mechanisms or numbers ("a column rename fails the build"). Cut any sentence that could sit unchanged in another project's docs.
28. **Shorten or split dense sentences.** One idea per sentence; break any sentence that needs backtracking.
29. **Active voice.** Name the actor ("the compiler validates queries"); use passive only when the actor is unknown or irrelevant.
30. **Cut adverbs, or use a stronger verb.** "significantly improves" -> the measured delta.
31. **Prefer the plain word.** utilize/leverage -> use, facilitate -> help, numerous -> many, in the event that -> if.
32. **Pages someone scans.** Keep provenance (run ids, frame numbers, timestamps, file paths) in a log or toggle, and rename internal states for outsiders (`AWAIT_REVIEW` -> "Waiting for a person"). Write each step as one line of action plus one line of state.
33. **Change-log narration in docs.** Cut "Removed on <date>", "moved from X", "per the owner". Docs describe what is; git is the record.
34. **Figurative verbs and personified code.** Replace "the parser swallows errors" or "the cache remembers" with what the code literally does.
35. **Dropped small words.** Write whole sentences with articles and verbs; spell out arrows and abbreviations in prose.
