// Status from the dates (a tender opens and closes by the calendar, not only when saved).
frappe.listview_settings["BD Tender"] = {
	add_fields: ["status", "start_date", "closing_date", "bids_opened_on", "docstatus"],
	has_indicator_for_draft: 1,
	get_indicator(doc) {
		let s = doc.status;
		if (doc.docstatus === 0 && !(s || "").startsWith("Pending")) {
			const t = frappe.datetime.get_today();
			s = doc.bids_opened_on ? "Bids Opened" : doc.start_date > t ? "Draft" : doc.closing_date >= t ? "Open" : "Closed";
		}
		const c = { Draft: "gray", Open: "blue", Closed: "orange", "Bids Opened": "purple", "Pending Award Approval": "yellow", Awarded: "green", Expired: "gray", Cancelled: "red" }[s] || "gray";
		return [__(s), c, `status,=,${s}`];
	},
};
