frappe.ui.form.on("BD Vendor Contract", {
	refresh(frm) {
		if (frm.doc.status === "Expiring Soon") frm.dashboard.add_indicator(__("Expires in {0} days", [frm.doc.days_left]), "orange");
		if (frm.doc.status === "Expired") frm.dashboard.add_indicator(__("Expired"), "red");
		if (!frm.is_new() && frm.doc.supplier) {
			frm.add_custom_button(__("Vendor"), () => frappe.set_route("Form", "Supplier", frm.doc.supplier), __("View"));
			frm.add_custom_button(__("Purchase Orders"), () => frappe.set_route("List", "Purchase Order", { supplier: frm.doc.supplier }), __("View"));
		}
	},
});
