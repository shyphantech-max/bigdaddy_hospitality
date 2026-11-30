// Purchase Order: one-click Receive / Bill on an approved order. They open ERPNext's own mapped
// Purchase Receipt / Purchase Invoice (the same as Create > Purchase Receipt / Purchase Invoice).
frappe.ui.form.on("Purchase Order", {
	setup(frm) {
		frm.set_query("bd_prepared_by", () => ({ query: "bigdaddy_hospitality.overrides.receipt.system_users" }));
	},
	onload(frm) {
		// show the default Prepared By (current user) by name straight away on a new document
		if (frm.is_new() && frm.doc.bd_prepared_by && !frm.doc.bd_prepared_by_name) {
			frappe.db.get_value("User", frm.doc.bd_prepared_by, "full_name").then((r) =>
				frm.set_value("bd_prepared_by_name", (r.message && r.message.full_name) || frm.doc.bd_prepared_by));
		}
	},
	refresh(frm) {
		// opened from a receipt's "Edit PO": show ERPNext's own Update Items dialog
		if (frappe.route_options && frappe.route_options.bd_update_items && frm.doc.docstatus === 1) {
			frappe.route_options = null;
			setTimeout(() => erpnext.utils.update_child_items({
				frm, child_docname: "items", child_doctype: "Purchase Order Detail", cannot_add_row: false,
			}), 300);
		} else if (frappe.route_options && frappe.route_options.bd_update_items) {
			frappe.route_options = null;
		}
		if (frm.doc.docstatus !== 1 || ["Closed", "On Hold", "Delivered", "Completed"].includes(frm.doc.status)) return;
		if (flt(frm.doc.per_received) < 100 && !frm.doc.is_subcontracted) {
			frm.add_custom_button(__("Receive"), () => frm.cscript.make_purchase_receipt())
				.removeClass("btn-default").addClass("btn-primary")
				.attr("title", __("Goods Receipt (GRN) for the items still to receive"));
		}
		if (flt(frm.doc.per_billed) < 100) {
			frm.add_custom_button(__("Bill"), () => frm.cscript.make_purchase_invoice())
				.attr("title", __("Purchase Bill for the amount still to bill"));
		}
	},
	bd_tds_tcs(frm) {
		if (frm.doc.bd_tds_tcs === "TDS" && !frm.doc.bd_tds_category && frm.doc.supplier) {
			frappe.db.get_value("Supplier", frm.doc.supplier, "tax_withholding_category").then((r) => {
				const cat = r.message && r.message.tax_withholding_category;
				if (cat) frm.set_value("bd_tds_category", cat);
			});
		}
		if (frm.doc.bd_tds_tcs) frappe.show_alert({ message: __("TDS / TCS amount updates when you save"), indicator: "blue" }, 3);
	},
});

