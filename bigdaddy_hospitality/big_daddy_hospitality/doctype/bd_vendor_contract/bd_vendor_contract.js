frappe.ui.form.on("BD Vendor Contract", {
	refresh(frm) {
		if (frm.doc.status === "Expiring Soon") frm.dashboard.add_indicator(__("Expires in {0} days", [frm.doc.days_left]), "orange");
		if (frm.doc.status === "Expired") frm.dashboard.add_indicator(__("Expired"), "red");
		if (!frm.is_new() && frm.doc.supplier) {
			frm.add_custom_button(__("Vendor"), () => frappe.set_route("Form", "Supplier", frm.doc.supplier), __("View"));
			frm.add_custom_button(__("Purchase Orders"), () => frappe.set_route("List", "Purchase Order", { supplier: frm.doc.supplier }), __("View"));
		}
		render_matches(frm);
	},
	items_covered: (frm) => render_matches(frm),
	// vendor contact from the supplier master, where the contract has none yet (2 Dec 2026)
	supplier(frm) {
		if (!frm.doc.supplier) return;
		frappe.db.get_value("Supplier", frm.doc.supplier, ["supplier_name", "email_id", "mobile_no"]).then((r) => {
			const s = (r && r.message) || {};
			if (!frm.doc.vendor_email && s.email_id) frm.set_value("vendor_email", s.email_id);
			if (!frm.doc.vendor_phone && s.mobile_no) frm.set_value("vendor_phone", s.mobile_no);
		});
	},
});

// "Items & Coverage": the item-master items that "Items Covered" describes, to add to the contract's Items table in one
// click (2 Dec 2026). Items in the table are matched exactly on Routine Purchase requisitions (contract_lookup.py).
function render_matches(frm) {
	const f = frm.fields_dict.matched_items_html;
	if (!f) return;
	if (frm.is_new() || !frm.doc.items_covered) return f.$wrapper.html("");
	const esc = frappe.utils.escape_html;
	const can_edit = frm.perm && frm.perm[0] && frm.perm[0].write && frm.doc.docstatus === 0;
	frappe.xcall("bigdaddy_hospitality.procurement.contract_lookup.vendor_contract_item_suggestions", { contract: frm.doc.name }).then((rows) => {
		rows = rows || [];
		if (!rows.length) {
			return f.$wrapper.html(`<p class="text-muted small" style="margin:12px 0 24px">${esc(__("No other items in the item master match \"{0}\". Add items to the table above by hand.", [frm.doc.items_covered]))}</p>`);
		}
		const body = rows.map((r) => `<tr>
			${can_edit ? `<td style="width:32px"><input type="checkbox" class="bd-vc-pick" data-item="${esc(r.name)}"></td>` : ""}
			<td><a href="/desk/item/${encodeURIComponent(r.name)}" target="_blank" rel="noopener">${esc(r.name)}</a></td>
			<td>${esc(r.item_name || "")}</td><td class="text-muted">${esc(r.item_group || "")}</td><td>${esc(r.stock_uom || "")}</td></tr>`).join("");
		f.$wrapper.html(`<div style="margin:16px 0 32px">
			<div class="d-flex align-items-center mb-2" style="gap:8px">
				<b>${esc(__("Matching items in the item master"))}</b>
				<span class="text-muted small">${esc(__("{0} found from \"Items Covered\"", [rows.length]))}</span>
				<span style="flex:1"></span>
				${can_edit ? `<button class="btn btn-xs btn-default bd-vc-all">${esc(__("Select all"))}</button>
				<button class="btn btn-xs btn-primary bd-vc-add">${esc(__("Add selected to contract"))}</button>` : ""}
			</div>
			<table class="table table-bordered table-sm mb-0" style="font-size:13px"><thead><tr>${can_edit ? "<th></th>" : ""}
				<th>${esc(__("Item"))}</th><th>${esc(__("Item Name"))}</th><th>${esc(__("Group"))}</th><th>${esc(__("UOM"))}</th></tr></thead>
				<tbody>${body}</tbody></table></div>`);
		f.$wrapper.find(".bd-vc-all").on("click", () => f.$wrapper.find(".bd-vc-pick").prop("checked", true));
		f.$wrapper.find(".bd-vc-add").on("click", () => {
			const picked = f.$wrapper.find(".bd-vc-pick:checked").map((_i, el) => $(el).data("item")).get();
			if (!picked.length) return frappe.msgprint(__("Tick the items to add."));
			const by = Object.fromEntries(rows.map((r) => [r.name, r]));
			picked.forEach((code) => {
				const r = by[code];
				frm.add_child("contract_items", { item_code: code, item_name: r.item_name, uom: r.stock_uom });
			});
			frm.refresh_field("contract_items");
			frm.save().then(() => frappe.show_alert({ message: __("{0} item(s) added to the contract", [picked.length]), indicator: "green" }));
		});
	});
}
