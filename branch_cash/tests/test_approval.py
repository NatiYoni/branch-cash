import frappe
from frappe.model.workflow import WorkflowPermissionError, WorkflowTransitionError, get_transitions

from branch_cash.constants import APPROVED, CANCELLED, DRAFT, PENDING_FINANCE, PENDING_MANAGER
from branch_cash.ledger import get_cash_balance
from branch_cash.tests.utils import (
	EXPENSE,
	FINANCE_USER,
	LIMIT,
	MANAGER_NORTH,
	NORTH,
	OPENING_CASH,
	REQUESTER_NORTH,
	BranchCashTestCase,
)

CASH = f"Cash {NORTH} - ST"


class TestApproval(BranchCashTestCase):
	def test_r1_manager_approves_up_to_the_limit(self):
		request = self.act(self.send(LIMIT), "Approve", MANAGER_NORTH)
		self.assertEqual(request.workflow_state, APPROVED)
		self.assertEqual(request.docstatus, 1)
		self.assertEqual(request.approved_by, MANAGER_NORTH)

	def test_r1_above_the_limit_also_needs_finance(self):
		request = self.act(self.send(LIMIT + 0.01), "Approve", MANAGER_NORTH)
		self.assertEqual(request.workflow_state, PENDING_FINANCE)
		self.assertFalse(request.journal_entry)

		with self.assertRaises(WorkflowTransitionError):
			self.act(request, "Approve", MANAGER_NORTH)

		self.assertEqual(self.act(request, "Approve", FINANCE_USER).workflow_state, APPROVED)

	def test_r2_own_request_cant_be_approved(self):
		request = self.send(user=MANAGER_NORTH)
		with self.assertRaisesRegex(frappe.ValidationError, "Self approval"):
			self.act(request, "Approve", MANAGER_NORTH)

	def test_r2_own_request_cant_be_approved_by_saving_the_state(self):
		"""What a REST client can do: skip the workflow button and send the new state."""
		request = self.send(user=MANAGER_NORTH)
		with self.set_user(MANAGER_NORTH):
			doc = frappe.get_doc("Cash Request", request.name)
			doc.workflow_state = APPROVED
			with self.assertRaisesRegex(frappe.PermissionError, "own request"):
				doc.submit()

	def test_r3_submitting_directly_doesnt_skip_the_approval(self):
		"""Managers hold the submit permission, so they could try it at any step."""
		own_draft = self.make_request(user=MANAGER_NORTH)
		above_limit = self.act(self.send(LIMIT + 1), "Approve", MANAGER_NORTH)
		for request in (own_draft, above_limit):
			with self.set_user(MANAGER_NORTH):
				with self.assertRaisesRegex(frappe.ValidationError, "by approving it"):
					frappe.get_doc("Cash Request", request.name).submit()

	def test_r3_steps_cant_be_skipped(self):
		request = self.make_request()
		with self.set_user(REQUESTER_NORTH):
			doc = frappe.get_doc("Cash Request", request.name)
			doc.workflow_state = PENDING_FINANCE
			with self.assertRaises(WorkflowPermissionError):
				doc.save()

	def test_r4_contents_are_locked_after_sending(self):
		request = self.send()
		changes = (
			lambda doc: doc.items[0].update({"amount": 9_000}),
			lambda doc: doc.items[0].update({"expense_account": "Travel Expenses - ST"}),
			lambda doc: doc.update({"purpose": "Something else"}),
			lambda doc: doc.append("items", {"description": "x", "expense_account": EXPENSE, "amount": 1}),
			lambda doc: doc.update({"needs_finance_approval": 1}),
		)
		for change in changes:
			for user in (REQUESTER_NORTH, MANAGER_NORTH):
				with self.set_user(user):
					doc = frappe.get_doc("Cash Request", request.name)
					change(doc)
					with self.assertRaisesRegex(frappe.ValidationError, "can't be changed"):
						doc.save()

	def test_r4_manager_cant_change_someone_elses_draft(self):
		request = self.make_request()
		with self.set_user(MANAGER_NORTH):
			doc = frappe.get_doc("Cash Request", request.name)
			doc.items[0].amount = 5
			with self.assertRaisesRegex(frappe.PermissionError, "Only the requester"):
				doc.save()

	def test_rejected_request_can_be_revised_and_sent_again(self):
		request = self.act(self.send(LIMIT + 1), "Reject", MANAGER_NORTH)
		request = self.act(request, "Revise", REQUESTER_NORTH)
		self.assertEqual(request.workflow_state, DRAFT)

		with self.set_user(REQUESTER_NORTH):
			doc = frappe.get_doc("Cash Request", request.name)
			doc.items[0].amount = 500
			doc.save()
			self.assertEqual(doc.total_amount, 500)
			self.assertEqual(doc.needs_finance_approval, 0)
		self.assertEqual(self.act(doc, "Send for Approval", REQUESTER_NORTH).workflow_state, PENDING_MANAGER)

	def test_only_drafts_can_be_deleted(self):
		request = self.send()
		with self.set_user(REQUESTER_NORTH), self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("Cash Request", request.name)

	def test_read_only_fields_sent_by_a_client_are_ignored(self):
		with self.set_user(REQUESTER_NORTH):
			doc = frappe.get_doc(
				{
					"doctype": "Cash Request",
					"branch": NORTH,
					"purpose": "Test",
					"company": "Selam Logistics",
					"approval_limit": 1_000_000,
					"total_amount": 1,
					"approved_by": MANAGER_NORTH,
					"items": [{"description": "x", "expense_account": EXPENSE, "amount": LIMIT + 1}],
				}
			).insert()
		self.assertEqual(doc.company, "Selam Trading")
		self.assertEqual(doc.approval_limit, LIMIT)
		self.assertEqual(doc.total_amount, LIMIT + 1)
		self.assertEqual(doc.needs_finance_approval, 1)
		self.assertIsNone(doc.approved_by)

	def test_items_must_be_valid(self):
		with self.assertRaisesRegex(frappe.ValidationError, "not an active expense account"):
			self.make_request(account="Travel Expenses - SL")  # another company
		with self.assertRaisesRegex(frappe.ValidationError, "not an active expense account"):
			self.make_request(account="Sales - ST")
		with self.assertRaises(frappe.ValidationError):
			self.make_request(amount=0)

	def test_disabled_branch_cant_ask_for_cash(self):
		frappe.db.set_value("Branch Cash Profile", NORTH, "disabled", 1)
		with self.assertRaisesRegex(frappe.ValidationError, "no active Branch Cash Profile"):
			self.make_request()


