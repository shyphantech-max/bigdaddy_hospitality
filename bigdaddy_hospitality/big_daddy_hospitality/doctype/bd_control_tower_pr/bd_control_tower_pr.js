frappe.ui.form.on("BD Control Tower PR", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.material_request) return;
		frm.add_custom_button(__("Open Purchase Requisition"), () => frappe.set_route("Form", "Material Request", frm.doc.material_request)).addClass("btn-primary");
		frm.set_intro(__("Linked to Purchase Requisition {0}: received quantities update here by themselves.",
			[`<a href="/desk/material-request/${encodeURIComponent(frm.doc.material_request)}">${frappe.utils.escape_html(frm.doc.material_request)}</a>`]), "blue");
	},
});
