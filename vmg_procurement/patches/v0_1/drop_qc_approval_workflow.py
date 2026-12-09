# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

import frappe

WORKFLOW_NAME = "VMG Quotation Comparison Approval"
DOCTYPE = "VMG Quotation Comparison"


def execute():
	"""A quotation comparison no longer goes through an approval workflow.

	The comparison is procurement's own working sheet: the spend decision is
	made on the Local Purchase Order, which keeps its CFO -> GM approval. Two
	approval chains over the same award was duplicated effort, so the client
	asked for the comparison one to go.

	Submitting the comparison is now the approval. Every submitted comparison
	is therefore stamped Approved so the existing "create an LPO from an
	approved comparison" guard, the dashboards and the reports keep working.
	"""
	submitted = frappe.get_all(
		DOCTYPE,
		filters={"docstatus": 1, "workflow_state": ["!=", "Rejected"]},
		fields=["name", "workflow_state", "status"],
	)
	for row in submitted:
		updates = {}
		if row.workflow_state != "Approved":
			updates["workflow_state"] = "Approved"
		if row.status == "Pending Approval":
			updates["status"] = "Approved"
		for field, value in updates.items():
			frappe.db.set_value(DOCTYPE, row.name, field, value, update_modified=False)
		if updates:
			print(f"  {row.name}: {row.workflow_state or 'Draft'} -> Approved")

	if frappe.db.exists("Workflow", WORKFLOW_NAME):
		frappe.delete_doc("Workflow", WORKFLOW_NAME, force=True, ignore_permissions=True)
		print(f"  removed workflow {WORKFLOW_NAME}")

	frappe.db.commit()
	frappe.clear_cache(doctype=DOCTYPE)
