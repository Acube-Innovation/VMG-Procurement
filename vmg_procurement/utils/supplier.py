# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

"""Supplier helpers.

The Supplier quick entry asks for a contact person by name (custom field
`vmg_contact_person_name`, plus mobile and email). Those three fields are only
a way in: on save they become a real Contact, linked to the supplier and set as
its primary contact, so `mobile_no` / `email_id` / the Approved Supplier List
(F05) all read from one place.
"""

import frappe


def sync_primary_contact(doc, method=None):
	"""Turn the typed contact person into the supplier's primary Contact."""
	name = (doc.get("vmg_contact_person_name") or "").strip()
	if not name:
		return

	contact_name = doc.get("supplier_primary_contact")
	if contact_name and frappe.db.exists("Contact", contact_name):
		update_contact(contact_name, doc)
		return

	contact_name = find_linked_contact(doc.name, name)
	if contact_name:
		update_contact(contact_name, doc)
	else:
		contact_name = create_contact(doc, name)

	if not contact_name:
		return

	# db_set, not save: this runs inside the supplier's own save.
	# mobile_no / email_id are read-only on the Supplier and ERPNext only fills
	# them when it builds the contact itself, which it cannot do from the quick
	# entry. Mirror what was typed so the Approved Supplier List and the LPO
	# print formats, which read the supplier, show the same details.
	updates = {}
	if doc.get("supplier_primary_contact") != contact_name:
		updates["supplier_primary_contact"] = contact_name
	mobile = (doc.get("vmg_contact_mobile_no") or "").strip()
	if mobile and not doc.get("mobile_no"):
		updates["mobile_no"] = mobile
	email = (doc.get("vmg_contact_email_id") or "").strip()
	if email and not doc.get("email_id"):
		updates["email_id"] = email

	if updates:
		doc.db_set(updates, update_modified=False)


def find_linked_contact(supplier, contact_person_name):
	"""A Contact already linked to this supplier and carrying the same name."""
	linked = frappe.get_all(
		"Dynamic Link",
		filters={"link_doctype": "Supplier", "link_name": supplier, "parenttype": "Contact"},
		pluck="parent",
	)
	if not linked:
		return None
	match = frappe.get_all(
		"Contact",
		filters={"name": ["in", linked], "first_name": contact_person_name},
		pluck="name",
		limit=1,
	)
	return match[0] if match else None


def create_contact(doc, contact_person_name):
	contact = frappe.new_doc("Contact")
	contact.first_name = contact_person_name
	contact.last_name = ""
	contact.company_name = doc.supplier_name or doc.name
	contact.is_primary_contact = 1
	contact.append("links", {"link_doctype": "Supplier", "link_name": doc.name})
	mobile = (doc.get("vmg_contact_mobile_no") or "").strip()
	if mobile:
		contact.append("phone_nos", {"phone": mobile, "is_primary_mobile_no": 1})
	email = (doc.get("vmg_contact_email_id") or "").strip()
	if email:
		contact.append("email_ids", {"email_id": email, "is_primary": 1})
	contact.insert(ignore_permissions=True)
	return contact.name


def update_contact(contact_name, doc):
	"""Keep an existing primary contact in step with what was typed on the
	supplier, without ever clearing details the Contact already holds."""
	contact = frappe.get_doc("Contact", contact_name)
	dirty = False

	typed_name = (doc.get("vmg_contact_person_name") or "").strip()
	if typed_name and contact.first_name != typed_name:
		contact.first_name = typed_name
		dirty = True

	mobile = (doc.get("vmg_contact_mobile_no") or "").strip()
	if mobile and mobile not in [row.phone for row in contact.phone_nos]:
		contact.append("phone_nos", {"phone": mobile, "is_primary_mobile_no": not contact.phone_nos})
		dirty = True

	email = (doc.get("vmg_contact_email_id") or "").strip()
	if email and email not in [row.email_id for row in contact.email_ids]:
		contact.append("email_ids", {"email_id": email, "is_primary": not contact.email_ids})
		dirty = True

	if dirty:
		contact.save(ignore_permissions=True)
