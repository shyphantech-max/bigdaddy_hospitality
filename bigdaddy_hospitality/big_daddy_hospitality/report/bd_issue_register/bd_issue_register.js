frappe.query_reports["BD Issue Register"] = {
	filters: [
		{
			fieldname: "report_type", label: __("View"), fieldtype: "Select", reqd: 1,
			options: [
				"Issue Item Detail",
				"Issue Item Detail - Receiving Store Wise",
				"Issue List - Date Wise",
				"Issue List - Receiving Store Wise",
				"Issue List - Issue Type Wise",
			],
			default: "Issue Item Detail",
		},
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", reqd: 1, default: frappe.datetime.add_days(frappe.datetime.get_today(), -7) },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
		{
			fieldname: "issue_store", label: __("Issue Store"), fieldtype: "Link", options: "Warehouse",
			get_query: () => ({ filters: { is_group: 0, company: frappe.query_report.get_filter_value("company") } }),
		},
		{
			fieldname: "receiving_store", label: __("Receiving Store"), fieldtype: "Link", options: "Warehouse",
			get_query: () => ({ filters: { is_group: 0, company: frappe.query_report.get_filter_value("company") } }),
		},
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "category", label: __("Category"), fieldtype: "Link", options: "Item Group" },
		{ fieldname: "item_code", label: __("Item"), fieldtype: "Link", options: "Item" },
		{ fieldname: "issue_type", label: __("Issue Type"), fieldtype: "Select", options: ["", "Daily", "Weekly", "Monthly", "Event", "Emergency", "-N/A-"] },
		{ fieldname: "value_with_tax", label: __("Value incl. Tax"), fieldtype: "Check", default: 1 },
	],

	formatter(value, row, column, data, default_formatter) {
		if (data && (data._group || data._total)) {
			const first = frappe.query_report?.columns?.[0]?.fieldname;
			if (column.fieldname === first) return `<b>${frappe.utils.escape_html(data._label || "")}</b>`;
			if (data._group) return "";
			if (value === undefined || value === null || value === "") return "";
			return `<b>${default_formatter(value, row, column, data)}</b>`;
		}
		return default_formatter(value, row, column, data);
	},
};
