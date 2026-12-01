// Assign on procurement documents: the Purchase Head only. Hides the sidebar "Assign" row for
// everyone else; existing assignees stay visible. Same doctypes and roles as overrides/assign.py, which also
// blocks the call on the server.
(function () {
	const A = frappe.ui.form && frappe.ui.form.AssignTo;
	if (!A || A.prototype.__bd_assign) return;
	A.prototype.__bd_assign = true;
	const DOCTYPES = ["Material Request", "Request for Quotation", "Supplier Quotation", "BD Quotation Comparison",
		"Purchase Order", "Purchase Receipt", "Purchase Invoice", "BD Tender", "BD Rate Contract", "BD Procurement Task"];
	const ROLES = ["BD Purchase Head", "BD Corporate Management", "BD Ownership", "System Manager"]; // Purchase Head + top authority (1 Dec 2026)
	const allowed = () => frappe.session.user === "Administrator" || ROLES.some((r) => frappe.user_roles.includes(r));
	// list view "Actions" menu: no Assign To / Clear Assignment / Apply Assignment Rule for anyone but the Purchase Head
	// (1 Dec 2026: executives still saw them on the requisition list)
	const LV = frappe.views && frappe.views.ListView;
	if (LV && !LV.prototype.__bd_assign) {
		LV.prototype.__bd_assign = true;
		const ASSIGN_ACTIONS = [__("Assign To", null, "Button in list view actions menu"),
			__("Clear Assignment", null, "Button in list view actions menu"),
			__("Apply Assignment Rule", null, "Button in list view actions menu")];
		const items = LV.prototype.get_actions_menu_items;
		LV.prototype.get_actions_menu_items = function () {
			const out = items.apply(this, arguments);
			if (!DOCTYPES.includes(this.doctype) || allowed()) return out;
			return out.filter((a) => !(a.standard && ASSIGN_ACTIONS.includes(a.label)));
		};
	}
	const HIDDEN = ["Request for Quotation"]; // no Assign section at all, for anyone (client, 28 Nov)
	const refresh = A.prototype.refresh;
	A.prototype.refresh = function () {
		refresh.apply(this, arguments);
		if (HIDDEN.includes(this.frm.doctype)) return this.parent.toggle(false);
		const block = DOCTYPES.includes(this.frm.doctype) && !allowed();
		this.parent.find(".add-assignment-label, .add-assignment-btn").closest(".form-sidebar-items").toggle(!block);
	};
	// the person a task is assigned to can only mark it complete: no "Cancel" (remove) on assignments for anyone but
	// the Purchase Head (the server refuses it as well)
	const C = frappe.ui.form.AssignmentClass;
	if (C && !C.prototype.__bd_assign) {
		C.prototype.__bd_assign = true;
		const row = C.prototype.get_assignment_row;
		C.prototype.get_assignment_row = function () {
			const $row = row.apply(this, arguments);
			if (this.frm && DOCTYPES.includes(this.frm.doctype) && !allowed()) $row.find(".remove-btn").remove();
			return $row;
		};
	}
})();
