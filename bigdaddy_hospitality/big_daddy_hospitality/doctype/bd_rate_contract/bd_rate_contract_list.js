frappe.listview_settings["BD Rate Contract"] = {
	add_fields: ["status", "days_left", "utilisation"],
	has_indicator_for_draft: 1,
	get_indicator(doc) {
		const c = { Active: "green", "Expiring Soon": "orange", Expired: "red", Cancelled: "red", Draft: "gray" }[doc.status] || "gray";
		return [__(doc.status), c, `status,=,${doc.status}`];
	},
};
