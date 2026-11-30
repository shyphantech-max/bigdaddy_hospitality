frappe.query_reports["BD Purchase Control Tower"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", default: "PO Register",
			options: ["PO Register", "Status Summary", "Buyer-wise", "Department-wise", "Category-wise", "Payment Advice", "Payment Ageing", "Follow-ups Due", "Overdue Deliveries"] },
		{ fieldname: "currency", label: __("Currency"), fieldtype: "Link", options: "Currency", default: "INR" },
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "from_date", label: __("PO From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("PO To"), fieldtype: "Date" },
		{ fieldname: "buyer_manager", label: __("Buyer Manager"), fieldtype: "Data" },
		{ fieldname: "department", label: __("Department"), fieldtype: "Data" },
		{ fieldname: "purchase_category", label: __("Purchase Category"), fieldtype: "Data" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && ["delivery_overdue_days", "payment_overdue_days", "overdue"].includes(column.fieldname) && data[column.fieldname] > 0) {
			value = `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		return value;
	},
};
