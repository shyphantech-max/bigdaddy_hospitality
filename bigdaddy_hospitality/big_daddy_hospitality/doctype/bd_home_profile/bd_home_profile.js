// Show the keys each "Show" type accepts, so the profile can be edited without reading code.
frappe.ui.form.on("BD Home Profile", {
	refresh(frm) {
		frappe.call("bigdaddy_hospitality.big_daddy_hospitality.doctype.bd_home_profile.bd_home_profile.get_item_options").then((r) => {
			const o = r.message || {};
			const html = Object.keys(o).map((k) => `<p><b>${frappe.utils.escape_html(k)}</b>: ${o[k].map((v) => `<code>${frappe.utils.escape_html(v)}</code>`).join(", ")}</p>`).join("")
				+ `<p><b>Insight Chart</b>: any Dashboard Chart name, e.g. <code>BD Sales by Outlet</code>, with a width of 4, 6, 8 or 12.</p>`;
			frm.get_field("help").$wrapper.html(`<div class="small">${html}</div>`);
		});
	},
});
