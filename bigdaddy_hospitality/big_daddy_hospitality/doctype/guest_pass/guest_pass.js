// Copyright (c) 2026, Vikas Saroj and contributors
// For license information, please see license.txt

frappe.ui.form.on("Guest Pass", {
	setup(frm) {
		frm.set_query("package_plan", () => ({ filters: { is_active: 1 } }));
		frm.set_query("sales_invoice", () => ({
			filters: { docstatus: 1, customer: frm.doc.customer, company: frm.doc.company, is_return: 0 },
		}));
	},

	onload(frm) {
		if (frm.is_new() && !frm.doc.customer) {
			frm.set_value("customer", "Walk-in Guest");
		}
	},

	refresh(frm) {
		const s = frm.doc.status;
		const color = { Draft: "red", Issued: "blue", "Checked In": "green", Expired: "gray", Cancelled: "red" }[s];
		if (color) frm.page.set_indicator(__(s), color);

		if (frm.doc.docstatus === 0 && !frm.is_new() && frm.doc.booking_channel !== "Complimentary") {
			frm.add_custom_button(__("Create Invoice"), () => {
				frappe.call({
					method: "bigdaddy_hospitality.api.make_sales_invoice",
					args: { guest_pass: frm.doc.name },
					freeze: true,
					callback: (r) => {
						frm.reload_doc();
						frappe.show_alert({ message: __("Collect payment on {0}, then submit this pass", [r.message]), indicator: "blue" });
						frappe.set_route("Form", "Sales Invoice", r.message);
					},
				});
			}).addClass("btn-primary");
		}

		if (frm.doc.docstatus === 1 && s === "Issued") {
			frm.add_custom_button(__("Check In Guest"), () => {
				frappe.call({
					method: "bigdaddy_hospitality.api.check_in",
					args: { pass_ref: frm.doc.name },
					freeze: true,
					callback: () => {
						frappe.show_alert({ message: __("{0} checked in", [frm.doc.guest_name]), indicator: "green" });
						frm.reload_doc();
					},
				});
			}).addClass("btn-primary");
		}

		if (frm.doc.docstatus === 1 && s === "Checked In") {
			frm.add_custom_button(__("Redeem"), () => redeem_dialog(frm)).addClass("btn-primary");
		}

		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Print Pass"), () =>
				frm.print_doc ? frm.print_doc() : frappe.set_route("print", frm.doctype, frm.doc.name)
			);
			frm.add_custom_button(__("Redemptions"), () =>
				frappe.set_route("List", "Package Redemption", { guest_pass: frm.doc.name })
			);
		}
	},
});

function redeem_dialog(frm) {
	const options = [...new Set((frm.doc.entitlements || []).map((e) => e.benefit))];
	const d = new frappe.ui.Dialog({
		title: __("Redeem for {0}", [frm.doc.guest_name]),
		fields: [
			{ fieldname: "benefit", fieldtype: "Select", label: __("Benefit"), options, reqd: 1 },
			{ fieldname: "outlet", fieldtype: "Link", label: __("Outlet"), options: "Outlet", reqd: 1,
				get_query: () => ({ filters: { is_active: 1, company: frm.doc.company } }) },
			{ fieldname: "qty", fieldtype: "Float", label: __("Quantity"), default: 1, reqd: 1 },
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Remarks") },
		],
		primary_action_label: __("Redeem"),
		primary_action(values) {
			frappe.call({
				method: "bigdaddy_hospitality.api.redeem",
				args: { pass_ref: frm.doc.name, ...values },
				freeze: true,
				callback: (r) => {
					d.hide();
					frappe.show_alert({ message: __("Redeemed ({0})", [r.message.redemption]), indicator: "green" });
					frm.reload_doc();
				},
			});
		},
	});
	d.show();
}
