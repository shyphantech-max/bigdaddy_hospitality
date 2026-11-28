// Purchase Order: one-click Receive / Bill on an approved order. They open ERPNext's own mapped
// Purchase Receipt / Purchase Invoice (the same as Create > Purchase Receipt / Purchase Invoice).
frappe.ui.form.on("Purchase Order", {
	setup(frm) {
		frm.set_query("bd_prepared_by", () => ({ query: "bigdaddy_hospitality.overrides.receipt.system_users" }));
	},
	onload(frm) {
		// show the default Prepared By (current user) by name straight away on a new document
		if (frm.is_new() && frm.doc.bd_prepared_by && !frm.doc.bd_prepared_by_name) {
			frappe.db.get_value("User", frm.doc.bd_prepared_by, "full_name").then((r) =>
				frm.set_value("bd_prepared_by_name", (r.message && r.message.full_name) || frm.doc.bd_prepared_by));
		}
	},
	refresh(frm) {
		// opened from a receipt's "Edit PO": show ERPNext's own Update Items dialog
		if (frappe.route_options && frappe.route_options.bd_update_items && frm.doc.docstatus === 1) {
			frappe.route_options = null;
			setTimeout(() => erpnext.utils.update_child_items({
				frm, child_docname: "items", child_doctype: "Purchase Order Detail", cannot_add_row: false,
			}), 300);
		} else if (frappe.route_options && frappe.route_options.bd_update_items) {
			frappe.route_options = null;
		}
		if (frm.doc.docstatus !== 1 || ["Closed", "On Hold", "Delivered", "Completed"].includes(frm.doc.status)) return;
		if (flt(frm.doc.per_received) < 100 && !frm.doc.is_subcontracted) {
			frm.add_custom_button(__("Receive"), () => frm.cscript.make_purchase_receipt())
				.removeClass("btn-default").addClass("btn-primary")
				.attr("title", __("Goods Receipt (GRN) for the items still to receive"));
		}
		if (flt(frm.doc.per_billed) < 100) {
			frm.add_custom_button(__("Bill"), () => frm.cscript.make_purchase_invoice())
				.attr("title", __("Purchase Bill for the amount still to bill"));
		}
	},
	bd_tds_tcs(frm) {
		if (frm.doc.bd_tds_tcs === "TDS" && !frm.doc.bd_tds_category && frm.doc.supplier) {
			frappe.db.get_value("Supplier", frm.doc.supplier, "tax_withholding_category").then((r) => {
				const cat = r.message && r.message.tax_withholding_category;
				if (cat) frm.set_value("bd_tds_category", cat);
			});
		}
		if (frm.doc.bd_tds_tcs) frappe.show_alert({ message: __("TDS / TCS amount updates when you save"), indicator: "blue" }, 3);
	},
});
