frappe.listview_settings["BD Control Tower PR"] = {
	add_fields: ["line_status", "priority"],
	get_indicator(doc) {
		const c = { Received: "green", "Partially Received": "yellow", Pending: doc.priority === "Urgent" ? "red" : "orange" }[doc.line_status];
		return c ? [__(doc.line_status), c, `line_status,=,${doc.line_status}`] : null;
	},
};
