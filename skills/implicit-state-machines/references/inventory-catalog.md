# Machine inventory catalog

When running Phase 1 in `SKILL.md`, scan for these recurring implicit state machine families after searching for status enums, boolean lifecycle flags, locks/atomics, retry loops, timers/expiry, multi-step transactions, callbacks, and catch-all error handlers:

- sessions, leases, claims, ownership, and reclaim after exit or expiry
- install, provision, publish, and completion reporting
- queues, retries, timeouts, generations, and quarantine
- reference counts, suspend counts, and borrowed-resource hand-off
- caches, residency windows, and dual views of the same bytes
- approval, payment, and upload flows with a partial-failure path
- membership, failover, and reconfiguration
- restart and recovery from saved state after a crash
- two versions of the code or the data format running at once
