frappe.ui.form.on("BD Control Tower PO", {
	refresh(frm) {
		if (frm.doc.delivery_overdue_days > 0) frm.dashboard.add_indicator(__("Delivery overdue {0} days", [frm.doc.delivery_overdue_days]), "red");
		if (frm.doc.payment_overdue_days > 0) frm.dashboard.add_indicator(__("Payment overdue {0} days", [frm.doc.payment_overdue_days]), "orange");
		if (!frm.is_new()) frm.add_custom_button(__("Control Tower Dashboard"), () => frappe.set_route("query-report", "BD Purchase Control Tower"));
	},
});
