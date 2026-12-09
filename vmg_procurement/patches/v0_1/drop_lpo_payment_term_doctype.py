# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

import frappe

OLD = "VMG LPO Payment Term"
NEW = "VMG Payment Schedule"


def execute():
	"""The payment schedule child table serves two parents now.

	It was built for the Local Purchase Order alone; the supplier quotation
	quotes the instalments and the order pulls them, so the table was renamed
	VMG Payment Schedule. It had no rows yet, so the old one is simply dropped
	rather than renamed (a rename of a standard DocType also moves the app's
	own files around, which the app does itself).
	"""
	if not frappe.db.exists("DocType", OLD):
		return
	if not frappe.db.exists("DocType", NEW):
		# the replacement has not synced yet: leave well alone
		return

	rows = 0
	if frappe.db.table_exists(OLD):
		rows = frappe.db.sql(f"select count(*) from `tab{OLD}`")[0][0]
	if rows:
		print(f"  {OLD} still holds {rows} row(s): left in place, move them by hand")
		return

	# low level on purpose: frappe.delete_doc on a DocType in developer mode
	# also hunts for module files that this app has already removed
	frappe.db.delete("DocField", {"parent": OLD})
	frappe.db.delete("DocType", {"name": OLD})
	frappe.db.sql_ddl(f"drop table if exists `tab{OLD}`")
	frappe.clear_cache()
	frappe.db.commit()
	print(f"  dropped {OLD} (replaced by {NEW})")
