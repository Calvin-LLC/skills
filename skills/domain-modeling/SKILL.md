---
name: domain-modeling
description: "Manual only. Load it when the user names this skill or types /domain-modeling. Build and sharpen a project's domain language (GLOSSARY.md, GLOSSARY-MAP.md) and architecture decision records (docs/adr/)."
disable-model-invocation: true
---

# Domain modeling

Actively build and sharpen the project's domain model while designing: challenge ambiguous terms, probe edge-case scenarios, cross-check language against live code, and write glossary entries and architecture decisions as they crystallize. Merely reading `GLOSSARY.md` for vocabulary is a one-line habit any task can do; use this skill when shaping or changing the model.

## File structure

Most repos have a single [Bounded Context](https://martinfowler.com/bliki/BoundedContext.html) in the DDD sense:

```text
/
├── GLOSSARY.md
├── docs/
│   └── adr/
│       ├── 0001-event-sourced-orders.md
│       └── 0002-postgres-for-write-model.md
└── src/
```

When a root `GLOSSARY-MAP.md` exists, the repo spans multiple bounded contexts and the map points to each context's glossary and local ADRs:

```text
/
├── GLOSSARY-MAP.md
├── docs/
│   └── adr/                  # system-wide decisions
├── src/
│   ├── ordering/
│   │   ├── GLOSSARY.md
│   │   └── docs/adr/         # context-specific decisions
│   └── billing/
│       ├── GLOSSARY.md
│       └── docs/adr/
```

Create files lazily, only when you have a settled term or an ADR to write. If no `GLOSSARY.md` exists, create it when the first term is resolved. If no `docs/adr/` exists, create it when the first ADR earns its place.

## During the session

### Challenge against the glossary

Read the active `GLOSSARY.md` (or `GLOSSARY-MAP.md` first in multi-context repos). When a term in the discussion conflicts with an existing definition, surface the conflict immediately and settle which meaning holds (use `ask` when the user must choose): "Your glossary defines Cancellation as X, but here it sounds like Y. Which is right?"

### Sharpen fuzzy language

When vague or overloaded terms appear ("account", "item", "record"), propose a precise canonical term and check whether two distinct concepts are being conflated: "You said 'account'; do you mean Customer or User?"

### Stress-test with concrete scenarios

When discussing domain relationships, invent concrete edge-case scenarios that probe boundaries between concepts and force exact definitions.

### Cross-reference with live code

When the discussion states how a domain rule works, check the running code with `lsp` (`symbols`, `definition`, `references`) and `grep`. Surface every contradiction immediately: "The code cancels whole Orders, but we just described partial cancellation. Which should be true?"

### Update `GLOSSARY.md` inline

Capture each resolved term in `GLOSSARY.md` as soon as it settles instead of batching updates at the end. Follow `references/glossary-format.md` for `_Avoid_` synonym lists, bolded inter-term links, and multi-context `GLOSSARY-MAP.md` structure.

Keep `GLOSSARY.md` strictly free of implementation details. Do not treat it as a spec, scratch pad, or code map; it is a domain glossary and nothing else.

### Offer ADRs sparingly and maintain their lifecycle

Offer to create an ADR only when all three hold:

1. **Hard to reverse:** changing direction later carries real cost.
2. **Surprising without context:** a future reader will ask why it was built this way.
3. **The result of a real trade-off:** genuine alternatives existed and one was chosen for specific reasons.

If any of the three is missing, skip the ADR. Follow `references/adr-format.md` for numbering, minimal structure, **Considered Options**, and superseding-by-deletion when code moves on.
