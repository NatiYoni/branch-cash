app_name = "branch_cash"
app_title = "Branch Cash"
app_publisher = "Natnael Yonas"
app_description = "Branch cash requests, approvals and ledger posting for ERPNext"
app_email = "148974950+NatiYoni@users.noreply.github.com"
app_license = "mit"

required_apps = ["erpnext"]

after_install = "branch_cash.install.after_install"

# Branch access. Both hooks point at the same rule: one filters lists and
# reports, the other checks a single document.
permission_query_conditions = {
	"Cash Request": "branch_cash.permissions.query_conditions",
	"Branch Cash Profile": "branch_cash.permissions.query_conditions",
}
has_permission = {
	"Cash Request": "branch_cash.permissions.has_permission",
	"Branch Cash Profile": "branch_cash.permissions.has_permission",
}

before_tests = "branch_cash.tests.utils.before_tests"
