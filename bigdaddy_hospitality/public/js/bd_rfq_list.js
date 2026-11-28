// RFQ list: deadline overdue in red, quotations received, an Overdue shortcut (Big Daddy requisition & RFQ enhancements).
frappe.listview_settings["Request for Quotation"] = Object.assign(frappe.listview_settings["Request for Quotation"] || {}, {
	add_fields: ["status", "docstatus", "bd_submission_deadline", "bd_quotes_received"],
	get_indicator(doc) {
		const today = frappe.datetime.get_today();
		const on = frappe.boot.bd_features && frappe.boot.bd_features.enabled;
		if (doc.docstatus === 2) return [__("Cancelled"), "red", "docstatus,=,2"];
		if (doc.docstatus === 0) return [__("Draft"), "gray", "docstatus,=,0"];
		if (on && doc.bd_submission_deadline && doc.bd_submission_deadline < today) {
			return [__("Overdue"), "red", `bd_submission_deadline,<,${today}`];
		}
		return [__(doc.status || "Submitted"), "blue", `status,=,${doc.status || "Submitted"}`];
	},
	onload(listview) {
		if (!(frappe.boot.bd_features && frappe.boot.bd_features.enabled)) return;
		listview.page.add_inner_button(__("Overdue RFQs"), () => {
			listview.filter_area.clear(false).then(() =>
				listview.filter_area.add([
					["Request for Quotation", "docstatus", "=", 1],
					["Request for Quotation", "bd_submission_deadline", "<", frappe.datetime.get_today()],
				])
			);
		});
		listview.page.add_inner_button(__("Due in 3 days"), () => {
			listview.filter_area.clear(false).then(() =>
				listview.filter_area.add([
					["Request for Quotation", "docstatus", "=", 1],
					["Request for Quotation", "bd_submission_deadline", "Between", [frappe.datetime.get_today(), frappe.datetime.add_days(frappe.datetime.get_today(), 3)]],
				])
			);
		});
	},
});
