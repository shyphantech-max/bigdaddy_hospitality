frappe.ui.form.on("BD Control Tower PO", {
	refresh(frm) {
		if (frm.doc.delivery_overdue_days > 0) frm.dashboard.add_indicator(__("Delivery overdue {0} days", [frm.doc.delivery_overdue_days]), "red");
		if (frm.doc.payment_overdue_days > 0) frm.dashboard.add_indicator(__("Payment overdue {0} days", [frm.doc.payment_overdue_days]), "orange");
		if (frm.is_new()) return;
		if (frm.doc.purchase_order) {
			frm.add_custom_button(__("Open Purchase Order"), () => frappe.set_route("Form", "Purchase Order", frm.doc.purchase_order)).addClass("btn-primary");
			frm.set_intro(__("Linked to Purchase Order {0}: approval, delivery, bills and payments update here by themselves. Follow-up dates and payment remarks are kept here.",
				[`<a href="/desk/purchase-order/${encodeURIComponent(frm.doc.purchase_order)}">${frappe.utils.escape_html(frm.doc.purchase_order)}</a>`]), "blue");
		}
		frm.add_custom_button(__("Control Tower Dashboard"), () => frappe.set_route("query-report", "BD Purchase Control Tower"));
	},
});
