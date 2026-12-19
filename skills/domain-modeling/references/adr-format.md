# ADR format and lifecycle

ADRs live in `docs/adr/` (or `<context>/docs/adr/` for context-local decisions in a multi-context repo) with sequential numbering: `0001-slug.md`, `0002-slug.md`, and so on.

Create `docs/adr/` lazily, only when the first ADR is needed.

## Template

```markdown
# {Short title of the decision}

{1-3 sentences: the context, what was decided, and why.}
```

An ADR can be a single paragraph. The value is recording *that* a decision was made and *why*, not filling out template sections.

## Optional sections

Include these only when they add genuine value:

- **Considered Options:** when rejected alternatives are worth remembering, or when superseding a previous ADR.
- **Consequences:** when non-obvious downstream effects must be called out.

## Superseding an ADR (delete, do not hoard)

The code states *what* the system does and stays the source of truth for it. An ADR records *why*.

When code moves on from an existing ADR:

1. Write a new ADR for the new decision.
2. Record the old approach in its **Considered Options** section (what was used before and why it was dropped).
3. Delete the superseded ADR file. Git preserves full history; do not leave stale or superseded files in `docs/adr/`.

Delete any ADR that no longer meets the three-part bar below.

## Numbering

Scan `docs/adr/` (and recent deletions in git history if the highest-numbered ADR was just removed) for the highest existing number and increment by one.

## When to offer an ADR

All three must be true:

1. **Hard to reverse:** changing direction later carries real cost.
2. **Surprising without context:** a future reader will ask "why did they build it this way?".
3. **The result of a real trade-off:** genuine alternatives existed and one was chosen for concrete reasons.

Skip easy-to-reverse choices, unsurprising choices, and choices with no real alternative.

### What qualifies

- **Architectural shape:** monorepo structure, write-model and read-model split, event-driven vs request/response core.
- **Integration patterns between contexts:** domain events instead of synchronous HTTP, ownership of shared identifiers.
- **Technology choices carrying lock-in:** database, message bus, auth provider, deployment target (not every small library).
- **Boundary and scope decisions:** explicit "no"s defining which context owns what data and what stays out of bounds.
- **Deliberate deviations from the obvious path:** manual SQL instead of an ORM, custom scheduler instead of a framework default, preventing future contributors from "fixing" an intentional choice.
- **Constraints invisible in code:** compliance rules, regulatory limits, partner API latency contracts.
- **Load-bearing rejected alternatives:** non-obvious rejections recorded so future architecture reviews or surveys do not re-suggest the same dropped option.
