frappe.listview_settings["Guest Pass"] = {
	add_fields: ["status", "docstatus"],
	get_indicator(doc) {
		const map = {
			Draft: ["red", "status,=,Draft"],
			Issued: ["blue", "status,=,Issued"],
			"Checked In": ["green", "status,=,Checked In"],
			Expired: ["gray", "status,=,Expired"],
			Cancelled: ["red", "status,=,Cancelled"],
		};
		const [color, filter] = map[doc.status] || ["gray", ""];
		return [__(doc.status), color, filter];
	},
};