// ---- Client meeting, 30 Nov 2026 --------------------------------------------------------------------------
// * Orders straight from a requisition show that the comparison was bypassed, and carry the reason given.
// * Quick Receive: while the store module is not in use, receive the goods (and prepare the bill) in one step.
(function () {
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));

	function carry_reason(frm) {
		const b = frappe.flags.bd_bypass;
		if (!frm.is_new() || !b || Date.now() - b.at > 30 * 60 * 1000 || !frm.fields_dict.bd_bypass_reason) return;
		if ((frm.doc.items || []).some((r) => r.material_request === b.mr) && !frm.doc.bd_bypass_reason) {
			frm.set_value("bd_bypass_reason", b.reason);
			frm.set_value("bd_comparison_bypassed", 1);
		}
	}

	function bypass_notice(frm) {
		if (!frm.doc.bd_comparison_bypassed) return;
		const reason = (frm.doc.bd_bypass_reason || "").trim();
		if (reason) {
			frm.set_intro(__("Comparison bypassed: raised directly from the requisition, without RFQ / quotation comparison. Reason: {0}",
				[esc(reason)]), "orange");
		} else if (frm.doc.docstatus === 0) {
			frm.set_intro(__("Comparison bypassed: this order skips the RFQ / quotation comparison. Give the Reason for Bypassing Comparison before submitting."), "red");
		}
		frm.dashboard.add_indicator(__("Comparison Bypassed"), "orange");
	}

	function quick_receive(frm) {
		frappe.xcall("bigdaddy_hospitality.procurement.quick_receive.pending_lines", { purchase_order: frm.doc.name }).then((lines) => {
			if (!lines.length) return frappe.msgprint(__("Everything on this order has been received."));
			const d = new frappe.ui.Dialog({
				title: __("Quick Receive {0}", [frm.doc.name]),
				size: "large",
				fields: [
					{ fieldtype: "HTML", options: `<p class="text-muted">${esc(__("Record what arrived. This creates and posts the Goods Receipt (GRN) in one step; change a quantity if only part came."))}</p>` },
					{ fieldtype: "Table", fieldname: "lines", label: __("Items"), cannot_add_rows: 1, in_place_edit: 1,
						data: lines.map((l) => ({ po_detail: l.po_detail, item: `${l.item_code}: ${l.item_name || ""}`, pending: l.pending, qty: l.qty, uom: l.uom })),
						fields: [
							{ fieldtype: "Data", fieldname: "po_detail", hidden: 1 },
							{ fieldtype: "Data", fieldname: "item", label: __("Item"), read_only: 1, in_list_view: 1, columns: 5 },
							{ fieldtype: "Float", fieldname: "pending", label: __("To Receive"), read_only: 1, in_list_view: 1, columns: 2 },
							{ fieldtype: "Float", fieldname: "qty", label: __("Received Now"), in_list_view: 1, columns: 2 },
							{ fieldtype: "Data", fieldname: "uom", label: __("UOM"), read_only: 1, in_list_view: 1, columns: 1 },
						] },
					{ fieldtype: "Section Break" },
					{ fieldtype: "Date", fieldname: "posting_date", label: __("Received On"), default: frappe.datetime.get_today(), reqd: 1 },
					{ fieldtype: "Data", fieldname: "supplier_delivery_note", label: __("Supplier Challan / Delivery Note No.") },
					{ fieldtype: "Column Break" },
					{ fieldtype: "Check", fieldname: "make_bill", label: __("Also prepare the Purchase Bill (draft, for accounts)"), default: 0 },
					{ fieldtype: "Data", fieldname: "bill_no", label: __("Supplier Invoice No."), depends_on: "make_bill" },
					{ fieldtype: "Date", fieldname: "bill_date", label: __("Supplier Invoice Date"), depends_on: "make_bill" },
					{ fieldtype: "Section Break" },
					{ fieldtype: "Small Text", fieldname: "remarks", label: __("Remarks") },
				],
				primary_action_label: __("Receive"),
				primary_action(v) {
					const rows = (v.lines || []).map((r) => ({ po_detail: r.po_detail, qty: r.qty || 0 }));
					frappe.xcall("bigdaddy_hospitality.procurement.quick_receive.receive", {
						purchase_order: frm.doc.name, lines: rows, posting_date: v.posting_date,
						supplier_delivery_note: v.supplier_delivery_note, bill_no: v.bill_no, bill_date: v.bill_date,
						remarks: v.remarks, make_bill: v.make_bill ? 1 : 0,
					}, "POST", { freeze: true, freeze_message: __("Posting the Goods Receipt...") }).then((r) => {
						d.hide();
						const links = [frappe.utils.get_form_link("Purchase Receipt", r.receipt, true)];
						if (r.invoice) links.push(frappe.utils.get_form_link("Purchase Invoice", r.invoice, true));
						frappe.msgprint({ title: __("Received"), indicator: "green",
							message: __("Goods Receipt {0} posted.", [links[0]]) + (r.invoice ? " " + __("Draft Purchase Bill {0} is ready for accounts.", [links[1]]) : "")
								+ (r.bill_note ? `<br><span class="text-muted">${esc(r.bill_note)}</span>` : "") });
						frm.reload_doc();
					});
				},
			});
			d.show();
		});
	}

	frappe.ui.form.on("Purchase Order", {
		onload(frm) { carry_reason(frm); },
		refresh(frm) {
			carry_reason(frm);
			bypass_notice(frm);
			if (frm.doc.docstatus !== 1 || ["Closed", "On Hold", "Delivered", "Completed"].includes(frm.doc.status)) return;
			if (flt(frm.doc.per_received) < 100 && !frm.doc.is_subcontracted && frappe.model.can_create("Purchase Receipt")) {
				frm.add_custom_button(__("Quick Receive"), () => quick_receive(frm))
					.attr("title", __("Receive the goods and post the GRN in one step (no store module needed)"));
			}
		},
	});
})();

// Purchase Control Tower (1 Dec 2026): jump to this order's Control Tower row (kept in step automatically)
frappe.ui.form.on("Purchase Order", {
	refresh(frm) {
		if (frm.is_new()) return;
		frappe.xcall("bigdaddy_hospitality.procurement.control_tower_sync.control_tower_of", { doctype: "Purchase Order", name: frm.doc.name })
			.then((r) => {
				if (r && r.po) frm.add_custom_button(__("Control Tower"), () => frappe.set_route("Form", "BD Control Tower PO", r.po), __("View"));
			}).catch(() => {});
	},
});

// Vendor contract of the supplier (1 Dec 2026): shown on the order, linked to the contract
frappe.ui.form.on("Purchase Order", {
	refresh(frm) { bd_po_contract(frm); },
	supplier(frm) { bd_po_contract(frm); },
});
function bd_po_contract(frm) {
	if (!frm.doc.supplier) return;
	frappe.xcall("bigdaddy_hospitality.procurement.supplier_links.contract_status", { supplier: frm.doc.supplier }, "GET").then((r) => {
		if (!r || frm.doc.supplier !== frm.__bd_ct_sup && frm.__bd_ct_sup) return;
		frm.__bd_ct_sup = frm.doc.supplier;
		if (r.live) {
			frm.dashboard.add_indicator(__("Under contract till {0}", [frappe.datetime.str_to_user(r.live.valid_till) || "—"]), r.live.status === "Expiring Soon" ? "orange" : "green");
			if (!frm.__bd_ct_btn) { frm.add_custom_button(__("Vendor Contract"), () => frappe.set_route("Form", "BD Vendor Contract", r.live.name), __("View")); frm.__bd_ct_btn = 1; }
		} else if (r.expired && r.expired.length) {
			frm.dashboard.add_indicator(__("Vendor contract expired"), "red");
		}
	}).catch(() => {});
}
