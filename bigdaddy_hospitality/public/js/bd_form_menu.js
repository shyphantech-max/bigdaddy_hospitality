// Form "⋯" menu, every document (client, 1 Dec 2026): no Toggle Sidebar, Reload, Duplicate, Jump to field,
// Show Links, Undo, Redo or Documentation. Print, PDF, Email, New, Copy to Clipboard, Remind Me and the
// document's own items stay. The items are hidden (Frappe builds the menu from the visible ones).
(function () {
	const T = frappe.ui.form && frappe.ui.form.Toolbar;
	if (!T || T.prototype.__bd_menu) return;
	T.prototype.__bd_menu = true;
	const HIDE = ["Toggle Sidebar", "Reload", "Duplicate", "Jump to field", "Show Links", "Undo", "Redo", "Documentation"];
	const labels = () => new Set(HIDE.map((l) => __(l)));
	function tidy(toolbar) {
		const menu = toolbar.page && toolbar.page.menu;
		if (!menu) return;
		const hide = labels();
		menu.children("li").each((_i, li) => {
			const $li = $(li);
			const text = ($li.find(".menu-item-label").text() || $li.children("a").text()).trim();
			if (hide.has(text)) $li.hide();
		});
	}
	for (const m of ["make_menu", "refresh"]) {
		const orig = T.prototype[m];
		if (!orig) continue;
		T.prototype[m] = function () {
			const r = orig.apply(this, arguments);
			tidy(this);
			return r;
		};
	}
})();

// List "⋯" menu (client, 1 Dec 2026): no Customize Quick Filters or Documentation for anyone but the Administrator /
// System Manager; when nothing else is left in it (the usual case), the "⋯" button itself goes.
(function () {
	const B = frappe.views && frappe.views.BaseList;
	if (!B || B.prototype.__bd_menu) return;
	B.prototype.__bd_menu = true;
	const keep = () => frappe.session.user === "Administrator" || frappe.user.has_role("System Manager");
	const HIDE = () => new Set([__("Customize Quick Filters", null, "Customize qucik filters of List View"),
		__("Customize Quick Filters"), __("Documentation")]);
	function tidy(list) {
		const page = list.page;
		if (!page || !page.menu || keep()) return;
		const hide = HIDE();
		let left = 0, small = 0;
		page.menu.children("li").each((_i, li) => {
			const $li = $(li);
			const text = ($li.find(".menu-item-label").text() || $li.children("a").text()).trim();
			if (hide.has(text)) return void $li.addClass("bd-hidden").hide();
			if ($li.hasClass("bd-hidden") || $li.hasClass("dropdown-divider") || $li.css("display") === "none") return;
			if ($li.hasClass("hidden-xl")) small++;
			else left++;
		});
		if (!page.menu_btn_group) return;
		if (left) page.menu_btn_group.removeClass("hide hidden-xl");
		else if (small) page.menu_btn_group.removeClass("hide").addClass("hidden-xl"); // mirrored buttons on phones
		else page.menu_btn_group.addClass("hide");
	}
	for (const m of ["set_menu_items", "refresh"]) {
		const orig = B.prototype[m];
		if (!orig) continue;
		B.prototype[m] = function () {
			const r = orig.apply(this, arguments);
			tidy(this);
			if (r && typeof r.then === "function") r.then(() => tidy(this));
			return r;
		};
	}
})();

