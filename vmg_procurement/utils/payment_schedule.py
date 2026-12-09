# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

"""Payment schedules (VMG Payment Schedule rows).

The supplier quotation carries what the supplier asked for; the purchase order
pulls those rows and the buyer may edit them. Both ends price the rows against
their own total and date, so the logic lives here once.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_last_day, getdate

# what travels from a quotation row to an order row: the agreement, not the
# numbers, which are always recomputed against the receiving document's total
COPIED_FIELDS = (
	"payment_term",
	"description",
	"due_date_based_on",
	"credit_days",
	"invoice_portion",
)


def term_due_date(row, anchor):
	"""Due date of one instalment, counted from the document's own date."""
	if not anchor:
		return None
	basis = row.due_date_based_on or "Day(s) after invoice date"
	days = cint(row.credit_days)
	if basis == "Day(s) after invoice date":
		return add_days(getdate(anchor), days)
	if basis == "Day(s) after the end of the invoice month":
		return add_days(get_last_day(getdate(anchor)), days)
	# Month(s) after the end of the invoice month
	due = get_last_day(getdate(anchor))
	for _month in range(days):
		due = get_last_day(add_days(due, 1))
	return due


def price_schedule(rows, total, anchor):
	"""Spread `total` over the rows by portion and date them. A row without a
	portion is left for the user to price. Returns the summary text."""
	summary = []
	for row in rows:
		if flt(row.invoice_portion):
			row.payment_amount = flt(
				flt(total) * flt(row.invoice_portion) / 100.0,
				row.precision("payment_amount"),
			)
		row.due_date = term_due_date(row, anchor)
		label = row.payment_term or (row.description or "").strip().split("\n")[0]
		if label:
			if flt(row.invoice_portion):
				summary.append(f"{flt(row.invoice_portion):g}% - {label}")
			else:
				summary.append(label)
	return "\n".join(summary) or None


def validate_portions(rows, label):
	"""The instalments must either carry no portions at all (free text terms)
	or add up to the whole document."""
	if not rows:
		return
	portion = sum(flt(row.invoice_portion) for row in rows)
	if portion and abs(portion - 100.0) > 0.01:
		frappe.throw(
			_("The payment terms on this {0} add up to {1}% of the total, not 100%").format(
				label, f"{portion:g}"
			),
			title=_("Payment Terms Do Not Add Up"),
		)


def copy_rows(rows):
	"""The rows of a schedule as plain dicts, ready to append elsewhere."""
	return [{field: row.get(field) for field in COPIED_FIELDS} for row in rows]


@frappe.whitelist()
def get_quotation_schedule(supplier_quotation):
	"""The payment schedule a VMG Supplier Quotation quoted, for the order form."""
	if not supplier_quotation:
		return []
	quotation = frappe.get_doc("VMG Supplier Quotation", supplier_quotation)
	quotation.check_permission("read")
	return copy_rows(quotation.payment_schedule)
