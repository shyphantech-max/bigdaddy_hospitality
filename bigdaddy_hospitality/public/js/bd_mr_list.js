// Requisition list: the page is "Purchase Requisition" (or "Material Indent" when filtered to indents), never
// "Material Request" — title, breadcrumb, browser tab and the Add button (client, 30 Nov 2026).
// Extends ERPNext's own Material Request list settings (indicators etc. are kept).
(function () {
	const S = (frappe.listview_settings["Material Request"] = frappe.listview_settings["Material Request"] || {});
	if (S.__bd_label) return;
	S.__bd_label = true;
	const INDENT = ["Material Transfer", "Material Issue"];

	function label(lv) {
		const f = (lv.filter_area ? lv.filter_area.get() : lv.filters || []).find((x) => x[1] === "material_request_type");
		const v = f ? (Array.isArray(f[3]) ? f[3] : [f[3]]) : [];
		if (v.length && v.every((t) => INDENT.includes(t))) return __("Material Indent");
		if (v.length === 1 && v[0] === "Manufacture") return __("Work Order Requisition");
		return __("Purchase Requisition");
	}

	function apply(lv) {
		const l = label(lv);
		if (lv.__bd_label === l && lv.page_title === l) return;
		lv.__bd_label = l;
		lv.page_title = l;
		lv.set_breadcrumbs && lv.set_breadcrumbs();
		lv.set_title && lv.set_title();
		if (lv.can_create && !frappe.boot.read_only) {
			lv.page.set_primary_action({ label: __("Add {0}", [l]), short_label: __("Add") },
				() => (lv.settings.primary_action ? lv.settings.primary_action() : lv.make_new_doc()), "plus");
		}
	}

	const onload = S.onload;
	S.onload = function (lv) {
		if (onload) onload.apply(this, arguments);
		// ERPNext / Frappe re-draw the Add button on refresh: put our label back each time
		const spa = lv.set_primary_action.bind(lv);
		lv.set_primary_action = function () {
			spa();
			lv.__bd_label = null;
			apply(lv);
		};
		// empty list: "No Purchase Requisition found", not "No Material Request found"
		const gnr = lv.get_no_result_message && lv.get_no_result_message.bind(lv);
		if (gnr) {
			const fix = (x) => (typeof x === "string" ? x.split(__("Material Request")).join(lv.page_title || label(lv)) : x);
			lv.get_no_result_message = function () {
				const r = gnr();
				if (typeof r === "string") return fix(r);
				if (r && typeof r === "object") Object.keys(r).forEach((k) => (r[k] = fix(r[k])));
				return r;
			};
		}
		apply(lv);
	};
	const refresh = S.refresh;
	S.refresh = function (lv) {
		if (refresh) refresh.apply(this, arguments);
		apply(lv);
	};
})();
