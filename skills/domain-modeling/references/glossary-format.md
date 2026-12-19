# GLOSSARY.md format

## Structure

```markdown
# {Context Name}

{One or two sentence description of what this context is and why it exists.}

## Language

**Order**:
{One or two sentence definition of the term.}
_Avoid_: Purchase, transaction

**Invoice**:
A request for payment for an **Order**, sent to its **Customer** after delivery.
_Avoid_: Bill, payment request

**Customer**:
A person or organization that places an **Order**.
_Avoid_: Client, buyer, account
```

## Rules

- **Be opinionated.** When multiple words name the same concept, pick one canonical term and list the rejected synonyms under `_Avoid_`.
- **Keep definitions tight.** One or two sentences max. State what the concept is, not how code implements it.
- **Bold other glossary terms inside definitions.** Write `**Order**` when a definition refers to another term so the sentence expresses the relationship directly.
- **Include only domain terms for this context.** Leave out general programming concepts (timeouts, retries, error wrappers, utility patterns) unless they hold a specific meaning unique to this domain.
- **Exclude implementation details.** No database table names, file paths, class names, or framework primitives belong in `GLOSSARY.md`.
- **Group under subheadings** only when natural clusters emerge; a flat list is fine for a single cohesive area.

## Single vs multi-context repos

- **Single context (most repos):** one `GLOSSARY.md` at the repo root.
- **Multiple contexts:** one `GLOSSARY-MAP.md` at the repo root grounded in DDD [Bounded Context](https://martinfowler.com/bliki/BoundedContext.html), listing each context, where its glossary lives, and how contexts relate:

```markdown
# Glossary Map

## Contexts

- [Ordering](./src/ordering/GLOSSARY.md): receives and tracks customer orders
- [Billing](./src/billing/GLOSSARY.md): generates invoices and processes payments
- [Fulfillment](./src/fulfillment/GLOSSARY.md): manages warehouse picking and shipping

## Relationships

- **Ordering -> Fulfillment**: Ordering emits `OrderPlaced` events; Fulfillment consumes them to start picking
- **Fulfillment -> Billing**: Fulfillment emits `ShipmentDispatched` events; Billing consumes them to generate invoices
- **Ordering <-> Billing**: Shared types for `CustomerId` and `Money`
```

Infer which layout applies from the repo:

- If `GLOSSARY-MAP.md` exists, read it to find the active context.
- If only a root `GLOSSARY.md` exists, treat the repo as single-context.
- If neither exists, create a root `GLOSSARY.md` lazily when the first term settles.

When multiple contexts exist and the active context is ambiguous, confirm with `ask`.
