# ADR-0002: No branch assigned means no access

**Status:** accepted, December 2026

## Context

Frappe's User Permissions restrict a user to the branches they are given. A user with no User Permission on Branch
isn't restricted, so a new manager would see every branch's cash until somebody remembered to set it up.

## Decision

Keep User Permission as the place where branches are assigned, and add two hooks that deny access when there is
none: `permission_query_conditions` for lists and reports, and `has_permission` for single documents. Both use the
same function. Finance and System Manager see every branch.

## Alternatives

- **User Permissions alone.** No code, but a forgotten setting exposes everything.
- **A table of users on the branch's profile.** A second place to manage access, which the rest of ERPNext ignores.

## Consequences

- Both hooks are needed. With only the first, a document hidden from the list still opens by its URL.
- Raw SQL and `frappe.get_all` skip these hooks. The report therefore gets its branches from `frappe.get_list` first.
