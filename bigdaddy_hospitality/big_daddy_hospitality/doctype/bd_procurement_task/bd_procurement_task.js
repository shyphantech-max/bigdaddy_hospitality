const BD_TASK = "bigdaddy_hospitality.procurement.assignment";

frappe.ui.form.on("BD Procurement Task", {
	refresh(frm) {
		const roles = frappe.user_roles || [];
		const head = roles.includes("BD Purchase Head") || roles.includes("System Manager");
		const mine = frm.doc.assigned_to === frappe.session.user;
		const open = !["Ordered", "Completed", "Cancelled"].includes(frm.doc.status);
		const colors = { Open: "orange", "RFQ Sent": "blue", "Quotations Received": "purple", "In Comparison": "purple",
			"Commercially Approved": "green", Ordered: "green", Completed: "green", Cancelled: "red" };
		frm.page.set_indicator(__(frm.doc.status), colors[frm.doc.status] || "gray");
		if (frm.doc.is_overdue) frm.dashboard.add_indicator(__("Overdue"), "red");
		if (open && (mine || head) && ["Open", "RFQ Sent"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Create RFQ"), () =>
				frappe.xcall("bigdaddy_hospitality.procurement.sourcing.make_rfq", { tasks: [frm.doc.name] }).then((rfq) =>
					frappe.set_route("Form", "Request for Quotation", rfq)
				)
			).addClass("btn-primary");
		}
		if (!frm.doc.assigned_to && open) {
			frm.add_custom_button(__("Claim"), () =>
				frappe.xcall(`${BD_TASK}.claim`, { task: frm.doc.name }).then(() => frm.reload_doc())
			);
		}
		if (head && open) {
			frm.add_custom_button(__("Reassign"), () => {
				frappe.prompt(
					[
						{ fieldname: "assigned_to", fieldtype: "Link", options: "User", label: __("New Purchaser") },
						{ fieldname: "purchase_team", fieldtype: "Link", options: "BD Purchase Team", label: __("Purchase Team") },
						{ fieldname: "target_date", fieldtype: "Date", label: __("Target Completion") },
						{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					],
					(v) => frappe.xcall(`${BD_TASK}.reassign`, Object.assign({ task: frm.doc.name }, v)).then(() => frm.reload_doc()),
					__("Reassign")
				);
			}, __("Actions"));
			frm.add_custom_button(__("Cancel Task"), () => {
				frappe.prompt({ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 }, (v) =>
					frappe.xcall(`${BD_TASK}.cancel_task`, { task: frm.doc.name, reason: v.reason }).then(() => frm.reload_doc())
				, __("Cancel Task"));
			}, __("Actions"));
		}
		frm.set_df_property("assigned_to", "read_only", head ? 0 : 1);
		frm.set_df_property("purchase_team", "read_only", head ? 0 : 1);
	},
});
