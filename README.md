# Branch Cash

**Cash requests for companies with many branches, on ERPNext: asked for at the branch, approved in order, posted to the ledger once.**

[![CI](https://github.com/NatiYoni/branch-cash/actions/workflows/ci.yml/badge.svg)](https://github.com/NatiYoni/branch-cash/actions/workflows/ci.yml)

A branch asks for cash. Its manager approves, and finance also approves when the amount is above the branch's
limit. The last approval checks that the branch holds enough cash and posts the Journal Entry. Each branch sees
only its own requests.

![A cash request waiting for finance](docs/images/form.png)

> **Status:** a portfolio project started in December 2026. It is tested against a real ERPNext 16 site
> and has not been used in production.

## How it works

```mermaid
flowchart LR
  D[Draft] -- Send --> M[Pending Branch Manager]
  M -- "Approve, within limit" --> A[Approved]
  M -- "Approve, above limit" --> F[Pending Finance]
  F -- Approve --> A
  M & F -- Reject --> R[Rejected]
  R -- Revise --> D
  A -- Cancel --> C[Cancelled]
  A -. posts .-> J[(Journal Entry)]
  C -. cancels .-> J
```

| Part | Where |
|---|---|
| Request, limits, posting | [`cash_request.py`](branch_cash/branch_cash/doctype/cash_request/cash_request.py) |
| Form behaviour | [`cash_request.js`](branch_cash/branch_cash/doctype/cash_request/cash_request.js) |
| Branch settings: limit, cash account, cost center | [`branch_cash_profile`](branch_cash/branch_cash/doctype/branch_cash_profile) |
| Approval workflow | [`install.py`](branch_cash/install.py) |
| Branch access | [`permissions.py`](branch_cash/permissions.py) |
| Cash balance | [`ledger.py`](branch_cash/ledger.py) |
| REST endpoints | [`api.py`](branch_cash/api.py) |
| Branch Cash Position report | [`branch_cash_position.py`](branch_cash/branch_cash/report/branch_cash_position/branch_cash_position.py) |

The rules the app keeps, with the code and test behind each one: **[docs/rules.md](docs/rules.md)**.
Decisions: [posting on approval](docs/adr/0001-post-on-approval.md) ·
[branch access](docs/adr/0002-branch-access-is-denied-by-default.md) ·
[checking the balance](docs/adr/0003-locking-read-for-the-balance.md) ·
[workflow in code](docs/adr/0004-workflow-created-in-code.md)

## Try it

Needs Docker and about 8 GB of disk.

```sh
docker compose up --build -d
docker compose logs -f setup     # the first start creates the site, which takes a few minutes
```

Open http://localhost:8080. The password for every user is `local-demo-4821`.

| User | Can |
|---|---|
| `hana@example.com` | ask for cash at Bole |
| `dawit@example.com` | approve for Bole, up to 10,000 birr |
| `sara@example.com` | ask for cash at Piassa and Adama Depot |
| `yonas@example.com` | approve for Piassa and Adama Depot |
| `finance@example.com` | approve above the limit, cancel, and see every branch |

### On an existing bench

```sh
bench get-app https://github.com/NatiYoni/branch-cash
bench --site <site> install-app branch_cash
```

Then create a **Branch Cash Profile** for each branch, give people the *Branch Cash Requester*, *Branch Cash
Manager* or *Branch Cash Finance* role, and add a User Permission on *Branch* for requesters and managers.
Without that User Permission they see nothing.

## REST

Calls run as the user who owns the API key, so roles, branch access and the workflow apply as they do in the browser.

```sh
curl -X POST http://localhost:8080/api/method/branch_cash.api.create_request \
  -H "Authorization: token $API_KEY:$API_SECRET" -H 'Content-Type: application/json' \
  -d '{"branch": "Bole", "purpose": "Printer paper", "client_reference": "pos-881",
       "items": [{"description": "A4 paper", "expense_account": "Office Maintenance Expenses - ST", "amount": 900}]}'

{"message": {"name": "CR-2026-00005", "workflow_state": "Pending Branch Manager", "total_amount": 900.0}}
```

Sending the same `client_reference` again returns the same request.
`GET branch_cash.api.get_branch_position?branch=Bole` returns the cash held and the amount waiting for approval.

## Report

![Branch Cash Position](docs/images/report.png)

*Other Payments* is cash that left a branch without a request, which is usually what finance wants to look into.

## Tests

```sh
docker compose run --rm --build tests
```

This installs the app on a new ERPNext site and runs the suite against MariaDB, including two approvals racing on
separate connections. [CONTRIBUTING.md](CONTRIBUTING.md) has the working rules.

## Known gaps

- Someone with both the manager and finance roles can give both approvals on another person's request.
- Rejecting doesn't ask for a reason.
- A branch has one cash account, in the company's currency.

## License

MIT
