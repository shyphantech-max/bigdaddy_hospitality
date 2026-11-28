// Purchase Receipt: receiving status (In Transit / Partially Received / Received), one-click
// Mark as In Transit / Mark as Received, Prepared By picker and a shortcut to edit the linked PO.
frappe.ui.form.on("Purchase Receipt", {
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
		const st = frm.doc.bd_receipt_status;
		if (st) {
			const colour = { "In Transit": "orange", "Partially Received": "yellow", Received: "green" }[st] || "blue";
			frm.dashboard.set_headline_alert(
				`<span class="indicator ${colour}">${__("Receipt Status")}: <b>${__(st)}</b></span>`
			);
		}
		if (frm.doc.docstatus === 0 && !frm.doc.is_return) {
			if (st !== "In Transit") {
				frm.add_custom_button(__("Mark as In Transit"), () => {
					frm.set_value("bd_receipt_status", "In Transit");
					frm.save().then(() => frappe.show_alert({ message: __("Marked In Transit: nothing is added to stock until received"), indicator: "orange" }));
				}).attr("title", __("Goods are on the way: saves the receipt without adding stock"));
			}
			frm.add_custom_button(__("Mark as Received"), () => frm.savesubmit())
				.removeClass("btn-default").addClass("btn-primary")
				.attr("title", __("Goods have arrived: submits the receipt, adds stock and posts the accounting entries"));
		}
		const pos = [...new Set((frm.doc.items || []).map((i) => i.purchase_order).filter(Boolean))];
		pos.forEach((po) => {
			frm.add_custom_button(__("Edit {0}", [po]), () => {
				frappe.route_options = { bd_update_items: 1 };
				frappe.set_route("Form", "Purchase Order", po);
			}, __("Purchase Order"));
			frm.add_custom_button(__("Open {0}", [po]), () => frappe.set_route("Form", "Purchase Order", po), __("Purchase Order"));
		});
	},
});

// Company-wise numbering: the series is chosen on the server, so keep the Series field hidden. ERPNext's
// transaction controller re-shows it on new documents, so re-hide it whenever the site setting hides it.
["Purchase Receipt"].forEach((dt) =>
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
