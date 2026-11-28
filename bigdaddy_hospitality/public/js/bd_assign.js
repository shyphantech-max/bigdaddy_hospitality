// Assign on procurement documents: Purchase Head and Purchase Manager only. Hides the sidebar "Assign" row for
// everyone else; existing assignees stay visible. Same doctypes and roles as overrides/assign.py, which also
// blocks the call on the server.
(function () {
	const A = frappe.ui.form && frappe.ui.form.AssignTo;
	if (!A || A.prototype.__bd_assign) return;
	A.prototype.__bd_assign = true;
	const DOCTYPES = ["Material Request", "Request for Quotation", "Supplier Quotation", "BD Quotation Comparison",
		"Purchase Order", "Purchase Receipt", "Purchase Invoice", "BD Tender", "BD Rate Contract", "BD Procurement Task"];
	const ROLES = ["BD Purchase Head", "Purchase Manager"];
	const allowed = () => frappe.session.user === "Administrator" || ROLES.some((r) => frappe.user_roles.includes(r));
	const HIDDEN = ["Request for Quotation"]; // no Assign section at all, for anyone (client, 28 Nov)
	const refresh = A.prototype.refresh;
	A.prototype.refresh = function () {
		refresh.apply(this, arguments);
		if (HIDDEN.includes(this.frm.doctype)) return this.parent.toggle(false);
		const block = DOCTYPES.includes(this.frm.doctype) && !allowed();
		this.parent.find(".add-assignment-label, .add-assignment-btn").closest(".form-sidebar-items").toggle(!block);
	};
})();
