// Live Tax % / Tax Amt / Total incl. Tax on item lines of buying and selling documents.
// Saved values are set on the server (overrides/line_tax.py); this only keeps the open form current.
(() => {
	const SELLING = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice"];
	const BUYING = ["Material Request", "Supplier Quotation", "Purchase Order", "Purchase Receipt", "Purchase Invoice"];
	const estimates = {}; // `${side}|${item_code}` -> rate
	const timers = {};

	const side = (dt) => (BUYING.includes(dt) ? "buying" : "selling");
	const net = (row) => flt(row.net_amount != null && row.net_amount !== 0 ? row.net_amount : row.amount);

	function actual_rate(frm, row) {
		let map = {};
		try {
			map = JSON.parse(row.item_tax_rate || "{}");
		} catch (e) {
			map = {};
		}
		let rate = 0;
		for (const tax of frm.doc.taxes || []) {
			if (tax.charge_type !== "On Net Total" || tax.category === "Valuation") continue;
			const r = tax.account_head in map ? map[tax.account_head] : tax.rate;
			if (r === "N/A") continue;
			rate += (tax.add_deduct_tax === "Deduct" ? -1 : 1) * flt(r);
		}
		return rate;
	}

	function paint(frm, row, rate) {
		const base = net(row);
		const amount = flt((base * rate) / 100, 2);
		const total = flt(base + amount, 2);
		if (row.bd_tax_rate === rate && row.bd_tax_amount === amount && row.bd_total_with_tax === total) return;
		row.bd_tax_rate = rate;
		row.bd_tax_amount = amount;
		row.bd_total_with_tax = total;
		const grid_row = frm.fields_dict.items?.grid?.grid_rows_by_docname?.[row.name];
		if (grid_row) ["bd_tax_rate", "bd_tax_amount", "bd_total_with_tax"].forEach((f) => grid_row.refresh_field(f));
	}

	function compute(frm) {
		if (!frm.doc || frm.doc.docstatus !== 0 || !frm.fields_dict.items) return;
		const rows = (frm.doc.items || []).filter((r) => r.item_code);
		if (!rows.length) return;
		if ((frm.doc.taxes || []).length) {
			rows.forEach((row) => paint(frm, row, actual_rate(frm, row)));
			return;
		}
		// no tax rows: estimate from each item's tax template
		const s = side(frm.doctype);
		const missing = [...new Set(rows.map((r) => r.item_code).filter((c) => !(`${s}|${c}` in estimates)))];
		const apply = () => rows.forEach((row) => paint(frm, row, flt(estimates[`${s}|${row.item_code}`])));
		if (!missing.length) return apply();
		frappe
			.xcall("bigdaddy_hospitality.overrides.line_tax.item_tax_rates", { items: missing, doctype: frm.doctype })
			.then((res) => {
				missing.forEach((c) => (estimates[`${s}|${c}`] = flt(res?.[c]?.rate)));
				apply();
			})
			.catch(() => {});
	}

	function later(frm, wait = 500) {
		clearTimeout(timers[frm.doctype]);
		timers[frm.doctype] = setTimeout(() => frappe.after_ajax(() => compute(frm)), wait);
	}

	for (const dt of [...SELLING, ...BUYING]) {
		frappe.ui.form.on(dt, {
			refresh: (frm) => later(frm, 300),
			taxes_and_charges: (frm) => later(frm, 1200),
			items_remove: (frm) => later(frm),
		});
		frappe.ui.form.on(dt + " Item", {
			item_code: (frm) => later(frm, 1200),
			qty: (frm) => later(frm),
			rate: (frm) => later(frm),
			price_list_rate: (frm) => later(frm),
			discount_percentage: (frm) => later(frm),
			item_tax_template: (frm) => later(frm, 1000),
			conversion_factor: (frm) => later(frm),
		});
	}
	// GST template by supplier state (Goa = VAT + CGST + SGST, other states = IGST); server does the same on save
	for (const dt of ["Purchase Order", "Purchase Receipt", "Purchase Invoice"]) {
		frappe.ui.form.on(dt, {
			supplier(frm) {
				if (!frm.doc.supplier || frm.doc.docstatus !== 0 || frm.doc.is_return) return;
				const supplier = frm.doc.supplier;
				setTimeout(() => {
					if (frm.doc.supplier !== supplier) return;
					frappe.xcall("bigdaddy_hospitality.overrides.purchase.gst_template_for", { supplier, company: frm.doc.company })
						.then((t) => { if (t && frm.doc.taxes_and_charges !== t) frm.set_value("taxes_and_charges", t); })
						.catch(() => {});
				}, 1500);
			},
		});
	}
	for (const child of ["Sales Taxes and Charges", "Purchase Taxes and Charges"]) {
		frappe.ui.form.on(child, {
			rate: (frm) => later(frm),
			account_head: (frm) => later(frm),
			charge_type: (frm) => later(frm),
		});
	}
	for (const dt of [...SELLING, ...BUYING]) {
		if (dt !== "Material Request") frappe.ui.form.on(dt, { taxes_remove: (frm) => later(frm) });
	}
})();
