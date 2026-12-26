"""Sample companies, branches, users and requests.

    bench --site <site> execute branch_cash.demo.create --kwargs '{"password": "..."}'

Only for an empty site. It skips the setup wizard and creates users.
"""

import frappe
from frappe.model.workflow import apply_workflow
from frappe.utils import add_days, get_year_ending, get_year_start, today

from branch_cash.constants import FINANCE, MANAGER, REQUESTER

COMPANY = "Selam Trading"
SECOND_COMPANY = "Selam Logistics"


def create(password: str):
	if frappe.is_setup_complete():
		frappe.throw("This site is already set up. Run the demo on a new site.")

	create_companies()
	create_branch("Bole", COMPANY, approval_limit=10_000, opening_cash=60_000)
	create_branch("Piassa", COMPANY, approval_limit=5_000, opening_cash=25_000)
	create_branch("Adama Depot", SECOND_COMPANY, approval_limit=20_000, opening_cash=80_000)

	create_user("hana@example.com", "Hana", [REQUESTER], ["Bole"], password)
	create_user("dawit@example.com", "Dawit", [MANAGER], ["Bole"], password)
	create_user("sara@example.com", "Sara", [REQUESTER], ["Piassa", "Adama Depot"], password)
	create_user("yonas@example.com", "Yonas", [MANAGER], ["Piassa", "Adama Depot"], password)
	create_user("finance@example.com", "Finance", [FINANCE, "Accounts Manager"], [], password)

	office = "Office Maintenance Expenses"
	travel = "Travel Expenses"
	create_request("hana@example.com", "Bole", "Generator fuel for the week", [("Diesel", office, 4_500)])
	run_workflow("hana@example.com", "Send for Approval")
	run_workflow("dawit@example.com", "Approve")

	create_request(
		"hana@example.com",
		"Bole",
		"Shop front repair",
		[("Glass", office, 14_000), ("Labour", office, 6_000)],
	)
	run_workflow("hana@example.com", "Send for Approval")
	run_workflow("dawit@example.com", "Approve")

	create_request("sara@example.com", "Piassa", "Delivery trips", [("Taxi", travel, 1_800)])
	run_workflow("sara@example.com", "Send for Approval")

	create_request("sara@example.com", "Adama Depot", "Loading crew", [("Day labour", office, 7_500)])
	run_workflow("sara@example.com", "Send for Approval")
	run_workflow("yonas@example.com", "Reject")
	frappe.db.commit()


def create_companies():
	from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

	setup_complete(
		{
			"language": "English",
			"country": "Ethiopia",
			"timezone": "Africa/Addis_Ababa",
			"currency": "ETB",
			"company_name": COMPANY,
			"company_abbr": "ST",
			"chart_of_accounts": "Standard",
			"fy_start_date": str(get_year_start(today())),
			"fy_end_date": str(get_year_ending(today())),
		}
	)
	if not frappe.db.exists("Company", SECOND_COMPANY):
		frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": SECOND_COMPANY,
				"abbr": "SL",
				"default_currency": "ETB",
				"country": "Ethiopia",
				"chart_of_accounts": "Standard",
			}
		).insert()


def create_branch(branch: str, company: str, approval_limit: float, opening_cash: float) -> str:
	"""A branch with its own cash account, cost center and opening cash."""
	abbr = frappe.get_cached_value("Company", company, "abbr")
	if not frappe.db.exists("Branch", branch):
		frappe.get_doc({"doctype": "Branch", "branch": branch}).insert()

	cash_account = frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": f"Cash {branch}",
			"parent_account": f"Cash In Hand - {abbr}",
			"account_type": "Cash",
			"company": company,
		}
	).insert()
	cost_center = frappe.get_doc(
		{
			"doctype": "Cost Center",
			"cost_center_name": branch,
			"parent_cost_center": f"{company} - {abbr}",
			"company": company,
		}
	).insert()
	frappe.get_doc(
		{
			"doctype": "Branch Cash Profile",
			"branch": branch,
			"company": company,
			"approval_limit": approval_limit,
			"cash_account": cash_account.name,
			"cost_center": cost_center.name,
		}
	).insert()

	if opening_cash:
		add_cash(cash_account.name, company, opening_cash)
	return cash_account.name


def add_cash(cash_account: str, company: str, amount: float, posting_date: str | None = None):
	abbr = frappe.get_cached_value("Company", company, "abbr")
	entry = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": posting_date or today(),
			"accounts": [
				{"account": cash_account, "debit_in_account_currency": amount},
				{"account": f"Capital Stock - {abbr}", "credit_in_account_currency": amount},
			],
		}
	)
	entry.insert()
	entry.submit()


def create_user(
	email: str, first_name: str, roles: list[str], branches: list[str], password: str | None = None
):
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": first_name,
			"send_welcome_email": 0,
			"new_password": password,
			"roles": [{"role": role} for role in roles],
		}
	).insert()
	for branch in branches:
		frappe.get_doc(
			{"doctype": "User Permission", "user": user.name, "allow": "Branch", "for_value": branch}
		).insert()


def create_request(user: str, branch: str, purpose: str, items: list[tuple[str, str, float]]):
	"""items: (description, expense account without the company suffix, amount)"""
	company = frappe.db.get_value("Branch Cash Profile", branch, "company")
	abbr = frappe.get_cached_value("Company", company, "abbr")
	frappe.set_user(user)
	try:
		return frappe.get_doc(
			{
				"doctype": "Cash Request",
				"branch": branch,
				"purpose": purpose,
				"required_by": add_days(today(), 3),
				"items": [
					{"description": description, "expense_account": f"{account} - {abbr}", "amount": amount}
					for description, account, amount in items
				],
			}
		).insert()
	finally:
		frappe.set_user("Administrator")


def run_workflow(user: str, action: str, name: str | None = None):
	"""Apply a workflow action as a user. Uses the newest request when no name is given."""
	name = name or frappe.get_last_doc("Cash Request").name
	frappe.set_user(user)
	try:
		return apply_workflow(frappe.get_doc("Cash Request", name), action)
	finally:
		frappe.set_user("Administrator")
