// Supplier Quotation list (client, 2 Dec 2026): no "Add" for the purchase team; a quotation is made from its RFQ
// (Create > Supplier Quotation to enter rates by hand, or Upload Vendor Quotation) so it is always linked to the RFQ.
(function () {
	const S = (frappe.listview_settings["Supplier Quotation"] = frappe.listview_settings["Supplier Quotation"] || {});
	if (S.__bd_vendor) return;
	S.__bd_vendor = true;
	const full = () => frappe.session.user === "Administrator" || ["System Manager", "BD Implementation Team"].some((r) => frappe.user.has_role(r));
	const hide = (lv) => {
		if (full()) return;
		lv.can_create = false;
		lv.page.clear_primary_action && lv.page.clear_primary_action();
	};
	for (const ev of ["onload", "refresh"]) {
		const prev = S[ev];
		S[ev] = function (lv) {
			if (prev) prev.apply(this, arguments);
			hide(lv);
		};
	}
})();
