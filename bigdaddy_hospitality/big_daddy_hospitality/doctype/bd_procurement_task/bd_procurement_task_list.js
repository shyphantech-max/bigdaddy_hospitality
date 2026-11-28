frappe.listview_settings["BD Procurement Task"] = {
	add_fields: ["status", "is_overdue", "priority", "assigned_to"],
	get_indicator(doc) {
		if (doc.is_overdue) return [__("Overdue"), "red", "is_overdue,=,1"];
		const c = { Open: "orange", "RFQ Sent": "blue", "Quotations Received": "purple", "In Comparison": "purple",
			"Commercially Approved": "green", Ordered: "green", Completed: "green", Cancelled: "red" };
		return [__(doc.status), c[doc.status] || "gray", `status,=,${doc.status}`];
	},
	onload(listview) {
		listview.page.add_actions_menu_item(__("Create RFQ"), () => {
			const names = listview.get_checked_items(true);
			if (!names.length) return frappe.msgprint(__("Tick the tasks to quote together"));
			frappe.xcall("bigdaddy_hospitality.procurement.sourcing.make_rfq", { tasks: names }).then((rfq) =>
				frappe.set_route("Form", "Request for Quotation", rfq)
			);
		});
	},
};
