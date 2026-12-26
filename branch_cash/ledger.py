import frappe
from frappe.query_builder.functions import Coalesce, Sum
from frappe.utils import flt, today

from branch_cash.constants import PENDING_STATES


def get_cash_balance(cash_account: str, lock: bool = False) -> float:
	"""Balance of a branch's cash account today, in company currency.

	Pass lock=True when a decision depends on the answer. Transactions run at
	REPEATABLE READ, so a plain SELECT returns the balance as it was when the
	transaction started, even after waiting for another approval to finish. A
	locking read returns the latest committed balance.
	"""
	gle = frappe.qb.DocType("GL Entry")
	query = (
		frappe.qb.from_(gle)
		.select(Coalesce(Sum(gle.debit - gle.credit), 0))
		.where((gle.account == cash_account) & (gle.is_cancelled == 0) & (gle.posting_date <= today()))
	)
	if lock:
		query = query.for_update()

	return flt(query.run()[0][0])


def get_pending_total(branch: str) -> float:
	"""Total of the requests that are waiting for an approval."""
	request = frappe.qb.DocType("Cash Request")
	query = (
		frappe.qb.from_(request)
		.select(Coalesce(Sum(request.total_amount), 0))
		.where(
			(request.branch == branch)
			& (request.docstatus == 0)
			& request.workflow_state.isin(PENDING_STATES)
		)
	)
	return flt(query.run()[0][0])
