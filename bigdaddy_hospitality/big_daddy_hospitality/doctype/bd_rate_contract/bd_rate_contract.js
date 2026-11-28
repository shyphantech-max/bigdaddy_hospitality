// Rate contract: validity / utilisation at a glance, Create Purchase Order, Extend Validity.
const BD_RC = "bigdaddy_hospitality.procurement.contracts";

frappe.ui.form.on("BD Rate Contract", {
	setup(frm) {
		frm.set_query("supplier", () => ({ filters: { disabled: 0 } }));
	},
	refresh(frm) {
		const d = frm.doc;
		if (d.docstatus === 1) {
			const colour = { Active: "green", "Expiring Soon": "orange", Expired: "red" }[d.status] || "gray";
			frm.dashboard.add_indicator(__(d.status), colour);
			if (d.days_left != null && d.status !== "Expired") frm.dashboard.add_indicator(__("{0} days left", [d.days_left]), colour);
			frm.dashboard.add_indicator(__("Used {0}%", [Math.round(d.utilisation || 0)]), "blue");
			const bars = (d.items || []).filter((r) => r.contracted_qty).map((r) => {
				const p = Math.min(100, ((r.ordered_qty || 0) / r.contracted_qty) * 100);
				return `<div style="margin:4px 0"><div style="display:flex;justify-content:space-between;font-size:12px"><span>${frappe.utils.escape_html(r.item_name || r.item_code)}</span>
					<span class="text-muted">${r.ordered_qty || 0} / ${r.contracted_qty} ${frappe.utils.escape_html(r.uom || "")}</span></div>
					<div style="height:6px;border-radius:4px;background:var(--subtle-fg)"><div style="height:6px;border-radius:4px;width:${p}%;background:${p > 90 ? "var(--orange-500,#e8860c)" : "var(--primary)"}"></div></div></div>`;
			}).join("");
			if (bars) frm.dashboard.set_headline(`<div style="max-width:640px">${bars}</div>`);
			if (d.status !== "Expired" && frappe.model.can_create("Purchase Order")) {
				frm.add_custom_button(__("Create Purchase Order"), () => {
					const dlg = new frappe.ui.Dialog({
						title: __("Purchase Order at contract rates"), size: "large",
						fields: [{ fieldname: "rows", fieldtype: "Table", label: __("Quantities"), cannot_add_rows: true, in_place_edit: true,
							data: (d.items || []).map((r) => ({ item_code: r.item_code, rate: r.rate, balance: r.contracted_qty ? r.balance_qty : null, qty: 0 })),
							fields: [
								{ fieldname: "item_code", fieldtype: "Link", options: "Item", label: __("Item"), in_list_view: 1, read_only: 1, columns: 4 },
								{ fieldname: "rate", fieldtype: "Currency", label: __("Contract rate"), in_list_view: 1, read_only: 1, columns: 2 },
								{ fieldname: "balance", fieldtype: "Float", label: __("Balance"), in_list_view: 1, read_only: 1, columns: 2 },
								{ fieldname: "qty", fieldtype: "Float", label: __("Order qty"), in_list_view: 1, columns: 2 },
							] }],
						primary_action_label: __("Create draft PO"),
						primary_action(v) {
							const items = Object.fromEntries((v.rows || []).filter((r) => flt(r.qty) > 0).map((r) => [r.item_code, r.qty]));
							frappe.xcall(`${BD_RC}.make_purchase_order`, { contract: d.name, items }).then((po) => {
								dlg.hide();
								frappe.set_route("Form", "Purchase Order", po);
							});
						},
					});
					dlg.show();
				}).addClass("btn-primary");
			}
			const r = frappe.user_roles || [];
			if (d.status !== "Cancelled" && (frappe.session.user === "Administrator" || ["BD Purchase Head", "Purchase Manager", "System Manager"].some((x) => r.includes(x)))) {
				frm.add_custom_button(__("Extend Validity"), () => {
					frappe.prompt([
						{ fieldname: "valid_to", fieldtype: "Date", label: __("New end date"), reqd: 1, default: frappe.datetime.add_months(d.valid_to, 1) },
						{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					], (v) => frappe.xcall(`${BD_RC}.extend_validity`, { name: d.name, valid_to: v.valid_to, reason: v.reason }).then(() => frm.reload_doc()),
					__("Extend {0}", [d.name]), __("Extend"));
				});
			}
		}
	},
});
