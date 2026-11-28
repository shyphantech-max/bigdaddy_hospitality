// Big Daddy: Purchase Requisition / Material Indent helpers on the standard Material Request form.
// Native ERPNext already fetches UOM, rate and amount on item select; this adds item type, stock in the
// issuing store and the preferred supplier immediately (no save needed).

function bd_source_warehouse(frm, row) {
	const t = frm.doc.material_request_type;
	if (t === "Material Transfer") return row.from_warehouse || frm.doc.set_from_warehouse;
	return row.warehouse || frm.doc.set_warehouse;
}

function bd_refresh_line(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	if (!row || !row.item_code) return;
	frappe.call({
		method: "bigdaddy_hospitality.overrides.material_request.get_line_context",
		args: { item_code: row.item_code, warehouse: bd_source_warehouse(frm, row) || null, company: frm.doc.company },
		callback: (r) => {
			const d = r.message || {};
			frappe.model.set_value(cdt, cdn, "bd_is_stock_item", d.is_stock_item ? 1 : 0);
			frappe.model.set_value(cdt, cdn, "bd_source_available_qty", d.available_qty || 0);
			if (frm.doc.material_request_type === "Purchase" && !row.bd_supplier && d.default_supplier) {
				frappe.model.set_value(cdt, cdn, "bd_supplier", d.default_supplier);
			}
		},
	});
}

frappe.ui.form.on("Material Request", {
	refresh(frm) {
		if (frm.doc.bd_requisition_type === "Material Indent" && frm.doc.docstatus === 1 && frm.doc.bd_indent_status) {
			const color = { Pending: "orange", "Partially Issued": "blue", "Fully Issued": "green" }[frm.doc.bd_indent_status] || "gray";
			frm.dashboard.add_indicator(__("Indent: {0}", [__(frm.doc.bd_indent_status)]), color);
		}
	},
	material_request_type(frm) {
		const t = frm.doc.material_request_type;
		frm.set_value("bd_requisition_type",
			t === "Purchase" ? "Purchase Requisition" : t === "Manufacture" ? "Work Order Requisition"
				: ["Material Transfer", "Material Issue"].includes(t) ? "Material Indent" : "Other");
	},
	set_from_warehouse(frm) {
		(frm.doc.items || []).forEach((r) => bd_refresh_line(frm, r.doctype, r.name));
	},
	set_warehouse(frm) {
		(frm.doc.items || []).forEach((r) => bd_refresh_line(frm, r.doctype, r.name));
	},
});

frappe.ui.form.on("Material Request Item", {
	item_code(frm, cdt, cdn) {
		bd_refresh_line(frm, cdt, cdn);
	},
	warehouse(frm, cdt, cdn) {
		bd_refresh_line(frm, cdt, cdn);
	},
	from_warehouse(frm, cdt, cdn) {
		bd_refresh_line(frm, cdt, cdn);
	},
});
