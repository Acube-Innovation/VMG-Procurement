// Copyright (c) 2026, VMG and contributors
// For license information, please see license.txt

// Delivery is typed on the order (contact name, mobile, free text) and the
// invoicing address is always the company's own, filled in by the server.
frappe.ui.form.on("VMG Local Purchase Order", {
	onload(frm) {
		// mapped drafts (from comparison / requisition / repeat order) arrive
		// without expense accounts: apply the settings default right away
		if (frm.is_new()) {
			apply_default_expense_account(frm, frm.doc.items || []);
		}
		show_expected_order_no(frm);
	},

	items_add(frm, cdt, cdn) {
		apply_default_expense_account(frm, [locals[cdt][cdn]]);
	},

	division(frm) {
		show_expected_order_no(frm);
	},

	order_date(frm) {
		show_expected_order_no(frm);
	},

	supplier_quotation(frm) {
		// a fresh quotation brings its own payment schedule; an order that
		// already carries one keeps it until the buyer asks for the new rows
		if (!frm.doc.supplier_quotation || (frm.doc.payment_schedule || []).length) {
			return;
		}
		pull_payment_schedule(frm, { silent: true });
	},

	refresh(frm) {
		show_expected_order_no(frm);
		frm.set_query("expense_account", "items", () => ({
			filters: { root_type: "Expense", is_group: 0 },
		}));
		frm.set_query("supplier_contact", () => ({
			query: "frappe.contacts.doctype.contact.contact.contact_query",
			filters: { link_doctype: "Supplier", link_name: frm.doc.supplier || "" },
		}));
		add_payment_schedule_button(frm);
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.add_custom_button(__("Get Items from Previous Order"), () => {
				if (!frm.doc.supplier) {
					frappe.msgprint(__("Pick a Supplier first"));
					return;
				}
				frappe.prompt(
					{
						fieldname: "previous_order",
						fieldtype: "Link",
						label: __("Previous Order"),
						options: "VMG Local Purchase Order",
						reqd: 1,
						get_query: () => ({
							filters: {
								supplier: frm.doc.supplier,
								docstatus: 1,
								name: ["!=", frm.doc.name],
							},
						}),
					},
					(values) => {
						frm.call({
							doc: frm.doc,
							method: "get_items_from_previous_order",
							args: { previous_order: values.previous_order },
						}).then(() => {
							frm.dirty();
							frm.refresh_fields();
						});
					},
					__("Repeat a Previous Order")
				);
			});
		}

		if (!frm.is_new()) {
			// the client's "copy to clipboard": an unsaved copy with a new number
			frm.add_custom_button(__("Duplicate"), () => {
				const copy = frappe.model.copy_doc(frm.doc);
				frappe.set_route("Form", copy.doctype, copy.name);
			});
		}

		if (frm.doc.docstatus === 1 && frm.doc.workflow_state === "Approved") {
			if (["To Receive", "Partially Received"].includes(frm.doc.status)) {
				frm.add_custom_button(
					__("Purchase Receipt"),
					() =>
						frappe.model.open_mapped_doc({
							method: "vmg_procurement.vmg_procurement.doctype.vmg_local_purchase_order.vmg_local_purchase_order.make_purchase_receipt",
							frm: frm,
						}),
					__("Create")
				);
			}
			if (flt(frm.doc.per_billed) < 100 && frm.doc.status !== "Completed") {
				frm.add_custom_button(
					__("Supplier Invoice"),
					() =>
						frappe.model.open_mapped_doc({
							method: "vmg_procurement.vmg_procurement.doctype.vmg_local_purchase_order.vmg_local_purchase_order.make_supplier_invoice",
							frm: frm,
						}),
					__("Create")
				);
			}

			frm.add_custom_button(__("Send to Supplier"), () => {
				const send = () =>
					frappe.xcall(
						"vmg_procurement.vmg_procurement.doctype.vmg_local_purchase_order.vmg_local_purchase_order.send_to_supplier",
						{ lpo_name: frm.doc.name }
					).then((r) => {
						frappe.msgprint(
							r.queued
								? __("Emailed to {0}", [r.recipient])
								: __(
										"Email account not configured: the issue was logged"
											+ " on the timeline - download the PDF and send it"
											+ " to {0} manually",
										[r.recipient]
								  ),
							__("Send to Supplier")
						);
						frm.reload_doc();
					});
				if (frm.doc.sent_to_supplier_on) {
					frappe.confirm(
						__("This order was already sent on {0}. Send again?", [
							frappe.datetime.str_to_user(frm.doc.sent_to_supplier_on),
						]),
						send
					);
				} else {
					send();
				}
			});
		}
	},

	required_delivery_date(frm) {
		set_week_number(frm);
	},

	purchase_requisition(frm) {
		if (frm.doc.purchase_requisition && !frm.doc.required_delivery_date) {
			frappe.db
				.get_value("VMG Purchase Requisition", frm.doc.purchase_requisition, "required_by_date")
				.then((r) => {
					if (r.message && r.message.required_by_date && !frm.doc.required_delivery_date) {
						frm.set_value("required_delivery_date", r.message.required_by_date);
					}
				});
		}
	},

	service_visit_date(frm) {
		if (!frm.doc.required_delivery_date) {
			set_week_number(frm);
		}
	},
});

