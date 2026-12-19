# Design red flags

Screen every candidate before synthesis. A red flag is a reason to revise or reject the shape.

## Shallow module

A shallow module exposes a large interface while hiding little complexity. Judge depth by the capability and policy hidden behind the public surface relative to the size of that surface. Prefer a simple interface backed by substantial behavior.

Do not confuse a deep module with a deep call chain. A deep call chain scatters understanding across layers. A deep module concentrates capability behind one interface.

Look for these signs:

- Callers coordinate several methods to complete one operation.
- Public options expose internal stages or implementation choices.
- Learning the interface does not save the caller from learning the implementation.

## Information leakage

Information leakage makes multiple modules depend on the same internal decision. A representation, policy, or protocol detail appears in more than one place, so changing it requires coordinated edits.

Public re-exports of transport or wire types are leakage. Parse external data into domain types behind the interface. Keep storage schemas, framework objects, and protocol details private.

## Temporal decomposition

Temporal decomposition organizes modules by execution order instead of the knowledge they own. Separate load, validate, transform, and save stages often repeat one representation and its invariants across several boundaries.

Group code around domain knowledge and ownership. Methods that run at different times can still belong to one module when they protect the same decisions.

## Pass-through method

A pass-through method forwards the same arguments to another method with the same shape. It adds a layer without hiding complexity.

Remove it or move responsibility to the module that can complete the operation. Keep a forwarding boundary only when it adds policy, adaptation, or a distinct abstraction.

## Deletion test

Imagine deleting the module. If its complexity vanishes, it was a pass-through: collapse it. If the complexity reappears across its callers, it was earning its place.

## One adapter is indirection

Cut an interface only where behavior actually varies across it. One implementation behind an interface is a layer with no payoff; two concrete implementations make a real seam.

## Deepening dependencies

When deepening a cluster of shallow modules, classify its dependencies to pick the seam shape:

| Tier | What it is | Deepening shape |
|---|---|---|
| **In-process** | Pure computation, in-memory state, no I/O | Merge the cluster and verify through the deepened interface directly. No adapter needed. |
| **Local-substitutable** | Dependencies with a real local stand-in (embedded DB, temp filesystem, local server) | Deepen behind the module interface and verify against the local stand-in. Keep the seam internal; add no external port. |
| **Remote-owned** | Your own services across a network boundary (internal APIs, queues, workers) | Define a port at the seam so the deepened module owns the policy and injects the transport adapter (production transport vs local/in-memory adapter when verifying offline). |
| **True-external** | Third-party services you do not control (payments, email, external APIs) | Inject a port at the boundary and back offline checks with a stand-in grounded in recorded real responses or contract checks so it cannot drift. |

## When a decision earns an ADR

Write `docs/adr/NNNN-slug.md` (context, choice, reason, one to three sentences) only when the decision is hard to reverse, surprising without context, and the result of a real trade-off. A decision that fails any of the three goes in the reply.

When code moves on from an existing ADR, write a new ADR for the new decision, record the dropped approach in its **Considered Options** section (what was used before and why it was dropped), and delete the superseded ADR file. Git keeps the history; do not leave stale or superseded ADR files behind. Delete any ADR that no longer meets the three-part bar above. For full ADR format and lifecycle, read `skill://domain-modeling/references/adr-format.md`.
