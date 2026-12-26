# Rules

What Branch Cash guarantees. Code that implements a rule names it in a comment, and the tests carry the number in
their names. A pull request that changes a rule updates this table.

| | Rule | Code | Tests |
|---|---|---|---|
| **R1** | A branch manager alone can approve up to the branch's limit. Above it, finance approves too. | `install.py` `TRANSITIONS`, `cash_request.py` `set_totals` | `test_r1_*` |
| **R2** | Nobody approves or rejects their own request, by button or by API. | `cash_request.py` `validate_not_own_decision` | `test_r2_*` |
| **R3** | Approval steps can't be skipped, even by a user with the submit permission. | `cash_request.py` `before_submit` | `test_r3_*` |
| **R4** | What was sent for approval is what gets approved. Contents are locked outside Draft. | `cash_request.py` `validate_unchanged` | `test_r4_*` |
| **R5** | Approval and posting happen together or not at all. | `cash_request.py` `on_submit` | `test_r5_*` |
| **R6** | An approval never takes a branch's cash below zero, including when two happen at once. | `cash_request.py` `validate_cash_available`, `ledger.py` | `test_r6_*` |
| **R7** | Cancelling a request reverses its entry. The entry can't be cancelled on its own. | `cash_request.py` `on_cancel` | `test_r7_*` |
| **R8** | People see only the branches they were given. With none given, they see nothing. | `permissions.py` | `test_r8_*` |
| **R9** | Repeating an API call with the same reference never creates a second request. | `api.py`, unique index on `client_reference` | `test_r9_*` |

R6 covers cash requests. A Journal Entry written by hand in ERPNext can still overdraw a branch's account.
