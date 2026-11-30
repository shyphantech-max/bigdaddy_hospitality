frappe.query_reports["BD Requisition Timeline"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -3) },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "category", label: __("Purchase Category"), fieldtype: "Select",
			options: ["", "Routine Purchase", "Bulk Purchase", "Capex Purchase", "Project Purchase"] },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department",
			get_query: () => ({ filters: { is_group: 0, company: frappe.query_report.get_filter_value("company") } }) },
		{ fieldname: "sub_department", label: __("Sub-Department"), fieldtype: "Link", options: "BD Sub Department",
			get_query: () => ({ filters: { department: frappe.query_report.get_filter_value("department") || undefined } }) },
		{ fieldname: "track", label: __("Timeline"), fieldtype: "Select", options: ["", "Open", "Overdue", "On time", "Late", "Stopped"] },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "track" && data) {
			const c = { Overdue: "red", Late: "orange", "On time": "green", Stopped: "gray", Open: "blue" }[data.track];
			if (c) value = `<span class="indicator-pill ${c}">${frappe.utils.escape_html(__(data.track))}</span>`;
		}
		return value;
	},
};
