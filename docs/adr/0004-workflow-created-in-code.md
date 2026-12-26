# ADR-0004: Create the workflow at install, not as a fixture

**Status:** accepted, December 2026

## Context

Apps usually ship a Workflow as a fixture. Fixtures are imported again on every `bench migrate`, which overwrites
what the site has. Approval steps are something each company adjusts.

## Decision

`after_install` creates the workflow once, and leaves it alone if it exists.

## Consequences

- Changes a company makes to its approval steps survive upgrades.
- A later version that needs a new step has to add it in a patch.
- The rules in [rules.md](../rules.md) that matter for money (R2 to R6) are checked in the document's own code, so
  editing the workflow can't switch them off.
