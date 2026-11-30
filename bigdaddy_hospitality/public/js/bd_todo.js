// Task (ToDo) form for procurement tasks (client, 1 Dec 2026): no Color field; the person a task is assigned to can
// only mark it complete — every other field is read-only and they cannot assign it on. The Purchase Head edits freely.
// The server enforces the same (procurement/assignments.py todo_guard).
(function () {
	const DOCS = ["Material Request", "Request for Quotation", "Supplier Quotation", "BD Quotation Comparison", "Purchase Order",
		"Purchase Receipt", "Purchase Invoice", "BD Tender", "BD Rate Contract", "BD Procurement Task"];
	const head = () => frappe.session.user === "Administrator" || (frappe.user_roles || []).includes("BD Purchase Head");
	frappe.ui.form.on("ToDo", {
		refresh(frm) {
			frm.toggle_display("color", false);
			if (frm.is_new() || !DOCS.includes(frm.doc.reference_type) || head()) return;
			const mine = frm.doc.allocated_to === frappe.session.user;
			frm.fields.forEach((f) => f.df && f.df.fieldname && f.df.fieldname !== "status" && frm.set_df_property(f.df.fieldname, "read_only", 1));
			if (!mine || frm.doc.status !== "Open") {
				frm.disable_save();
				frm.set_df_property("status", "read_only", 1);
			} else {
				frm.set_df_property("status", "options", ["Open", "Closed"]);
			}
			frm.set_intro(mine && frm.doc.status === "Open"
				? __("Set by the Purchase Head. You can only mark this task complete: set Status to Closed and save.")
				: __("Only the Purchase Head can change this task."), "blue");
			$(frm.wrapper).find(".form-assignments, .add-assignment-btn").closest(".form-sidebar-items").hide();
			frm.page.wrapper.find(".form-sidebar .form-assignments").hide();
		},
	});
})();
