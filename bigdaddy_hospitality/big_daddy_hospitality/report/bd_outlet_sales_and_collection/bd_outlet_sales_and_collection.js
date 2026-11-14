frappe.query_reports["BD Outlet Sales and Collection"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1, default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", default: "Outlet",
			options: ["Outlet", "Cashier", "Mode of Payment", "Outlet and Mode of Payment", "Outlet and Cashier"] },
		{ fieldname: "outlet", label: __("Outlet"), fieldtype: "Link", options: "Outlet" },
		{ fieldname: "cashier", label: __("Cashier"), fieldtype: "Link", options: "User" },
	],
};
