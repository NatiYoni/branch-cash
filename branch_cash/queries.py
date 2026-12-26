"""Search results for Link fields on the request form.

Branch staff have no permission on Branch or Account, so the standard Link
search would show them nothing. These return only the rows they need.
"""

import frappe

from branch_cash.branch_cash.doctype.cash_request.cash_request import expense_account_filters


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def branches(doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict):
	# get_list applies the user's branch access
	return frappe.get_list(
		"Branch Cash Profile",
		filters={"disabled": 0, "branch": ["like", f"%{txt}%"]},
		fields=["branch", "company"],
		order_by="branch",
		offset=start,
		limit=page_len,
		as_list=True,
	)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def expense_accounts(doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict):
	profile = frappe.get_doc("Branch Cash Profile", filters.get("branch"))
	profile.check_permission("read")

	# get_all because branch staff can't read Account. The filters decide what they see.
	return frappe.get_all(
		"Account",
		filters={**expense_account_filters(profile.company), "name": ["like", f"%{txt}%"]},
		fields=["name", "account_number"],
		order_by="name",
		offset=start,
		limit=page_len,
		as_list=True,
	)
