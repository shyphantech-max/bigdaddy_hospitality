frappe.query_reports["BD Procurement Team Performance"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "from_date", label: __("Assigned From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Assigned To"), fieldtype: "Date" },
	],
};
