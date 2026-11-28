// GSTIN autofill on Customer and Supplier: validates the number as it is typed and fills what it encodes.
// The server repeats the same check on save (overrides/gstin.py), so quick entry and imports are covered.
(() => {
const bd_party_gst = {
	refresh(frm) {
		show_status(frm, frm.doc.bd_gstin ? { valid: true, ...from_doc(frm) } : null);
	},
	bd_gstin(frm) {
		const raw = frm.doc.bd_gstin || "";
		const g = raw.replace(/[^0-9a-z]/gi, "").toUpperCase();
		if (g !== raw) {
			frm.set_value("bd_gstin", g);
			return; // fires again with the clean value
		}
		if (!g) {
			["bd_gst_state", "bd_gst_state_code", "bd_gst_supply_type"].forEach((f) => frm.set_value(f, ""));
			frm.set_value("bd_gst_category", "Unregistered");
			return show_status(frm, null);
		}
		if (g.length < 15) return show_status(frm, { valid: false, error: __("{0} of 15 characters", [g.length]), typing: true });
		frappe.xcall("bigdaddy_hospitality.overrides.gstin.parse", { gstin: g }).then((info) => {
			if (frm.doc.bd_gstin !== g) return;
			show_status(frm, info);
			if (!info.valid) return;
			frm.set_value({
				bd_gst_state: info.state || "",
				bd_gst_state_code: info.state_code || "",
				bd_pan: info.pan || "",
				bd_gst_supply_type: info.supply_type || "",
				tax_id: g,
			});
			const keep = ["Registered Composition", "SEZ", "Deemed Export", "Tax Collector"];
			if (!keep.includes(frm.doc.bd_gst_category)) frm.set_value("bd_gst_category", info.category);
			const type_field = frm.doctype === "Supplier" ? "supplier_type" : "customer_type";
			if (info.customer_type && frm.doc[type_field] !== info.customer_type) frm.set_value(type_field, info.customer_type);
			frappe.show_alert({ message: __("GSTIN verified: {0} · PAN {1}", [info.state || info.category, info.pan || "-"]), indicator: "green" }, 4);
		});
	},
	bd_pan(frm) {
		const v = (frm.doc.bd_pan || "").replace(/[^0-9a-z]/gi, "").toUpperCase();
		if (v !== (frm.doc.bd_pan || "")) frm.set_value("bd_pan", v);
	},
};
// this file is attached to both forms; register the handlers only once per page load
if (!window.__bd_party_gst) {
	window.__bd_party_gst = true;
	frappe.ui.form.on("Customer", bd_party_gst);
	frappe.ui.form.on("Supplier", bd_party_gst);
}

function from_doc(frm) {
	return { state: frm.doc.bd_gst_state, pan: frm.doc.bd_pan, supply_type: frm.doc.bd_gst_supply_type, category: frm.doc.bd_gst_category };
}

function show_status(frm, info) {
	const field = frm.fields_dict.bd_gstin;
	if (!field) return;
	const base = __("15-character GST number. State, PAN, GST treatment and Tax ID fill in automatically");
	let html = base;
	if (info && info.valid) {
		const bits = [info.state, info.pan && `PAN ${info.pan}`, info.holder, info.supply_type].filter(Boolean);
		html = `<span style="color: var(--green-600, #16a34a); font-weight: 600;">✓ ${__("Valid GSTIN")}</span>${bits.length ? " · " + frappe.utils.escape_html(bits.join(" · ")) : ""}`;
	} else if (info) {
		const color = info.typing ? "var(--text-muted)" : "var(--red-600, #dc2626)";
		html = `<span style="color: ${color}; font-weight: 600;">${frappe.utils.escape_html(info.error || __("Invalid GSTIN"))}</span>`;
	}
	field.set_description(html);
}
})();
