"""R8: which branches a user may see.

Frappe's own User Permissions narrow a user to the branches they are given, but
a user with *no* User Permission on Branch is not restricted at all. For cash
that default is the wrong way round, so these hooks deny access until a branch
has been assigned.
"""

import frappe
from frappe.core.doctype.user_permission.user_permission import get_user_permissions

from branch_cash.constants import FINANCE


def sees_all_branches(user: str) -> bool:
	return user == "Administrator" or bool({FINANCE, "System Manager"} & set(frappe.get_roles(user)))


def allowed_branches(user: str, doctype: str) -> set[str]:
	return {
		permission.doc
		for permission in get_user_permissions(user).get("Branch", [])
		if permission.applicable_for in (None, "", doctype)
	}


def query_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""SQL added to every list and report query on the doctype."""
	user = user or frappe.session.user
	if sees_all_branches(user):
		return ""

	branches = allowed_branches(user, doctype)
	if not branches:
		return "1 = 0"

	values = ", ".join(frappe.db.escape(branch) for branch in sorted(branches))
	return f"`tab{doctype}`.branch in ({values})"


def has_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
	"""Checked for a single document, after the role permissions have passed."""
	user = user or frappe.session.user
	if sees_all_branches(user):
		return True

	# A blank form has no branch yet. It can't be saved without one.
	return not doc.get("branch") or doc.branch in allowed_branches(user, doc.doctype)
