// Big Daddy: Issue Voucher against a Material Indent on the standard Stock Entry form.

frappe.ui.form.on("Stock Entry", {
	setup(frm) {
		// only indents that still have something to issue; fully issued ones disappear from the picker
		frm.set_query("bd_indent", () => ({
			filters: {
				docstatus: 1,
				bd_requisition_type: "Material Indent",
				status: ["not in", ["Stopped", "Cancelled", "Issued", "Transferred"]],
				per_ordered: ["<", 100],
				company: frm.doc.company,
			},
		}));
	},

	bd_indent(frm) {
		if (!frm.doc.bd_indent || frm.doc.docstatus !== 0) return;
		frappe.call({
			method: "bigdaddy_hospitality.overrides.stock_entry.get_indent_items",
			args: { indent: frm.doc.bd_indent },
			freeze: true,
			callback: async (r) => {
				const m = r.message;
				if (!m) return;
				await frm.set_value("stock_entry_type", m.stock_entry_type);
				await frm.set_value({
					from_warehouse: m.from_warehouse || "",
					to_warehouse: m.to_warehouse || "",
					bd_department: m.bd_department,
					bd_requested_by: m.bd_requested_by,
				});
				frm.clear_table("items");
				const keep = [
					"item_code", "item_name", "description", "qty", "transfer_qty", "uom", "stock_uom", "conversion_factor",
					"s_warehouse", "t_warehouse", "basic_rate", "valuation_rate", "actual_qty", "expense_account", "cost_center",
					"material_request", "material_request_item", "bd_requested_qty", "bd_pending_qty",
				];
				m.items.forEach((it) => {
					const row = frm.add_child("items");
					keep.forEach((k) => { if (it[k] !== undefined && it[k] !== null) row[k] = it[k]; });
				});
				frm.refresh_field("items");
				frappe.show_alert({ message: __("{0} pending line(s) fetched from {1}", [m.items.length, frm.doc.bd_indent]), indicator: "blue" });
			},
		});
	},
});

// Company-wise numbering: the series is chosen on the server, so keep the Series field hidden. ERPNext's
// transaction controller re-shows it on new documents, so re-hide it whenever the site setting hides it.
["Stock Entry"].forEach((dt) =>
	frappe.ui.form.on(dt, {
		refresh(frm) {
			const df = frappe.meta.get_docfield(frm.doctype, "naming_series");
			if (df && df.hidden && frm.fields_dict.naming_series) {
				frm.toggle_display("naming_series", false);
				setTimeout(() => frm.toggle_display("naming_series", false), 50);
			}
		},
	})
);
