# Copyright (c) 2026, Natnael Yonas and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, fmt_money, today

from branch_cash.constants import APPROVED, CANCELLED, DRAFT, PENDING_STATES
from branch_cash.ledger import get_cash_balance

# R5: ERPNext posts a Journal Entry with more than 100 rows in the background. The
# posting has to succeed or fail together with the approval, so stay well below.
MAX_ITEMS = 50

# R4: what the approver saw. None of it may change once the request leaves Draft.
LOCKED_FIELDS = (
	"branch",
	"company",
	"cost_center",
	"request_date",
	"required_by",
	"purpose",
	"client_reference",
	"total_amount",
	"approval_limit",
	"needs_finance_approval",
)


class CashRequest(Document):
	def validate(self):
		before = self.get_doc_before_save()

		if before and before.workflow_state != DRAFT:
			self.validate_not_own_decision(before)
			self.validate_unchanged(before)
			return

		if before and self.owner != frappe.session.user:
			frappe.throw(_("Only the requester can change a draft."), frappe.PermissionError)

		self.set_defaults_from_profile()
		self.validate_items()
		self.set_totals()

	def before_submit(self):
		# R3: role permissions alone would let a manager submit a draft through the
		# API and skip the approval steps.
		if self.workflow_state != APPROVED:
			frappe.throw(_("A Cash Request can only be submitted by approving it."))

		self.validate_cash_available()
		self.approved_by = frappe.session.user

	def on_submit(self):
		self.db_set("journal_entry", self.make_journal_entry())

	def before_cancel(self):
		if self.workflow_state != CANCELLED:
			frappe.throw(_("Use the Cancel action on the request."))

	def on_cancel(self):
		# R7. The workflow only lets finance cancel, and that covers the entry too.
		entry = frappe.get_doc("Journal Entry", self.journal_entry)
		entry.flags.ignore_permissions = True
		entry.cancel()

	def on_trash(self):
		if self.workflow_state != DRAFT and frappe.session.user != "Administrator":
			frappe.throw(_("Only a draft can be deleted."))

	def validate_not_own_decision(self, before):
		"""R2: the workflow blocks self approval, but only when its buttons are used.
		Saving the document with a new state through the API skips that check."""
		decided = before.workflow_state in PENDING_STATES and self.workflow_state != before.workflow_state
		if decided and self.owner == frappe.session.user:
			frappe.throw(_("You can't approve or reject your own request."), frappe.PermissionError)

	def validate_unchanged(self, before):
		def contents(doc):
			rows = [(row.description, row.expense_account, flt(row.amount, 2)) for row in doc.items]
			return [doc.get_formatted(field) for field in LOCKED_FIELDS], rows

		if contents(self) != contents(before):
			frappe.throw(_("A request can't be changed after it was sent for approval."))

	def set_defaults_from_profile(self):
		"""Fields the user sees as read-only. The API doesn't enforce read-only,
		so they are always set here and never trusted from the client."""
		profile = get_profile(self.branch)
		self.company = profile.company
		self.cost_center = profile.cost_center
		self.approval_limit = profile.approval_limit
		self.request_date = today()
		self.approved_by = None
		self.journal_entry = None

	def validate_items(self):
		if len(self.items) > MAX_ITEMS:
			frappe.throw(_("A request can have at most {0} items.").format(MAX_ITEMS))

		valid_accounts = set(
			frappe.get_all(
				"Account",
				filters={
					"name": ["in", [row.expense_account for row in self.items]],
					**expense_account_filters(self.company),
				},
				pluck="name",
			)
		)
		for row in self.items:
			if flt(row.amount) <= 0:
				frappe.throw(_("Row {0}: the amount must be more than zero.").format(row.idx))
			if row.expense_account not in valid_accounts:
				frappe.throw(
					_("Row {0}: {1} is not an active expense account of {2}.").format(
						row.idx, row.expense_account, self.company
					)
				)

	def set_totals(self):
		self.total_amount = flt(sum(flt(row.amount) for row in self.items), self.precision("total_amount"))
		self.needs_finance_approval = int(self.total_amount > flt(self.approval_limit))

	def validate_cash_available(self):
		# R6: without the lock, two approvals at the same moment would both see
		# enough cash. With it, the second waits until the first is committed.
		balance = get_cash_balance(get_profile(self.branch).cash_account, lock=True)

		if self.total_amount > balance:
			currency = frappe.get_cached_value("Company", self.company, "default_currency")
			frappe.throw(
				_("{0} has {1} in cash, which doesn't cover this request of {2}.").format(
					self.branch,
					fmt_money(balance, currency=currency),
					fmt_money(self.total_amount, currency=currency),
				),
				title=_("Not enough cash"),
			)

	def make_journal_entry(self) -> str:
		"""R5: debit each expense, credit the branch's cash account."""
		entry = frappe.new_doc("Journal Entry")
		entry.voucher_type = "Cash Entry"
		entry.company = self.company
		entry.posting_date = today()
		entry.user_remark = _("Cash Request {0}: {1}").format(self.name, self.purpose)

		for row in self.items:
			entry.append(
				"accounts",
				{
					"account": row.expense_account,
					"debit_in_account_currency": row.amount,
					"cost_center": self.cost_center,
					"user_remark": row.description,
				},
			)
		entry.append(
			"accounts",
			{
				"account": get_profile(self.branch).cash_account,
				"credit_in_account_currency": self.total_amount,
				"cost_center": self.cost_center,
			},
		)

		# Approving the request is the authority to post. Branch managers have no
		# rights on Journal Entry and don't need them.
		entry.flags.ignore_permissions = True
		entry.insert()
		entry.submit()
		return entry.name


def get_profile(branch: str):
	profile = frappe.db.get_value(
		"Branch Cash Profile",
		{"branch": branch, "disabled": 0},
		["name", "company", "cost_center", "cash_account", "approval_limit"],
		as_dict=True,
	)
	if not profile:
		frappe.throw(_("Branch {0} has no active Branch Cash Profile.").format(branch))
	return profile


def expense_account_filters(company: str) -> dict:
	return {
		"company": company,
		"root_type": "Expense",
		"is_group": 0,
		"disabled": 0,
		"account_currency": frappe.get_cached_value("Company", company, "default_currency"),
	}
