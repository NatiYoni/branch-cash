"""Creates the approval workflow.

It is created once, in code, instead of being shipped as a fixture. Fixtures are
imported again on every `bench migrate`, which would undo any change a company
makes to its own approval steps.
"""

import frappe

from branch_cash.constants import (
	APPROVED,
	CANCELLED,
	DRAFT,
	FINANCE,
	MANAGER,
	PENDING_FINANCE,
	PENDING_MANAGER,
	REJECTED,
	REQUESTER,
)

WORKFLOW = "Cash Request Approval"

# state, docstatus, role that may edit, colour
STATES = (
	(DRAFT, 0, REQUESTER, ""),
	(PENDING_MANAGER, 0, MANAGER, "Warning"),
	(PENDING_FINANCE, 0, FINANCE, "Warning"),
	(APPROVED, 1, FINANCE, "Success"),
	(REJECTED, 0, REQUESTER, "Danger"),
	(CANCELLED, 2, FINANCE, "Inverse"),
)

# from, action, to, role, condition. R1 is the pair of conditions on the manager's Approve.
TRANSITIONS = (
	(DRAFT, "Send for Approval", PENDING_MANAGER, REQUESTER, None),
	(PENDING_MANAGER, "Approve", APPROVED, MANAGER, "not doc.needs_finance_approval"),
	(PENDING_MANAGER, "Approve", PENDING_FINANCE, MANAGER, "doc.needs_finance_approval"),
	(PENDING_MANAGER, "Reject", REJECTED, MANAGER, None),
	(PENDING_FINANCE, "Approve", APPROVED, FINANCE, None),
	(PENDING_FINANCE, "Reject", REJECTED, FINANCE, None),
	(REJECTED, "Revise", DRAFT, REQUESTER, None),
	(APPROVED, "Cancel", CANCELLED, FINANCE, None),
)

OWN_REQUEST_ACTIONS = ("Send for Approval", "Revise")


def after_install():
	create_workflow()


def create_workflow():
	if frappe.db.exists("Workflow", WORKFLOW):
		return

	for state, _docstatus, _role, style in STATES:
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc(
				{"doctype": "Workflow State", "workflow_state_name": state, "style": style}
			).insert()

	for action in {row[1] for row in TRANSITIONS}:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert()

	frappe.get_doc(
		{
			"doctype": "Workflow",
			"workflow_name": WORKFLOW,
			"document_type": "Cash Request",
			"workflow_state_field": "workflow_state",
			"is_active": 1,
			"send_email_alert": 0,
			"states": [
				{"state": state, "doc_status": str(docstatus), "allow_edit": role}
				for state, docstatus, role, _style in STATES
			],
			"transitions": [
				{
					"state": state,
					"action": action,
					"next_state": next_state,
					"allowed": role,
					"allow_self_approval": int(action in OWN_REQUEST_ACTIONS),
					"condition": condition,
				}
				for state, action, next_state, role, condition in TRANSITIONS
			],
		}
	).insert()