function set_week_number(frm) {
	const anchor = frm.doc.required_delivery_date || frm.doc.service_visit_date;
	if (anchor) {
		frm.set_value("delivery_week_number", "WK" + String(moment(anchor).isoWeek()).padStart(2, "0"));
	}
}

// The number this order will be saved under. Peeked, never reserved: opening
// a draft and walking away must not burn a number off the series.
function show_expected_order_no(frm) {
	if (!frm.is_new()) {
		return;
	}
	if (!frm.doc.division) {
		frm.set_value("expected_order_no", "");
		return;
	}
	frappe
		.xcall(
			"vmg_procurement.vmg_procurement.doctype.vmg_local_purchase_order" +
				".vmg_local_purchase_order.peek_next_order_no",
			{ division: frm.doc.division, order_date: frm.doc.order_date }
		)
		.then((name) => frm.set_value("expected_order_no", name || ""));
}

// 3: the quoted instalments are the starting point for the order's own
// schedule, and stay editable once pulled.
function add_payment_schedule_button(frm) {
	if (frm.doc.docstatus !== 0 || !frm.doc.supplier_quotation) {
		return;
	}
	frm.add_custom_button(__("Get Payment Terms from Quotation"), () =>
		pull_payment_schedule(frm)
	);
}

function pull_payment_schedule(frm, { silent = false } = {}) {
	return frappe
		.xcall("vmg_procurement.utils.payment_schedule.get_quotation_schedule", {
			supplier_quotation: frm.doc.supplier_quotation,
		})
		.then((rows) => {
			if (!rows || !rows.length) {
				if (!silent) {
					frappe.msgprint(
						__("Quotation {0} carries no payment schedule", [
							frm.doc.supplier_quotation,
						])
					);
				}
				return;
			}
			frm.clear_table("payment_schedule");
			rows.forEach((row) => frm.add_child("payment_schedule", row));
			frm.refresh_field("payment_schedule");
			if (!silent) {
				frappe.show_alert({
					message: __("{0} payment term(s) pulled from {1}", [
						rows.length,
						frm.doc.supplier_quotation,
					]),
					indicator: "green",
				});
			}
		});
}

function apply_default_expense_account(frm, rows) {
	if (frm.doc.docstatus !== 0 || !rows.length) {
		return;
	}
	frappe.db
		.get_single_value("VMG Procurement Settings", "default_expense_account")
		.then((account) => {
			if (!account) {
				return;
			}
			rows.forEach((row) => {
				if (!row.expense_account) {
					frappe.model.set_value(row.doctype, row.name, "expense_account", account);
				}
			});
		});
}
