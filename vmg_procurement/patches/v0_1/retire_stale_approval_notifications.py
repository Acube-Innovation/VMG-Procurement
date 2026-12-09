# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

import frappe

# Notifications whose workflow step no longer exists:
# - the requisition chain lost its GM step (Site Operation Manager ->
#   Purchase Department now),
# - the quotation comparison lost its approval workflow altogether.
RETIRED = [
	"VMG PR Pending GM Approval",
	"VMG QC Pending Division Approval",
	"VMG QC Pending CFO Approval",
	"VMG QC Pending GM Approval",
]

# the two requisition notifications that survive now cover different steps,
# so they are renamed to say what they do; the app ships them under the new
# names and the old records would otherwise linger as duplicates
REPLACED = {
	"VMG PR Pending Division Approval": "VMG PR Pending Site Ops Approval",
	"VMG PR Pending CFO Approval": "VMG PR Pending Procurement Approval",
}


def execute():
	"""Switch off notifications for approval steps that no longer happen.

	The JSON files in the app already say enabled = 0, but frappe's module
	importer lists Notification under `ignore_values` ("enabled"), so that it
	never overrides an on/off choice made on site. The flag therefore has to
	be cleared in the database.
	"""
	switched = []
	for name in RETIRED:
		if frappe.db.get_value("Notification", name, "enabled"):
			frappe.db.set_value("Notification", name, "enabled", 0, update_modified=False)
			switched.append(name)

	dropped = []
	for old_name, new_name in REPLACED.items():
		# only once the replacement is in place, so a half-migrated bench is
		# never left without the notification
		if frappe.db.exists("Notification", old_name) and frappe.db.exists("Notification", new_name):
			frappe.delete_doc("Notification", old_name, force=True, ignore_permissions=True)
			dropped.append(f"{old_name} -> {new_name}")

	if not (switched or dropped):
		return

	frappe.clear_cache()
	frappe.db.commit()
	if switched:
		print(f"  disabled: {', '.join(switched)}")
	for line in dropped:
		print(f"  renamed: {line}")
