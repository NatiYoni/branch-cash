import frappe
from frappe.utils import add_days, today

from branch_cash.branch_cash.report.branch_cash_position.branch_cash_position import execute
from branch_cash.demo import COMPANY, add_cash
from branch_cash.tests.utils import (
	FINANCE_USER,
	MANAGER_NORTH,
	NO_BRANCH_MANAGER,
	NORTH,
	OPENING_CASH,
	SOUTH,
	BranchCashTestCase,
)

FILTERS = {"from_date": today(), "to_date": today()}


class TestBranchCashPosition(BranchCashTestCase):
	def run_as(self, user, **filters):
		with self.set_user(user):
			return {row["branch"]: row for row in execute({**FILTERS, **filters})[1]}

	def test_figures(self):
		before = self.run_as(FINANCE_USER)[NORTH]
		cash = f"Cash {NORTH} - ST"
		self.act(self.send(3_000), "Approve", MANAGER_NORTH)
		self.send(400)
		self.make_request(99)  # a draft is not pending
		add_cash(cash, COMPANY, 1_000)
		add_cash(cash, COMPANY, -250)  # money leaving without a request

		row = self.run_as(FINANCE_USER)[NORTH]
		self.assertEqual(row["received"] - before["received"], 1_000)
		self.assertEqual(row["paid_by_request"], 3_000)
		self.assertEqual(row["other_payments"], 250)
		self.assertEqual(row["pending"], 400)
		self.assertEqual(row["closing"], OPENING_CASH + 1_000 - 3_000 - 250)

	def test_earlier_entries_are_in_the_opening_balance(self):
		tomorrow = add_days(today(), 1)
		row = self.run_as(FINANCE_USER, from_date=tomorrow, to_date=tomorrow)[NORTH]
		self.assertEqual((row["opening"], row["received"]), (OPENING_CASH, 0))

	def test_cancelled_request_is_left_out(self):
		request = self.act(self.send(3_000), "Approve", MANAGER_NORTH)
		self.act(request, "Cancel", FINANCE_USER)
		row = self.run_as(FINANCE_USER)[NORTH]
		self.assertEqual((row["paid_by_request"], row["closing"]), (0, OPENING_CASH))

	def test_r8_rows_follow_branch_access(self):
		self.assertEqual(set(self.run_as(FINANCE_USER)), {NORTH, SOUTH})
		self.assertEqual(set(self.run_as(MANAGER_NORTH)), {NORTH})
		self.assertEqual(self.run_as(NO_BRANCH_MANAGER), {})

	def test_company_filter(self):
		self.assertEqual(set(self.run_as(FINANCE_USER, company=COMPANY)), {NORTH})

	def test_number_of_queries_doesnt_grow_with_branches(self):
		with self.set_user(FINANCE_USER):
			execute(FILTERS)  # warm the caches
			with self.assertQueryCount(4):
				execute(FILTERS)

	def test_dates_are_checked(self):
		with self.assertRaises(frappe.ValidationError):
			execute({"from_date": today(), "to_date": add_days(today(), -1)})
