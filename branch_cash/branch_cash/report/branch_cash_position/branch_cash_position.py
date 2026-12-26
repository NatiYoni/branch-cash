# Copyright (c) 2026, Natnael Yonas and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.query_builder import Case
from frappe.query_builder.functions import Sum
from frappe.utils import flt, getdate

from branch_cash.constants import PENDING_STATES


def execute(filters: dict | None = None):
	filters = frappe._dict(filters or {})
	if not (filters.from_date and filters.to_date):
		frappe.throw(_("Choose a from date and a to date."))
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("The from date must be before the to date."))

	return get_columns(), get_data(filters)


def get_columns() -> list[dict]:
	def money(fieldname, label):
		return {
			"fieldname": fieldname,
			"label": label,
			"fieldtype": "Currency",
			"options": "currency",
			"width": 125,
		}

	return [
		{"fieldname": "branch", "label": _("Branch"), "fieldtype": "Data", "width": 120},
		{"fieldname": "company", "label": _("Company"), "fieldtype": "Data", "width": 140},
		money("opening", _("Opening")),
		money("received", _("Received")),
		money("paid_by_request", _("Paid by Request")),
		money("other_payments", _("Other Payments")),
		money("closing", _("Closing")),
		money("pending", _("Pending Approval")),
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Data", "hidden": 1},
	]


def get_data(filters) -> list[dict]:
	# get_list applies the user's branch and company access, so everything
	# below only sees branches this user may see.
	profiles = frappe.get_list(
		"Branch Cash Profile",
		filters={"company": filters.company} if filters.company else {},
		fields=["branch", "company", "cash_account"],
		order_by="company, branch",
		limit=0,
	)
	if not profiles:
		return []

	movements = get_movements([p.cash_account for p in profiles], filters.from_date, filters.to_date)
	pending = get_pending([p.branch for p in profiles])

	rows = []
	for profile in profiles:
		movement = movements.get(profile.cash_account, frappe._dict())
		opening, received = flt(movement.opening), flt(movement.received)
		paid, paid_by_request = flt(movement.paid), flt(movement.paid_by_request)
		rows.append(
			{
				"branch": profile.branch,
				"company": profile.company,
				"opening": opening,
				"received": received,
				"paid_by_request": paid_by_request,
				"other_payments": paid - paid_by_request,
				"closing": opening + received - paid,
				"pending": flt(pending.get(profile.branch)),
				"currency": frappe.get_cached_value("Company", profile.company, "default_currency"),
			}
		)
	return rows


def get_movements(accounts: list[str], from_date, to_date) -> dict:
	"""One row per cash account, from a single pass over the ledger."""
	gle = frappe.qb.DocType("GL Entry")
	request = frappe.qb.DocType("Cash Request")
	in_period = gle.posting_date >= from_date

	rows = (
		frappe.qb.from_(gle)
		.left_join(request)
		.on(
			(gle.voucher_type == "Journal Entry")
			& (request.journal_entry == gle.voucher_no)
			& (request.docstatus == 1)
		)
		.select(
			gle.account,
			Sum(Case().when(gle.posting_date < from_date, gle.debit - gle.credit).else_(0)).as_("opening"),
			Sum(Case().when(in_period, gle.debit).else_(0)).as_("received"),
			Sum(Case().when(in_period, gle.credit).else_(0)).as_("paid"),
			Sum(Case().when(in_period & request.name.isnotnull(), gle.credit).else_(0)).as_(
				"paid_by_request"
			),
		)
		.where(gle.account.isin(accounts) & (gle.is_cancelled == 0) & (gle.posting_date <= to_date))
		.groupby(gle.account)
	).run(as_dict=True)

	return {row.account: row for row in rows}


def get_pending(branches: list[str]) -> dict:
	request = frappe.qb.DocType("Cash Request")
	rows = (
		frappe.qb.from_(request)
		.select(request.branch, Sum(request.total_amount))
		.where(
			request.branch.isin(branches)
			& (request.docstatus == 0)
			& request.workflow_state.isin(PENDING_STATES)
		)
		.groupby(request.branch)
	).run()
	return dict(rows)