// List view switcher > layouts submenu (client, 1 Dec 2026): no "Create Layout" / "Manage Layouts" for anyone but the
// Administrator / System Manager; the saved layouts themselves (Default, Global, Your Layouts) stay selectable.
// Frappe loads the layouts code (list_filter.bundle.js) only when a list first opens, so it is patched then.
(function () {
	const keep = () => frappe.session.user === "Administrator" || frappe.user.has_role("System Manager");
	function patch() {
		const F = frappe.views && frappe.views.ListFilter;
		if (!F || F.prototype.__bd_layouts) return;
		F.prototype.__bd_layouts = true;
		const orig = F.prototype.get_layout_menu_items;
		F.prototype.get_layout_menu_items = function () {
			const items = orig.apply(this, arguments);
			if (keep()) return items;
			const drop = new Set([__("Create Layout"), __("Manage Layouts")]);
			return (items || [])
				.map((it) => (it && Array.isArray(it.options) ? { ...it, options: it.options.filter((o) => !drop.has(o.label)) } : it))
				.filter((it) => !(it && Array.isArray(it.options) && !it.options.length) && !(it && drop.has(it.label)));
		};
		for (const m of ["open_layout_dialog", "open_manage_layouts_dialog"]) {  // the dialogs, however reached
			const o = F.prototype[m];
			if (o) F.prototype[m] = function () { return keep() ? o.apply(this, arguments) : undefined; };
		}
	}
	patch();
	const B = frappe.views && frappe.views.BaseList;
	if (!B || B.prototype.__bd_layouts) return;
	B.prototype.__bd_layouts = true;
	const setup = B.prototype.setup_list_filter_by;
	if (setup) {
		B.prototype.setup_list_filter_by = function () {
			const r = setup.apply(this, arguments);
			patch();
			if (r && typeof r.then === "function") r.then(patch, patch);
			return r;
		};
	}
})();

// List view switcher ("List View ⌄": List / Report / Dashboard / Kanban views, saved layouts and reports) - removed for
// anyone but the Administrator / System Manager (client, 1 Dec 2026): everyone works in the plain list.
(function () {
	const S = frappe.views && frappe.views.ListViewSelect;
	if (!S || S.prototype.__bd_hide) return;
	S.prototype.__bd_hide = true;
	const keep = () => frappe.session.user === "Administrator" || frappe.user.has_role("System Manager");
	const make = S.prototype.make_switcher;
	S.prototype.make_switcher = function () {
		const r = make.apply(this, arguments);
		if (!keep() && this.$wrapper) this.$wrapper.addClass("hide").hide();
		return r;
	};
})();

// "Series" on new documents (client, 2 Dec 2026): ERPNext's toggle_naming_series shows it on every refresh of a new
// document, overriding the field's "hidden" setting. Where the field is set hidden (e.g. Purchase Requisition, whose
// number is set on save) it now stays hidden.
(function () {
	function wrap() {
		const E = window.erpnext;
		if (!E || !E.toggle_naming_series || E.toggle_naming_series.__bd) return;
		const orig = E.toggle_naming_series;
		E.toggle_naming_series = function () {
			const frm = window.cur_frm;
			if (frm && frm.fields_dict && frm.fields_dict.naming_series) {
				const meta = (frm.meta && frm.meta.fields || []).find((d) => d.fieldname === "naming_series");
				const df = frappe.meta.get_docfield(frm.doctype, "naming_series", frm.doc && frm.doc.name);
				if ((meta && meta.hidden) || (df && df.hidden)) {
					frm.toggle_display("naming_series", false);
					return;
				}
			}
			return orig.apply(this, arguments);
		};
		E.toggle_naming_series.__bd = true;
	}
	wrap();
	$(document).on("startup app_ready", wrap);
})();

