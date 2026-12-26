# ADR-0001: Post the Journal Entry when the request is approved

**Status:** accepted, December 2026

## Context

An approved request has to reach the ledger. If posting can fail separately from the approval, someone has to
find and repair approved requests that never reached the books.

## Decision

Approving submits the Cash Request, and `on_submit` creates and submits the Journal Entry in the same database
transaction. If ERPNext refuses the entry, for example because the period is closed, the approval is rolled back.

The entry is posted with `ignore_permissions`. Branch managers get no rights on Journal Entry. Approving the
request is the only way they can post, and only for the amounts in it.

## Alternatives

- **A background job after approval.** Faster to respond, but a failed job leaves an approved request with no entry.
- **Finance posts by hand.** Work the app exists to remove, and easy to do twice.

## Consequences

- The approver waits for the posting and sees its errors.
- ERPNext moves entries of more than 100 rows to a background job, which would break this. Requests are limited to
  50 items.
