frappe.query_reports["BD Night Audit"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1, default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "date", label: __("Business Date"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "flag" && data && data.flag) {
			const c = { OK: "green", Check: "red", Review: "orange" }[data.flag] || "gray";
			value = `<span class="indicator-pill ${c}">${value}</span>`;
		}
		if (column.fieldname === "section" && data && data.section === "Day totals") value = `<b>${value}</b>`;
		return value;
	},
};
