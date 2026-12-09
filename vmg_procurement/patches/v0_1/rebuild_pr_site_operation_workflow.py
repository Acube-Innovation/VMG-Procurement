# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

import frappe

WORKFLOW_NAME = "VMG Purchase Requisition Approval"
DOCTYPE = "VMG Purchase Requisition"

SITE_OPS_ROLE = "VMG Site Operation Manager"
SITE_OPS_STATE = "Pending Site Operation Manager Approval"
PROCUREMENT_STATE = "Pending Procurement Approval"

RAISER_ROLES = ("VMG Site User", "VMG Procurement User")
PROCUREMENT_ROLES = ("VMG Procurement User", "VMG Procurement Manager")

# the retired chain, and where a document parked on it has to go
RETIRED_STATES = {
	"Pending Division Approval": SITE_OPS_STATE,
	"Pending CFO Approval": PROCUREMENT_STATE,
	"Pending GM Approval": PROCUREMENT_STATE,
}

NEW_STATES = [(SITE_OPS_STATE, "Warning"), (PROCUREMENT_STATE, "Warning")]


def execute():
	"""Requisitions run Site Employee -> Site Operation Manager -> Purchase Department.

	The build shipped the Division Manager -> CFO -> GM chain. That is the
	order approval chain, not the requisition one: a site requisition is
	signed off by the Site Operation Manager and then picked up by the
	purchase department, which is where the spend decision actually sits.

	Both intermediate states and the role behind the first one are created
	here, the workflow is rewritten in place, and anything mid-flight on a
	retired state is moved onto its replacement so no document is stranded
	without a valid action.
	"""
	if not frappe.db.exists("Role", SITE_OPS_ROLE):
		frappe.get_doc(
			{"doctype": "Role", "role_name": SITE_OPS_ROLE, "desk_access": 1}
		).insert(ignore_permissions=True)

	for state, style in NEW_STATES:
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc(
				{"doctype": "Workflow State", "workflow_state_name": state, "style": style}
			).insert(ignore_permissions=True)

	if not frappe.db.exists("Workflow", WORKFLOW_NAME):
		return

	workflow = frappe.get_doc("Workflow", WORKFLOW_NAME)
	if any(s.state == SITE_OPS_STATE for s in workflow.states):
		return  # already migrated

	states = [{"state": "Draft", "doc_status": "0", "allow_edit": role} for role in RAISER_ROLES]
	states.append({"state": SITE_OPS_STATE, "doc_status": "1", "allow_edit": SITE_OPS_ROLE})
	states += [
		{"state": PROCUREMENT_STATE, "doc_status": "1", "allow_edit": role}
		for role in PROCUREMENT_ROLES
	]
	states.append({"state": "Approved", "doc_status": "1", "allow_edit": "VMG Procurement User"})
	states.append({"state": "Rejected", "doc_status": "1", "allow_edit": "VMG Procurement User"})

	transitions = [
		{
			"state": "Draft",
			"action": "Submit",
			"next_state": SITE_OPS_STATE,
			"allowed": role,
			"allow_self_approval": 1,
		}
		for role in RAISER_ROLES
	]
	transitions += [
		{
			"state": SITE_OPS_STATE,
			"action": "Approve",
			"next_state": PROCUREMENT_STATE,
			"allowed": SITE_OPS_ROLE,
			"allow_self_approval": 1,
		},
		{
			"state": SITE_OPS_STATE,
			"action": "Reject",
			"next_state": "Rejected",
			"allowed": SITE_OPS_ROLE,
			"allow_self_approval": 1,
		},
	]
	for role in PROCUREMENT_ROLES:
		transitions += [
			{
				"state": PROCUREMENT_STATE,
				"action": "Approve",
				"next_state": "Approved",
				"allowed": role,
				"allow_self_approval": 1,
			},
			{
				"state": PROCUREMENT_STATE,
				"action": "Reject",
				"next_state": "Rejected",
				"allowed": role,
				"allow_self_approval": 1,
			},
		]

	# states and transitions have to be replaced in one save: Workflow
	# validation rejects a transition whose state is not in the table
	workflow.set("states", states)
	workflow.set("transitions", transitions)
	workflow.save(ignore_permissions=True)

	moved = []
	for old_state, new_state in RETIRED_STATES.items():
		stranded = frappe.get_all(DOCTYPE, filters={"workflow_state": old_state}, pluck="name")
		for name in stranded:
			frappe.db.set_value(
				DOCTYPE, name, "workflow_state", new_state, update_modified=False
			)
			moved.append(f"{name}: {old_state} -> {new_state}")

	frappe.db.commit()
	frappe.clear_cache(doctype=DOCTYPE)

	print(f"  {WORKFLOW_NAME}: Site Employee -> Site Operation Manager -> Purchase Department")
	for line in moved:
		print(f"    {line}")
