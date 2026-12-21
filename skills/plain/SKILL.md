---
name: plain
description: Manual only. Load it when the user names this skill or types /plain or /bro. Says the last message, or what the user typed after the command, in plain human language with no jargon or codenames, then teaches the expert words for it, each one explained plainly.
disable-model-invocation: true
---

One command, one answer in two parts: first say it in everyday words, then teach the expert words for it. `/bro` is an alias some installs configure.

The subject is what the user typed after the command. With nothing typed, it is your last message and the work it reports. Start from their own files, code and words, not a summary.

## Voice and style

Apply these rules across both parts:

- Lead with the answer in sentence 1; skip throat clearing and closing wrap-ups, and end on the last fact.
- Write clean technical English without mirroring prompt typos or casual slang.
- Use mostly short, single-point sentences in active voice with plain verbs (`is`, `has`, `fix`, `add`, `run`, `check`), not inflated ones (`serves as`, `underscores`, `highlights`, `showcases`, `leverage`, `seamless`, `pivotal`, `comprehensive`).
- Prefer concrete mechanisms, real file paths, and full human names over vague abstractions or internal slugs.
- State tradeoffs in short clauses or parentheses, constraint then action (for example: "keep the queue small (memory is tight), then drop stale jobs").
- Use light markdown only where it helps scanning: never bold every bullet, never force a table for two or three facts, and use no em dashes or curly quotes.

## 1. Say it in everyday words

Restate the subject. Drop the jargon, aliases, and codenames; use the real names or describe the thing in words. Say it more simply and concisely, like one person talking to another. When the subject is your last message, end this part with what works now, how it reaches the goal, and the one next step.

If the subject could be two or three different problems, name each in one line with the sign that tells it apart, pick the most likely one, and say why.

## 2. Teach the expert words

Give the terms an expert would use for this subject, ranked by how much each would change what gets built. Give only terms that pass that test: a small subject has 3, a whole project has up to 12. For each term give:

- the word, and what it means in one sentence a person outside the field would follow, with something from their own project as the example
- the phrase of theirs, or of part 1, that it names
- one real project, paper or system that uses it that way, with a link
- what it lets them ask an agent for, as a sentence they could type

Then, in this order:

1. Name what they did not mention but should care about.
2. For a subject the size of a project, pick 2 or 3 neighbouring fields that solved the same shape of problem under other names. For each, say what carries over, where the comparison breaks, and which terms come back.
3. Rewrite part 1 with the new words and mark which word replaced which phrase.

A term is explained properly when the user could use it correctly in their next message. No meaning leans on another term from the list unless that term came earlier. Open every link and confirm it uses the term that way; cut any citation you cannot confirm. No padding.
