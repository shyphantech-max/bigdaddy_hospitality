frappe.query_reports["BD Purchase Control Tower"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", default: "PO Register",
			options: ["PO Register", "Currency-wise", "Status Summary", "Buyer-wise", "Department-wise", "Category-wise", "Payment Advice", "Payment Ageing", "Follow-ups Due", "Overdue Deliveries"] },
		{ fieldname: "currency", label: __("Currency"), fieldtype: "Link", options: "Currency",
			description: __("Leave empty for all currencies, shown in INR") },
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "from_date", label: __("PO From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("PO To"), fieldtype: "Date" },
		{ fieldname: "buyer_manager", label: __("Buyer Manager"), fieldtype: "Select", options: [""] },
		{ fieldname: "department", label: __("Department"), fieldtype: "Select", options: [""] },
		{ fieldname: "purchase_category", label: __("Purchase Category"), fieldtype: "Select", options: [""] },
	],
	onload(report) {
		report.page.add_inner_button(__("Control Tower Dashboard"), () => frappe.set_route("purchase-control-tower"));
		// Buyer / Department / Category: drop-downs of the values in the register
		frappe.xcall("bigdaddy_hospitality.procurement.control_tower_dash.filter_options", {}, "GET").then((o) => {
			[["buyer_manager", o.buyers], ["department", o.departments], ["purchase_category", o.categories]].forEach(([k, vals]) => {
				const f = report.get_filter(k);
				if (!f) return;
				f.df.options = [""].concat(vals || []);
				f.refresh();
			});
		});
	},
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		const PILL = { Approved: "green", "Pending Approval": "orange", "Verbal Approval": "orange", Draft: "gray", Rejected: "red", Cancelled: "gray",
			Delivered: "green", "Partially Delivered": "yellow", Pending: "orange", Closed: "green", "Fully Delivered": "blue", Released: "blue",
			"Advance Paid": "purple" };
		if (data && ["approval_status", "delivery_status", "po_status"].includes(column.fieldname) && data[column.fieldname]) {
			const c = PILL[data[column.fieldname]] || "gray";
			return `<span class="indicator-pill ${c}">${frappe.utils.escape_html(__(data[column.fieldname]))}</span>`;
		}
		if (data && ["delivery_overdue_days", "payment_overdue_days", "overdue"].includes(column.fieldname) && data[column.fieldname] > 0) {
			value = `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		return value;
	},
};
