from unittest.mock import patch

import frappe

from branch_cash import api
from branch_cash.constants import PENDING_MANAGER
from branch_cash.tests.utils import (
	EXPENSE,
	MANAGER_NORTH,
	NORTH,
	REQUESTER_NORTH,
	BranchCashTestCase,
)


class TestCreateRequest(BranchCashTestCase):
	def call(self, reference="pos-1", user=REQUESTER_NORTH):
		with self.set_user(user):
			return api.create_request(
				branch=NORTH,
				purpose="Printer paper",
				items=[{"description": "A4 paper", "expense_account": EXPENSE, "amount": 900}],
				client_reference=reference,
			)

	def test_creates_and_sends(self):
		response = self.call()
		self.assertEqual(response["workflow_state"], PENDING_MANAGER)
		self.assertEqual(response["total_amount"], 900)

	def test_r9_repeating_a_call_returns_the_first_request(self):
		self.assertEqual(self.call(), self.call())
		self.assertEqual(frappe.db.count("Cash Request", {"client_reference": "pos-1"}), 1)

	def test_r9_two_calls_at_once_create_one_request(self):
		"""Both calls look for the reference before either has saved."""
		first = self.call()
		lookup = api.find_by_reference
		answers = iter([None])

		def not_found_the_first_time(*args, **kwargs):
			return next(answers) if not kwargs.get("for_update") else lookup(*args, **kwargs)

		with patch.object(api, "find_by_reference", not_found_the_first_time):
			self.assertEqual(self.call(), first)
		self.assertEqual(frappe.db.count("Cash Request", {"client_reference": "pos-1"}), 1)

	def test_r9_another_users_reference_is_refused(self):
		self.call()
		with self.assertRaises(frappe.DuplicateEntryError):
			self.call(user=MANAGER_NORTH)

	def test_reference_is_required(self):
		with self.assertRaisesRegex(frappe.ValidationError, "client_reference"):
			self.call(reference="")
