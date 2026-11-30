frappe.listview_settings["BD Control Tower PO"] = {
	add_fields: ["po_status", "delivery_status", "approval_status", "delivery_overdue_days"],
	get_indicator(doc) {
		if (doc.po_status === "Closed") return [__("Closed"), "green", "po_status,=,Closed"];
		if (doc.po_status === "Cancelled" || doc.delivery_status === "Cancelled") return [__("Cancelled"), "gray", "po_status,=,Cancelled"];
		if (doc.approval_status === "Pending Approval") return [__("Pending Approval"), "orange", "approval_status,=,Pending Approval"];
		if (doc.delivery_overdue_days > 0) return [__("Delivery Overdue"), "red", "delivery_overdue_days,>,0"];
		if (doc.delivery_status === "Delivered") return [__("Delivered"), "blue", "delivery_status,=,Delivered"];
		if (doc.delivery_status === "Partially Delivered") return [__("Partially Delivered"), "yellow", "delivery_status,=,Partially Delivered"];
		return [__(doc.po_status || doc.delivery_status || "Open"), "gray"];
	},
	onload(lv) {
		lv.page.add_inner_button(__("Control Tower Dashboard"), () => frappe.set_route("query-report", "BD Purchase Control Tower"));
	},
};
