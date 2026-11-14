// Big Daddy home screen (the app launcher at /desk after login), enterprise layout.
//   top bar   : app switcher (Big Daddy / ERPNext / Framework), built from Frappe's own app tiles
//   header    : greeting, date and role, Management Dashboard + Create menu
//   KPI strip : today / this month with comparison to yesterday / last month
//   body      : 14-day sales trend and department modules | needs your attention, recent activity
// All data comes from bigdaddy_hospitality.api.home_summary, evaluated with the signed-in user's
// permissions; links and actions are filtered by what the user may read or create.
// Plain static file with its own styles, so it needs no asset build.
(function () {
	const STYLE_ID = "bd-home-style";

	const CSS = `
#page-desktop .desktop-navbar { background: #fff !important; border-bottom: 1px solid #e6e4ec; }
#page-desktop .desktop-container::before,
#page-desktop .icons-container::before { content: none !important; display: none !important; }
#page-desktop .desktop-container { padding: 24px 32px 48px !important; }
/* the app tiles move into the top bar */
#page-desktop .desktop-container .icons-container { display: none !important; }

.bd-home { width: 100%; color: #1f1a2e; }
/* lucide icons are outlines: stroke, not fill */
.bd-ico svg, .bd-btn svg, .bd-menu svg, .bd-appnav svg { fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }

.bd-hero { position: relative; display: flex; align-items: center; justify-content: space-between; gap: 24px;
	padding: 28px 36px; border-radius: 18px; color: #fff;
	background:
		radial-gradient(ellipse at 88% 0%, rgba(211,173,60,.30) 0%, rgba(211,173,60,0) 45%),
		radial-gradient(ellipse at 0% 100%, rgba(162,78,234,.35) 0%, rgba(162,78,234,0) 50%),
		linear-gradient(120deg, #1d1430 0%, #33235c 55%, #452f78 100%); }
.bd-hero-text { min-width: 0; }
.bd-hero-eyebrow { font-size: 12px; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; color: #e9cf7c; }
.bd-hero h1 { margin: 8px 0 4px; font-size: 28px; line-height: 1.2; font-weight: 700; letter-spacing: -.02em; color: #fff; }
.bd-hero p { margin: 0; font-size: 14px; color: rgba(255,255,255,.75); }
.bd-hero-emblem { width: 132px; height: 132px; flex: none;
	background: url(/assets/bigdaddy_hospitality/images/bd-emblem.png) center / contain no-repeat;
	filter: drop-shadow(0 8px 24px rgba(0,0,0,.35)); }
.bd-head-actions { margin-top: 20px; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; position: relative; }
.bd-appnav { display: flex; align-items: center; gap: 4px; height: 38px; padding: 3px; border-radius: 10px;
	background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.18); }
.bd-appnav-label { font-size: 11px; font-weight: 600; letter-spacing: .1em; text-transform: uppercase;
	color: #e9cf7c; padding: 0 8px 0 10px; }
.bd-appnav a { display: inline-flex; align-items: center; gap: 8px; height: 30px; padding: 0 12px; border-radius: 7px;
	color: #fff; font-size: 13px; font-weight: 500; text-decoration: none; white-space: nowrap;
	border: 1px solid transparent; transition: border-color .15s ease, background .15s ease; }
.bd-appnav a:hover, .bd-appnav a:focus-visible { border-color: #e9cf7c; background: rgba(255,255,255,.10);
	color: #fff; text-decoration: none; }
.bd-appnav img { width: 18px; height: 18px; object-fit: contain; border-radius: 4px; background: #fff; padding: 1px; }
.bd-btn { display: inline-flex; align-items: center; gap: 8px; height: 38px; padding: 0 14px; border-radius: 10px;
	border: 1px solid rgba(255,255,255,.28); background: rgba(255,255,255,.08); color: #fff; font-size: 13px;
	font-weight: 600; cursor: pointer; transition: border-color .15s ease, background .15s ease; }
.bd-btn:hover, .bd-btn:focus-visible { border-color: #e9cf7c; background: rgba(255,255,255,.14); }
.bd-btn.primary { background: #d3ad3c; border-color: #d3ad3c; color: #1d1430; }
.bd-btn.primary:hover, .bd-btn.primary:focus-visible { background: #e2bf52; border-color: #e2bf52; }
.bd-btn svg { width: 16px; height: 16px; }
@media (max-width: 1000px) { .bd-appnav a span { display: none; } }
@media (max-width: 700px) { .bd-hero { padding: 22px; } .bd-hero h1 { font-size: 22px; } .bd-hero-emblem { width: 72px; height: 72px; } }
.bd-menu { position: absolute; left: 0; top: 46px; z-index: 20; min-width: 240px; padding: 6px; background: #fff;
	border: 1px solid #e6e4ec; border-radius: 10px; box-shadow: 0 12px 32px rgba(17,13,27,.12); display: none; }
.bd-menu.open { display: block; }
.bd-menu button { display: flex; width: 100%; align-items: center; gap: 10px; padding: 9px 10px; border: 0; background: none;
	border-radius: 6px; color: #1f1a2e; font-size: 13px; text-align: left; cursor: pointer; }
.bd-menu button:hover, .bd-menu button:focus-visible { background: #f4f2f8; }
.bd-menu svg { width: 16px; height: 16px; color: #452f78; }

.bd-kpis { margin-top: 20px; display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; }
.bd-card { background: #fff; border: 1px solid #e6e4ec; border-radius: 12px; transition: border-color .15s ease; }
a.bd-card:hover, a.bd-card:focus-visible { border-color: #452f78; text-decoration: none; }
.bd-kpi { display: block; padding: 16px; color: inherit; text-decoration: none; min-width: 0; }
.bd-kpi-top { display: flex; align-items: center; gap: 10px; }
.bd-ico { display: inline-grid; place-items: center; flex: none; width: 32px; height: 32px; border-radius: 8px;
	background: #f1edf9; color: #452f78; }
.bd-ico svg { width: 17px; height: 17px; }
.bd-kpi-label { font-size: 12px; font-weight: 600; color: #6b6878; text-transform: uppercase; letter-spacing: .04em;
	white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bd-kpi-value { margin-top: 12px; font-size: 22px; font-weight: 700; letter-spacing: -.01em; white-space: nowrap;
	overflow: hidden; text-overflow: ellipsis; }
.bd-kpi-delta { margin-top: 6px; font-size: 12px; color: #8a8796; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bd-kpi-delta .up { color: #1e8449; font-weight: 600; }
.bd-kpi-delta .down { color: #c0392b; font-weight: 600; }
.bd-kpi.is-loading .bd-kpi-value { height: 22px; width: 70%; border-radius: 6px; background: #efedf4; }

.bd-body { margin-top: 16px; display: grid; grid-template-columns: minmax(0, 2fr) minmax(320px, 1fr); gap: 16px; align-items: stretch; }
/* both columns end level: the last card in each column takes up the remaining height */
.bd-right .bd-recent { flex: 1; }
.bd-left .bd-modules { flex: 1; grid-auto-rows: 1fr; }
/* dashboards (workspaces): the grey canvas always reaches the bottom of the screen */
#page-Workspaces .layout-main-section-wrapper, #page-Workspaces .layout-main-section { min-height: calc(100vh - 49px); }
.bd-col { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.bd-panel { padding: 18px 20px; min-width: 0; }
.bd-panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.bd-panel-title { font-size: 14px; font-weight: 600; color: #1f1a2e; }
.bd-panel-sub { font-size: 12px; color: #8a8796; }
.bd-panel-total { margin-top: 4px; font-size: 20px; font-weight: 700; color: #452f78; }
.bd-chart { margin: 4px -8px 0; min-height: 240px; overflow: hidden; }
.bd-modules { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.bd-module { padding: 16px 18px; }
.bd-module-head { display: flex; align-items: center; gap: 10px; font-size: 14px; font-weight: 600; }
.bd-module ul { list-style: none; margin: 12px 0 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
.bd-module a { display: flex; align-items: center; justify-content: space-between; padding: 6px 8px; margin: 0 -8px;
	border-radius: 6px; color: #3d3a4a; font-size: 13px; text-decoration: none; }
.bd-module a:hover, .bd-module a:focus-visible { background: #f4f2f8; color: #452f78; text-decoration: none; }
.bd-module a .tag { font-size: 10px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: #a19eae; }
.bd-rows { list-style: none; margin: 10px 0 0; padding: 0; }
.bd-rows li + li { border-top: 1px solid #f0eef4; }
.bd-rows a { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 0;
	color: #1f1a2e; font-size: 13px; text-decoration: none; }
.bd-rows a:hover .bd-row-main, .bd-rows a:focus-visible .bd-row-main { color: #452f78; }
.bd-row-main { min-width: 0; }
.bd-row-title { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bd-row-sub { margin-top: 2px; font-size: 12px; color: #8a8796; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bd-count { min-width: 28px; padding: 2px 8px; border-radius: 999px; background: #f1edf9; color: #452f78;
	font-size: 12px; font-weight: 700; text-align: center; }
.bd-badge { flex: none; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; white-space: nowrap; }
.bd-badge.green { background: #e8f5ec; color: #1e7a43; }
.bd-badge.orange { background: #fdf1e3; color: #b25e09; }
.bd-badge.red { background: #fdecea; color: #b42318; }
.bd-badge.grey { background: #f1f0f4; color: #5f5c6b; }
.bd-badge.blue { background: #e8f1fb; color: #1d5fa0; }
.bd-empty { padding: 28px 0 12px; text-align: center; color: #6b6878; font-size: 13px; }
.bd-empty b { display: block; color: #1e7a43; font-size: 14px; margin-bottom: 2px; }

/* clickable */
.bd-click { cursor: pointer; }
.bd-click:focus-visible { outline: 2px solid #452f78; outline-offset: 2px; }
.bd-table tr.bd-click:hover td { background: #faf9fc; }
.bd-chart-card.bd-click:hover, .bd-kpi.bd-click:hover, .bd-panel.bd-click:hover { border-color: #452f78; }
#page-Workspaces .widget.dashboard-widget-box[data-bd-drill] .chart-container { cursor: pointer; }
/* operations */
.bd-ops { margin-top: 16px; display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 16px; align-items: stretch; }
.bd-ops > .bd-card { min-width: 0; }
.bd-seg { display: inline-flex; padding: 2px; border: 1px solid #e6e4ec; border-radius: 8px; background: #f7f6fa; }
.bd-seg button { border: 0; background: none; padding: 4px 10px; border-radius: 6px; font-size: 12px; font-weight: 600;
	color: #6b6878; cursor: pointer; }
.bd-seg button.on { background: #fff; color: #452f78; box-shadow: 0 0 0 1px #e6e4ec; }
.bd-table { width: 100%; margin-top: 10px; border-collapse: collapse; font-size: 13px; }
.bd-table th { text-align: left; font-size: 11px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase;
	color: #8a8796; padding: 8px 10px; border-bottom: 1px solid #ecebf1; }
.bd-table td { padding: 10px; border-bottom: 1px solid #f3f2f6; color: #1f1a2e; }
.bd-table tr:last-child td { border-bottom: 0; }
.bd-table .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.bd-table .muted { color: #a19eae; }
.bd-bar { height: 6px; border-radius: 99px; background: #f1edf9; overflow: hidden; margin-top: 6px; }
.bd-bar i { display: block; height: 100%; background: #452f78; border-radius: 99px; }
.bd-notice { padding: 12px 0; border-bottom: 1px solid #f0eef4; }
.bd-notice:last-child { border-bottom: 0; }
.bd-notice a { color: #1f1a2e; font-weight: 600; font-size: 13px; text-decoration: none; }
.bd-notice a:hover { color: #452f78; }
.bd-notice p { margin: 4px 0 0; color: #6b6878; font-size: 12px; line-height: 1.5; }
.bd-notice small { display: block; margin-top: 4px; color: #a19eae; font-size: 11px; }
.bd-mini { font-size: 12px; font-weight: 600; color: #452f78; background: none; border: 0; cursor: pointer; padding: 0; }
.bd-mini:hover { text-decoration: underline; }
.bd-pill { display: inline-block; padding: 1px 8px; border-radius: 99px; font-size: 11px; font-weight: 600; }
.bd-pill.red { background: #fdecea; color: #b42318; }
.bd-pill.orange { background: #fdf1e3; color: #b25e09; }
@media (max-width: 1200px) { .bd-ops > * { grid-column: span 6 !important; } }
@media (max-width: 800px) { .bd-ops > * { grid-column: span 12 !important; } }
/* tabs */
.bd-tabs { margin-top: 16px; display: flex; flex-wrap: wrap; gap: 6px; padding: 6px; background: #fff;
	border: 1px solid #e6e4ec; border-radius: 12px; }
.bd-tab { appearance: none; border: 1px solid transparent; background: transparent; color: #4a4658; padding: 9px 16px;
	border-radius: 8px; font-size: 14px; font-weight: 500; cursor: pointer; white-space: nowrap;
	transition: border-color .15s ease, color .15s ease, background .15s ease; }
.bd-tab:hover, .bd-tab:focus-visible { border-color: #452f78; color: #1f1a2e; }
.bd-tab.active, .bd-tab.active:hover { background: #452f78; border-color: #452f78; color: #fff; font-weight: 600; }
.bd-tab-head { margin-top: 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.bd-tab-title { font-size: 16px; font-weight: 700; color: #1f1a2e; }
.bd-link { color: #452f78; font-size: 13px; font-weight: 600; text-decoration: none; }
.bd-link:hover { text-decoration: underline; }
.bd-tab-cards { margin-top: 12px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.bd-tab-cards .bd-kpi-value { margin-top: 8px; }
/* 12-column chart grid */
.bd-grid12 { margin-top: 16px; display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 16px; }
.bd-chart-card { padding: 18px 20px 8px; min-width: 0; }
.bd-chart-card .bd-chart { min-height: 250px; }
.bd-chart-empty { height: 250px; display: grid; place-items: center; color: #9a97a6; font-size: 13px; }
.bd-section-label { margin-top: 24px; font-size: 13px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #6b6878; }
.bd-skel { height: 300px; border-radius: 12px; background: linear-gradient(90deg, #f1eff5 0%, #f8f7fa 50%, #f1eff5 100%); }
@media (max-width: 1000px) { .bd-grid12 > * { grid-column: span 12 !important; } .bd-tab-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 1400px) { .bd-kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 1200px) { .bd-modules { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 1000px) { .bd-body { grid-template-columns: 1fr; } }
@media (max-width: 700px) {
	#page-desktop .desktop-container { padding: 16px !important; }
	.bd-kpis, .bd-modules { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
`;

	const esc = (s) => frappe.utils.escape_html(String(s ?? ""));
	const icon = (name) => `<svg aria-hidden="true"><use href="#icon-${name}"></use></svg>`;
	const money = (v, cur) => format_currency(v, cur || "INR", 0);
	const can_read = (dt) => frappe.model && frappe.model.can_read && frappe.model.can_read(dt);
	const can_create = (dt) => frappe.model && frappe.model.can_create && frappe.model.can_create(dt);
	const list_url = (dt, query) => "/desk/" + frappe.router.slug(dt) + (query ? "?" + query : "");
	const report_url = (r) => "/desk/query-report/" + encodeURIComponent(r);

	// department modules: [label, url, doctype that must be readable, tag]
	const MODULES = [
		{ key: "Sales & POS", title: __("Sales & POS"), icon: "store", links: [
			[__("Sales Invoices"), list_url("Sales Invoice"), "Sales Invoice"],
			[__("Point of Sale"), "/desk/point-of-sale", "POS Profile"],
			[__("Customers"), list_url("Customer"), "Customer"],
			[__("Outlet Sales & Collection"), report_url("BD Outlet Sales and Collection"), "Sales Invoice", "report"],
			[__("Night Audit"), report_url("BD Night Audit"), "Sales Invoice", "report"],
		] },
		{ key: "Front Office", title: __("Front Office"), icon: "ticket", links: [
			[__("Guest Passes"), list_url("Guest Pass"), "Guest Pass"],
			[__("Package Redemptions"), list_url("Package Redemption"), "Package Redemption"],
			[__("Package Plans"), list_url("Package Plan"), "Package Plan"],
			[__("Outlets"), list_url("Outlet"), "Outlet"],
		] },
		{ key: "Purchasing", title: __("Purchasing"), icon: "shopping-cart", links: [
			[__("Purchase Requisitions"), list_url("Material Request", "material_request_type=Purchase"), "Material Request"],
			[__("Purchase Orders"), list_url("Purchase Order"), "Purchase Order"],
			[__("Goods Receipts (GRN)"), list_url("Purchase Receipt"), "Purchase Receipt"],
			[__("Suppliers"), list_url("Supplier"), "Supplier"],
			[__("GRN Register"), report_url("BD GRN Register"), "Purchase Receipt", "report"],
		] },
		{ key: "Stores & Inventory", title: __("Stores & Inventory"), icon: "warehouse", links: [
			[__("Material Indents"), list_url("Material Request", "material_request_type=Material%20Transfer"), "Material Request"],
			[__("Issue Vouchers"), list_url("Stock Entry"), "Stock Entry"],
			[__("Items"), list_url("Item"), "Item"],
			[__("Stock Balance"), report_url("Stock Balance"), "Bin", "report"],
			[__("Indent Register"), report_url("BD Indent Register"), "Material Request", "report"],
		] },
		{ key: "Finance", title: __("Finance"), icon: "landmark", links: [
			[__("Payment Entries"), list_url("Payment Entry"), "Payment Entry"],
			[__("Journal Entries"), list_url("Journal Entry"), "Journal Entry"],
			[__("Accounts Receivable"), report_url("Accounts Receivable"), "Sales Invoice", "report"],
			[__("Accounts Payable"), report_url("Accounts Payable"), "Purchase Invoice", "report"],
			[__("General Ledger"), report_url("General Ledger"), "GL Entry", "report"],
		] },
		{ key: "Administration", title: __("Administration"), icon: "shield-check", links: [
			[__("Users"), list_url("User"), "User"],
			[__("Role Profiles"), list_url("Role Profile"), "Role Profile"],
			[__("Employees"), list_url("Employee"), "Employee"],
			[__("System Settings"), "/desk/system-settings", "System Settings"],
		] },
	];

	function create_actions() {
		const list = [];
		const add = (key, dt, ic, label, go) => { if (can_create(dt)) list.push([ic, label, go, key]); };
		add("guest_pass", "Guest Pass", "ticket", __("Guest Pass"), () => frappe.new_doc("Guest Pass"));
		add("sales_invoice", "Sales Invoice", "receipt-text", __("Sales Invoice"), () => frappe.new_doc("Sales Invoice"));
		add("purchase_requisition", "Material Request", "clipboard-list", __("Purchase Requisition"),
			() => frappe.new_doc("Material Request", { material_request_type: "Purchase" }));
		add("material_indent", "Material Request", "clipboard-check", __("Material Indent"),
			() => frappe.new_doc("Material Request", { material_request_type: "Material Transfer" }));
		add("issue_voucher", "Stock Entry", "package", __("Issue Voucher"),
			() => frappe.new_doc("Stock Entry", { stock_entry_type: "Material Transfer" }));
		add("goods_receipt", "Purchase Receipt", "truck", __("Goods Receipt"), () => frappe.new_doc("Purchase Receipt"));
		add("payment_entry", "Payment Entry", "wallet", __("Payment Entry"), () => frappe.new_doc("Payment Entry"));
		add("customer", "Customer", "users", __("Customer"), () => frappe.new_doc("Customer"));
		return list;
	}

	// ---------- layout: re-flow cards into full rows so removed items never leave gaps ----------
	// weight: 3 = full row, 2 = two thirds, 1.5 = half, 1 = a third
	function balance(grid) {
		if (!grid) return;
		const items = [...grid.children].filter((el) => !el.hidden);
		let row = [], used = 0;
		const rows = [];
		for (const el of items) {
			const w = +el.dataset.w || 1;
			if (row.length && used + w > 3.001) { rows.push(row); row = []; used = 0; }
			row.push(el); used += w;
		}
		if (row.length) rows.push(row);
		for (const r of rows) {
			const total = r.reduce((a, el) => a + (+el.dataset.w || 1), 0);
			let left = 12;
			r.forEach((el, i) => {
				const span = i === r.length - 1 ? left : Math.max(3, Math.round((12 * (+el.dataset.w || 1)) / total));
				left -= span;
				el.style.gridColumn = `span ${span}`;
			});
		}
	}
	const col_weight = (col) => (col >= 12 ? 3 : col >= 8 ? 2 : col >= 6 ? 1.5 : 1);

	function greeting() {
		const h = new Date().getHours();
		return h < 12 ? __("Good morning") : h < 17 ? __("Good afternoon") : __("Good evening");
	}

	function status_colour(s) {
		s = (s || "").toLowerCase();
		if (/cancel|expired|overdue|unpaid|reject/.test(s)) return "red";
		if (/draft/.test(s)) return "grey";
		if (/paid|completed|received|submitted|checked in|issued|approved|transferred|delivered/.test(s) && !/partly|partial/.test(s)) return "green";
		if (/to bill|to receive|pending|partial|partly|open|ordered/.test(s)) return "orange";
		return "blue";
	}

	function build_appnav(container) {
		const slot = container.querySelector(".bd-home .bd-head-actions");
		if (!slot || slot.querySelector(".bd-appnav")) return;
		const tiles = [...container.querySelectorAll(".icons-container .desktop-icon")];
		const apps = tiles.map((t) => {
			const link = t.querySelector(".icon-title");
			return { label: link ? link.textContent.trim() : "", href: link && link.getAttribute("href"),
				img: (t.querySelector("img.app-icon") || {}).src };
		}).filter((a) => a.href);
		if (!apps.length) return;
		apps.sort((a, b) => (b.href === "/desk/guest-pass") - (a.href === "/desk/guest-pass"));
		const nav = document.createElement("nav");
		nav.className = "bd-appnav";
		nav.setAttribute("aria-label", __("Apps"));
		nav.innerHTML = `<span class="bd-appnav-label">${esc(__("Apps"))}</span>` + apps.map((a) =>
			`<a href="${esc(a.href)}" title="${esc(a.label)}">${a.img ? `<img src="${esc(a.img)}" alt="">` : ""}<span>${esc(a.label)}</span></a>`).join("");
		slot.prepend(nav);
	}

	function render(container) {
		const name = (frappe.session.user_fullname || "").trim() || __("there");
		const today = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
		const has_dashboard = frappe.workspaces && frappe.workspaces["management-dashboard"];
		const actions = create_actions();

		const modules = MODULES.map((m) => ({ ...m, links: m.links.filter((l) => can_read(l[2])) }))
			.filter((m) => m.links.length);

		const home = document.createElement("section");
		home.className = "bd-home";
		home.innerHTML = `
			<div class="bd-hero">
				<div class="bd-hero-text">
					<div class="bd-hero-eyebrow">${esc(today)}</div>
					<h1>${esc(greeting())}, ${esc(name)}</h1>
					<p>${esc(__("Here is what is happening at Big Daddy Casino, Goa today."))}</p>
					<div class="bd-head-actions">
						${actions.length ? `<span class="bd-create-wrap" style="position:relative"><button type="button" class="bd-btn bd-create" aria-haspopup="true" aria-expanded="false">${icon("plus")}${esc(__("Create"))}</button>
							<div class="bd-menu" role="menu"></div></span>` : ""}
					</div>
				</div>
				<div class="bd-hero-emblem" role="img" aria-label="Big Daddy"></div>
			</div>
			<div class="bd-tabs" role="tablist" hidden></div>
			<div class="bd-tabpanel" data-panel="overview">
			<div class="bd-kpis">${'<div class="bd-card bd-kpi is-loading"><div class="bd-kpi-top"><span class="bd-ico"></span></div><div class="bd-kpi-value"></div></div>'.repeat(6)}</div>
			<div class="bd-body">
				<div class="bd-col bd-left">
					<div class="bd-card bd-panel bd-trend" hidden></div>
					${modules.length ? `<div class="bd-modules">${modules.map((m) => `
						<div class="bd-card bd-module" data-module="${esc(m.key)}">
							<div class="bd-module-head"><span class="bd-ico">${icon(m.icon)}</span>${esc(m.title)}</div>
							<ul>${m.links.map((l) => `<li data-link="${esc(l[4] || l[0])}"><a href="${esc(l[1])}"><span>${esc(l[0])}</span>${l[3] ? `<span class="tag">${esc(__("Report"))}</span>` : ""}</a></li>`).join("")}</ul>
						</div>`).join("")}</div>` : ""}
				</div>
				<div class="bd-col bd-right">
					<div class="bd-card bd-panel bd-attention"><div class="bd-panel-title">${esc(__("Needs your attention"))}</div></div>
					<div class="bd-card bd-panel bd-recent"><div class="bd-panel-title">${esc(__("Recent activity"))}</div></div>
				</div>
			</div>
			<div class="bd-section-label">${esc(__("Operations"))}</div>
			<div class="bd-ops">
				<div class="bd-card bd-panel bd-op-outlets" data-w="2"></div>
				<div class="bd-card bd-panel bd-op-notices" data-w="1"></div>
				<div class="bd-card bd-panel bd-op-items" data-w="1"></div>
				<div class="bd-card bd-panel bd-op-stock" data-w="1"></div>
				<div class="bd-card bd-panel bd-op-shifts" data-w="1"></div>
			</div>
			<div class="bd-section-label">${esc(__("Insights"))}</div>
			<div class="bd-grid12 bd-overview-charts"><div class="bd-skel" style="grid-column: span 12"></div></div>
			</div>
			<div class="bd-tabpanel" data-panel="dept" hidden></div>`;
		container.insertBefore(home, container.querySelector(".icons-container"));
		build_appnav(container);

		const create = home.querySelector(".bd-create");
		if (create) {
			const menu = home.querySelector(".bd-menu");
			for (const [ic, label, go, key] of actions) {
				const b = document.createElement("button");
				b.type = "button";
				b.dataset.key = key;
				b.setAttribute("role", "menuitem");
				b.innerHTML = `${icon(ic)}${esc(label)}`;
				b.addEventListener("click", () => { menu.classList.remove("open"); go(); });
				menu.appendChild(b);
			}
			create.addEventListener("click", (e) => {
				e.stopPropagation();
				const open = menu.classList.toggle("open");
				create.setAttribute("aria-expanded", open);
			});
			document.addEventListener("click", () => { menu.classList.remove("open"); create.setAttribute("aria-expanded", "false"); });
		}

		frappe.call({ method: "bigdaddy_hospitality.api.home_summary", type: "GET" }).then((r) => {
			const d = (r && r.message) || {};
			apply_profile(home, d);
			render_kpis(home, d.kpis || []);
			render_trend(home, d.trend);
			if (d.show_attention === false) home.querySelector(".bd-attention").remove();
			else render_attention(home, d.attention || []);
			if (d.show_recent === false) home.querySelector(".bd-recent").remove();
			else render_recent(home, d.recent || []);
			fit_body(home);
		}).catch(() => { home.querySelector(".bd-kpis").innerHTML = ""; });

		load_operations(home, "today");
		load_charts(home.querySelector(".bd-overview-charts"), "overview");
		frappe.call({ method: "bigdaddy_hospitality.api.home_tabs", type: "GET" }).then((r) => {
			render_tabs(home, (r && r.message) || []);
		});
	}

	// ---------- click-through ("drill") ----------
	function open_list(doctype, route_options) {
		frappe.route_options = route_options || {};
		frappe.set_route("List", doctype);
	}
	function drill(method, args) {
		frappe.call({ method: "bigdaddy_hospitality.api." + method, args, type: "GET" })
			.then((r) => r && r.message && open_list(r.message.doctype, r.message.route_options));
	}
	const drill_card = (name) => drill("card_drill", { card_name: name });
	const drill_chart = (name, index) => drill("chart_drill", index === undefined || index === null
		? { chart_name: name } : { chart_name: name, index });

	// which data point (bar, line point, pie or donut slice) a click landed on, or null
	function point_index(target) {
		const p = target.closest("[data-point-index]");
		if (p) return +p.getAttribute("data-point-index");
		const slice = target.closest(".pie-path, .donut-path");
		if (slice && slice.parentElement) {
			const same = [...slice.parentElement.children].filter((c) => c.tagName === slice.tagName);
			return same.indexOf(slice);
		}
		return null;
	}
	function wire_chart_card(card, chart_name) {
		card.classList.add("bd-click");
		card.setAttribute("title", __("Click a bar or slice to see its records, or anywhere else to open the list"));
		card.addEventListener("click", (e) => {
			if (e.target.closest("button, a, select, input, .dropdown, .widget-control, .chart-legend, .legend-dataset")) return;
			drill_chart(chart_name, point_index(e.target));
		});
	}

	function panel_head(title, extra) {
		return `<div class="bd-panel-head"><div class="bd-panel-title">${esc(title)}</div>${extra || ""}</div>`;
	}
	const empty = (msg) => `<div class="bd-empty">${esc(msg)}</div>`;

	function load_operations(home, period) {
		frappe.call({ method: "bigdaddy_hospitality.api.home_operations", args: { period }, type: "GET" }).then((r) => {
			const d = (r && r.message) || {};
			const cur = frappe.boot.sysdefaults.currency || "INR";
			const panels = {
				outlets: home.querySelector(".bd-op-outlets"), notices: home.querySelector(".bd-op-notices"),
				items: home.querySelector(".bd-op-items"), stock: home.querySelector(".bd-op-stock"),
				shifts: home.querySelector(".bd-op-shifts"),
			};

			// outlet performance
			if (d.outlets === null) panels.outlets.remove();
			else {
				const max = Math.max(1, ...d.outlets.map((o) => o.sales));
				const seg = `<div class="bd-seg" role="group" aria-label="${esc(__("Period"))}">
					<button type="button" data-p="today" class="${d.period === "today" ? "on" : ""}">${esc(__("Today"))}</button>
					<button type="button" data-p="month" class="${d.period === "month" ? "on" : ""}">${esc(__("This month"))}</button></div>`;
				panels.outlets.innerHTML = panel_head(__("Outlet performance"), seg) + (d.outlets.length ? `
					<table class="bd-table"><thead><tr><th>${esc(__("Outlet"))}</th><th class="num">${esc(__("Bills"))}</th>
						<th class="num">${esc(__("Sales"))}</th><th class="num">${esc(__("Avg bill"))}</th></tr></thead><tbody>
					${d.outlets.map((o) => `<tr class="bd-click" data-outlet="${esc(o.outlet)}"><td>${esc(o.outlet)}<div class="bd-bar"><i style="width:${(o.sales / max) * 100}%"></i></div></td>
						<td class="num ${o.bills ? "" : "muted"}">${esc(format_number(o.bills, null, 0))}</td>
						<td class="num ${o.sales ? "" : "muted"}">${esc(money(o.sales, cur))}</td>
						<td class="num ${o.avg ? "" : "muted"}">${esc(money(o.avg, cur))}</td></tr>`).join("")}
					</tbody></table>` : empty(__("No outlets set up yet.")));
				panels.outlets.querySelectorAll("tr[data-outlet]").forEach((tr) => tr.addEventListener("click", () =>
					open_list("Sales Invoice", { docstatus: 1, bd_outlet: tr.dataset.outlet,
						posting_date: [["Timespan", d.period === "today" ? "today" : "this month"]] })));
				panels.outlets.querySelectorAll(".bd-seg button").forEach((b) =>
					b.addEventListener("click", () => load_operations(home, b.dataset.p)));
			}
			if (period !== "today" && d.period) return; // the toggle only refreshes the outlet table

			// notice board
			if (d.notices === null) panels.notices.remove();
			else {
				const post = d.can_post_notice ? `<button type="button" class="bd-mini bd-post">+ ${esc(__("Post notice"))}</button>` : "";
				panels.notices.innerHTML = panel_head(__("Notice board"), post) + (d.notices.length
					? d.notices.map((n) => `<div class="bd-notice"><a href="/desk/note/${encodeURIComponent(n.name)}">${esc(n.title)}</a>
						${n.text ? `<p>${esc(n.text)}</p>` : ""}<small>${esc(n.by)} &middot; ${esc(frappe.datetime.prettyDate(n.modified))}</small></div>`).join("")
					: empty(__("No notices yet. Post one for all staff to see.")));
				const pb = panels.notices.querySelector(".bd-post");
				if (pb) pb.addEventListener("click", () => frappe.new_doc("Note", { public: 1, notify_on_login: 1 }));
			}

			// top items
			if (d.top_items === null) panels.items.remove();
			else {
				panels.items.innerHTML = panel_head(__("Top selling items"), `<span class="bd-panel-sub">${esc(__("This month"))}</span>`) + (d.top_items.length
					? `<table class="bd-table"><tbody>${d.top_items.map((i) => `<tr class="bd-click" data-href="/desk/item/${encodeURIComponent(i.code)}"><td>${esc(i.item)}</td>
						<td class="num muted">${esc(format_number(i.qty, null, 0))} ${esc(__("qty"))}</td>
						<td class="num">${esc(money(i.amount, cur))}</td></tr>`).join("")}</tbody></table>`
					: empty(__("No sales this month yet.")));
			}

			// low stock
			if (d.low_stock === null) panels.stock.remove();
			else {
				panels.stock.innerHTML = panel_head(__("Low stock alerts"), `<a class="bd-mini" href="/desk/query-report/Stock%20Balance">${esc(__("Stock balance"))}</a>`) + (d.low_stock.length
					? `<table class="bd-table"><tbody>${d.low_stock.map((l) => `<tr class="bd-click" data-item="${esc(l.code)}" data-wh="${esc(l.warehouse)}"><td>${esc(l.item)}<div class="bd-panel-sub">${esc(l.warehouse)}</div></td>
						<td class="num">${l.qty <= 0 ? `<span class="bd-pill red">${esc(__("Out of stock"))}</span>`
							: `<span class="bd-pill orange">${esc(format_number(l.qty, null, 0))} / ${esc(format_number(l.level, null, 0))}</span>`}</td></tr>`).join("")}</tbody></table>`
					: `<div class="bd-empty"><b>${esc(__("Stock is healthy"))}</b>${esc(__("Nothing at or below reorder level."))}</div>`);
			}

			home.querySelectorAll(".bd-op-items tr[data-href]").forEach((tr) =>
				tr.addEventListener("click", () => frappe.set_route(tr.dataset.href.replace(/^\/desk\//, ""))));
			home.querySelectorAll(".bd-op-stock tr[data-item]").forEach((tr) =>
				tr.addEventListener("click", () => frappe.set_route("query-report", "Stock Balance",
					{ item_code: tr.dataset.item, warehouse: tr.dataset.wh })));

			// staff on shift
			if (d.shifts === null) panels.shifts.remove();
			else {
				panels.shifts.innerHTML = panel_head(__("Staff on shift"), `<span class="bd-panel-sub">${esc(__("Open POS shifts"))}</span>`) + (d.shifts.length
					? `<ul class="bd-rows">${d.shifts.map((s) => `<li><a href="/desk/pos-opening-entry/${encodeURIComponent(s.name)}">
						<span class="bd-row-main"><div class="bd-row-title">${esc(s.user)}</div><div class="bd-row-sub">${esc(s.counter)}</div></span>
						<span class="bd-panel-sub">${esc(__("since"))} ${esc(frappe.datetime.prettyDate(s.since))}</span></a></li>`).join("")}</ul>`
					: empty(__("No POS shift is open right now.")));
			}

			// keep the row tidy: if a panel was removed, let the remaining ones share the width
			const ops = home.querySelector(".bd-ops");
			if (ops && !ops.children.length) { ops.previousElementSibling.remove(); ops.remove(); }
			else balance(ops);
		});
	}

	const TAB_KEY = "bd-home-tab";
	const DASH = { sales: "sales-dashboard", finance: "finance-dashboard", purchasing: "purchase-dashboard",
		stores: "stores-dashboard", front: "front-office-dashboard" };
	const BRAND = ["#452f78", "#d3ad3c", "#a24eea", "#2e86c1", "#1e8449", "#e67e22", "#c0392b", "#7f8c8d"];
	const remember = (k) => { try { localStorage.setItem(TAB_KEY, k); } catch (e) { /* storage unavailable */ } };
	const recall = () => { try { return localStorage.getItem(TAB_KEY); } catch (e) { return null; } };

	function render_tabs(home, tabs) {
		const bar = home.querySelector(".bd-tabs");
		if (tabs.length < 2) return;
		bar.hidden = false;
		bar.innerHTML = tabs.map((t) => `<button type="button" role="tab" class="bd-tab" data-tab="${esc(t.key)}">${esc(__(t.label))}</button>`).join("");
		bar.addEventListener("click", (e) => {
			const b = e.target.closest(".bd-tab");
			if (b) select_tab(home, b.dataset.tab, tabs);
		});
		const saved = recall();
		select_tab(home, tabs.some((t) => t.key === saved) ? saved : "overview", tabs);
	}

	function select_tab(home, key, tabs) {
		remember(key);
		home.querySelectorAll(".bd-tab").forEach((b) => {
			const on = b.dataset.tab === key;
			b.classList.toggle("active", on);
			b.setAttribute("aria-selected", on);
		});
		const overview = home.querySelector('[data-panel="overview"]');
		const dept = home.querySelector('[data-panel="dept"]');
		overview.hidden = key !== "overview";
		dept.hidden = key === "overview";
		if (key === "overview") return;
		const tab = tabs.find((t) => t.key === key) || {};
		const dash = DASH[key] && frappe.workspaces && frappe.workspaces[DASH[key]] ? DASH[key] : null;
		dept.innerHTML = `<div class="bd-tab-head"><div class="bd-tab-title">${esc(__(tab.label || ""))}</div>
				${dash ? `<a class="bd-link" href="/desk/${esc(dash)}">${esc(__("Open full dashboard"))} &rarr;</a>` : ""}</div>
			<div class="bd-tab-cards">${'<div class="bd-card bd-kpi is-loading"><div class="bd-kpi-value"></div></div>'.repeat(4)}</div>
			<div class="bd-grid12"><div class="bd-skel" style="grid-column: span 12"></div></div>`;
		load_charts(dept.querySelector(".bd-grid12"), key, dept.querySelector(".bd-tab-cards"));
	}

	function load_charts(grid, key, cards_el) {
		frappe.call({ method: "bigdaddy_hospitality.api.home_tab", args: { tab: key }, type: "GET" }).then((r) => {
			const d = (r && r.message) || {};
			if (cards_el) {
				cards_el.innerHTML = (d.cards || []).map((c) => `<div class="bd-card bd-kpi bd-click" role="link" tabindex="0" data-card="${esc(c.name)}">
					<div class="bd-kpi-label">${esc(__(c.label))}</div>
					<div class="bd-kpi-value" style="color:${esc(c.color || "#1f1a2e")}">${esc(c.currency ? money(c.value, c.currency) : format_number(c.value, null, 0))}</div></div>`).join("");
				if (!(d.cards || []).length) cards_el.remove();
				else cards_el.style.gridTemplateColumns = `repeat(${Math.min(4, d.cards.length)}, minmax(0, 1fr))`;
				cards_el.querySelectorAll("[data-card]").forEach((el) => {
					const go = () => drill_card(el.dataset.card);
					el.addEventListener("click", go);
					el.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
				});
			}
			const charts = d.charts || [];
			if (!charts.length) {
				if (grid.classList.contains("bd-overview-charts")) {
					const label = grid.previousElementSibling;
					if (label && label.classList.contains("bd-section-label")) label.remove();
					grid.remove();
				} else {
					grid.innerHTML = `<div class="bd-card bd-panel bd-empty" style="grid-column: span 12">${esc(__("No charts available for your role."))}</div>`;
				}
				return;
			}
			grid.innerHTML = charts.map((c, i) => `<div class="bd-card bd-chart-card" data-w="${col_weight(c.col || 6)}">
				<div class="bd-panel-title">${esc(__(c.title))}</div><div class="bd-chart" data-i="${i}"></div></div>`).join("");
			balance(grid);
			charts.forEach((c, i) => {
				const el = grid.querySelector(`.bd-chart[data-i="${i}"]`);
				draw_chart(el, c);
				if (c.name) wire_chart_card(el.closest(".bd-chart-card"), c.name);
			});
		}).catch(() => {
			grid.innerHTML = `<div class="bd-card bd-panel bd-empty" style="grid-column: span 12">${esc(__("Could not load charts."))}</div>`;
		});
	}

	function axis_label(label, c) {
		const str = String(label);
		let m = /^(\d{4})-(\d{2})-(\d{2})/.exec(str), d;
		if (m) d = new Date(+m[1], +m[2] - 1, +m[3]);
		else if ((m = /^(\d{2})-(\d{2})-(\d{4})$/.exec(str))) d = new Date(+m[3], +m[2] - 1, +m[1]);
		else return label;
		return c.time_interval === "Monthly" || c.time_interval === "Quarterly" || c.time_interval === "Yearly"
			? d.toLocaleDateString(undefined, { month: "short", year: "2-digit" })
			: d.toLocaleDateString(undefined, { day: "2-digit", month: "short" });
	}

	function draw_chart(el, c) {
		const data = c.data || {};
		const labels = (data.labels || []).map((l) => axis_label(l === null ? __("Not set") : l, c));
		const datasets = (data.datasets || []).map((ds) => ({ name: ds.name, values: ds.values || [] }));
		const has_data = labels.length && datasets.some((ds) => ds.values.some((v) => +v));
		if (!has_data || !frappe.Chart) {
			el.innerHTML = `<div class="bd-chart-empty">${esc(__("No data yet"))}</div>`;
			return;
		}
		const type = { Line: "line", Bar: "bar", Pie: "pie", Donut: "donut", Percentage: "percentage" }[c.type] || "bar";
		const round = ["pie", "donut", "percentage"].includes(type);
		new frappe.Chart(el, {
			type, height: 250, data: { labels, datasets },
			colors: round ? (c.colors || BRAND) : [c.color || "#452f78"],
			axisOptions: { xIsSeries: !!c.timeseries, shortenYAxisNumbers: 1 },
			lineOptions: { regionFill: 1, hideDots: labels.length > 20 ? 1 : 0 },
			barOptions: { spaceRatio: 0.5 },
			truncateLegends: true,
			tooltipOptions: { formatTooltipY: (v) => (c.currency ? money(v, c.currency) : format_number(v, null, 0)) },
		});
	}

	function delta_html(k) {
		if (k.previous === null || k.previous === undefined) return `<div class="bd-kpi-delta">${esc(__("Open balance"))}</div>`;
		const fmt = (v) => (k.currency ? money(v, k.currency) : format_number(v, null, 0));
		let text;
		if (k.previous > 0) {
			const pct = ((k.value - k.previous) / k.previous) * 100;
			const cls = pct > 0 ? "up" : pct < 0 ? "down" : "";
			text = `<span class="${cls}">${pct > 0 ? "&#9650;" : pct < 0 ? "&#9660;" : ""} ${esc(Math.abs(pct).toFixed(0))}%</span> ${esc(__(k.compare))}`;
		} else if (k.value > 0) {
			text = `<span class="up">&#9650; ${esc(fmt(k.value))}</span> ${esc(__(k.compare))}`;
		} else {
			text = `${esc(__("No change"))} ${esc(__(k.compare))}`;
		}
		return `<div class="bd-kpi-delta">${text}</div>`;
	}

	function apply_profile(home, d) {
		if (d.profile_title) {
			const eb = home.querySelector(".bd-hero-eyebrow");
			eb.textContent = `${eb.textContent} \u00b7 ${__(d.profile_title)}`;
		}
		if (Array.isArray(d.links)) {
			home.querySelectorAll(".bd-module li[data-link]").forEach((li) => { if (!d.links.includes(li.dataset.link)) li.remove(); });
			home.querySelectorAll(".bd-module").forEach((m) => { if (!m.querySelector("li")) m.remove(); });
		}
		if (Array.isArray(d.modules)) {
			home.querySelectorAll(".bd-module").forEach((m) => { if (!d.modules.includes(m.dataset.module)) m.remove(); });
			const grid = home.querySelector(".bd-modules");
			if (grid) {
				const n = grid.children.length;
				if (!n) grid.remove();
				else grid.style.gridTemplateColumns = `repeat(${Math.min(3, n)}, minmax(0, 1fr))`;
			}
		}
		if (Array.isArray(d.create)) {
			home.querySelectorAll(".bd-menu [data-key]").forEach((b) => { if (!d.create.includes(b.dataset.key)) b.remove(); });
			const menu = home.querySelector(".bd-menu");
			if (menu && !menu.children.length) home.querySelector(".bd-create-wrap").remove();
		}
	}

	// two columns only when both have content; otherwise the remaining column takes the full width
	function fit_body(home) {
		const body = home.querySelector(".bd-body");
		const left = home.querySelector(".bd-left"), right = home.querySelector(".bd-right");
		const has = (col) => [...col.children].some((c) => !c.hidden);
		if (!has(right)) { right.remove(); body.style.gridTemplateColumns = "1fr"; }
		if (!has(left)) { left.remove(); body.style.gridTemplateColumns = "1fr"; }
		if (!body.children.length) body.remove();
	}

	function render_kpis(home, kpis) {
		const grid = home.querySelector(".bd-kpis");
		if (!kpis.length) { grid.remove(); return; }
		grid.style.gridTemplateColumns = `repeat(${Math.min(6, kpis.length)}, minmax(0, 1fr))`;
		grid.innerHTML = kpis.map((k) => `
			<a class="bd-card bd-kpi" href="${esc(k.route)}">
				<div class="bd-kpi-top"><span class="bd-ico">${icon(k.icon)}</span><span class="bd-kpi-label">${esc(__(k.label))}</span></div>
				<div class="bd-kpi-value">${esc(k.currency ? money(k.value, k.currency) : format_number(k.value, null, 0))}</div>
				${delta_html(k)}
			</a>`).join("");
	}

	function render_trend(home, trend) {
		const panel = home.querySelector(".bd-trend");
		if (!trend) return;
		const total = trend.values.reduce((a, b) => a + (b || 0), 0);
		panel.hidden = false;
		panel.innerHTML = `
			<div class="bd-panel-head"><div><div class="bd-panel-title">${esc(__(trend.title || "Sales trend"))}</div>
				<div class="bd-panel-sub">${esc(__(trend.sub || ""))}</div></div>
				<div class="bd-panel-total">${esc(trend.currency ? money(total, trend.currency) : format_number(total, null, 0))}</div></div>
			<div class="bd-chart"></div>`;
		if (frappe.Chart) {
			panel.classList.add("bd-click");
			panel.addEventListener("click", (e) => {
				const i = point_index(e.target);
				const field = trend.date_field || "posting_date";
				const opts = {};
				if (trend.doctype !== "Activity Log") opts.docstatus = 1;
				for (const [k, v] of Object.entries(trend.scope || {})) opts[k] = Array.isArray(v) ? [v] : v;
				const day = i !== null && trend.dates && trend.dates[i];
				opts[field] = day ? [["between", [day, day]]]
					: [["between", [trend.dates[0], trend.dates[trend.dates.length - 1]]]];
				open_list(trend.doctype || "Sales Invoice", opts);
			});
			new frappe.Chart(panel.querySelector(".bd-chart"), {
				type: "bar", height: 240, colors: ["#452f78"],
				data: { labels: trend.labels, datasets: [{ name: __("Sales"), values: trend.values }] },
				barOptions: { spaceRatio: 0.5 },
				axisOptions: { xIsSeries: true, shortenYAxisNumbers: 1 },
				tooltipOptions: { formatTooltipY: (v) => (trend.currency ? money(v, trend.currency) : format_number(v, null, 0)) },
			});
		}
	}

	function render_attention(home, items) {
		const panel = home.querySelector(".bd-attention");
		panel.insertAdjacentHTML("beforeend", items.length
			? `<ul class="bd-rows">${items.map((a) => `<li><a href="${esc(a.route)}"><span class="bd-row-main"><span class="bd-row-title">${esc(__(a.label))}</span></span><span class="bd-count">${esc(a.count)}</span></a></li>`).join("")}</ul>`
			: `<div class="bd-empty"><b>${esc(__("All caught up"))}</b>${esc(__("Nothing is waiting for you right now."))}</div>`);
	}

	function render_recent(home, rows) {
		const panel = home.querySelector(".bd-recent");
		if (!rows.length) {
			panel.insertAdjacentHTML("beforeend", `<div class="bd-empty">${esc(__("No recent documents yet."))}</div>`);
			return;
		}
		panel.insertAdjacentHTML("beforeend", `<ul class="bd-rows">${rows.map((r) => `
			<li><a href="${esc(list_url(r.doctype) + "/" + encodeURIComponent(r.name))}">
				<span class="bd-row-main">
					<div class="bd-row-title">${esc(r.name)}</div>
					<div class="bd-row-sub">${esc(__(r.doctype))}${r.title ? " &middot; " + esc(r.title) : ""} &middot; ${esc(frappe.datetime.prettyDate(r.modified))}</div>
				</span>
				<span class="bd-badge ${status_colour(r.status)}">${esc(__(r.status || ""))}</span>
			</a></li>`).join("")}</ul>`);
	}

	const BD_DASHBOARDS = ["Management Dashboard", "Sales Dashboard", "Finance Dashboard", "Purchase Dashboard",
		"Stores Dashboard", "Front Office Dashboard"];
	function enhance_dashboards() {
		let route = [];
		try { route = (frappe.router && frappe.get_route()) || []; } catch (e) { return; } // router not ready yet
		if (route[0] !== "Workspaces" || !BD_DASHBOARDS.includes(route[1])) return;
		document.querySelectorAll("#page-Workspaces .widget.dashboard-widget-box:not([data-bd-drill])").forEach((w) => {
			const title = (w.querySelector(".widget-title") || {}).textContent;
			if (!title || !title.trim()) return;
			w.setAttribute("data-bd-drill", "1");
			wire_chart_card(w, "BD " + title.trim());
		});
	}

	function ensure() {
		if (!document.getElementById(STYLE_ID)) {
			const s = document.createElement("style");
			s.id = STYLE_ID;
			s.textContent = CSS;
			document.head.appendChild(s);
		}
		enhance_dashboards();
		const container = document.querySelector("#page-desktop .desktop-container");
		if (!container || !container.querySelector(".icons-container")) return;
		if (!container.querySelector(".bd-home")) render(container);
		else build_appnav(container);
	}

	let queued = false;
	const schedule = () => {
		if (queued) return;
		queued = true;
		requestAnimationFrame(() => {
			queued = false;
			try { ensure(); } catch (e) { console.error("bd_home", e); }
		});
	};
	const start = () => {
		// observe first, so a failure while rendering can never stop later attempts
		new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true });
		try { ensure(); } catch (e) { console.error("bd_home", e); }
	};
	if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
	else start();
})();