// Sidebar header logo (client, 2 Dec 2026): the Big Daddy emblem (the winged lion) instead of the ERPNext / Frappe
// mark, on every module's sidebar.
(function () {
	const H = frappe.ui && frappe.ui.SidebarHeader;
	if (!H || H.prototype.__bd_logo) return;
	H.prototype.__bd_logo = true;
	const SRC = "/assets/bigdaddy_hospitality/images/bd-emblem.png";
	const logo = () => `<img src="${SRC}" alt="${frappe.utils.escape_html(__("Big Daddy"))}" class="bd-sidebar-emblem" />`;
	H.prototype.get_header_logo = function () {
		return logo();
	};
	const apply = () => {
		const h = frappe.app && frappe.app.sidebar && frappe.app.sidebar.sidebar_header;
		if (h && h.$header_logo) h.$header_logo.html(logo());
	};
	$(document).on("startup page-change", () => setTimeout(apply, 0));
	if (!document.getElementById("bd-sidebar-emblem-style")) {
		const s = document.createElement("style");
		s.id = "bd-sidebar-emblem-style";
		// brand mark: the gold lion on a royal-purple tile, the module name beside it and "Big Daddy" under it
		s.textContent = `
			.shell-header:has(.bd-sidebar-emblem) { gap: 10px; height: 48px; padding: 0 8px; }
			.shell-header .header-logo:has(.bd-sidebar-emblem) {
				width: 34px; height: 34px; border-radius: 9px; overflow: hidden;
				background: linear-gradient(145deg, var(--bd-purple, #452f78) 0%, var(--bd-night, #110d1b) 100%);
				box-shadow: 0 1px 2px rgba(17, 13, 27, .25), inset 0 0 0 1px rgba(255, 207, 63, .18);
			}
			.shell-header .header-logo img.bd-sidebar-emblem {
				width: 24px !important; height: 24px !important; object-fit: contain;
				background: transparent !important; border-radius: 0 !important;
				filter: drop-shadow(0 1px 1px rgba(0, 0, 0, .35));
			}
			.shell-header:has(.bd-sidebar-emblem) .title-container {
				display: flex; flex-direction: column; justify-content: center; gap: 3px; min-width: 0;
			}
			.shell-header:has(.bd-sidebar-emblem) .header-title {
				font-size: 15px; line-height: 1.1; font-weight: 600; letter-spacing: .01em;
				color: var(--bd-purple, #452f78); margin: 0;
			}
			.shell-header:has(.bd-sidebar-emblem) .title-container::after {
				content: "Big Daddy"; font-size: 10.5px; line-height: 1; font-weight: 600; letter-spacing: .12em;
				text-transform: uppercase; color: var(--bd-gold-deep, #d3ad3c);
			}
			[data-theme="dark"] .shell-header:has(.bd-sidebar-emblem) .header-title { color: var(--ink-gray-8); }
			/* collapsed sidebar (48px strip): a smaller tile, centred, nothing beside it */
			.body-sidebar-container:not(.expanded) .shell-header:has(.bd-sidebar-emblem),
			body.sidebar-collapsed .shell-header:has(.bd-sidebar-emblem) {
				padding: 0; gap: 0; justify-content: center; overflow: visible;
			}
			.body-sidebar-container:not(.expanded) .shell-header .header-logo:has(.bd-sidebar-emblem),
			body.sidebar-collapsed .shell-header .header-logo:has(.bd-sidebar-emblem) {
				width: 32px; height: 32px; border-radius: 8px; margin: 0 auto;
			}
			.body-sidebar-container:not(.expanded) .shell-header .header-logo img.bd-sidebar-emblem,
			body.sidebar-collapsed .shell-header .header-logo img.bd-sidebar-emblem { width: 22px !important; height: 22px !important; }
			.body-sidebar-container:not(.expanded) .shell-header:has(.bd-sidebar-emblem) .title-container,
			.body-sidebar-container:not(.expanded) .shell-header:has(.bd-sidebar-emblem) .drop-icon,
			body.sidebar-collapsed .shell-header:has(.bd-sidebar-emblem) .title-container,
			body.sidebar-collapsed .shell-header:has(.bd-sidebar-emblem) .drop-icon { display: none !important; }
			/* purchase users (procurement only, body.bd-exec): no module-switcher arrow after the title */
			body.bd-exec .shell-header .drop-icon { display: none !important; }
			body.bd-exec .shell-header { cursor: default; }
		`;
		document.head.appendChild(s);
	}
})();

