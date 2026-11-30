frappe.listview_settings["BD Vendor Contract"] = {
	add_fields: ["status", "days_left"],
	get_indicator(doc) {
		const c = { Active: "green", "Expiring Soon": "orange", Upcoming: "blue", Expired: "red", "Not in use": "gray" }[doc.status];
		return c ? [__(doc.status), c, `status,=,${doc.status}`] : null;
	},
};
