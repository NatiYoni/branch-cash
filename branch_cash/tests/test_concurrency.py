"""Two managers approve at the same moment, on two real database connections."""

import threading

import frappe
from frappe.model.workflow import apply_workflow

from branch_cash.constants import APPROVED
from branch_cash.ledger import get_cash_balance
from branch_cash.tests.utils import MANAGER_NORTH, NORTH, OPENING_CASH, BranchCashTestCase

CASH = f"Cash {NORTH} - ST"


class TestConcurrentApproval(BranchCashTestCase):
	def test_r6_two_approvals_cant_spend_the_same_cash(self):
		# Each request fits on its own. Together they are more than the branch has.
		frappe.db.set_value("Branch Cash Profile", NORTH, "approval_limit", OPENING_CASH)
		requests = [self.send(OPENING_CASH * 0.6).name for _ in range(2)]
		frappe.db.commit()  # the other connections must see them
		self.addCleanup(self.clean_up, requests)

		site = frappe.local.site
		start = threading.Barrier(2, timeout=30)
		errors = []

		def approve(name):
			frappe.init(site)
			frappe.connect()
			try:
				frappe.set_user(MANAGER_NORTH)
				doc = frappe.get_doc("Cash Request", name)
				get_cash_balance(CASH)  # both transactions have now seen the full balance
				start.wait()
				apply_workflow(doc, "Approve")
				frappe.db.commit()
			except Exception as error:
				frappe.db.rollback()
				errors.append(error)
			finally:
				frappe.destroy()

		threads = [threading.Thread(target=approve, args=(name,)) for name in requests]
		for thread in threads:
			thread.start()
		for thread in threads:
			thread.join(timeout=60)

		frappe.db.rollback()  # start a new snapshot
		states = [frappe.db.get_value("Cash Request", name, "workflow_state") for name in requests]
		self.assertEqual(states.count(APPROVED), 1, errors)
		self.assertEqual(len(errors), 1)
		self.assertIn("doesn't cover this request", str(errors[0]))
		self.assertEqual(get_cash_balance(CASH), OPENING_CASH * 0.4)

	def clean_up(self, requests):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.db.set_value("Branch Cash Profile", NORTH, "approval_limit", 10_000)
		for name in requests:
			entry = frappe.db.get_value("Cash Request", name, "journal_entry")
			frappe.db.delete("Cash Request Item", {"parent": name})
			frappe.db.delete("Cash Request", {"name": name})
			if entry:
				frappe.db.delete("GL Entry", {"voucher_no": entry})
				frappe.db.delete("Journal Entry Account", {"parent": entry})
				frappe.db.delete("Journal Entry", {"name": entry})
		frappe.db.commit()
