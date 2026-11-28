// Purchase Invoice: Create Credit Note (ERPNext's return against this bill) and Prepared By picker.
frappe.ui.form.on("Purchase Invoice", {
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
		const d = frm.doc;
		if (d.docstatus === 1 && !d.is_return && frappe.model.can_create("Purchase Invoice")
				&& (d.outstanding_amount >= 0 || Math.abs(flt(d.outstanding_amount)) < flt(d.grand_total))) {
			frm.add_custom_button(__("Create Credit Note"), () =>
				frappe.model.open_mapped_doc({ method: "bigdaddy_hospitality.overrides.purchase.make_credit_note", frm })
			).attr("title", __("Return / credit against this bill: reverses the amounts you choose"));
		}
	},
});
