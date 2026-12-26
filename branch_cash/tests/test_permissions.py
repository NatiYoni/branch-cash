import frappe

from branch_cash import queries
from branch_cash.api import get_branch_position
from branch_cash.tests.utils import (
	EXPENSE,
	FINANCE_USER,
	MANAGER_NORTH,
	MANAGER_SOUTH,
	NO_BRANCH_MANAGER,
	NORTH,
	REQUESTER_NORTH,
	REQUESTER_SOUTH,
	SOUTH,
	BranchCashTestCase,
)


class TestBranchAccess(BranchCashTestCase):
	def visible(self, user):
		with self.set_user(user):
			return frappe.get_list("Cash Request", pluck="name")

	def test_r8_users_see_only_their_branch(self):
		request = self.send()
		self.assertIn(request.name, self.visible(MANAGER_NORTH))
		self.assertIn(request.name, self.visible(FINANCE_USER))
		self.assertEqual(self.visible(MANAGER_SOUTH), [])

		self.assertTrue(frappe.has_permission("Cash Request", "read", request.name, user=MANAGER_NORTH))
		self.assertFalse(frappe.has_permission("Cash Request", "read", request.name, user=MANAGER_SOUTH))

	def test_r8_no_branch_means_no_access(self):
		"""Frappe on its own would show this user every branch."""
		request = self.send()
		self.assertEqual(self.visible(NO_BRANCH_MANAGER), [])
		self.assertFalse(frappe.has_permission("Cash Request", "read", request.name, user=NO_BRANCH_MANAGER))

	def test_r8_other_branch_cant_approve(self):
		with self.assertRaises(frappe.PermissionError):
			self.act(self.send(), "Approve", MANAGER_SOUTH)

	def test_r8_cant_request_for_another_branch(self):
		with self.assertRaises(frappe.PermissionError):
			self.make_request(user=REQUESTER_SOUTH, branch=NORTH)

	def test_requester_sees_only_own_requests(self):
		other = self.send(user=MANAGER_NORTH)
		self.assertNotIn(other.name, self.visible(REQUESTER_NORTH))

	def test_link_searches_follow_branch_access(self):
		def search(method, filters=None):
			return [row[0] for row in method("", "", "name", 0, 500, filters or {})]

		with self.set_user(REQUESTER_NORTH):
			self.assertEqual(search(queries.branches), [NORTH])
			accounts = search(queries.expense_accounts, {"branch": NORTH})
			self.assertIn(EXPENSE, accounts)
			self.assertNotIn("Sales - ST", accounts)
			with self.assertRaises(frappe.PermissionError):
				search(queries.expense_accounts, {"branch": SOUTH})

	def test_position_follows_branch_access(self):
		self.send(700)
		with self.set_user(REQUESTER_NORTH):
			position = get_branch_position(NORTH)
			self.assertEqual(position["available"], position["balance"] - 700)
			with self.assertRaises(frappe.PermissionError):
				get_branch_position(SOUTH)
