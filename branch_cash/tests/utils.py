import frappe
from frappe.model.workflow import apply_workflow
from frappe.tests import IntegrationTestCase

from branch_cash.constants import FINANCE, MANAGER, REQUESTER
from branch_cash.demo import COMPANY, SECOND_COMPANY, create_branch, create_companies, create_user

NORTH, SOUTH = "Test North", "Test South"
LIMIT = 10_000
OPENING_CASH = 50_000

REQUESTER_NORTH = "requester.north@example.com"
MANAGER_NORTH = "manager.north@example.com"
REQUESTER_SOUTH = "requester.south@example.com"
MANAGER_SOUTH = "manager.south@example.com"
FINANCE_USER = "finance.test@example.com"
NO_BRANCH_MANAGER = "manager.nobranch@example.com"

EXPENSE = "Office Maintenance Expenses - ST"


def before_tests():
	"""Runs once per test run. Tests roll their own changes back."""
	if frappe.db.exists("Branch Cash Profile", NORTH):
		return

	create_companies()
	create_branch(NORTH, COMPANY, LIMIT, OPENING_CASH)
	create_branch(SOUTH, SECOND_COMPANY, LIMIT, OPENING_CASH)
	create_user(REQUESTER_NORTH, "Requester North", [REQUESTER], [NORTH])
	create_user(MANAGER_NORTH, "Manager North", [REQUESTER, MANAGER], [NORTH])
	create_user(REQUESTER_SOUTH, "Requester South", [REQUESTER], [SOUTH])
	create_user(MANAGER_SOUTH, "Manager South", [MANAGER], [SOUTH])
	create_user(FINANCE_USER, "Finance", [FINANCE], [])
	create_user(NO_BRANCH_MANAGER, "No Branch", [MANAGER], [])
	frappe.db.commit()


class BranchCashTestCase(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDown()

	def make_request(self, amount=1_000, user=REQUESTER_NORTH, branch=NORTH, account=EXPENSE):
		with self.set_user(user):
			return frappe.get_doc(
				{
					"doctype": "Cash Request",
					"branch": branch,
					"purpose": "Test purchase",
					"items": [{"description": "Item", "expense_account": account, "amount": amount}],
				}
			).insert()

	def act(self, request, action, user):
		with self.set_user(user):
			return apply_workflow(frappe.get_doc("Cash Request", request.name), action)

	def send(self, amount=1_000, user=REQUESTER_NORTH):
		return self.act(self.make_request(amount, user), "Send for Approval", user)
