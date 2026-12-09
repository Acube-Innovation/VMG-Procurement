# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

import frappe

DOCTYPE = "VMG Local Purchase Order"


def execute():
	"""Fill `company`, the company invoicing address and the typed delivery
	fields on orders raised before those fields existed.

	Submitted orders are updated with db_set-style writes rather than a save:
	their totals, budget checks and workflow state must not move, and the only
	thing changing is how the same addresses are stored.
	"""
	from vmg_procurement.vmg_procurement.doctype.vmg_local_purchase_order.vmg_local_purchase_order import (
		get_company_billing_address,
	)

	company = frappe.db.get_single_value("Global Defaults", "default_company")
	invoicing_address = get_company_billing_address(company) if company else None
	address_display = None
	if invoicing_address:
		from frappe.contacts.doctype.address.address import get_address_display

		address_display = get_address_display(invoicing_address)

	orders = frappe.get_all(
		DOCTYPE,
		fields=[
			"name",
			"company",
			"invoicing_address",
			"delivery_details",
			"delivery_address",
			"delivery_address_display",
			"docstatus",
		],
	)
	filled_company = filled_invoicing = filled_delivery = 0

	for order in orders:
		if company and not order.company:
			frappe.db.set_value(DOCTYPE, order.name, "company", company, update_modified=False)
			filled_company += 1

		if invoicing_address and order.invoicing_address != invoicing_address:
			frappe.db.set_value(
				DOCTYPE,
				order.name,
				{
					"invoicing_address": invoicing_address,
					"invoicing_address_display": address_display,
				},
				update_modified=False,
			)
			filled_invoicing += 1

		# the linked delivery Address becomes the free text that replaced it,
		# so the order still prints a delivery block
		if not (order.delivery_details or "").strip() and order.delivery_address_display:
			frappe.db.set_value(
				DOCTYPE,
				order.name,
				"delivery_details",
				order.delivery_address_display,
				update_modified=False,
			)
			filled_delivery += 1

	frappe.db.commit()
	print(
		f"  {DOCTYPE}: company on {filled_company}, invoicing address on"
		f" {filled_invoicing}, delivery details on {filled_delivery} order(s)"
	)
