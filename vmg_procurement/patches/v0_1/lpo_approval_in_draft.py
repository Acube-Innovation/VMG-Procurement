# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

import frappe

WORKFLOW = "VMG Local Purchase Order Approval"
NEW_ACTION = "Send for Approval"
APPROVAL_STATES = ("Pending CFO Approval", "Pending GM Approval")
DRAFT_STATES = APPROVAL_STATES + ("Rejected",)


def execute():
	"""The CFO and the GM now approve a DRAFT order.

	Approval used to run after submit, which left a rejected order stranded:
	frappe will not turn a submitted document back into a draft, so the only
	way to correct one was to cancel it and amend. The approval states now
	carry doc_status 0 and the General Manager's approval IS the submit, so a
	rejection simply hands the draft back to the purchase department.

	Moves the workflow over, and with it the orders caught mid-approval.
	"""
	ensure_actions()
	move_workflow_states()
	return_orders_to_draft()


def ensure_actions():
	"""Every action the workflow names needs its master record.

	The first step no longer submits anything, so it says what it does. The
	others are checked too: a workflow that arrived as a fixture can reference
	an action master that was never created, because fixture imports skip link
	validation while an ordinary save does not.
	"""
	wanted = {NEW_ACTION}
	if frappe.db.exists("Workflow", WORKFLOW):
		wanted.update(
			frappe.get_all(
				"Workflow Transition", filters={"parent": WORKFLOW}, pluck="action"
			)
		)
	for action in sorted(a for a in wanted if a):
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc(
				{"doctype": "Workflow Action Master", "workflow_action_name": action}
			).insert(ignore_permissions=True)
			print(f"  created Workflow Action Master {action}")


def move_workflow_states():
	if not frappe.db.exists("Workflow", WORKFLOW):
		return

	workflow = frappe.get_doc("Workflow", WORKFLOW)
	changed = False
	for state in workflow.states:
		wanted = "0" if state.state in DRAFT_STATES else state.doc_status
		if state.state == "Approved":
			wanted = "1"
		if state.doc_status != wanted:
			state.doc_status = wanted
			changed = True
	for transition in workflow.transitions:
		if transition.state == "Draft" and transition.action == "Submit":
			transition.action = NEW_ACTION
			changed = True

	if not changed:
		return

	workflow.save(ignore_permissions=True)
	frappe.db.commit()
	frappe.clear_cache(doctype="VMG Local Purchase Order")
	print(f"  {WORKFLOW}: the CFO and the GM now approve a draft")


def return_orders_to_draft():
	"""An order sitting with the CFO or the GM was submitted under the old
	rules. Its state now means "draft", so put the document back in step with
	it and undo what submitting had stamped downstream."""
	orders = frappe.get_all(
		"VMG Local Purchase Order",
		filters={"docstatus": 1, "workflow_state": ["in", APPROVAL_STATES]},
		fields=["name", "workflow_state", "purchase_requisition", "quotation_comparison"],
	)
	if not orders:
		return

	for order in orders:
		blockers = downstream_documents(order.name)
		if blockers:
			# cannot happen under the old rules either (both demand an Approved
			# order), but never unsubmit something that is already acted on
			print(f"  SKIPPED {order.name}: {blockers}")
			continue

		frappe.db.set_value(
			"VMG Local Purchase Order",
			order.name,
			{"docstatus": 0, "status": "Pending Approval"},
			update_modified=False,
		)
		reverse_submit_side_effects(order)
		print(f"  {order.name}: back to draft, still {order.workflow_state}")

	frappe.db.commit()


def downstream_documents(lpo_name):
	found = []
	for doctype, field in (
		("VMG Purchase Receipt", "local_purchase_order"),
		("VMG Supplier Invoice", "local_purchase_order"),
	):
		if not frappe.db.exists("DocType", doctype):
			continue
		names = frappe.get_all(
			doctype, filters={field: lpo_name, "docstatus": ["<", 2]}, pluck="name"
		)
		found.extend(names)
	return ", ".join(found)


def reverse_submit_side_effects(order):
	"""Ordered quantities and the comparison status are both derived from the
	submitted orders, so recomputing them is enough."""
	from vmg_procurement.utils.routing import update_requisition_status
	from vmg_procurement.vmg_procurement.doctype.vmg_local_purchase_order.vmg_local_purchase_order import (
		update_requisition_ordered_qty,
	)
	from vmg_procurement.vmg_procurement.doctype.vmg_quotation_comparison.vmg_quotation_comparison import (
		compute_ordered_status,
	)

	if order.purchase_requisition:
		update_requisition_ordered_qty(order.purchase_requisition)
		update_requisition_status(order.purchase_requisition)

	if not order.quotation_comparison:
		return
	comparison = frappe.db.get_value(
		"VMG Quotation Comparison",
		order.quotation_comparison,
		["docstatus", "status"],
		as_dict=True,
	)
	if not comparison or comparison.docstatus != 1:
		return
	if comparison.status in ("Rejected", "Cancelled"):
		return
	status = compute_ordered_status(order.quotation_comparison)
	if status != comparison.status:
		frappe.db.set_value(
			"VMG Quotation Comparison",
			order.quotation_comparison,
			"status",
			status,
			update_modified=False,
		)