class TestPosting(BranchCashTestCase):
	def test_r5_approval_posts_to_the_ledger(self):
		request = self.act(self.send(2_500), "Approve", MANAGER_NORTH)
		entries = frappe.get_all(
			"GL Entry",
			filters={"voucher_no": request.journal_entry, "is_cancelled": 0},
			fields=["account", "debit", "credit", "cost_center"],
			order_by="debit desc",
		)
		self.assertEqual(
			[(e.account, e.debit, e.credit, e.cost_center) for e in entries],
			[(EXPENSE, 2_500, 0, f"{NORTH} - ST"), (CASH, 0, 2_500, f"{NORTH} - ST")],
		)
		self.assertEqual(get_cash_balance(CASH), OPENING_CASH - 2_500)

	def test_r5_failed_posting_leaves_the_request_unapproved(self):
		request = self.send()
		frappe.db.savepoint("before_approval")
		# Close the books through a future date, so ERPNext refuses the entry
		frappe.db.set_value("Company", "Selam Trading", "accounts_frozen_till_date", "2099-12-31")
		frappe.clear_cache(doctype="Company")
		with self.assertRaises(frappe.ValidationError):
			self.act(request, "Approve", MANAGER_NORTH)

		frappe.db.rollback(save_point="before_approval")
		frappe.clear_cache(doctype="Company")
		request.reload()
		self.assertEqual((request.workflow_state, request.docstatus), (PENDING_MANAGER, 0))
		self.assertEqual(get_cash_balance(CASH), OPENING_CASH)

	def test_r6_cant_approve_more_than_the_branch_holds(self):
		request = self.act(self.send(OPENING_CASH + 1), "Approve", MANAGER_NORTH)
		with self.assertRaisesRegex(frappe.ValidationError, "doesn't cover this request"):
			self.act(request, "Approve", FINANCE_USER)

	def test_r7_cancelling_reverses_the_entry(self):
		request = self.act(self.send(2_500), "Approve", MANAGER_NORTH)
		request = self.act(request, "Cancel", FINANCE_USER)
		self.assertEqual((request.workflow_state, request.docstatus), (CANCELLED, 2))
		self.assertEqual(frappe.db.get_value("Journal Entry", request.journal_entry, "docstatus"), 2)
		self.assertEqual(get_cash_balance(CASH), OPENING_CASH)

	def test_r7_the_entry_cant_be_cancelled_on_its_own(self):
		request = self.act(self.send(2_500), "Approve", MANAGER_NORTH)
		with self.assertRaises(frappe.LinkExistsError):
			frappe.get_doc("Journal Entry", request.journal_entry).cancel()

	def test_r7_only_finance_can_cancel(self):
		request = self.act(self.send(), "Approve", MANAGER_NORTH)
		with self.set_user(MANAGER_NORTH):
			self.assertEqual(get_transitions(frappe.get_doc("Cash Request", request.name)), [])
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc("Cash Request", request.name).cancel()
