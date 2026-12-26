# How we work on Branch Cash

These rules keep `main` releasable and make every change easy to review, even when one person is doing all of the
work.

## 1. Every change has a key

- Work starts from a GitHub issue. Its key is `BC-<issue number>`. A small change with no issue uses its PR number.
- Branch: `BC-<n>-<short-slug>`, for example `BC-12-rejection-reason`.
- One concern per branch. If you find a second problem, open a second issue.

## 2. Titles say what changed for the user

Format: `BC-<n> <type>(<scope>): <outcome in plain words>`

- `type`: `feat`, `fix`, `test`, `perf`, `refactor`, `docs`, `ci`, `chore`.
- `scope`: `request`, `access`, `ledger`, `api`, `report`, `docker`.
- Good: `BC-14 fix(request): a rejected request can be sent again`
- Weak: `BC-14 fix(request): change validate()`

## 3. Pull requests

Changes land through a PR, and CI must be green before merge. The description follows
[the template](.github/pull_request_template.md): why, what changed, what was verified, what was left out, and what a
deployer must do. State any assumption you made.

## 4. Checks

```sh
ruff check && ruff format --check
docker compose run --rm --build tests    # coverage floor 80%
```

- Tests run on a real ERPNext site. Permissions, the workflow, posting and locking are what is being tested, so they
  are never mocked.
- A bug fix comes with a test that failed before the fix.
- Never skip or loosen a test, or lower the coverage floor, to make CI pass.

## 5. Rules are numbered

The guarantees are listed as R1, R2, … in [docs/rules.md](docs/rules.md). Code that implements a rule names it in a
comment, and its tests carry the number. A PR that changes a rule updates the table.

## 6. Decisions are written down

A decision that is expensive to reverse gets an ADR in [docs/adr](docs/adr): context, decision, alternatives,
consequences. To change one, add a new ADR that replaces it.

## 7. Frappe defaults for this app

- The server decides. The form script helps the user and is never the only check. `read_only` isn't enforced by the API.
- Use `frappe.get_list` for anything a user sees. `frappe.get_all` skips permissions, so say why when you use it.
- `ignore_permissions` needs a comment that says what gives the right instead.
- Never call `frappe.db.commit()` in request code. The framework commits when the request succeeds.
- DocType changes that affect existing data come with a patch.
- No changes to ERPNext itself. Use hooks, or don't do it.
