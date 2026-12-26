# Copyright (c) 2026, Natnael Yonas and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class BranchCashProfile(Document):
	def validate(self):
		self.validate_cash_account()
		self.validate_cost_center()

	def validate_cash_account(self):
		account = frappe.db.get_value(
			"Account",
			self.cash_account,
			["company", "is_group", "account_type", "account_currency"],
			as_dict=True,
		)
		if account.company != self.company or account.is_group or account.account_type != "Cash":
			frappe.throw(
				_("{0} must be a ledger account of type Cash in {1}.").format(self.cash_account, self.company)
			)
		if account.account_currency != frappe.get_cached_value("Company", self.company, "default_currency"):
			frappe.throw(_("{0} must use the company's currency.").format(self.cash_account))

	def validate_cost_center(self):
		cost_center = frappe.db.get_value(
			"Cost Center", self.cost_center, ["company", "is_group"], as_dict=True
		)
		if cost_center.company != self.company or cost_center.is_group:
			frappe.throw(
				_("{0} must be a cost center of {1}, not a group.").format(self.cost_center, self.company)
			)
