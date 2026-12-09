# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

import frappe

OLD_NOTIFICATION = "VMG QC Approved"
NEW_NOTIFICATION = "VMG QC Submitted"
RETIRED_NOTIFICATION = "VMG QC Rejected"


def execute():
	"""A submitted comparison is "Submitted", not "Approved".

	The comparison lost its approval workflow, so nothing approves it: the
	buyer submits it and that is the decision. The status wording follows,
	and so does the notification that announces it.
	"""
	retitle_comparisons()
	move_notification()


def retitle_comparisons():
	# "Pending Approval" belonged to the retired CFO/GM chain and can only be
	# sitting on a comparison that was submitted, so it moves over too
	moved = frappe.db.sql(
		"""
		update `tabVMG Quotation Comparison`
		set status = 'Submitted'
		where docstatus = 1 and status in ('Approved', 'Pending Approval')
		"""
	)
	count = frappe.db.sql(
		"select count(*) from `tabVMG Quotation Comparison` where status = 'Submitted'"
	)[0][0]
	if moved:
		frappe.db.commit()
		print(f"  comparisons now Submitted: {count}")


def move_notification():
	"""The app ships the renamed notification; drop the one it replaces.
	Notification.enabled is in frappe's import ignore_values, so the rejection
	notice can only be switched off from here."""
	if frappe.db.exists("Notification", RETIRED_NOTIFICATION) and frappe.db.get_value(
		"Notification", RETIRED_NOTIFICATION, "enabled"
	):
		frappe.db.set_value(
			"Notification", RETIRED_NOTIFICATION, "enabled", 0, update_modified=False
		)
		print(f"  disabled: {RETIRED_NOTIFICATION} (a comparison can no longer be rejected)")

	if frappe.db.exists("Notification", OLD_NOTIFICATION) and frappe.db.exists(
		"Notification", NEW_NOTIFICATION
	):
		frappe.delete_doc("Notification", OLD_NOTIFICATION, force=True, ignore_permissions=True)
		print(f"  renamed: {OLD_NOTIFICATION} -> {NEW_NOTIFICATION}")

	frappe.clear_cache(doctype="VMG Quotation Comparison")
	frappe.db.commit()
