frappe.query_reports["BD Indent Register"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -1) },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "warehouse", label: __("Location (Warehouse)"), fieldtype: "Link", options: "Warehouse" },
		{ fieldname: "item_code", label: __("Item"), fieldtype: "Link", options: "Item" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select",
			options: ["", "Open (Pending + Partial)", "Pending", "Partially Issued", "Fully Issued", "Stopped"] },
		{ fieldname: "min_qty", label: __("Min Requested Qty"), fieldtype: "Float" },
		{ fieldname: "max_qty", label: __("Max Requested Qty"), fieldtype: "Float" },
		{ fieldname: "indent", label: __("Indent"), fieldtype: "Link", options: "Material Request" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "indent_status" && data) {
			const c = { Pending: "orange", "Partially Issued": "blue", "Fully Issued": "green", Stopped: "gray" }[data.indent_status];
			if (c) value = `<span class="indicator-pill ${c}">${value}</span>`;
		}
		if (column.fieldname === "pending_qty" && data && data.pending_qty > 0) value = `<b>${value}</b>`;
		return value;
	},
};
