# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class VMGPaymentSchedule(Document):
	"""One instalment of a payment schedule. Shared by VMG Supplier Quotation
	(what the supplier quoted) and VMG Local Purchase Order (what was agreed):
	the order pulls the quotation's rows and the buyer may edit them."""

	pass
