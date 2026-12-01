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

	// quick filters that only make sense for indents: hidden on the Purchase Requisition list (client, 1 Dec 2026)
	const INDENT_ONLY = ["bd_indent_status"];
	function filters_for(lv, l) {
		const fd = lv.page && lv.page.fields_dict;
		if (!fd) return;
		const show = l === __("Material Indent");
		for (const f of INDENT_ONLY) {
			if (fd[f] && fd[f].$wrapper) fd[f].$wrapper.toggle(show);
		}
		// Requisition Type filter on the Purchase Requisition list: no "Material Indent" / "Other" (client, 1 Dec 2026)
		const rt = fd.bd_requisition_type;
		if (rt && rt.df) {
			if (rt.__bd_all == null) rt.__bd_all = rt.df.options;
			const all = String(rt.__bd_all || "").split("\n");
			const opts = show ? all : all.filter((o) => !["Material Indent", "Other"].includes(o));
			const want = opts.join("\n");
			if (rt.df.options !== want) {
				rt.df.options = want;
				if (rt.set_options) rt.set_options(rt.get_value && rt.get_value());
				else rt.refresh && rt.refresh();
			}
		}
	}

	function apply(lv) {
		const l = label(lv);
		filters_for(lv, l);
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

	// ID in the first column (the clickable one, with the checkbox), Title right after it (client, 1 Dec 2026)
	function id_first(lv) {
		const cols = lv.columns || [];
		if (!cols.length || (cols[0].type === "Subject" && cols[0].df && cols[0].df.fieldname === "name")) return;
		const subject = cols[0];
		const at = cols.findIndex((c) => c.type === "Field" && c.df && c.df.fieldname === "name");
		const id_df = at > -1 ? cols[at].df : { label: __("ID"), fieldname: "name" };
		if (at > -1) cols.splice(at, 1);
		cols.splice(0, 1, { type: "Subject", df: id_df }, { type: "Field", df: subject.df });
		lv.columns = cols;
	}

	const onload = S.onload;
	S.onload = function (lv) {
		if (onload) onload.apply(this, arguments);
		id_first(lv);
		if (!lv.__bd_id_first) {
			lv.__bd_id_first = true;
			const sc = lv.setup_columns.bind(lv);
			lv.setup_columns = async function () {
				const r = await sc(...arguments);
				id_first(lv);
				return r;
			};
		}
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

// Priority column: a coloured pill (client, 1 Dec 2026). Urgent / High red, Medium orange, Low green, Regular blue.
(function () {
	const S = (frappe.listview_settings["Material Request"] = frappe.listview_settings["Material Request"] || {});
	if (S.__bd_priority) return;
	S.__bd_priority = true;
	const COLOR = { urgent: "red", high: "red", critical: "red", medium: "orange", normal: "blue", regular: "blue", low: "green" };
	S.formatters = S.formatters || {};
	const prev = S.formatters.bd_priority;
	S.formatters.bd_priority = function (value, df, doc) {
		if (!value) return prev ? prev(value, df, doc) : "";
		const color = COLOR[String(value).toLowerCase()] || "gray";
		return `<span class="indicator-pill ${color} filterable no-indicator-dot ellipsis" data-filter="bd_priority,=,${frappe.utils.escape_html(value)}"
			title="${frappe.utils.escape_html(__("Priority"))}: ${frappe.utils.escape_html(__(value))}"><span class="ellipsis">${frappe.utils.escape_html(__(value))}</span></span>`;
	};
})();
