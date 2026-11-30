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
		report.page.add_inner_button(__("Control Tower Dashboard"), () => frappe.set_route("purchase-dashboard"));
		// summary figures as dashboard cards: left-aligned, even 4-column grid (not Frappe's centred, ragged row)
		$(report.page.wrapper).addClass("bd-ctr");
		frappe.dom.set_style(`
			.bd-ctr .report-summary { display: grid !important; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; padding: 0 !important;
				margin: 12px 15px 16px !important; height: auto !important; background: transparent; border: 0; box-shadow: none; }
			.bd-ctr .report-summary .summary-separator { display: none; }
			.bd-ctr .report-summary .summary-item { margin: 0 !important; min-width: 0; height: auto !important; min-height: 92px; display: flex;
				flex-direction: column; justify-content: space-between; align-items: flex-start; gap: 10px; text-align: left; padding: 16px 18px !important;
				background: var(--card-bg); border: 1px solid var(--border-color); border-radius: 12px; }
			.bd-ctr .report-summary .summary-label { font-size: 12px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase;
				color: var(--text-muted); white-space: normal; line-height: 1.3 !important; height: auto !important; margin: 0 !important; }
			.bd-ctr .report-summary .summary-value { font-size: 22px; font-weight: 700; letter-spacing: -.01em; line-height: 1.2 !important;
				height: auto !important; margin: 0 !important;
				font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
			.bd-ctr .report-summary .summary-value.blue { color: #2e86c1; } .bd-ctr .report-summary .summary-value.green { color: #1e8449; }
			.bd-ctr .report-summary .summary-value.red { color: #c0392b; } .bd-ctr .report-summary .summary-value.orange { color: #b8901f; }
			@media (max-width: 1100px) { .bd-ctr .report-summary { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
			[data-theme="dark"] .bd-ctr .report-summary .summary-value.blue { color: #5dade2; }
			[data-theme="dark"] .bd-ctr .report-summary .summary-value.green { color: #58d68d; }
			[data-theme="dark"] .bd-ctr .report-summary .summary-value.red { color: #f1948a; }`, "bd-ctr-style");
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
