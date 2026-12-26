"""Endpoints for other systems, such as a branch's point of sale or a mobile app.

Every call runs as the user whose API key was sent, so the same roles, branch
access and workflow apply as in the browser.
"""

import frappe
from frappe import _
from frappe.model.workflow import apply_workflow

from branch_cash.ledger import get_cash_balance, get_pending_total


@frappe.whitelist(methods=["POST"])
def create_request(
	branch: str,
	purpose: str,
	items: list | str,
	client_reference: str,
	required_by: str | None = None,
) -> dict:
	"""Create a Cash Request and send it for approval.

	R9: client_reference makes the call safe to repeat. If the network drops before
	the reply arrives, sending the same reference again returns the first request.
	"""
	existing = find_by_reference(client_reference)
	if existing:
		return existing

	doc = frappe.new_doc("Cash Request")
	doc.update(
		{
			"branch": branch,
			"purpose": purpose,
			"required_by": required_by,
			"client_reference": client_reference,
		}
	)
	for item in frappe.parse_json(items):
		doc.append("items", {key: item.get(key) for key in ("description", "expense_account", "amount")})

	frappe.db.savepoint("create_cash_request")
	try:
		doc.insert()
	except frappe.UniqueValidationError:
		# The same call arrived twice at once and the other one was saved first.
		frappe.db.rollback(save_point="create_cash_request")
		frappe.clear_last_message()
		return find_by_reference(client_reference, for_update=True)

	return as_response(apply_workflow(doc, "Send for Approval"))


@frappe.whitelist(methods=["GET"])
def get_branch_position(branch: str) -> dict:
	"""Cash in the branch now, and how much of it is already asked for."""
	profile = frappe.get_doc("Branch Cash Profile", branch)
	profile.check_permission("read")

	balance = get_cash_balance(profile.cash_account)
	pending = get_pending_total(branch)
	return {
		"branch": branch,
		"company": profile.company,
		"currency": frappe.get_cached_value("Company", profile.company, "default_currency"),
		"approval_limit": profile.approval_limit,
		"balance": balance,
		"pending": pending,
		"available": balance - pending,
	}


def find_by_reference(client_reference: str, for_update: bool = False) -> dict | None:
	if not client_reference:
		frappe.throw(_("client_reference is required."))

	request = frappe.db.get_value(
		"Cash Request",
		{"client_reference": client_reference},
		["name", "owner", "workflow_state", "total_amount"],
		as_dict=True,
		for_update=for_update,
	)
	if request and request.owner != frappe.session.user:
		frappe.throw(_("This client_reference is already in use."), frappe.DuplicateEntryError)

	return as_response(request) if request else None


def as_response(request) -> dict:
	return {
		"name": request.name,
		"workflow_state": request.workflow_state,
		"total_amount": request.total_amount,
	}
