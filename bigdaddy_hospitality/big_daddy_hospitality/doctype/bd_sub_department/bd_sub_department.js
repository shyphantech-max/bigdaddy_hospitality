frappe.ui.form.on("BD Sub Department", {
	setup(frm) {
		frm.set_query("department", () => ({ filters: { is_group: 0 } }));
		frm.set_query("cost_center", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
	},
});
