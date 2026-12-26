# ADR-0003: Read the balance with a lock when approving

**Status:** accepted, December 2026

## Context

A branch holds 50,000. Two requests of 30,000 are approved at the same moment. If both read the balance before
either posts, both pass the check and the branch ends at minus 10,000.

MariaDB runs these transactions at REPEATABLE READ. A plain `SELECT` returns data as it was when the transaction
first read, so waiting for the other approval isn't enough on its own: the second one would still see 50,000.

## Decision

The check in `before_submit` reads the balance with `SELECT ... FOR UPDATE`. That waits for the other transaction
and then reads the latest committed rows. The form and the report use the plain read, so viewing never blocks.

## Alternatives

- **Lock the branch's profile row, then read normally.** Serialises the approvals, but the read is still the old one.
- **Store a running balance.** Quick to read and lock, but a second copy of the ledger that can drift from it.

## Consequences

- Approvals for one branch queue behind each other, as do other postings to its cash account.
- `test_r6_two_approvals_cant_spend_the_same_cash` runs the race on two connections. It fails if the lock is removed.