// Link fields (client, 2 Dec 2026): no "Open Link" arrow (it jumps to the linked record, e.g. the Company) for anyone
// but the Administrator / System Manager. Choosing a value in the field works as before.
(function () {
	const keep = () => frappe.session.user === "Administrator" || (frappe.user && frappe.user.has_role("System Manager"));
	function mark() {
		if (document.body) document.body.classList.toggle("bd-no-open-link", !keep());
	}
	if (!document.getElementById("bd-no-open-link-style")) {
		const s = document.createElement("style");
		s.id = "bd-no-open-link-style";
		s.textContent = `body.bd-no-open-link .frappe-control .link-btn, body.bd-no-open-link .link-btn .btn-open { display: none !important; }
			/* go-live tidy (2 Dec 2026): no jumping out of a document for anyone but the Administrator / System Manager */
			body.bd-no-open-link .frappe-control[data-fieldtype="Link"] .control-value a,
			body.bd-no-open-link .frappe-control[data-fieldtype="Dynamic Link"] .control-value a,
			body.bd-no-open-link .frappe-control .like-disabled-input a,
			body.bd-no-open-link .form-sidebar .modified-by a,
			body.bd-no-open-link .form-sidebar .created-by a {
				pointer-events: none !important; color: inherit !important; text-decoration: none !important; cursor: default;
			}
			body.bd-no-open-link .form-sidebar .form-shared,
			body.bd-no-open-link .form-sidebar .form-tags,
			body.bd-no-open-link .form-sidebar .liked-by,
			body.bd-no-open-link .form-sidebar .pageview-count { display: none !important; }
			/* the company drop-down arrow at the right edge: the Open Link arrow it made room for is gone */
			body.bd-no-open-link .bd-co-dd { right: 8px !important; }
			body.bd-no-open-link .awesomplete:has(.bd-co-dd) > input { padding-right: 38px !important; }`;
		document.head.appendChild(s);
	}
	$(document).on("startup app_ready", mark);
	if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mark);
	else mark();
})();

// User menu (2 Dec 2026): no "My Space" or "Manage Dock" for anyone but the Administrator / System Manager (a personal
// dock once brought every module back onto the Purchase Head's rail). Settings, Reload and Logout stay.
(function () {
	const S = frappe.ui && frappe.ui.Sidebar;
	if (!S || S.prototype.__bd_user_menu || !S.prototype.create_user_menu) return;
	S.prototype.__bd_user_menu = true;
	const keep = () => frappe.session.user === "Administrator" || (frappe.user && frappe.user.has_role("System Manager"));
	const DROP = ["my-space", "workspace-selector"];
	const orig = S.prototype.create_user_menu;
	S.prototype.create_user_menu = function () {
		if (keep()) return orig.apply(this, arguments);
		const D = frappe.ui.Dropdown;
		const Filtered = function (o) {
			if (o && Array.isArray(o.options)) {
				o.options = o.options.map((g) => (g && Array.isArray(g.options)
					? { ...g, options: g.options.filter((x) => !DROP.includes(x && x.name)) } : g));
			}
			return new D(o);
		};
		Filtered.prototype = D.prototype;
		frappe.ui.Dropdown = Filtered;
		try {
			return orig.apply(this, arguments);
		} finally {
			frappe.ui.Dropdown = D;
		}
	};
})();

// Collapsible form sections ("Currency and Price List ›" etc., 2 Dec 2026): the arrow at the far right of the card's
// header, not straight after the title. Everyone.
(function () {
	if (document.getElementById("bd-section-head-style")) return;
	const s = document.createElement("style");
	s.id = "bd-section-head-style";
	s.textContent = `
		.form-section .section-head.collapsible, .form-dashboard-section .section-head.collapsible {
			display: flex !important; align-items: center; justify-content: space-between; gap: 8px;
		}
		.form-section .section-head.collapsible .collapse-indicator,
		.form-dashboard-section .section-head.collapsible .collapse-indicator { margin-left: auto; flex: 0 0 auto; }
	`;
	document.head.appendChild(s);
})();

// Activity timeline (2 Dec 2026): no "+ New Email" button for anyone but the Administrator / System Manager. A document
// can still be e-mailed from the form's "⋯" menu (Email), e.g. a Purchase Order to its supplier.
(function () {
	const keep = () => frappe.session.user === "Administrator" || (frappe.user && frappe.user.has_role("System Manager"));
	function tidy(frm) {
		if (keep() || !frm || !frm.timeline || !frm.timeline.timeline_actions_wrapper) return;
		const w = frm.timeline.timeline_actions_wrapper;
		const label = __("New Email");
		w.find(".action-buttons .action-btn").each((_i, b) => {
			if ($(b).text().trim() === label) $(b).remove();
		});
		if (!w.find(".action-buttons .action-btn").length) w.find(".action-buttons").hide();
	}
	frappe.ui.form.on("*", {
		refresh(frm) {
			tidy(frm);
			setTimeout(() => tidy(frm), 300);
		},
		timeline_refresh: tidy,
	});
})();
