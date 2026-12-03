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
#page-desktop .desktop-navbar { background: var(--bd-card) !important; border-bottom: 1px solid var(--bd-border); }
#page-desktop .desktop-container::before,
#page-desktop .icons-container::before { content: none !important; display: none !important; }
#page-desktop .desktop-container { padding: 24px 32px 48px !important; }
/* the app tiles move into the top bar */
#page-desktop .desktop-container .icons-container { display: none !important; }

.bd-home { width: 100%; color: var(--bd-text); }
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
.bd-menu { position: absolute; left: 0; top: 46px; z-index: 20; min-width: 240px; padding: 6px; background: var(--bd-card);
	border: 1px solid var(--bd-border); border-radius: 10px; box-shadow: 0 12px 32px rgba(17,13,27,.12); display: none; }
.bd-menu.open { display: block; }
.bd-menu button { display: flex; width: 100%; align-items: center; gap: 10px; padding: 9px 10px; border: 0; background: none;
	border-radius: 6px; color: var(--bd-text); font-size: 13px; text-align: left; cursor: pointer; }
.bd-menu button:hover, .bd-menu button:focus-visible { background: var(--bd-hover); }
.bd-menu svg { width: 16px; height: 16px; color: var(--bd-accent); }

.bd-kpis { margin-top: 20px; display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; }
.bd-card { background: var(--bd-card); border: 1px solid var(--bd-border); border-radius: 12px; transition: border-color .15s ease; }
a.bd-card:hover, a.bd-card:focus-visible { border-color: var(--bd-accent); text-decoration: none; }
.bd-kpi { display: block; padding: 16px; color: inherit; text-decoration: none; min-width: 0; }
.bd-kpi-top { display: flex; align-items: center; gap: 10px; }
.bd-ico { display: inline-grid; place-items: center; flex: none; width: 32px; height: 32px; border-radius: 8px;
	background: var(--bd-tint); color: var(--bd-accent); }
.bd-ico svg { width: 17px; height: 17px; }
.bd-kpi-label { font-size: 12px; font-weight: 600; color: var(--bd-muted); text-transform: uppercase; letter-spacing: .04em;
	white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bd-kpi-value { margin-top: 12px; font-size: 22px; font-weight: 700; letter-spacing: -.01em; white-space: nowrap;
	overflow: hidden; text-overflow: ellipsis; }
.bd-kpi-delta { margin-top: 6px; font-size: 12px; color: var(--bd-subtle); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bd-kpi-delta .up { color: var(--bd-green); font-weight: 600; }
.bd-kpi-delta .down { color: var(--bd-red); font-weight: 600; }
.bd-kpi.is-loading .bd-kpi-value { height: 22px; width: 70%; border-radius: 6px; background: var(--bd-sunken); }

.bd-body { margin-top: 16px; display: grid; grid-template-columns: minmax(0, 2fr) minmax(320px, 1fr); gap: 16px; align-items: stretch; }
/* both columns end level: the last card in each column takes up the remaining height */
.bd-right .bd-recent { flex: 1; }
.bd-left .bd-modules { flex: 1; grid-auto-rows: 1fr; }
/* the left column (trend + links) sets the height; recent activity fills what is left and scrolls, so link cards never stretch into empty space */
@media (min-width: 1001px) {
	.bd-body:has(> .bd-left .bd-trend:not([hidden])):has(> .bd-left .bd-modules) > .bd-right { height: 0; min-height: 100%; }
	.bd-body:has(> .bd-left .bd-trend:not([hidden])):has(> .bd-left .bd-modules) > .bd-right .bd-recent { flex: 1 1 0; min-height: 200px; overflow-y: auto; }
}
/* dashboards (workspaces): the grey canvas always reaches the bottom of the screen */
#page-Workspaces .layout-main-section-wrapper, #page-Workspaces .layout-main-section { min-height: calc(100vh - 49px); }
.bd-col { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.bd-panel { padding: 18px 20px; min-width: 0; }
.bd-panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.bd-panel-title { font-size: 14px; font-weight: 600; color: var(--bd-text); }
.bd-panel-sub { font-size: 12px; color: var(--bd-subtle); }
.bd-panel-total { margin-top: 4px; font-size: 20px; font-weight: 700; color: var(--bd-accent); }
.bd-chart { margin: 4px -8px 0; min-height: 240px; overflow: hidden; }
.bd-modules { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.bd-module { padding: 16px 18px; }
.bd-module-head { display: flex; align-items: center; gap: 10px; font-size: 14px; font-weight: 600; }
.bd-module ul { list-style: none; margin: 12px 0 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
.bd-module a { display: flex; align-items: center; justify-content: space-between; padding: 6px 8px; margin: 0 -8px;
	border-radius: 6px; color: var(--bd-text-2); font-size: 13px; text-decoration: none; }
.bd-module a:hover, .bd-module a:focus-visible { background: var(--bd-hover); color: var(--bd-accent); text-decoration: none; }
.bd-module a .tag { font-size: 10px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: var(--bd-subtle); }
.bd-rows { list-style: none; margin: 10px 0 0; padding: 0; }
.bd-rows li + li { border-top: 1px solid var(--bd-border-soft); }
.bd-rows a { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 0;
	color: var(--bd-text); font-size: 13px; text-decoration: none; }
.bd-rows a:hover .bd-row-main, .bd-rows a:focus-visible .bd-row-main { color: var(--bd-accent); }
.bd-row-main { min-width: 0; }
.bd-row-title { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bd-row-sub { margin-top: 2px; font-size: 12px; color: var(--bd-subtle); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bd-count { min-width: 28px; padding: 2px 8px; border-radius: 999px; background: var(--bd-tint); color: var(--bd-accent);
	font-size: 12px; font-weight: 700; text-align: center; }
.bd-badge { flex: none; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; white-space: nowrap; }
.bd-badge.green { background: var(--bd-green-bg); color: var(--bd-green); }
.bd-badge.orange { background: var(--bd-orange-bg); color: var(--bd-orange); }
.bd-badge.red { background: var(--bd-red-bg); color: var(--bd-red); }
.bd-badge.grey { background: var(--bd-sunken); color: var(--bd-text-2); }
.bd-badge.blue { background: var(--bd-blue-bg); color: var(--bd-blue); }
.bd-empty { padding: 28px 0 12px; text-align: center; color: var(--bd-muted); font-size: 13px; }
.bd-empty b { display: block; color: var(--bd-green); font-size: 14px; margin-bottom: 2px; }

/* clickable */
.bd-click { cursor: pointer; }
.bd-click:focus-visible { outline: 2px solid var(--bd-accent); outline-offset: 2px; }
.bd-table tr.bd-click:hover td { background: var(--bd-hover); }
.bd-chart-card.bd-click:hover, .bd-kpi.bd-click:hover, .bd-panel.bd-click:hover { border-color: var(--bd-accent); }
#page-Workspaces .widget.dashboard-widget-box[data-bd-drill] .chart-container { cursor: pointer; }
/* operations */
.bd-ops { margin-top: 16px; display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 16px; align-items: stretch; }
.bd-ops > .bd-card { min-width: 0; }
body.bd-dper-on #page-Workspaces .ce-block:has(.number-widget-box),
body.bd-dper-on #page-Workspaces .ce-block:has(.dashboard-widget-box) { display: none !important; }
.bd-dper { margin: 6px 0 14px; }
.bd-dper .bd-period { margin-top: 4px; }
.bd-dper-note { margin-top: 10px; font-size: 12px; color: var(--bd-muted); }
.bd-period { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 14px 0 4px; }
.bd-period-label { font-size: 12px; font-weight: 600; color: var(--bd-muted); margin-right: 2px; display: inline-flex; align-items: center; gap: 4px; }
.bd-period-label svg { width: 14px; height: 14px; }
.bd-period button.bd-pchip { border: 1px solid var(--bd-border); background: var(--bd-card); color: var(--bd-text-2); padding: 5px 11px; border-radius: 999px;
	font-size: 12px; font-weight: 600; cursor: pointer; white-space: nowrap; }
.bd-period button.bd-pchip:hover { border-color: var(--bd-accent); color: var(--bd-text); }
.bd-period button.bd-pchip.on { background: #452f78; border-color: #452f78; color: #fff; }
.bd-period-custom { display: inline-flex; align-items: center; gap: 6px; }
.bd-period-custom[hidden] { display: none; }
.bd-period-custom input { border: 1px solid var(--bd-border); border-radius: 8px; padding: 4px 8px; font-size: 12px; background: var(--bd-card); color: var(--bd-text); }
.bd-period-custom .bd-apply { border: 0; background: #452f78; color: #fff; border-radius: 8px; padding: 5px 12px; font-size: 12px; font-weight: 600; cursor: pointer; }
.bd-period-range { font-size: 12px; color: var(--bd-muted); margin-left: 4px; }
@media (max-width: 700px) { .bd-period { flex-wrap: nowrap; overflow-x: auto; padding-bottom: 4px; } }
.bd-seg { display: inline-flex; padding: 2px; border: 1px solid var(--bd-border); border-radius: 8px; background: var(--bd-sunken); }
.bd-seg button { border: 0; background: none; padding: 4px 10px; border-radius: 6px; font-size: 12px; font-weight: 600;
	color: var(--bd-muted); cursor: pointer; }
.bd-seg button.on { background: var(--bd-card); color: var(--bd-accent); box-shadow: 0 0 0 1px var(--bd-border); }
.bd-table { width: 100%; margin-top: 10px; border-collapse: collapse; font-size: 13px; }
.bd-table th { text-align: left; font-size: 11px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase;
	color: var(--bd-subtle); padding: 8px 10px; border-bottom: 1px solid var(--bd-border-soft); }
.bd-table td { padding: 10px; border-bottom: 1px solid var(--bd-border-soft); color: var(--bd-text); }
.bd-table tr:last-child td { border-bottom: 0; }
.bd-table .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.bd-table .muted { color: var(--bd-subtle); }
.bd-bar { height: 6px; border-radius: 99px; background: var(--bd-tint); overflow: hidden; margin-top: 6px; }
.bd-bar i { display: block; height: 100%; background: var(--bd-chart-purple, #452f78); border-radius: 99px; }
.bd-notice { padding: 12px 0; border-bottom: 1px solid var(--bd-border-soft); }
.bd-notice:last-child { border-bottom: 0; }
.bd-notice a { color: var(--bd-text); font-weight: 600; font-size: 13px; text-decoration: none; }
.bd-notice a:hover { color: var(--bd-accent); }
.bd-notice p { margin: 4px 0 0; color: var(--bd-muted); font-size: 12px; line-height: 1.5; }
.bd-notice small { display: block; margin-top: 4px; color: var(--bd-subtle); font-size: 11px; }
.bd-mini { font-size: 12px; font-weight: 600; color: var(--bd-accent); background: none; border: 0; cursor: pointer; padding: 0; }
.bd-mini:hover { text-decoration: underline; }
.bd-pill { display: inline-block; padding: 1px 8px; border-radius: 99px; font-size: 11px; font-weight: 600; }
.bd-pill.red { background: var(--bd-red-bg); color: var(--bd-red); }
.bd-pill.orange { background: var(--bd-orange-bg); color: var(--bd-orange); }
@media (max-width: 1200px) { .bd-ops > * { grid-column: span 6 !important; } }
@media (max-width: 800px) { .bd-ops > * { grid-column: span 12 !important; } }
/* tabs */
.bd-tabs { margin-top: 16px; display: flex; flex-wrap: wrap; gap: 6px; padding: 6px; background: var(--bd-card);
	border: 1px solid var(--bd-border); border-radius: 12px; }
.bd-tab { appearance: none; border: 1px solid transparent; background: transparent; color: var(--bd-text-2); padding: 9px 16px;
	border-radius: 8px; font-size: 14px; font-weight: 500; cursor: pointer; white-space: nowrap;
	transition: border-color .15s ease, color .15s ease, background .15s ease; }
.bd-tab:hover, .bd-tab:focus-visible { border-color: var(--bd-accent); color: var(--bd-text); }
.bd-tab.active, .bd-tab.active:hover { background: #452f78; border-color: #452f78; color: #fff; font-weight: 600; }
.bd-tab-head { margin-top: 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.bd-tab-title { font-size: 16px; font-weight: 700; color: var(--bd-text); }
.bd-link { color: var(--bd-accent); font-size: 13px; font-weight: 600; text-decoration: none; }
.bd-link:hover { text-decoration: underline; }
.bd-tab-cards { margin-top: 12px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.bd-tab-cards .bd-kpi-value { margin-top: 8px; }
/* 12-column chart grid */
.bd-grid12 { margin-top: 16px; display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 16px; }
.bd-chart-card { padding: 18px 20px 8px; min-width: 0; }
.bd-chart-card .bd-chart { min-height: 250px; }
.bd-chart-empty { height: 250px; display: grid; place-items: center; color: var(--bd-subtle); font-size: 13px; }
/* ---- Big Daddy header on ERPNext workspaces (Accounting) ---- */
.bd-wsx { margin: 4px 0 8px; color: var(--bd-text); }
.bd-wsx .bd-hero { padding: 24px 30px; }
.bd-wsx .bd-hero h1 { font-size: 26px; }
.bd-wsx .bd-hero-emblem { width: 96px; height: 96px; }
.bd-wsx .bd-head-actions { margin-top: 18px; }
.bd-wsx-reports { margin-top: 14px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.bd-wsx-reports .lbl { font-size: 11px; font-weight: 600; letter-spacing: .1em; text-transform: uppercase; color: #e9cf7c; margin-right: 6px; }
.bd-wsx-reports a { display: inline-flex; align-items: center; gap: 6px; height: 28px; padding: 0 10px; border-radius: 7px;
	font-size: 12.5px; font-weight: 500; color: rgba(255,255,255,.9); text-decoration: none; border: 1px solid rgba(255,255,255,.16); }
.bd-wsx-reports a:hover, .bd-wsx-reports a:focus-visible { border-color: #e9cf7c; color: #fff; text-decoration: none; }
.bd-wsx-reports svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
.bd-wsx .bd-tab-cards .bd-kpi { padding: 16px 18px; }
.bd-wsx .bd-tab-head { display: flex; align-items: baseline; justify-content: space-between; margin-top: 24px; }
.bd-wsx .bd-tab-head .bd-section-label { margin-top: 0; }
.bd-wsx-on #page-Workspaces .widget { border: 1px solid var(--bd-border) !important; border-radius: 12px !important; box-shadow: none !important;
	transition: border-color .15s ease; }
.bd-wsx-on #page-Workspaces .widget:hover { border-color: var(--bd-accent) !important; }
.bd-wsx-on #page-Workspaces .links-widget-box { padding: 18px 20px !important; }
.bd-wsx-on #page-Workspaces .links-widget-box .widget-head { padding-bottom: 10px; margin-bottom: 8px; border-bottom: 1px solid var(--bd-border-soft); }
.bd-wsx-on #page-Workspaces .links-widget-box .widget-title { font-size: 12px; font-weight: 700; letter-spacing: .07em;
	text-transform: uppercase; color: var(--bd-accent); }
.bd-wsx-on #page-Workspaces .links-widget-box .link-item { display: flex; border-radius: 6px; padding: 5px 8px !important;
	margin: 1px -8px; color: var(--bd-text-2); text-decoration: none; }
.bd-wsx-on #page-Workspaces .links-widget-box .link-item:hover { background: var(--bd-hover); color: var(--bd-accent); }
.bd-wsx-on #page-Workspaces .number-widget-box { padding: 16px 18px !important; }
.bd-wsx-on #page-Workspaces .number-widget-box .widget-title { font-size: 12px; font-weight: 600; letter-spacing: .04em;
	text-transform: uppercase; color: var(--bd-muted); }
.bd-wsx-on #page-Workspaces .number-widget-box .number { font-size: 22px; font-weight: 700; color: var(--bd-text); }
.bd-wsx-on #page-Workspaces .dashboard-widget-box .widget-title { font-size: 14px; font-weight: 600; color: var(--bd-text); }
/* workspace blocks line up with the Big Daddy cards above: same edges, same 16px gaps */
.bd-wsx-on #page-Workspaces .layout-main-section:not(.edit-mode) .codex-editor__redactor { margin-left: -8px !important; margin-right: -8px !important; }
.bd-wsx-on #page-Workspaces .layout-main-section:not(.edit-mode) .codex-editor__redactor > .ce-block > .ce-block__content { padding: 8px !important; }
/* link cards: every row filled; a long list goes full width in columns */
@media (min-width: 992px) {
	.bd-wsx-on #page-Workspaces .ce-block.bd-lk-3 { flex: 0 0 25% !important; max-width: 25% !important; }
	.bd-wsx-on #page-Workspaces .ce-block.bd-lk-4 { flex: 0 0 33.3333% !important; max-width: 33.3333% !important; }
	.bd-wsx-on #page-Workspaces .ce-block.bd-lk-6 { flex: 0 0 50% !important; max-width: 50% !important; }
	.bd-wsx-on #page-Workspaces .ce-block.bd-lk-12 { flex: 0 0 100% !important; max-width: 100% !important; }
}
@media (min-width: 992px) and (max-width: 1199px) {
	.bd-wsx-on #page-Workspaces .ce-block.bd-lk-3 { flex: 0 0 50% !important; max-width: 50% !important; }
}
@media (min-width: 992px) {
	.bd-wsx-on #page-Workspaces .ce-block.bd-lk-wide .links-widget-box .widget-body { display: grid !important; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); column-gap: 32px; align-items: start; }
}
@media (max-width: 700px) { .bd-wsx .bd-hero { padding: 20px; } .bd-wsx .bd-hero-emblem { display: none; } }
.bd-dbx .bd-kpi-value.neg { color: var(--bd-red); }
.bd-dbx-fy { font-size: 12px; color: var(--bd-subtle); }
.bd-dbx .bd-snap-cards { margin-top: 12px; }
@media (max-width: 1000px) { .bd-dbx .bd-snap-cards { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; } }
.bd-dbx-on #page-dashboard-view .dashboard { padding-top: 4px; }
.bd-dbx-on #page-dashboard-view .widget { border: 1px solid var(--bd-border) !important; border-radius: 12px !important; box-shadow: none !important;
	transition: border-color .15s ease; background: var(--bd-card); }
.bd-dbx-on #page-dashboard-view .widget:hover { border-color: var(--bd-accent) !important; }
.bd-dbx-on #page-dashboard-view .widget-group-body:has(> .number-widget-box) { display: grid !important;
	grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)) !important; gap: 12px !important; }
.bd-dbx-on #page-dashboard-view .widget-group-body:has(> .number-widget-box) > .widget { margin: 0 !important; width: auto !important; }
.bd-dbx-on #page-dashboard-view .number-widget-box { padding: 16px 18px !important; }
.bd-dbx-on #page-dashboard-view .number-widget-box .widget-title { font-size: 12px; font-weight: 600; letter-spacing: .04em;
	text-transform: uppercase; color: var(--bd-muted); }
.bd-dbx-on #page-dashboard-view .number-widget-box .number { font-size: 22px; font-weight: 700; color: var(--bd-text); }
.bd-dbx-on #page-dashboard-view .dashboard-widget-box .widget-title { font-size: 14px; font-weight: 600; color: var(--bd-text); }
.bd-dbx-on #page-dashboard-view .dashboard-widget-box { padding: 18px 20px !important; }
/* top bar logo: a little larger; negative margin keeps the bar height unchanged */
.desktop-navbar .navbar-home img { width: 40px; height: 40px; object-fit: contain; margin: -4px 0; }
/* POS full screen: only the Point of Sale stays visible */
.bd-pos-full-btn, .bd-pos-xbtn { display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 12px; margin-right: 8px;
	border-radius: 8px; border: 1px solid var(--bd-border); background: var(--bd-card); color: var(--bd-text); font-size: 13px; font-weight: 500;
	cursor: pointer; white-space: nowrap; }
.bd-pos-full-btn:hover, .bd-pos-full-btn:focus-visible, .bd-pos-xbtn:hover, .bd-pos-xbtn:focus-visible { border-color: var(--bd-accent); color: var(--bd-accent); }
.bd-pos-full-btn svg, .bd-pos-xbtn svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
body.bd-pos-full #desk-dock, body.bd-pos-full .main-section > header, body.bd-pos-full .main-section > footer,
body.bd-pos-full .navbar, body.bd-pos-full .desk-sidebar, body.bd-pos-full .body-sidebar-container { display: none !important; }
body.bd-pos-full .main-section { margin-left: 0 !important; padding-left: 0 !important; width: 100% !important; max-width: 100% !important; }
body.bd-pos-full #page-point-of-sale .container, body.bd-pos-full #page-point-of-sale .page-body { max-width: 100% !important; }
@media (max-width: 600px) { .bd-pos-full-btn span, .bd-pos-xbtn span { display: none; } .bd-pos-full-btn, .bd-pos-xbtn { padding: 0 8px; } }
/* POS order summary shown as the printed receipt: the slip scrolls inside the card, buttons stay visible */
.bd-receipt-mode > .upper-section, .bd-receipt-mode > .label, .bd-receipt-mode > .summary-container { display: none !important; }
.past-order-summary > .invoice-summary-wrapper:has(.bd-receipt-mode) { max-width: 100%; min-height: 0; }
.invoice-summary-wrapper > .abs-container.bd-receipt-mode { overflow: hidden; }
.bd-receipt-box { flex: 1 1 auto; min-height: 0; overflow-y: auto; overflow-x: hidden; overscroll-behavior: contain;
	display: flex; justify-content: center; align-items: flex-start; padding: 16px 12px; margin-bottom: 12px;
	border-radius: 12px; background: var(--bd-sunken); }
.bd-receipt-mode > .summary-btns { flex: 0 0 auto; }
.bd-receipt-box iframe { flex: 0 0 auto; width: 340px; max-width: 100%; min-height: 200px; border: 0; background: #fff;
	border-radius: 4px; box-shadow: 0 2px 14px rgba(31, 26, 46, .16); }
.bd-receipt-box .bd-receipt-wait { color: var(--bd-muted); font-size: 13px; padding: 40px 0; }
@media (max-width: 600px) { .bd-receipt-box { padding: 10px 6px; } .bd-receipt-box iframe { width: 100%; } }
/* POS extras: shift bar, category chips, guest pass, KOT */
.bd-pos-bar { display: flex; align-items: center; gap: 6px; flex: 1 1 auto; min-width: 0; margin: 0 12px; overflow: hidden; }
.bd-pos-bar .bd-pb { display: inline-flex; align-items: center; gap: 5px; height: 26px; padding: 0 10px; border-radius: 13px;
	background: var(--bd-hover); color: var(--bd-text-2); font-size: 12px; white-space: nowrap; flex: 0 0 auto; }
.bd-pos-bar .bd-pb svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.bd-pos-bar .bd-pb.money { background: var(--bd-green-bg); color: var(--bd-green); font-weight: 600; }
.bd-pos-bar .bd-pb.warn { background: var(--bd-orange-bg); color: var(--bd-orange); }
.bd-pos-bar .bd-pb.clock { font-variant-numeric: tabular-nums; }
#page-point-of-sale .page-head .page-title { flex: 0 0 auto; }
@media (max-width: 1700px) { .bd-pos-bar .bd-pb.modes { display: none; } }
@media (max-width: 1500px) { .bd-pos-bar .bd-pb.shift { display: none; } }
@media (max-width: 1320px) { .bd-pos-bar .bd-pb.clock { display: none; } .bd-pos-full-btn span, .bd-pos-xbtn span { display: none; } .bd-pos-full-btn, .bd-pos-xbtn { padding: 0 9px; } }
@media (max-width: 1100px) { .bd-pos-bar { display: none; } }
.bd-pos-chips { display: flex; gap: 6px; flex: 0 0 auto; overflow-x: auto; padding: 2px var(--padding-lg, 16px) 10px; scrollbar-width: thin; }
.bd-pos-chips button { flex: 0 0 auto; height: 30px; padding: 0 12px; border-radius: 15px; border: 1px solid var(--bd-border); background: var(--bd-card);
	color: var(--bd-text-2); font-size: 12.5px; font-weight: 500; cursor: pointer; white-space: nowrap; }
.bd-pos-chips button:hover { border-color: var(--bd-accent); color: var(--bd-accent); }
.bd-pos-chips button.on { background: #452f78; border-color: #452f78; color: #fff; }
.bd-gp-card { border: 1px solid var(--bd-border); border-radius: 10px; padding: 14px; margin-top: 4px; }
.bd-gp-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
.bd-gp-name { font-size: 18px; font-weight: 700; color: var(--bd-text); }
.bd-gp-sub { color: var(--bd-muted); font-size: 12.5px; margin-top: 2px; }
.bd-gp-pill { display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 12px; font-weight: 700; background: var(--bd-hover); color: var(--bd-accent); }
.bd-gp-pill.in { background: var(--bd-green-bg); color: var(--bd-green); } .bd-gp-pill.no { background: var(--bd-red-bg); color: var(--bd-red); }
.bd-gp-table { width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13px; }
.bd-gp-table th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--bd-muted); padding: 6px; border-bottom: 1px solid var(--bd-border); }
.bd-gp-table td { padding: 7px 6px; border-bottom: 1px solid var(--bd-border-soft); vertical-align: middle; }
.bd-gp-table .r { text-align: right; }
.bd-gp-actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
/* POS: cart toolbar, held orders, shift report, stock-aware cards, polish */
.bd-cart-tools { display: flex; gap: 8px; flex-wrap: wrap; margin: var(--margin-md, 12px) 0 0; }
.cart-item-wrapper .bd-line-tax { font-size: 11px; line-height: 1.3; color: var(--text-muted); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cart-item-wrapper .bd-line-tax b { font-weight: 600; color: var(--text-color); }
.cart-item-wrapper .bd-line-tax.none { opacity: .7; }
.bd-cart-tools .bd-pos-xbtn { flex: 1 1 0; justify-content: center; margin: 0; height: 34px; }
.bd-cart-tools .bd-pos-xbtn span { display: inline !important; }
.bd-badge-n { display: inline-flex; align-items: center; justify-content: center; min-width: 18px; height: 18px; padding: 0 5px;
	border-radius: 9px; background: #452f78; color: #fff; font-size: 11px; font-weight: 700; }
.bd-badge-n.zero { background: var(--bd-sunken-2); color: var(--bd-muted); }
.bd-x-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.bd-x-kpi { border: 1px solid var(--bd-border); border-radius: 10px; padding: 10px 12px; }
.bd-x-kpi .l { font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--bd-muted); }
.bd-x-kpi .v { font-size: 18px; font-weight: 700; color: var(--bd-text); margin-top: 2px; }
.bd-x-kpi.good .v { color: var(--bd-green); }
.bd-x-cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 14px; }
.bd-x-h { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--bd-accent); margin-bottom: 6px; }
.bd-x-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; align-items: center; font-size: 13px; padding: 4px 0; }
.bd-x-bar { grid-column: 1 / -1; height: 6px; border-radius: 3px; background: var(--bd-sunken); overflow: hidden; }
.bd-x-bar i { display: block; height: 100%; background: linear-gradient(90deg, #452f78, #8b6fd1); border-radius: 3px; }
.bd-x-note { margin-top: 12px; padding: 8px 10px; border-radius: 8px; background: var(--bd-tint); font-size: 12.5px; color: var(--bd-text-2); }
@media (max-width: 700px) { .bd-x-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .bd-x-cols { grid-template-columns: 1fr; } }
#page-point-of-sale .items-container .item-wrapper { border: 1px solid var(--bd-border); border-radius: 12px; transition: transform .12s ease, box-shadow .12s ease, border-color .12s ease; }
#page-point-of-sale .items-container .item-wrapper:hover { transform: translateY(-2px); box-shadow: 0 8px 18px rgba(31, 26, 46, .12); border-color: var(--bd-border-strong); }
#page-point-of-sale .items-container .item-wrapper .item-rate { color: var(--bd-accent); font-weight: 700; }
#page-point-of-sale .items-container .item-wrapper .item-display { position: relative; }
#page-point-of-sale .items-container .item-wrapper:has(.indicator-pill.red) { opacity: .6; }
#page-point-of-sale .items-container .item-wrapper:has(.indicator-pill.red) .item-display img { filter: grayscale(.85); }
#page-point-of-sale .items-container .item-wrapper:has(.indicator-pill.red) .item-display::after { content: "Out of stock";
	position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); padding: 3px 10px; border-radius: 12px;
	background: rgba(180, 35, 24, .92); color: #fff; font-size: 11px; font-weight: 700; letter-spacing: .03em; white-space: nowrap; }
#page-point-of-sale .items-container .item-wrapper:has(.indicator-pill.orange) { border-color: #f1d49a; }
#page-point-of-sale .checkout-btn[style*="btn-primary"] { background: #452f78 !important; color: #fff !important; font-weight: 700; }
#page-point-of-sale .checkout-btn[style*="btn-primary"]:hover { background: #352263 !important; }
.bd-held-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.bd-held-table th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--bd-muted); padding: 6px; border-bottom: 1px solid var(--bd-border); }
.bd-held-table td { padding: 8px 6px; border-bottom: 1px solid var(--bd-border-soft); vertical-align: middle; }
.bd-held-table .r { text-align: right; }
.bd-held-table .t { font-weight: 700; color: var(--bd-accent); }
.bd-section-label { margin-top: 24px; font-size: 13px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: var(--bd-muted); }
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
	// a report link is shown only when the user's roles may run that report (not just read its doctype)
	const can_report = (r) => { const all = frappe.boot && frappe.boot.user && frappe.boot.user.all_reports; return !all || !!all[r]; };
	const report_ok = (url) => !String(url).startsWith("/desk/query-report/") || can_report(decodeURIComponent(String(url).split("/").pop()));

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
			[__("Requests for Quotation"), list_url("Request for Quotation"), "Request for Quotation"],
			[__("Supplier Quotations"), list_url("Supplier Quotation"), "Supplier Quotation"],
			[__("Quotation Comparisons"), list_url("BD Quotation Comparison"), "BD Quotation Comparison"],
			[__("E-Tenders"), list_url("BD Tender"), "BD Tender"],
			[__("Rate Contracts"), list_url("BD Rate Contract"), "BD Rate Contract"],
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

		const modules = MODULES.map((m) => ({ ...m, links: m.links.filter((l) => can_read(l[2]) && report_ok(l[1])) }))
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
			<div class="bd-period" role="group" aria-label="${esc(__("Period"))}"></div>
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
			<div class="bd-tasks-host"></div>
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

		frappe.call({ method: "bigdaddy_hospitality.api.home_summary", args: period_args(), type: "GET" }).then((r) => {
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

		render_period(home);
		load_operations(home, "today");
		load_tasks(home);
		load_charts(home.querySelector(".bd-overview-charts"), "overview");
		frappe.call({ method: "bigdaddy_hospitality.api.home_tabs", type: "GET" }).then((r) => {
			home.__bd_tabs = (r && r.message) || [];
			render_tabs(home, home.__bd_tabs);
		});
	}

	// ---------- period filter (whole home screen) ----------
	const PERIOD_KEY = "bd-home-period";
	const ymd = (d) => frappe.datetime.obj_to_str(d);
	const day_add = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
	function fy_start_year(t) { return t.getMonth() >= 3 ? t.getFullYear() : t.getFullYear() - 1; } // FY = April-March
	function period_presets() {
		const t = frappe.datetime.str_to_obj(frappe.datetime.get_today());
		const y = t.getFullYear(), m = t.getMonth(), fy = fy_start_year(t);
		const fy_label = (s) => `FY ${s}-${String((s + 1) % 100).padStart(2, "0")}`;
		return [
			["default", __("Live"), null, __("Today and this month, as usual")],
			["today", __("Today"), [t, t]],
			["yesterday", __("Yesterday"), [day_add(t, -1), day_add(t, -1)]],
			["last7", __("Last 7 days"), [day_add(t, -6), t]],
			["month", __("This month"), [new Date(y, m, 1), t]],
			["last_month", __("Last month"), [new Date(y, m - 1, 1), new Date(y, m, 0)]],
			["quarter", __("This quarter"), [new Date(y, Math.floor(m / 3) * 3, 1), t]],
			["fy", __("This year") + ` (${fy_label(fy)})`, [new Date(fy, 3, 1), t]],
			["last_fy", __("Last year") + ` (${fy_label(fy - 1)})`, [new Date(fy - 1, 3, 1), new Date(fy, 2, 31)]],
			["last12", __("Last 12 months"), [new Date(y, m - 11, 1), t]],
			["custom", __("Custom"), null],
		];
	}
	function load_period() {
		try { return JSON.parse(localStorage.getItem(PERIOD_KEY) || "null") || { key: "default" }; } catch (e) { return { key: "default" }; }
	}
	function save_period(p) { try { localStorage.setItem(PERIOD_KEY, JSON.stringify(p)); } catch (e) { /* storage unavailable */ } }
	function current_range() {
		const p = load_period();
		if (p.key === "custom") return p.from && p.to ? [p.from, p.to] : null;
		const preset = period_presets().find((x) => x[0] === p.key);
		return preset && preset[2] ? [ymd(preset[2][0]), ymd(preset[2][1])] : null;
	}
	function period_args() {
		const r = current_range();
		return r ? { from_date: r[0], to_date: r[1] } : {};
	}
	function period_text() {
		const r = current_range();
		if (!r) return "";
		const f = frappe.datetime.str_to_user(r[0]), t = frappe.datetime.str_to_user(r[1]);
		return f === t ? f : `${f} – ${t}`;
	}
	function render_period(home, on_change) {
		on_change = on_change || (() => reload_home(home));
		const bar = home.querySelector(".bd-period");
		if (!bar) return;
		const p = load_period();
		const presets = period_presets();
		const r = current_range() || [];
		bar.innerHTML = `<span class="bd-period-label">${esc(__("Period"))}</span>`
			+ presets.map(([k, label, _r, title]) => `<button type="button" class="bd-pchip ${p.key === k ? "on" : ""}" data-k="${esc(k)}"${title ? ` title="${esc(title)}"` : ""}>${esc(label)}</button>`).join("")
			+ `<span class="bd-period-custom" ${p.key === "custom" ? "" : "hidden"}>
				<input type="date" class="bd-from" value="${esc(p.key === "custom" ? p.from || "" : r[0] || "")}" aria-label="${esc(__("From date"))}">
				<span>${esc(__("to"))}</span>
				<input type="date" class="bd-to" value="${esc(p.key === "custom" ? p.to || "" : r[1] || "")}" aria-label="${esc(__("To date"))}">
				<button type="button" class="bd-apply">${esc(__("Apply"))}</button></span>`
			+ `<span class="bd-period-range">${esc(period_text())}</span>`;
		bar.querySelectorAll(".bd-pchip").forEach((b) => b.addEventListener("click", () => {
			if (b.dataset.k === "custom") {
				bar.querySelectorAll(".bd-pchip").forEach((x) => x.classList.toggle("on", x === b));
				bar.querySelector(".bd-period-custom").hidden = false;
				bar.querySelector(".bd-from").focus();
				return;
			}
			save_period({ key: b.dataset.k });
			on_change();
		}));
		bar.querySelector(".bd-apply").addEventListener("click", () => {
			const from = bar.querySelector(".bd-from").value, to = bar.querySelector(".bd-to").value;
			if (!from || !to) { frappe.show_alert({ message: __("Choose both dates"), indicator: "orange" }); return; }
			save_period(from <= to ? { key: "custom", from, to } : { key: "custom", from: to, to: from });
			on_change();
		});
		const lead = home.querySelector(".bd-hero p");
		if (lead) {
			lead.textContent = current_range()
				? __("Showing figures for {0}.", [period_text()])
				: __("Here is what is happening at Big Daddy Casino, Goa today.");
		}
	}
	function reload_home(home) {
		render_period(home, () => reload_home(home));
		const kp = home.querySelector(".bd-kpis");
		if (kp) kp.innerHTML = '<div class="bd-card bd-kpi is-loading"><div class="bd-kpi-top"><span class="bd-ico"></span></div><div class="bd-kpi-value"></div></div>'.repeat(6);
		frappe.call({ method: "bigdaddy_hospitality.api.home_summary", args: period_args(), type: "GET" }).then((r) => {
			const d = (r && r.message) || {};
			if (home.querySelector(".bd-kpis")) render_kpis(home, d.kpis || []);
			render_trend(home, d.trend);
		});
		load_operations(home, "today");
		load_tasks(home);
		const ov = home.querySelector(".bd-overview-charts");
		if (ov) { ov.innerHTML = '<div class="bd-skel" style="grid-column: span 12"></div>'; load_charts(ov, "overview"); }
		const active = home.querySelector(".bd-tab.active");
		if (active && active.dataset.tab !== "overview" && home.__bd_tabs) select_tab(home, active.dataset.tab, home.__bd_tabs);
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
	const drill_card = (name) => drill("card_drill", { card_name: name, ...period_args() });
	const drill_chart = (name, index) => drill("chart_drill", index === undefined || index === null
		? { chart_name: name, ...period_args() } : { chart_name: name, index, ...period_args() });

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

	// ---------- task board (my tasks; the team view for the Purchase Head) ----------
	const TK_CSS = `
.bd-tk-stats{display:flex;flex-wrap:wrap;gap:12px;margin-top:12px}.bd-tk-stats>*{flex:1 1 140px;min-width:0}
.bd-tk-stat{padding:14px 16px;cursor:pointer}.bd-tk-stat:hover{border-color:var(--bd-accent)}
.bd-tk-stat .n{font-size:24px;font-weight:650;line-height:1.15;color:var(--bd-text)}.bd-tk-stat .l{font-size:12px;color:var(--bd-subtle);margin-top:2px}
.bd-tk-stat.red .n{color:#d64545}.bd-tk-stat.amber .n{color:#d9822b}.bd-tk-stat.green .n{color:#1e8449}.bd-tk-stat.violet .n{color:var(--bd-accent)}
.bd-tk-grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:16px;margin-top:16px;align-items:stretch}
.bd-tk-grid>.bd-card{min-width:0;display:flex;flex-direction:column}.bd-tk-grid>.bd-card>.bd-empty{flex:1;display:flex;align-items:center;justify-content:center}
.bd-tk-grid .bd-tk-list{max-height:330px;overflow-y:auto}.bd-tk-s6{grid-column:span 6}
.bd-wsx-live.cards-only .bd-grid12{display:none}
.bd-wsx-tabs{margin:16px 0 4px}
.bd-rep{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:12px;align-items:stretch}
.bd-rep>.bd-rep-g:first-child{grid-column:1/-1}
.bd-rep>.bd-rep-g:first-child .bd-rep-list{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));column-gap:16px}
.bd-rep>.bd-rep-g:first-child .bd-rep-a{margin:0}
@media (max-width:1300px){.bd-rep>.bd-rep-g:first-child .bd-rep-list{grid-template-columns:repeat(2,minmax(0,1fr))}}
.bd-rep-g{padding:18px 20px}
.bd-rep-h{display:flex;align-items:center;gap:10px;font-size:14px;font-weight:700;color:var(--bd-text);padding-bottom:12px;border-bottom:1px solid var(--bd-border-soft)}
.bd-rep-h svg{width:18px;height:18px;fill:none;stroke:var(--bd-accent);stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.bd-rep-n{margin-left:auto;font-size:11.5px;font-weight:600;color:var(--bd-accent);background:var(--bd-sunken);padding:2px 9px;border-radius:999px}
.bd-rep-list{display:flex;flex-direction:column;margin-top:6px}
.bd-rep-a{display:flex;align-items:center;gap:12px;padding:10px 8px;margin:0 -8px;border-radius:10px;color:inherit;text-decoration:none !important}
.bd-rep-a:hover{background:var(--bd-sunken)}
.bd-rep-i{width:34px;height:34px;border-radius:9px;background:var(--bd-sunken);display:flex;align-items:center;justify-content:center;flex:none;color:var(--bd-accent)}
.bd-rep-a:hover .bd-rep-i{background:#452f78;color:#fff}
.bd-rep-i svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.bd-rep-t{display:flex;flex-direction:column;min-width:0;flex:1}
.bd-rep-t b{font-size:13px;color:var(--bd-text);font-weight:600}
.bd-rep-t span{font-size:12px;color:var(--bd-subtle);margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bd-rep-go{font-size:20px;color:var(--bd-muted);flex:none}
@media (max-width:900px){.bd-rep{grid-template-columns:minmax(0,1fr)}.bd-rep>.bd-rep-g:first-child .bd-rep-list{grid-template-columns:minmax(0,1fr)}}
.bd-wsx[data-tabp="overview"] [data-pane]:not([data-pane~="overview"]),.bd-wsx[data-tabp="analytics"] [data-pane]:not([data-pane~="analytics"]),
.bd-wsx[data-tabp="action"] [data-pane]:not([data-pane~="action"]),.bd-wsx[data-tabp="suppliers"] [data-pane]:not([data-pane~="suppliers"]),
.bd-wsx[data-tabp="payments"] [data-pane]:not([data-pane~="payments"]),.bd-wsx[data-tabp="advances"] [data-pane]:not([data-pane~="advances"]),.bd-wsx[data-tabp="tasks"] [data-pane]:not([data-pane~="tasks"]),
.bd-wsx[data-tabp="reports"] [data-pane]:not([data-pane~="reports"]){display:none !important}
.bd-wsx[data-tabp]:not([data-tabp="reports"]) ~ .editor-js-container{display:none !important}
.bd-wsx[data-tabp="tasks"] .bd-ct,.bd-wsx[data-tabp="reports"] .bd-ct{display:none !important}
.bd-wsx[data-tabp="analytics"] .bd-ct .bd-body,.bd-wsx[data-tabp="action"] .bd-ct .bd-body{grid-template-columns:minmax(0,1fr)}
.bd-wsx[data-tabp="analytics"] .bd-ct .bd-right,.bd-wsx[data-tabp="action"] .bd-ct .bd-left{display:none !important}
.bd-wsx[data-tabp="action"] .bd-ct .bd-right{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;height:auto !important;min-height:0 !important;align-items:stretch}
.bd-wsx[data-tabp="action"] .bd-ct .bd-right>.bd-panel{min-height:0;height:auto}
.bd-wsx[data-tabp="action"] .bd-ct .bd-right .bd-recent .bd-rows{max-height:420px;flex:none}
.bd-wsx[data-tabp="tasks"] .bd-tasks-host>:first-child,.bd-wsx[data-tabp="reports"] [data-pane="reports"]{margin-top:16px}
@media (max-width:1100px){.bd-wsx[data-tabp="action"] .bd-ct .bd-right{grid-template-columns:minmax(0,1fr)}}
body.bd-ws-buying #page-Workspaces .ce-block:has(.onboarding-widget-box),
body.bd-ws-buying #page-Workspaces .ce-block:has(.number-widget-box),
body.bd-ws-buying #page-Workspaces .ce-block:has(.dashboard-widget-box){display:none !important}
.bd-tk-allclear{display:flex;align-items:center;gap:12px;padding:14px 18px}.bd-tk-allclear b{color:var(--bd-green)}.bd-tk-allclear span{color:var(--bd-subtle);font-size:13px}
.bd-tk-idle{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:12px;font-size:12px;color:var(--bd-subtle)}
.bd-tk-chart{flex:1;display:flex;flex-direction:column;justify-content:flex-end}.bd-tk-s7{grid-column:span 7}.bd-tk-s5{grid-column:span 5}.bd-tk-s8{grid-column:span 8}.bd-tk-s4{grid-column:span 4}.bd-tk-s12{grid-column:span 12}
@media (max-width:1100px){.bd-tk-grid>.bd-card{grid-column:span 12}}
.bd-tk-list{list-style:none;margin:8px 0 0;padding:0}
.bd-tk-row{display:flex;align-items:center;gap:10px;padding:10px 0;border-top:1px solid var(--bd-border-soft)}.bd-tk-row:first-child{border-top:0}
.bd-tk-dot{width:8px;height:8px;border-radius:50%;flex:none;background:#9aa5b1}.bd-tk-dot.High{background:#d64545}.bd-tk-dot.Medium{background:#d9822b}.bd-tk-dot.Low{background:#5e9bf0}
.bd-tk-main{flex:1;min-width:0}.bd-tk-main a{color:var(--bd-text);font-weight:600}.bd-tk-main a:hover{color:var(--bd-accent)}
.bd-tk-sub{font-size:12px;color:var(--bd-subtle);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bd-tk-due{font-size:12px;border-radius:999px;padding:2px 9px;white-space:nowrap;background:var(--bd-border-soft);color:var(--bd-subtle)}
.bd-tk-due.Overdue{background:rgba(214,69,69,.12);color:#d64545}.bd-tk-due.Today{background:rgba(217,130,43,.14);color:#c0701f}
.bd-tk-acts{display:flex;gap:6px;flex:none}
.bd-tk-seg{display:inline-flex;gap:4px;flex-wrap:wrap}.bd-tk-seg button{border:1px solid var(--bd-border);background:transparent;border-radius:999px;padding:2px 10px;font-size:12px;color:var(--bd-subtle)}
.bd-tk-seg button.on{background:var(--bd-accent);border-color:var(--bd-accent);color:#fff}
.bd-tk-table{width:100%;font-size:13px;border-collapse:collapse;margin-top:8px}
.bd-tk-table th{font-weight:500;color:var(--bd-subtle);text-align:center;padding:6px;border-bottom:1px solid var(--bd-border-soft);white-space:nowrap}
.bd-tk-table td{padding:8px 6px;border-bottom:1px solid var(--bd-border-soft);text-align:center;color:var(--bd-text)}
.bd-tk-table th:first-child,.bd-tk-table td:first-child{text-align:left}
.bd-tk-load{height:6px;border-radius:4px;background:var(--bd-border-soft);overflow:hidden;display:flex;min-width:70px}.bd-tk-load i{display:block;height:100%}
.bd-tk-scroll{overflow-x:auto}
.bd-tk-weeks{display:flex;align-items:flex-end;gap:10px;height:150px;margin-top:12px;padding-bottom:18px;position:relative}
.bd-tk-week{flex:1;display:flex;align-items:flex-end;justify-content:center;gap:3px;height:100%;position:relative}
.bd-tk-week i{display:block;width:12px;border-radius:3px 3px 0 0;min-height:2px}.bd-tk-week span{position:absolute;bottom:-18px;font-size:10px;color:var(--bd-subtle);white-space:nowrap}
.bd-tk-legend{display:flex;gap:14px;font-size:12px;color:var(--bd-subtle);margin-top:6px}.bd-tk-legend b{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px}
.bd-tk-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.bd-tk-chip{border:1px solid var(--bd-border);border-radius:999px;padding:3px 10px;font-size:12px;color:var(--bd-text)}
.bd-tk-chip b{color:var(--bd-accent)}
.bd-tk-person{display:inline-flex;align-items:center;gap:6px;color:var(--bd-text)}`;
	const TK_FILTERS = [["all", "All"], ["Overdue", "Overdue"], ["Today", "Today"], ["week", "This week"]];
	// live updates (bd_live.js): reload the task board when a new notification arrives
	window.bd_home_refresh_tasks = () => {
		document.querySelectorAll(".bd-tasks-host").forEach((h) => { const home = h.closest(".bd-home") || h.parentElement; if (home && h.isConnected) load_tasks(home); });
	};
	function load_tasks(home) {
		const host = home.querySelector(".bd-tasks-host");
		if (!host) return;
		frappe.dom.set_style(TK_CSS, "bd-home-tasks-css");
		frappe.call({ method: "bigdaddy_hospitality.procurement.assignments.home_tasks", type: "GET" }).then((r) => {
			const d = r && r.message;
			if (!d) { host.innerHTML = ""; return; }
			host.__bd = d;
			render_tasks(home, host, d, host.__bd_filter || "all");
		}).catch(() => { host.innerHTML = ""; });
	}
	function render_tasks(home, host, d, filter) {
		host.__bd_filter = filter;
		const date = (v) => (v ? frappe.datetime.str_to_user(v) : __("No date"));
		const link = (t) => (t.doctype && t.docname ? frappe.utils.get_form_link(t.doctype, t.docname) : "/desk/todo");
		// every tile opens the list behind its number
		const today = d.today, week_end = frappe.datetime.add_days(d.today, 7), d30 = frappe.datetime.add_days(d.today, -30);
		const month = frappe.datetime.month_start();
		const go = (doctype, opts) => esc(JSON.stringify({ doctype, opts }));
		const stat = (n, label, cls, target) => `<div class="bd-card bd-tk-stat ${cls || ""}" role="link" tabindex="0" title="${esc(__("Open the list"))}"
			${target ? `data-go="${target}"` : ""}><div class="n">${n == null ? "–" : esc(n)}</div><div class="l">${esc(label)}</div></div>`;
		const me_todo = (extra) => go("ToDo", { allocated_to: frappe.session.user, ...extra });
		const PROC = ["in", (d.team && d.team.doctypes) || ["Material Request"]];
		const team_todo = (extra) => go("ToDo", { reference_type: PROC, ...extra });
		const row = (t, opts = {}) => `<li class="bd-tk-row"><span class="bd-tk-dot ${esc(t.priority || "")}" title="${esc(__(t.priority || "Medium"))} ${esc(__("priority"))}"></span>
			<div class="bd-tk-main"><a href="${esc(link(t))}">${esc(t.label)} ${esc(t.docname || "")}</a>
				<div class="bd-tk-sub">${opts.team ? `${esc(t.user_name || t.user)} · ` : ""}${esc(t.items ? __("Items: {0}", [t.items]) : __("Whole document"))} · ${esc(__("by {0}", [t.by || ""]))}</div></div>
			<span class="bd-tk-due ${esc(t.due)}">${esc(t.due === "Overdue" ? __("Overdue · {0}", [date(t.date)]) : t.due === "Today" ? __("Due today") : date(t.date))}</span>
			<span class="bd-tk-acts">${opts.done ? `<button class="btn btn-xs btn-default" data-done="${esc(t.name)}">${esc(__("Done"))}</button>` : ""}
			${opts.transfer && window.bd_tasks ? `<button class="btn btn-xs btn-default" data-transfer="${esc(t.name)}">${esc(__("Transfer"))}</button>` : ""}</span></li>`;
		const m = d.my_stats || {};
		const ts = (d.team && d.team.stats) || {};
		if (!(d.mine || []).length && !ts.open && !ts.unassigned) {
			host.innerHTML = `<div class="bd-section-label">${esc(d.track ? __("Tasks & team") : __("My tasks"))}</div>
				<div class="bd-card bd-tk-allclear">${'<span class="bd-ico">' + icon("circle-check") + "</span>"}<div><b>${esc(__("All caught up"))}</b>
				<div><span>${esc(d.track ? __("No open tasks, and no approved requisition is waiting for an owner. New requisitions to assign appear here.")
					: __("No open tasks. Work assigned to you appears here."))}</span></div></div></div>`;
			return;
		}
		const pick = (t) => filter === "all" || (filter === "week" ? ["Today", "This week"].includes(t.due) : t.due === filter);
		const mine = (d.mine || []).filter(pick);
		const seg = `<div class="bd-tk-seg">${TK_FILTERS.map(([k, l]) => `<button data-f="${k}" class="${k === filter ? "on" : ""}">${esc(__(l))}</button>`).join("")}</div>`;
		const my_card = (span) => `<div class="bd-card bd-panel ${span}">${panel_head(__("My tasks"), seg)}
			${mine.length ? `<ul class="bd-tk-list">${mine.slice(0, 12).map((t) => row(t, { done: true })).join("")}</ul>`
				+ (mine.length > 12 ? `<a class="bd-mini" href="/desk/todo?status=Open&allocated_to=${encodeURIComponent(frappe.session.user)}">${esc(__("All {0} tasks", [mine.length]))}</a>` : "")
				: empty(filter === "all" ? __("No open tasks. New assignments will appear here.") : __("Nothing in this view."))}</div>`;
		const stages = {};
		(d.mine || []).forEach((t) => { stages[t.label] = (stages[t.label] || 0) + 1; });
		let html = `<div class="bd-section-label">${esc(d.track ? __("Tasks & team") : __("My tasks"))}</div>`;
		if (!d.track) {
			html += `<div class="bd-tk-stats">${stat(m.open, __("Open tasks"), "violet", me_todo({ status: "Open" }))}
				${stat(m.overdue, __("Overdue"), m.overdue ? "red" : "", me_todo({ status: "Open", date: ["<", today] }))}
				${stat(m.today, __("Due today"), m.today ? "amber" : "", me_todo({ status: "Open", date: today }))}
				${stat(m.week, __("Due this week"), "", me_todo({ status: "Open", date: ["Between", [today, week_end]] }))}
				${stat(m.done_month, __("Completed this month"), "green", me_todo({ status: "Closed", modified: [">=", month] }))}
				${stat(m.on_time == null ? null : m.on_time + "%", __("On time (this month)"), "green", me_todo({ status: "Closed", modified: [">=", month] }))}</div>
				<div class="bd-tk-grid">${my_card("bd-tk-s8")}
				<div class="bd-card bd-panel bd-tk-s4">${panel_head(__("Workload"))}
					<div class="bd-tk-chips">${Object.entries(stages).map(([k, v]) => `<span class="bd-tk-chip"><b>${v}</b> ${esc(k)}</span>`).join("") || `<span class="bd-tk-sub">${esc(__("No open work"))}</span>`}</div>
					<div class="bd-tk-chips"><span class="bd-tk-chip"><b>${m.high || 0}</b> ${esc(__("high priority"))}</span><span class="bd-tk-chip"><b>${m.overdue || 0}</b> ${esc(__("overdue"))}</span></div>
					<p class="bd-tk-sub" style="white-space:normal;margin-top:12px">${esc(__("Tasks are given by the Purchase Head. Open a task to work on the document; press Done when your part is finished."))}</p></div></div>`;
		} else {
			const t = d.team, s = t.stats;
			const all_open = t.open_tasks || t.overdue;
			const team_pick = (k) => all_open.filter((x) => k === "all" || (k === "week" ? ["Overdue", "Today", "This week"].includes(x.due) : x.due === k));
			const tf = host.__bd_tf || (team_pick("Overdue").length ? "Overdue" : "all");
			const max = Math.max(1, ...t.people.map((p) => p.open + p.done30));
			const active = t.people.filter((p) => p.open || p.done30), idle = t.people.filter((p) => !p.open && !p.done30);
			const idle_line = idle.length ? `<div class="bd-tk-idle"><span>${esc(__("No tasks right now:"))}</span>${idle.map((p) =>
				`<a class="bd-tk-chip bd-tk-person" href="/desk/todo?allocated_to=${encodeURIComponent(p.user)}">${frappe.avatar(p.user, "avatar-xs")} ${esc(p.name)}</a>`).join("")}</div>` : "";
			const ppl = active.length ? `<div class="bd-tk-scroll"><table class="bd-tk-table"><tr><th>${esc(__("Person"))}</th><th>${esc(__("Open"))}</th><th>${esc(__("Overdue"))}</th>
				<th>${esc(__("This week"))}</th><th>${esc(__("Done (30 days)"))}</th><th>${esc(__("On time"))}</th><th>${esc(__("Avg days"))}</th><th>${esc(__("Load"))}</th></tr>
				${active.map((p) => `<tr><td><a class="bd-tk-person" href="/desk/todo?status=Open&allocated_to=${encodeURIComponent(p.user)}">${frappe.avatar(p.user, "avatar-xs")} ${esc(p.name)}</a></td>
				<td>${p.open}</td><td>${p.overdue ? `<b style="color:#d64545">${p.overdue}</b>` : 0}</td><td>${p.week}</td><td>${p.done30}</td>
				<td>${p.on_time == null ? "–" : p.on_time + "%"}</td><td>${p.avg_days == null ? "–" : p.avg_days}</td>
				<td><div class="bd-tk-load" title="${esc(__("{0} open, {1} done", [p.open, p.done30]))}"><i style="width:${100 * (p.open - p.overdue) / max}%;background:#d9822b"></i><i style="width:${100 * p.overdue / max}%;background:#d64545"></i><i style="width:${100 * p.done30 / max}%;background:#1e8449"></i></div></td></tr>`).join("")}</table></div>`
				+ idle_line : (idle_line || empty(__("No purchase users yet.")));
			const wmax = Math.max(1, ...t.weeks.map((w) => Math.max(w.assigned, w.done)));
			const weeks = `<div class="bd-tk-weeks">${t.weeks.map((w) => `<div class="bd-tk-week" title="${esc(__("{0}: {1} assigned, {2} done", [w.label, w.assigned, w.done]))}">
				<i style="height:${(100 * w.assigned) / wmax}%;background:#a99bd1"></i><i style="height:${(100 * w.done) / wmax}%;background:#1e8449"></i><span>${esc(w.label)}</span></div>`).join("")}</div>
				<div class="bd-tk-legend"><span><b style="background:#a99bd1"></b>${esc(__("Assigned"))}</span><span><b style="background:#1e8449"></b>${esc(__("Completed"))}</span></div>`;
			html += `<div class="bd-tk-stats">${stat(s.open, __("Team open tasks"), "violet", team_todo({ status: "Open" }))}
				${stat(s.overdue, __("Overdue"), s.overdue ? "red" : "", team_todo({ status: "Open", date: ["<", today] }))}
				${stat(s.week, __("Due this week"), "amber", team_todo({ status: "Open", date: ["Between", [today, week_end]] }))}
				${stat(s.done30, __("Completed (30 days)"), "green", team_todo({ status: "Closed", modified: [">=", d30] }))}
				${stat(s.on_time == null ? null : s.on_time + "%", __("On time (30 days)"), "green", team_todo({ status: "Closed", modified: [">=", d30] }))}
				${stat(s.unassigned, __("Approved, not assigned"), s.unassigned ? "amber" : "", go("Material Request", { name: ["in", t.unassigned_names && t.unassigned_names.length ? t.unassigned_names : ["-"]] }))}
				${stat(s.by_me, __("Assigned by me, open"), "", team_todo({ status: "Open", assigned_by: frappe.session.user }))}</div>
				<div class="bd-tk-grid">
				<div class="bd-card bd-panel bd-tk-s12">${panel_head(__("Team workload"), `<span class="bd-panel-sub">${esc(__("Open now · last 30 days"))}</span>`)}${ppl}</div>
				<div class="bd-card bd-panel bd-tk-s6">${panel_head(__("Team tasks"), `<div class="bd-tk-seg">${[["Overdue", __("Overdue")], ["week", __("This week")], ["all", __("All open")]].map(([k, l]) =>
						`<button data-tf="${k}" class="${k === tf ? "on" : ""}">${esc(l)} <b>${team_pick(k).length}</b></button>`).join("")}</div>`)}
					${team_pick(tf).length ? `<ul class="bd-tk-list">${team_pick(tf).map((x) => row(x, { team: true, transfer: true })).join("")}</ul>`
						: empty(tf === "Overdue" ? __("Nothing overdue. Well done, team.") : __("No open tasks in this view."))}</div>
				<div class="bd-card bd-panel bd-tk-s6">${panel_head(__("Approved requisitions to assign"), `<span class="bd-panel-sub">${esc(__("{0} waiting", [s.unassigned]))}</span>`)}
					${t.unassigned.length ? `<ul class="bd-tk-list">${t.unassigned.map((u) => `<li class="bd-tk-row"><span class="bd-tk-dot ${u.urgent ? "High" : "Low"}"></span>
						<div class="bd-tk-main"><a href="${esc(frappe.utils.get_form_link("Material Request", u.name))}">${esc(u.name)}</a><div class="bd-tk-sub">${esc(u.title || "")} · ${esc(u.company || "")}</div></div>
						<span class="bd-tk-due">${esc(__("needed {0}", [date(u.date)]))}</span>
						<span class="bd-tk-acts"><a class="btn btn-xs btn-primary" href="${esc(frappe.utils.get_form_link("Material Request", u.name))}">${esc(__("Assign"))}</a></span></li>`).join("")}</ul>`
						: empty(__("Every approved requisition has an owner."))}</div>
				${(d.mine || []).length ? my_card("bd-tk-s7") : ""}
				<div class="bd-card bd-panel ${(d.mine || []).length ? "bd-tk-s5" : "bd-tk-s7"}">${panel_head(__("Assigned vs completed"), `<span class="bd-panel-sub">${esc(__("Last 6 weeks"))}</span>`)}<div class="bd-tk-chart">${weeks}
					<div class="bd-tk-chips">${t.by_doc.map((b) => `<span class="bd-tk-chip"><b>${b.count}</b> ${esc(b.label)}</span>`).join("")}</div></div></div>
				${(d.mine || []).length ? "" : `<div class="bd-card bd-panel bd-tk-s5">${panel_head(__("Open work by stage"), `<span class="bd-panel-sub">${esc(__("{0} open", [s.open]))}</span>`)}
					${t.by_doc.length ? `<ul class="bd-tk-list">${t.by_doc.map((b) => `<li class="bd-tk-row"><div class="bd-tk-main"><b>${esc(b.label)}</b>
						<div class="bd-tk-load" style="margin-top:6px"><i style="width:${(100 * b.count) / Math.max(1, s.open)}%;background:var(--bd-accent)"></i></div></div>
						<span class="bd-tk-due">${b.count}</span></li>`).join("")}</ul>` : empty(__("No open work."))}
					<div class="bd-tk-chips" style="margin-top:auto;padding-top:12px"><span class="bd-tk-chip"><b>${s.week}</b> ${esc(__("due this week"))}</span>
						<span class="bd-tk-chip"><b>${s.unassigned}</b> ${esc(__("waiting for an owner"))}</span></div></div>`}
				${(t.suppliers_pending || []).length ? `<div class="bd-card bd-panel bd-tk-s12">${panel_head(__("Suppliers to approve"), `<span class="bd-panel-sub">${esc(__("{0} waiting · added from RFQs", [t.suppliers_pending.length]))}</span>`)}
					<ul class="bd-tk-list">${t.suppliers_pending.map((p) => `<li class="bd-tk-row"><span class="bd-tk-dot Medium"></span>
						<div class="bd-tk-main"><a href="${esc(frappe.utils.get_form_link("Supplier", p.name))}">${esc(p.supplier_name)}</a>
						<div class="bd-tk-sub">${esc(__("Added by {0}", [p.added_by]))}${p.from ? ` · ${esc(p.from)}` : ""}${p.email ? ` · ${esc(p.email)}` : ""}${p.mobile ? ` · ${esc(p.mobile)}` : ""}</div></div>
						<span class="bd-tk-due">${esc(frappe.datetime.str_to_user(p.creation).slice(0, 16))}</span>
						<span class="bd-tk-acts"><button class="btn btn-xs btn-primary" data-sup-ok="${esc(p.name)}">${esc(__("Approve"))}</button>
						<button class="btn btn-xs btn-default" data-sup-no="${esc(p.name)}">${esc(__("Reject"))}</button></span></li>`).join("")}</ul></div>` : ""}</div>`;
		}
		host.innerHTML = html;
		host.querySelectorAll(".bd-tk-seg button").forEach((b) => b.addEventListener("click", () => render_tasks(home, host, d, b.dataset.f)));
		host.querySelectorAll(".bd-tk-stat[data-go]").forEach((c) => {
			const open = () => {
				const g = JSON.parse(c.dataset.go);
				frappe.route_options = g.opts;
				frappe.set_route("List", g.doctype);
			};
			c.addEventListener("click", open);
			c.addEventListener("keydown", (e) => { if (e.key === "Enter") open(); });
		});
		host.querySelectorAll("[data-done]").forEach((b) => b.addEventListener("click", () => {
			frappe.xcall("bigdaddy_hospitality.procurement.assignments.complete_my_task", { todo: b.dataset.done }).then(() => {
				frappe.show_alert({ message: __("Task completed"), indicator: "green" });
				load_tasks(home);
			});
		}));
		host.querySelectorAll("[data-sup-ok],[data-sup-no]").forEach((b) => b.addEventListener("click", () => {
			if (window.bd_supplier_decide) window.bd_supplier_decide(b.dataset.supOk || b.dataset.supNo, b.dataset.supOk ? "Approve" : "Reject", () => load_tasks(home));
		}));
		host.querySelectorAll("[data-tf]").forEach((b) => b.addEventListener("click", () => { host.__bd_tf = b.dataset.tf; render_tasks(home, host, d, filter); }));
		host.querySelectorAll("[data-transfer]").forEach((b) => b.addEventListener("click", () => {
			const t = ((d.team && (d.team.open_tasks || d.team.overdue)) || []).find((x) => x.name === b.dataset.transfer);
			if (t && window.bd_tasks) window.bd_tasks.transfer({ reload_doc: () => load_tasks(home) }, t);
		}));
	}

	function load_operations(home, period) {
		frappe.call({ method: "bigdaddy_hospitality.api.home_operations", args: { period, ...period_args() }, type: "GET" }).then((r) => {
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
				const seg = d.period === "range" ? `<span class="bd-panel-sub">${esc(period_text())}</span>`
					: `<div class="bd-seg" role="group" aria-label="${esc(__("Period"))}">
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
						posting_date: d.period === "range" ? [["between", [d.from_date, d.to_date]]]
							: [["Timespan", d.period === "today" ? "today" : "this month"]] })));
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
				panels.items.innerHTML = panel_head(__("Top selling items"), `<span class="bd-panel-sub">${esc(d.period === "range" ? period_text() : __("This month"))}</span>`) + (d.top_items.length
					? `<table class="bd-table"><tbody>${d.top_items.map((i) => `<tr class="bd-click" data-href="/desk/item/${encodeURIComponent(i.code)}"><td>${esc(i.item)}</td>
						<td class="num muted">${esc(format_number(i.qty, null, 0))} ${esc(__("qty"))}</td>
						<td class="num">${esc(money(i.amount, cur))}</td></tr>`).join("")}</tbody></table>`
					: empty(d.period === "range" ? __("No sales in this period.") : __("No sales this month yet.")));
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

	function load_charts(grid, key, cards_el, source) {
		const req = source || { method: "bigdaddy_hospitality.api.home_tab", args: { tab: key, ...period_args() } };
		frappe.call({ method: req.method, args: req.args, type: "GET" }).then((r) => {
			const d = (r && r.message) || {};
			if (cards_el) {
				cards_el.innerHTML = (d.cards || []).map((c) => `<div class="bd-card bd-kpi bd-click" role="link" tabindex="0" data-card="${esc(c.name)}">
					<div class="bd-kpi-label">${esc(__(c.label))}</div>
					<div class="bd-kpi-value" style="color:${esc(c.color || "var(--bd-text)")}">${esc(c.currency ? money(c.value, c.currency) : format_number(c.value, null, 0))}</div></div>`).join("");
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
		grid.innerHTML = kpis.map((k, i) => `
			<a class="bd-card bd-kpi" href="${esc(k.route)}" data-i="${i}">
				<div class="bd-kpi-top"><span class="bd-ico">${icon(k.icon)}</span><span class="bd-kpi-label">${esc(__(k.label))}</span></div>
				<div class="bd-kpi-value">${esc(k.currency ? money(k.value, k.currency) : format_number(k.value, null, 0))}</div>
				${delta_html(k)}
			</a>`).join("");
		const r = current_range();
		grid.querySelectorAll("a.bd-kpi").forEach((a) => {
			const k = kpis[+a.dataset.i];
			if (!r || !k || !k.date_field || !k.doctype || k.doctype === "GL Entry") return;
			a.addEventListener("click", (e) => {
				e.preventDefault();
				const opts = {};
				for (const [f, v] of Object.entries(k.filters || {})) opts[f] = Array.isArray(v) ? [v] : v;
				opts[k.date_field] = [["between", [r[0], r[1]]]];
				open_list(k.doctype, opts);
			});
		});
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
			panel.onclick = (e) => {
				const i = point_index(e.target);
				const field = trend.date_field || "posting_date";
				const opts = {};
				if (trend.doctype !== "Activity Log") opts.docstatus = 1;
				for (const [k, v] of Object.entries(trend.scope || {})) opts[k] = Array.isArray(v) ? [v] : v;
				const ranges = trend.ranges || (trend.dates || []).map((d) => [d, d]);
				const hit = i !== null && ranges[i];
				opts[field] = hit ? [["between", hit]]
					: [["between", [ranges[0][0], ranges[ranges.length - 1][1]]]];
				open_list(trend.doctype || "Sales Invoice", opts);
			};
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

	// ---------- period filter on the Big Daddy dashboard pages ----------
	// "Live" keeps Frappe's own widgets as they are. Any other period hides them and shows the same
	// cards and charts re-filtered to that period (api.dashboard_widgets), clicks included.
	function bd_dashboard_name() {
		try {
			const route = (frappe.router && frappe.get_route()) || [];
			return route[0] === "Workspaces" && BD_DASHBOARDS.includes(route[1]) ? route[1] : null;
		} catch (e) { return null; }
	}
	// Purchase Dashboard: the Control Tower block below the dashboard's own cards and charts (one Procurement dashboard)
	function enhance_dashboard_control_tower() {
		const ws = bd_dashboard_name();
		document.querySelectorAll(".bd-ct-dash").forEach((el) => { if (ws !== "Purchase Dashboard" || !el.isConnected) el.remove(); });
		if (ws !== "Purchase Dashboard" || !window.bd_control_tower || !can_read("BD Control Tower PO")) return;
		const editor = document.querySelector("#page-Workspaces .layout-main-section .editor-js-container");
		if (!editor || document.querySelector(".bd-ct-dash")) return;
		const host = document.createElement("section");
		host.className = "bd-ct-dash";
		editor.after(host);
		window.bd_control_tower.mount(host);
	}

	function enhance_dashboard_period() {
		const ws = bd_dashboard_name();
		document.querySelectorAll(".bd-dper").forEach((el) => { if (el.dataset.ws !== ws || !el.isConnected) el.remove(); });
		if (!ws) { document.body.classList.remove("bd-dper-on"); return; }
		const editor = document.querySelector("#page-Workspaces .layout-main-section .editor-js-container");
		if (!editor) return;
		const tabs_widget = editor.querySelector(".custom-block-widget-box");
		const tabs_block = tabs_widget ? tabs_widget.closest(".ce-block") : null;
		// (CSS here is this file's stylesheet text, not window.CSS: match on the data attribute instead)
		let box = [...document.querySelectorAll(".bd-dper")].find((el) => el.dataset.ws === ws);
		if (!box) {
			box = document.createElement("section");
			box.className = "bd-dper";
			box.dataset.ws = ws;
			box.innerHTML = '<div class="bd-period" role="group"></div><div class="bd-dper-body"></div>';
			if (tabs_block) tabs_block.after(box);
			else editor.parentNode.insertBefore(box, editor);
			paint_dashboard_period(box);
		} else if (tabs_block && box.previousElementSibling !== tabs_block) {
			tabs_block.after(box); // the tabs block rendered after us: sit right below it
		}
	}
	function paint_dashboard_period(box) {
		const ws = box.dataset.ws;
		render_period(box, () => paint_dashboard_period(box));
		const r = current_range();
		document.body.classList.toggle("bd-dper-on", !!r);
		const body = box.querySelector(".bd-dper-body");
		const key = r ? r.join("|") : "";
		if (body.dataset.key === key) return;
		body.dataset.key = key;
		if (!r) { body.innerHTML = ""; return; }
		body.innerHTML = `<div class="bd-tab-cards">${'<div class="bd-card bd-kpi is-loading"><div class="bd-kpi-value"></div></div>'.repeat(4)}</div>
			<div class="bd-grid12"><div class="bd-skel" style="grid-column: span 12"></div></div>
			<div class="bd-dper-note">${esc(__("Showing {0}. Balances such as receivables and stock value are as of today.", [period_text()]))}</div>`;
		load_charts(body.querySelector(".bd-grid12"), null, body.querySelector(".bd-tab-cards"),
			{ method: "bigdaddy_hospitality.api.dashboard_widgets", args: { workspace: ws, from_date: r[0], to_date: r[1] } });
	}

	// ---------- Big Daddy header on ERPNext workspaces ----------
	// ERPNext's own pages stay untouched; this adds live cards and charts from the matching Big Daddy
	// department dashboard (Number Cards / Dashboard Charts in the DB, filtered by the user's permissions).
	const R = (ic, label, report, dt) => [ic, label, report_url(report), dt];
	const ERP_WORKSPACES = {
		Accounting: {
			tab: "finance", eyebrow: "Accounts", title: "Finance & Accounting",
			sub: "Live figures from your books. Click any card or chart to see the entries behind it.",
			create: [["file-plus", "Sales Invoice"], ["receipt-text", "Purchase Invoice"], ["wallet", "Payment Entry"], ["book-open", "Journal Entry"]],
			reports: [["network", "Chart of Accounts", "/desk/account/view/tree", "Account"],
				R("book-text", "General Ledger", "General Ledger", "GL Entry"),
				R("scale", "Trial Balance", "Trial Balance", "GL Entry"),
				R("chart-line", "Profit and Loss", "Profit and Loss Statement", "GL Entry"),
				R("landmark", "Balance Sheet", "Balance Sheet", "GL Entry"),
				R("hand-coins", "Accounts Receivable", "Accounts Receivable", "Sales Invoice"),
				R("banknote", "Accounts Payable", "Accounts Payable", "Purchase Invoice")],
		},
		Selling: {
			tab: "sales", eyebrow: "Selling", title: "Sales & Outlets",
			sub: "Today's billing across every outlet. Click any card or chart to see the bills behind it.",
			create: [["file-plus", "Sales Invoice"], ["clipboard-list", "Sales Order"], ["file-text", "Quotation"], ["user-plus", "Customer"]],
			reports: [R("store", "Outlet Sales & Collection", "BD Outlet Sales and Collection", "Sales Invoice"),
				R("moon", "Night Audit", "BD Night Audit", "Sales Invoice"),
				R("book-text", "Sales Register", "Sales Register", "Sales Invoice"),
				R("chart-line", "Sales Analytics", "Sales Analytics", "Sales Invoice"),
				R("indian-rupee", "Gross Profit", "Gross Profit", "Sales Invoice"),
				R("history", "Item-wise Sales History", "Item-wise Sales History", "Sales Order"),
				R("hand-coins", "Accounts Receivable", "Accounts Receivable", "Sales Invoice")],
		},
		Buying: {
			tab: "purchasing", eyebrow: "Procurement", title: "Purchasing",
			sub: "Requisitions, orders and goods received. Click any card or chart to see the documents behind it.",
			create: [["file-plus", "Purchase Order"], ["clipboard-list", "Material Request", "Purchase Requisition", { material_request_type: "Purchase" }], ["package-check", "Purchase Receipt"], ["user-plus", "Supplier"]],
			reports: [R("clipboard-check", "GRN Register", "BD GRN Register", "Purchase Receipt"),
				R("book-text", "Purchase Register", "Purchase Register", "Purchase Invoice"),
				R("chart-line", "Purchase Analytics", "Purchase Analytics", "Purchase Order"),
				R("list-checks", "Purchase Order Analysis", "Purchase Order Analysis", "Purchase Order"),
				R("history", "Item-wise Purchase History", "Item-wise Purchase History", "Purchase Order"),
				R("scale", "Supplier Quotation Comparison", "Supplier Quotation Comparison", "Supplier Quotation"),
				R("banknote", "Accounts Payable", "Accounts Payable", "Purchase Invoice")],
		},
		Stock: {
			tab: "stores", eyebrow: "Stores", title: "Stores & Inventory",
			sub: "Stock value, indents and issues across every location. Click any card or chart to see the details.",
			create: [["arrow-left-right", "Stock Entry"], ["clipboard-list", "Material Request", "Material Indent", { material_request_type: "Material Transfer" }], ["package-check", "Purchase Receipt"], ["package-plus", "Item"]],
			reports: [R("clipboard-check", "Indent Register", "BD Indent Register", "Material Request"),
				R("boxes", "Stock Balance", "Stock Balance", "Item"),
				R("book-text", "Stock Ledger", "Stock Ledger", "Stock Ledger Entry"),
				R("chart-line", "Stock Analytics", "Stock Analytics", "Item"),
				R("hourglass", "Stock Ageing", "Stock Ageing", "Item"),
				R("layers", "Stock Projected Qty", "Stock Projected Qty", "Bin"),
				R("triangle-alert", "Item Shortage Report", "Item Shortage Report", "Bin")],
		},
		Manufacturing: {
			eyebrow: "Manufacturing", title: "Manufacturing", sub: "Bills of materials, work orders and production.",
			create: [["file-plus", "Work Order"], ["layers", "BOM"], ["clipboard-list", "Job Card"]],
			reports: [R("calendar-range", "Production Planning", "Production Planning Report", "Work Order"),
				R("list-checks", "Work Order Summary", "Work Order Summary", "Work Order"),
				R("timer", "Downtime Analysis", "Downtime Analysis", "Downtime Entry")],
		},
		Projects: {
			eyebrow: "Projects", title: "Projects", sub: "Projects, tasks and time spent.",
			create: [["file-plus", "Project"], ["list-checks", "Task"], ["timer", "Timesheet"]],
			reports: [R("chart-line", "Project Summary", "Project Summary", "Project"),
				R("calendar-range", "Daily Timesheet Summary", "Daily Timesheet Summary", "Timesheet"),
				R("indian-rupee", "Timesheet Billing Summary", "Timesheet Billing Summary", "Timesheet")],
		},
		Assets: {
			eyebrow: "Assets", title: "Assets", sub: "Everything the business owns, where it is and what it is worth.",
			create: [["file-plus", "Asset"], ["arrow-left-right", "Asset Movement"], ["wrench", "Asset Repair"]],
			reports: [R("book-text", "Fixed Asset Register", "Fixed Asset Register", "Asset"),
				R("chart-line", "Asset Depreciation Ledger", "Asset Depreciation Ledger", "Asset"),
				R("history", "Asset Activity", "Asset Activity", "Asset")],
		},
		Quality: {
			eyebrow: "Quality", title: "Quality", sub: "Inspections, goals and non-conformances.",
			create: [["file-plus", "Quality Inspection"], ["triangle-alert", "Non Conformance"], ["target", "Quality Goal"]],
			reports: [R("list-checks", "Quality Inspection Summary", "Quality Inspection Summary", "Quality Inspection")],
		},
		Support: {
			eyebrow: "Support", title: "Support", sub: "Issues raised and how quickly they are answered.",
			create: [["file-plus", "Issue"], ["shield-check", "Warranty Claim"]],
			reports: [R("list-checks", "Issue Summary", "Issue Summary", "Issue"),
				R("timer", "First Response Time", "First Response Time for Issues", "Issue")],
		},
	};
	let allowed_tabs = null;
	const get_allowed_tabs = () => (allowed_tabs = allowed_tabs || frappe.call({ method: "bigdaddy_hospitality.api.home_tabs", type: "GET" })
		.then((r) => ((r && r.message) || []).map((t) => t.key)).catch(() => []));

	// ERPNext dashboard pages (Dashboard doctype) -> the workspace config whose header they share
	const ERP_DASHBOARDS = { Accounts: "Accounting", Payments: "Accounting", Selling: "Selling", Buying: "Buying",
		Stock: "Stock", Manufacturing: "Manufacturing", Project: "Projects", Asset: "Assets", CRM: null };

	function erp_target() {
		let route = [];
		try { route = (frappe.router && frappe.get_route()) || []; } catch (e) { return null; }
		if (route[0] === "Workspaces") {
			const name = route[route.length - 1];
			const cfg = ERP_WORKSPACES[name];
			if (!cfg) return null;
			const host = document.querySelector("#page-Workspaces .layout-main-section");
			return { kind: "ws", key: "ws:" + name, name, cfg, host, before: host && host.querySelector(".editor-js-container") };
		}
		if (route[0] === "dashboard-view" && route[1] in ERP_DASHBOARDS) {
			const name = route[1], ws = ERP_DASHBOARDS[name];
			const cfg = (ws && ERP_WORKSPACES[ws]) || { eyebrow: name, title: name, sub: "", create: [], reports: [] };
			const host = document.querySelector("#page-dashboard-view .dashboard");
			return { kind: "dash", key: "dash:" + name, name, ws, cfg, host, before: host && host.querySelector(".dashboard-graph") };
		}
		return null;
	}

	const placeholder_cards = (n) => '<div class="bd-card bd-kpi is-loading"><div class="bd-kpi-value"></div></div>'.repeat(n);

	// Reports & setup tab of the Procurement home: our own reports and registers first, each with what it answers
	function procurement_reports() {
		const ct = (view) => `/desk/query-report/BD%20Purchase%20Control%20Tower?view=${encodeURIComponent(view)}`;
		const groups = [
			[__("Control Tower views"), "radar", [
				["file-text", __("PO register"), __("Delivery and payment status"), ct("PO Register"), "BD Control Tower PO"],
				["wallet", __("Payment advice"), __("Bills to pay, with due dates"), ct("Payment Advice"), "BD Control Tower PO"],
				["hourglass", __("Payment ageing"), __("Outstanding by days overdue"), ct("Payment Ageing"), "BD Control Tower PO"],
				["triangle-alert", __("Overdue deliveries"), __("Goods past the expected date"), ct("Overdue Deliveries"), "BD Control Tower PO"],
				["phone-call", __("Follow-ups due"), __("Suppliers to chase today"), ct("Follow-ups Due"), "BD Control Tower PO"],
				["coins", __("Currency-wise"), __("Orders in each currency"), ct("Currency-wise"), "BD Control Tower PO"],
				["users", __("Buyer-wise"), __("Totals per buyer"), ct("Buyer-wise"), "BD Control Tower PO"],
				["building-2", __("Department-wise"), __("Totals per department"), ct("Department-wise"), "BD Control Tower PO"]]],
			[__("Registers"), "book-open", [
				["shopping-cart", __("PO tracker"), __("One row per order, kept in step with the ERP"), "/desk/bd-control-tower-po", "BD Control Tower PO"],
				["clipboard-list", __("PR register"), __("Requisition lines: ordered, received, pending"), "/desk/bd-control-tower-pr", "BD Control Tower PR"],
				["file-check", __("Vendor contracts"), __("Contracts, validity and expiry"), "/desk/bd-vendor-contract", "BD Vendor Contract"],
				["badge-percent", __("Rate contracts"), __("Agreed item rates per supplier"), "/desk/bd-rate-contract", "BD Rate Contract"],
				["store", __("Suppliers"), __("Supplier master with GST and MSME details"), "/desk/supplier", "Supplier"]]],
			[__("Procurement reports"), "chart-column", [
				["timer", __("Requisition timeline"), __("Each requisition from raised to received"), "/desk/query-report/BD%20Requisition%20Timeline", "Material Request"],
				["zap", __("Direct purchase orders"), __("POs raised without a comparison, and why"), "/desk/query-report/BD%20Direct%20Purchase%20Orders", "Purchase Order"],
				["calendar-clock", __("Procurement ageing"), __("How long documents wait at each step"), "/desk/query-report/BD%20Procurement%20Aging", "Material Request"],
				["award", __("Team performance"), __("Speed and volume per buyer"), "/desk/query-report/BD%20Procurement%20Team%20Performance", "Purchase Order"],
				["package-check", __("GRN register"), __("Goods received, line by line"), "/desk/query-report/BD%20GRN%20Register", "Purchase Receipt"]]],
		];
		const html = groups.map(([title, ic, links]) => {
			const ok = links.filter((l) => can_read(l[4]) && report_ok(String(l[3]).split("?")[0]));
			if (!ok.length) return "";
			return `<div class="bd-card bd-rep-g"><div class="bd-rep-h">${icon(ic)}<span>${esc(title)}</span><span class="bd-rep-n">${ok.length}</span></div>
				<div class="bd-rep-list">${ok.map(([i, label, sub, url]) => `<a class="bd-rep-a" href="${esc(url)}"><span class="bd-rep-i">${icon(i)}</span>
					<span class="bd-rep-t"><b>${esc(label)}</b><span>${esc(sub)}</span></span><span class="bd-rep-go">&rsaquo;</span></a>`).join("")}</div></div>`;
		}).join("");
		return html ? `<div class="bd-section-label" data-pane="reports">${esc(__("Procurement reports & registers"))}</div><div class="bd-rep" data-pane="reports">${html}</div>` : "";
	}

	function enhance_erp_pages() {
		const t = erp_target();
		document.body.classList.toggle("bd-wsx-on", !!t && t.kind === "ws");
		document.body.classList.toggle("bd-dbx-on", !!t && t.kind === "dash");
		// Procurement home: ERPNext's own setup checklist, donut and number cards repeat (and disagree with) the figures above
		document.body.classList.toggle("bd-ws-buying", !!t && t.kind === "ws" && t.name === "Buying" && can_read("BD Control Tower PO"));
		document.querySelectorAll(".bd-wsx").forEach((el) => { if (!t || el.dataset.key !== t.key) el.remove(); });
		// display names of workspaces (the route stays /desk/<workspace>)
		const shown = t && t.kind === "ws" && { Buying: __("Procurement"), Stock: __("Stores") }[t.name];
		if (shown) {
			document.querySelectorAll(".es-breadcrumbs__label, #page-Workspaces .page-head .title-text").forEach((el) => {
				if (el.children.length === 0 && el.textContent.trim() === t.name) el.textContent = shown;
			});
			if (document.title !== shown) document.title = shown;
		}
		if (!t || !t.before || t.host.querySelector(`.bd-wsx[data-key="${t.key}"]`)) return;

		const { cfg } = t;
		const dash = t.kind === "dash";
		const el = document.createElement("section");
		el.className = "bd-wsx" + (dash ? " bd-dbx" : "");
		el.dataset.key = t.key;
		t.host.insertBefore(el, t.before);
		const company = frappe.defaults.get_default("company") || "";
		const today = new Date().toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
		const create = (cfg.create || []).filter(([, dt]) => can_create(dt));
		const reports = (cfg.reports || []).filter((r) => can_read(r[3]) && report_ok(r[2]));
		const snapshot = dash && cfg.tab === "finance" && can_read("GL Entry");
		const eyebrow = dash ? `${__("Dashboard")} · ${__(cfg.eyebrow)}` : __(cfg.eyebrow);
		// Procurement home: one page, in tabs (client, 1 Dec 2026) - Overview, Analytics, Action items, Tasks, Reports & setup
		const tabbed = !dash && cfg.tab === "purchasing" && can_read("BD Control Tower PO");
		const PANES = [["overview", __("Overview")], ["analytics", __("Analytics")], ["suppliers", __("Suppliers")], ["payments", __("Payments")],
			["advances", __("Advances & billing")], ["action", __("Action items")], ["tasks", __("Tasks")], ["reports", __("Reports & setup")]];
		let pane = "overview";
		try { const k = localStorage.getItem("bd-buying-tab"); if (PANES.some(([x]) => x === k)) pane = k; } catch (e) { /* private window */ }
		// Workspace pages greet the person ("Good morning, Angaraj"); the module name moves into the line below.
		const who = (frappe.session.user_fullname || "").trim() || __("there");
		const title = dash ? __("{0} dashboard", [__(cfg.title)]) : `${greeting()}, ${who}`;
		const sub = dash ? __("Key figures, trends and ageing in one place. Click any card or chart to see the entries behind it.")
			: [__(cfg.title), __(cfg.sub)].filter(Boolean).join(" - ");
		el.innerHTML = `
			<div class="bd-hero">
				<div class="bd-hero-text">
					<div class="bd-hero-eyebrow">${esc(eyebrow)}${company ? " · " + esc(company) : ""} · ${esc(today)}</div>
					<h1>${esc(title)}</h1>
					${sub ? `<p>${esc(sub)}</p>` : ""}
					${create.length || (dash && t.ws) ? `<div class="bd-head-actions">${create.map(([ic, dt, label, opts], i) =>
						`<button type="button" class="bd-btn${i ? "" : " primary"}" data-new="${esc(dt)}" data-opts="${esc(JSON.stringify(opts || {}))}">${icon(i ? ic : "plus")}${esc(__(label || dt))}</button>`).join("")}
						${dash && t.ws ? `<button type="button" class="bd-btn" data-ws="${esc(t.ws)}">${icon("layout-dashboard")}${esc(__("{0} workspace", [__(cfg.eyebrow)]))}</button>` : ""}</div>` : ""}
					${reports.length ? `<div class="bd-wsx-reports"><span class="lbl">${esc(__("Reports"))}</span>${reports.map(([ic, label, url]) =>
						`<a href="${esc(url)}">${icon(ic)}${esc(__(label))}</a>`).join("")}</div>` : ""}
				</div>
				<div class="bd-hero-emblem" role="img" aria-label="Big Daddy"></div>
			</div>
			${tabbed ? `<div class="bd-tabs bd-wsx-tabs" role="tablist" aria-label="${esc(__("Procurement"))}">${PANES.map(([k, label]) =>
				`<button type="button" role="tab" class="bd-tab${k === pane ? " active" : ""}" data-pane-btn="${k}" aria-selected="${k === pane}">${esc(label)}</button>`).join("")}</div>` : ""}
			${snapshot ? `<div class="bd-dbx-snap">
				<div class="bd-tab-head"><div class="bd-section-label">${esc(__("Financial position"))}</div><span class="bd-dbx-fy"></span></div>
				<div class="bd-kpis bd-snap-cards">${placeholder_cards(4)}</div>
			</div>` : ""}
			${cfg.tab ? `<div class="bd-wsx-live${cfg.tab === "purchasing" && can_read("BD Control Tower PO") ? " cards-only" : ""}"${tabbed ? ' data-pane="overview"' : ""} hidden>
				<div class="bd-tab-head"><div class="bd-section-label">${esc(__(dash ? "Big Daddy at a glance" : "At a glance"))}</div>
					${!tabbed && DASH[cfg.tab] && (!frappe.workspaces || frappe.workspaces[DASH[cfg.tab]]) ? `<a class="bd-link" href="/desk/${esc(DASH[cfg.tab])}">${esc(__("Open full dashboard"))} &rarr;</a>` : ""}</div>
				<div class="bd-tab-cards">${placeholder_cards(4)}</div>
				<div class="bd-grid12"><div class="bd-skel" style="grid-column: span 12"></div></div>
			</div>` : ""}
			${cfg.tab === "purchasing" && can_read("BD Control Tower PO") ? `<div class="bd-ct-host"></div>` : ""}
			${!dash && cfg.tab === "purchasing" ? `<div class="bd-tasks-host"${tabbed ? ' data-pane="tasks"' : ""}></div>` : ""}
			${tabbed ? procurement_reports() : ""}
			<div class="bd-section-label"${tabbed ? ' data-pane="reports"' : ""}>${esc(dash ? __("Detailed analytics") : cfg.tab === "purchasing" ? (tabbed ? __("ERPNext reports & setup") : __("Reports & setup")) : __("{0} workspace", [__(cfg.eyebrow)]))}</div>`;
		if (tabbed) {
			el.dataset.tabp = pane;
			el.querySelectorAll("[data-pane-btn]").forEach((b) => b.addEventListener("click", () => {
				el.dataset.tabp = b.dataset.paneBtn;
				el.querySelectorAll("[data-pane-btn]").forEach((x) => {
					x.classList.toggle("active", x === b);
					x.setAttribute("aria-selected", x === b);
				});
				try { localStorage.setItem("bd-buying-tab", b.dataset.paneBtn); } catch (e) { /* private window */ }
				// charts drawn while hidden have no width: redraw them
				setTimeout(() => window.dispatchEvent(new Event("resize")), 30);
			}));
		}
		el.querySelectorAll("[data-new]").forEach((b) => b.addEventListener("click", () =>
			frappe.new_doc(b.dataset.new, JSON.parse(b.dataset.opts || "{}"))));
		el.querySelectorAll("[data-ws]").forEach((b) => b.addEventListener("click", () => frappe.set_route("Workspaces", b.dataset.ws)));
		if (snapshot) load_snapshot(el.querySelector(".bd-dbx-snap"));
		if (el.querySelector(".bd-tasks-host")) load_tasks(el); // the task board: my tasks, and the team for the Purchase Head
		// Purchase Control Tower: part of the Procurement home and the Purchase Dashboard, not a separate area
		const ct_host = el.querySelector(".bd-ct-host");
		if (ct_host && window.bd_control_tower) window.bd_control_tower.mount(ct_host);

		const nothing = () => !create.length && !reports.length && !snapshot && !dash;
		if (!cfg.tab) {
			if (nothing()) el.remove();
			return;
		}
		get_allowed_tabs().then((tabs) => {
			if (!el.isConnected) return;
			if (!tabs.includes(cfg.tab)) {
				// nothing to offer this user here: leave ERPNext's page as it is
				const live = el.querySelector(".bd-wsx-live");
				if (live) live.remove();
				if (nothing()) el.remove();
				return;
			}
			const live = el.querySelector(".bd-wsx-live");
			live.hidden = false;
			load_charts(live.querySelector(".bd-grid12"), cfg.tab, live.querySelector(".bd-tab-cards"));
		});
	}

	function load_snapshot(box) {
		frappe.call({ method: "bigdaddy_hospitality.api.finance_snapshot", type: "GET" }).then((r) => {
			const d = (r && r.message) || {};
			const cur = d.currency;
			const pl = report_url("Profit and Loss Statement");
			const cards = [
				["landmark", __("Cash & bank balance"), d.cash_bank, __("As of today"), report_url("General Ledger")],
				["trending-up", __("Income this year"), d.income, d.fiscal_year ? __("Financial year {0}", [d.fiscal_year]) : __("Since {0}", [d.from_date]), pl],
				["trending-down", __("Expenses this year"), d.expense, d.fiscal_year ? __("Financial year {0}", [d.fiscal_year]) : __("Since {0}", [d.from_date]), pl],
				["scale", __("Net profit this year"), d.profit, d.income ? __("{0}% of income", [((d.profit / d.income) * 100).toFixed(1)]) : __("No income posted yet"), pl],
			];
			box.querySelector(".bd-snap-cards").innerHTML = cards.map(([ic, label, v, note, url]) => `
				<a class="bd-card bd-kpi" href="${esc(url)}">
					<div class="bd-kpi-top"><span class="bd-ico">${icon(ic)}</span><span class="bd-kpi-label">${esc(label)}</span></div>
					<div class="bd-kpi-value${v < 0 ? " neg" : ""}">${esc(money(v || 0, cur))}</div>
					<div class="bd-kpi-delta">${esc(note)}</div>
				</a>`).join("");
			box.querySelector(".bd-snap-cards").style.gridTemplateColumns = "repeat(4, minmax(0, 1fr))";
		}).catch(() => box.remove());
	}

	// ---------- Point of Sale: full-screen button (only the POS visible) ----------
	const POS_FULL = "bd-pos-full";
	function on_pos_route() {
		try { return ((frappe.router && frappe.get_route()) || [])[0] === "point-of-sale"; } catch (e) { return false; }
	}
	function set_pos_full(on) {
		document.body.classList.toggle(POS_FULL, on);
		if (on && !document.fullscreenElement && document.documentElement.requestFullscreen) {
			document.documentElement.requestFullscreen().catch(() => {}); // still covers the window if the browser refuses
		} else if (!on && document.fullscreenElement && document.exitFullscreen) {
			document.exitFullscreen().catch(() => {});
		}
		document.querySelectorAll(".bd-pos-full-btn").forEach(paint_pos_btn);
		$(window).trigger("resize"); // let the POS grid re-flow to the new width
	}
	function paint_pos_btn(btn) {
		const on = document.body.classList.contains(POS_FULL);
		btn.innerHTML = `${icon(on ? "minimize" : "maximize")}<span>${esc(on ? __("Exit full screen") : __("Full screen"))}</span>`;
		btn.setAttribute("aria-pressed", on ? "true" : "false");
		btn.title = on ? __("Exit full screen (Esc)") : __("Show only the Point of Sale");
	}
	function enhance_pos() {
		if (!on_pos_route()) {
			if (document.body.classList.contains(POS_FULL)) set_pos_full(false);
			return;
		}
		const actions = document.querySelector("#page-point-of-sale .page-head .page-actions");
		if (!actions || actions.querySelector(".bd-pos-full-btn")) return;
		const btn = document.createElement("button");
		btn.type = "button";
		btn.className = "bd-pos-full-btn";
		paint_pos_btn(btn);
		btn.addEventListener("click", () => set_pos_full(!document.body.classList.contains(POS_FULL)));
		actions.prepend(btn);
	}
	document.addEventListener("fullscreenchange", () => {
		// Esc (or the browser's own exit) leaves full screen: bring the desk back too
		if (!document.fullscreenElement && document.body.classList.contains(POS_FULL)) set_pos_full(false);
	});

	// ---------- Point of Sale: show the finished order as the printed receipt ----------
	function enhance_pos_receipt() {
		if (!on_pos_route()) return;
		const abs = document.querySelector("#page-point-of-sale .past-order-summary .abs-container");
		const pos = window.cur_pos;
		const doc = pos && pos.order_summary && pos.order_summary.doc;
		if (!abs || !abs.offsetParent || !doc || !doc.name) return;
		const key = `${doc.name}:${doc.modified || ""}:${doc.docstatus}`;
		if (abs.dataset.bdReceipt === key) return;
		abs.dataset.bdReceipt = key;
		abs.classList.add("bd-receipt-mode");
		setTimeout(posx_load, 800); // the bill just posted: refresh shift takings
		let box = abs.querySelector(".bd-receipt-box");
		if (!box) {
			box = document.createElement("div");
			box.className = "bd-receipt-box";
			abs.insertBefore(box, abs.querySelector(".summary-btns"));
		}
		box.innerHTML = `<div class="bd-receipt-wait">${esc(__("Preparing receipt…"))}</div>`;
		const print_format = (pos.frm && pos.frm.pos_print_format) || "Big Daddy POS Receipt";
		frappe.call({
			method: "frappe.www.printview.get_html_and_style",
			args: { doc: doc.doctype, name: doc.name, print_format, no_letterhead: 1 },
			freeze: false,
		}).then((r) => {
			if (abs.dataset.bdReceipt !== key) return; // another order was opened meanwhile
			const m = (r && r.message) || {};
			const frame = document.createElement("iframe");
			frame.title = __("Receipt");
			frame.srcdoc = `<!doctype html><html><head><meta charset="utf-8"><style>${m.style || ""}
				html,body{margin:0;background:#fff;min-height:0!important;height:auto!important}.print-format{padding:10px 8px!important;margin:0!important;max-width:none!important;min-height:0!important;height:auto!important;
				box-shadow:none!important;border:0!important}.print-format-gutter{padding:0!important;margin:0!important}</style></head>
				<body><div class="print-format">${m.html || ""}</div></body></html>`;
			frame.addEventListener("load", () => {
				try { const pf = frame.contentDocument.querySelector(".print-format"); frame.style.height = Math.ceil((pf || frame.contentDocument.body).getBoundingClientRect().height) + 6 + "px"; } catch (e) { /* ignore */ }
			});
			box.replaceChildren(frame);
		}).catch(() => {
			// fall back to ERPNext's own summary if the receipt cannot be rendered
			abs.classList.remove("bd-receipt-mode");
			box.remove();
		});
	}

	// ---------- Point of Sale extras: shift bar, category chips, Guest Pass, KOT, shortcut keys ----------
	const posx = { profile: null, info: null, timer: null, clock: null, loading: false };
	const pos_frm = () => (window.cur_pos && window.cur_pos.frm) || null;
	const short_group = (g) => String(g).replace(/\s*\([^)]*\)\s*/g, " ").replace(/\s+-\s+Others$/i, "").trim();
	const hhmm = (d) => (d ? frappe.datetime.str_to_user(d).split(" ").pop().slice(0, 5) : "");

	function posx_load() {
		const frm = pos_frm();
		if (!frm || !frm.doc || !frm.doc.pos_profile) return;
		if (posx.loading) { posx.pending = true; return; } // refresh again once the running one finishes
		posx.loading = true;
		posx.pending = false;
		frappe.call({ method: "bigdaddy_hospitality.api.pos_counter_info", args: { pos_profile: frm.doc.pos_profile }, freeze: false })
			.then((r) => { posx.info = (r && r.message) || null; posx_render(); })
			.catch(() => {})
			.finally(() => { posx.loading = false; if (posx.pending) setTimeout(posx_load, 300); });
	}

	function posx_render() {
		const info = posx.info;
		const bar = document.querySelector("#page-point-of-sale .bd-pos-bar");
		if (bar && info) {
			const cur = info.currency || "INR";
			const pills = [`<span class="bd-pb">${icon("store")}${esc(info.outlet || pos_frm()?.doc?.pos_profile || "")}</span>`];
			if (info.shift_start) {
				pills.push(`<span class="bd-pb shift" title="${esc(__("Shift opened"))}">${icon("clock")}${esc(__("Since {0}", [hhmm(info.shift_start)]))}</span>`);
				pills.push(`<span class="bd-pb">${icon("receipt-text")}${esc(__("{0} bills", [info.bills]))}</span>`);
				pills.push(`<span class="bd-pb money" title="${esc(__("Takings this shift"))}">${esc(format_currency(info.takings, cur, 0))}</span>`);
				if ((info.by_mode || []).length) pills.push(`<span class="bd-pb modes">${(info.by_mode || []).map((m) =>
					`${esc(m.mode)} ${esc(format_currency(m.amount, cur, 0))}`).join(" · ")}</span>`);
			} else {
				pills.push(`<span class="bd-pb warn">${icon("clock")}${esc(__("No open shift"))}</span>`);
			}
			pills.push(`<span class="bd-pb clock">${icon("calendar")}<span class="bd-clock"></span></span>`);
			bar.innerHTML = pills.join("");
			tick_clock();
		}
		const badge = document.querySelector("#page-point-of-sale .bd-held-btn .bd-badge-n");
		if (badge && info) { badge.textContent = info.held || 0; badge.classList.toggle("zero", !info.held); }
		const chips = document.querySelector("#page-point-of-sale .bd-pos-chips");
		if (chips && info && !chips.dataset.ready && (info.groups || []).length) {
			chips.dataset.ready = "1";
			chips.innerHTML = [`<button type="button" class="on" data-group="">${esc(__("All"))}</button>`]
				.concat(info.groups.map((g) => `<button type="button" data-group="${esc(g)}" title="${esc(g)}">${esc(short_group(g))}</button>`)).join("");
			chips.addEventListener("click", (e) => {
				const b = e.target.closest("button[data-group]");
				const sel = window.cur_pos && window.cur_pos.item_selector;
				if (!b || !sel || !sel.item_group_field) return;
				chips.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
				sel.item_group_field.set_value(b.dataset.group || "");
			});
		}
	}

	function tick_clock() {
		const el = document.querySelector("#page-point-of-sale .bd-clock");
		if (el) el.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
	}

	// Tax on each cart line (same rule as ERPNext: item tax template rate, else the tax row's rate)
	function line_tax(frm, row) {
		let map = {};
		try { map = JSON.parse(row.item_tax_rate || "{}"); } catch (e) { map = {}; }
		const parts = [];
		let rate = 0;
		for (const tax of frm.doc.taxes || []) {
			if (tax.charge_type !== "On Net Total") continue;
			const r = tax.account_head in map ? map[tax.account_head] : tax.rate;
			if (r === "N/A" || !flt(r)) continue;
			rate += flt(r);
			parts.push(`${tax.description || tax.account_head} ${flt(r)}%`);
		}
		return { rate, parts, amount: (flt(row.net_amount || row.amount) * rate) / 100 };
	}
	function annotate_cart_tax() {
		const frm = pos_frm();
		const wrap = document.querySelector("#page-point-of-sale .cart-items-section");
		if (!frm || !frm.doc || !wrap) return;
		const cur = frm.doc.currency;
		wrap.querySelectorAll(".cart-item-wrapper").forEach((el) => {
			const row = (frm.doc.items || []).find((r) => r.name === el.dataset.rowName);
			const host = el.querySelector(".item-name-desc");
			if (!row || !host) return;
			const t = line_tax(frm, row);
			const html = t.rate
				? `${esc(t.parts.join(" + "))} · <b>${format_currency(t.amount, cur)}</b>`
				: esc(__("No tax"));
			let tag = host.querySelector(".bd-line-tax");
			if (!tag) { tag = document.createElement("div"); host.appendChild(tag); }
			tag.className = "bd-line-tax" + (t.rate ? "" : " none");
			if (tag.innerHTML !== html) tag.innerHTML = html;
		});
	}
	function hook_cart_tax() {
		const cart = window.cur_pos && cur_pos.cart;
		if (!cart || cart.__bd_tax) return;
		cart.__bd_tax = true;
		for (const fn of ["render_cart_item", "update_totals_section"]) {
			const orig = cart[fn];
			if (typeof orig !== "function") continue;
			cart[fn] = function (...args) {
				const out = orig.apply(this, args);
				setTimeout(annotate_cart_tax, 0);
				return out;
			};
		}
		annotate_cart_tax();
	}

	function enhance_pos_extras() {
		if (!on_pos_route()) {
			clearInterval(posx.timer); clearInterval(posx.clock);
			posx.timer = posx.clock = null;
			return;
		}
		const page = document.querySelector("#page-point-of-sale");
		const frm = pos_frm();
		if (!page || !frm || !frm.doc || !frm.doc.pos_profile) return;
		const actions = page.querySelector(".page-head .page-actions");
		if (actions && !actions.querySelector(".bd-pos-gp-btn")) {
			const kot = document.createElement("button");
			kot.type = "button";
			kot.className = "bd-pos-xbtn bd-pos-report-btn";
			kot.title = __("Shift report: takings so far this shift (F8)");
			kot.innerHTML = `${icon("chart-column")}<span>${esc(__("Shift report"))}</span>`;
			kot.addEventListener("click", open_shift_report);
			const gp = document.createElement("button");
			gp.type = "button";
			gp.className = "bd-pos-xbtn bd-pos-gp-btn";
			gp.title = __("Find a guest pass: scan or type the pass code or mobile (F4)");
			gp.innerHTML = `${icon("ticket")}<span>${esc(__("Guest Pass"))}</span>`;
			gp.addEventListener("click", open_guest_pass);
			actions.prepend(kot);
			actions.prepend(gp);
		}
		const head = page.querySelector(".page-head .page-head-content");
		if (head && !head.querySelector(".bd-pos-bar")) {
			const bar = document.createElement("div");
			bar.className = "bd-pos-bar";
			const title = head.querySelector(".page-title") || head.firstElementChild;
			title.after(bar);
			posx_render();
		}
		const cust = page.querySelector(".point-of-sale-app .customer-cart-container > .customer-section");
		if (cust && !cust.parentElement.querySelector(".bd-cart-tools")) {
			const tools = document.createElement("div");
			tools.className = "bd-cart-tools";
			tools.innerHTML = `<button type="button" class="bd-pos-xbtn bd-hold-btn" title="${esc(__("Park this order under a table / tab (F6)"))}">${icon("pause")}<span>${esc(__("Hold"))}</span></button>
				<button type="button" class="bd-pos-xbtn bd-held-btn" title="${esc(__("Open tabs waiting to be paid (F7)"))}">${icon("list-ordered")}<span>${esc(__("Held"))}</span><span class="bd-badge-n zero">0</span></button>
				<button type="button" class="bd-pos-xbtn bd-pos-kot-btn" title="${esc(__("Print a kitchen / bar order ticket for the cart (F9)"))}">${icon("utensils")}<span>${esc(__("KOT"))}</span></button>`;
			tools.querySelector(".bd-hold-btn").addEventListener("click", hold_order);
			tools.querySelector(".bd-held-btn").addEventListener("click", open_held);
			tools.querySelector(".bd-pos-kot-btn").addEventListener("click", print_kot);
			cust.after(tools);
			posx_render();
		}
		const sel = page.querySelector(".point-of-sale-app .items-selector");
		if (sel && !sel.querySelector(".bd-pos-chips")) {
			const chips = document.createElement("div");
			chips.className = "bd-pos-chips";
			const filter = sel.querySelector(".filter-section");
			if (filter) filter.after(chips); else sel.prepend(chips);
			posx_render();
		}
		hook_cart_tax();
		if (posx.profile !== frm.doc.pos_profile) { posx.profile = frm.doc.pos_profile; posx_load(); }
		if (!posx.timer) posx.timer = setInterval(posx_load, 30000);
		if (!posx.clock) posx.clock = setInterval(tick_clock, 1000);
	}

	// Guest Pass: look up, add the guest to the bill, check in, redeem at this counter
	function open_guest_pass() {
		const d = new frappe.ui.Dialog({
			title: __("Guest Pass"),
			size: "large",
			fields: [
				{ fieldname: "ref", fieldtype: "Data", label: __("Scan the pass QR, or type the pass code / mobile number") },
				{ fieldname: "out", fieldtype: "HTML" },
			],
			primary_action_label: __("Find"),
			primary_action: () => lookup(),
		});
		const out = d.fields_dict.out.$wrapper.get(0);
		let current = null;
		const lookup = (ref) => {
			ref = (ref || d.get_value("ref") || "").trim();
			if (!ref) return;
			frappe.call({ method: "bigdaddy_hospitality.api.get_pass", args: { pass_ref: ref } }).then((r) => paint(r && r.message));
		};
		const paint = (s) => {
			current = s;
			if (!s) { out.innerHTML = ""; return; }
			const outlet = posx.info && posx.info.outlet;
			const pill = s.status === "Checked In" ? "in" : (["Cancelled", "Expired"].includes(s.status) ? "no" : "");
			const rows = (s.entitlements || []).map((e, i) => {
				const left = e.unlimited ? __("Unlimited") : flt(e.balance);
				const here = !e.outlet || e.outlet === outlet;
				const can = s.status === "Checked In" && here && (e.unlimited || flt(e.balance) > 0);
				return `<tr><td><b>${esc(e.benefit)}</b></td><td>${esc(e.outlet || __("Any outlet"))}</td>
					<td class="r">${esc(left)}</td><td class="r">${can ? `<button type="button" class="btn btn-xs btn-primary" data-i="${i}">${esc(__("Redeem 1"))}</button>`
					: `<span class="text-muted small">${esc(!here ? __("Other outlet") : (s.status !== "Checked In" ? __("Check in first") : __("Used up")))}</span>`}</td></tr>`;
			}).join("");
			out.innerHTML = `<div class="bd-gp-card">
				<div class="bd-gp-top"><div><div class="bd-gp-name">${esc(s.guest_name)}</div>
					<div class="bd-gp-sub">${esc(s.package_plan)} · ${esc(__("{0} person(s)", [s.persons || 1]))} · ${esc(s.name)} · ${esc(s.pass_code || "")}</div>
					<div class="bd-gp-sub">${esc(__("Valid {0} to {1}", [frappe.datetime.str_to_user(s.visit_date), frappe.datetime.str_to_user(s.valid_till)]))}</div></div>
					<span class="bd-gp-pill ${pill}">${esc(__(s.status))}</span></div>
				<table class="bd-gp-table"><thead><tr><th>${esc(__("Benefit"))}</th><th>${esc(__("Where"))}</th><th class="r">${esc(__("Left"))}</th><th class="r"></th></tr></thead>
					<tbody>${rows || `<tr><td colspan="4" class="text-muted">${esc(__("No benefits on this pass"))}</td></tr>`}</tbody></table>
				<div class="bd-gp-actions">
					${s.customer ? `<button type="button" class="btn btn-sm btn-primary bd-gp-add">${esc(__("Add guest to this bill"))}</button>` : ""}
					${s.status === "Issued" ? `<button type="button" class="btn btn-sm btn-default bd-gp-in">${esc(__("Check in guest"))}</button>` : ""}
				</div></div>`;
		};
		out.addEventListener("click", (e) => {
			if (!current) return;
			const red = e.target.closest("button[data-i]");
			if (red) {
				const ent = current.entitlements[+red.dataset.i];
				const outlet = posx.info && posx.info.outlet;
				if (!outlet) { frappe.msgprint(__("This POS counter is not linked to an outlet.")); return; }
				red.disabled = true;
				frappe.call({ method: "bigdaddy_hospitality.api.redeem", type: "POST",
					args: { pass_ref: current.name, benefit: ent.benefit, outlet, qty: 1 } })
					.then((r) => { frappe.show_alert({ message: __("{0} redeemed for {1}", [ent.benefit, current.guest_name]), indicator: "green" }); paint(r.message); })
					.catch(() => { red.disabled = false; });
			} else if (e.target.closest(".bd-gp-in")) {
				frappe.call({ method: "bigdaddy_hospitality.api.check_in", type: "POST", args: { pass_ref: current.name } })
					.then((r) => { frappe.show_alert({ message: __("{0} checked in", [current.guest_name]), indicator: "green" }); paint(r.message); });
			} else if (e.target.closest(".bd-gp-add")) {
				const cart = window.cur_pos && window.cur_pos.cart;
				if (cart && cart.customer_field) cart.customer_field.set_value(current.customer);
				frappe.show_alert({ message: __("{0} added to the bill", [current.guest_name]), indicator: "green" });
				d.hide();
			}
		});
		d.fields_dict.ref.$input.on("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); lookup(); } });
		d.show();
		setTimeout(() => d.fields_dict.ref.$input.trigger("focus"), 200);
	}

	// KOT: kitchen / bar order ticket for the current cart (not a bill)
	function print_kot() {
		const frm = pos_frm();
		const items = ((frm && frm.doc && frm.doc.items) || []).filter((i) => i.item_code && flt(i.qty));
		if (!items.length) { frappe.show_alert({ message: __("Add items to the cart first"), indicator: "orange" }); return; }
		const d = new frappe.ui.Dialog({
			title: __("Print KOT"),
			fields: [
				{ fieldname: "table", fieldtype: "Data", label: __("Table / Tab No"), default: frm.doc.bd_table_no || "" },
				{ fieldname: "covers", fieldtype: "Int", label: __("Guests"), default: 1 },
				{ fieldname: "note", fieldtype: "Small Text", label: __("Note for kitchen / bar") },
			],
			primary_action_label: __("Print KOT"),
			primary_action: (v) => {
				d.hide();
				if (v.table && frm.fields_dict.bd_table_no && v.table !== frm.doc.bd_table_no) frm.set_value("bd_table_no", v.table);
				do_print_kot(frm, items, v);
			},
		});
		d.show();
	}

	function do_print_kot(frm, items, v) {
		const profile = frm.doc.pos_profile || "";
		const key = `bd-kot-${profile}-${frappe.datetime.get_today()}`;
		let no = 1;
		try { no = (parseInt(localStorage.getItem(key) || "0", 10) || 0) + 1; localStorage.setItem(key, String(no)); } catch (e) { /* private mode */ }
		const now = new Date();
		const when = `${frappe.datetime.str_to_user(frappe.datetime.get_today())} ${now.toTimeString().slice(0, 5)}`;
		const guest = frm.doc.customer && frm.doc.customer !== "Walk-in Guest" ? (frm.doc.customer_name || frm.doc.customer) : "";
		const qty = items.reduce((s, i) => s + flt(i.qty), 0);
		const row = (a, b) => `<tr><td>${a}</td><td style="text-align:right">${b}</td></tr>`;
		const html = `<!doctype html><html><head><meta charset="utf-8"><title>KOT ${no}</title><style>
			@page{size:80mm auto;margin:3mm}body{font-family:"Courier New",Courier,monospace;font-size:13px;width:72mm;margin:0 auto;color:#000}
			.c{text-align:center}h1{font-size:24px;margin:2px 0;letter-spacing:.25em}.rule{border-top:1px dashed #000;margin:6px 0}
			table{width:100%;border-collapse:collapse}td{padding:2px 0;vertical-align:top}.q{width:48px;font-weight:700;font-size:16px}
			.n{font-weight:700;font-size:15px}.s{font-size:11px}.note{border:1px solid #000;padding:5px;margin-top:6px;font-weight:700}
			</style></head><body>
			<div class="c"><b>BIG DADDY</b><h1>KOT</h1><div><b>No. ${no}</b></div></div><div class="rule"></div>
			<table>${row("Counter", esc((posx.info && posx.info.outlet) || profile))}${row("Table", `<b>${esc(v.table || "-")}</b>`)}
			${row("Guests", esc(v.covers || 1))}${guest ? row("Guest", esc(guest)) : ""}${row("By", esc(frappe.session.user_fullname || frappe.session.user))}${row("Time", esc(when))}</table>
			<div class="rule"></div><table>${items.map((i) => `<tr><td class="q">${esc(flt(i.qty))} x</td><td class="n">${esc(i.item_name || i.item_code)}<div class="s">${esc(i.uom || "")}</div></td></tr>`).join("")}</table>
			<div class="rule"></div><table>${row("Items", items.length)}${row("Total qty", esc(qty))}</table>
			${v.note ? `<div class="note">${esc(v.note)}</div>` : ""}<div class="rule"></div><div class="c s">--- KITCHEN / BAR ORDER - NOT A BILL ---</div></body></html>`;
		const frame = document.createElement("iframe");
		frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden";
		frame.srcdoc = html;
		frame.addEventListener("load", () => {
			try { frame.contentWindow.focus(); frame.contentWindow.print(); } catch (e) { frappe.msgprint(__("Could not open the print dialog")); }
			setTimeout(() => frame.remove(), 60000);
		});
		document.body.appendChild(frame);
		frappe.show_alert({ message: __("KOT {0} sent to printer", [no]), indicator: "green" });
	}

	// Hold: park the order as a draft under a table / tab; Held: list and resume parked orders
	function hold_order() {
		const frm = pos_frm();
		if (!frm || !(frm.doc.items || []).some((i) => i.item_code)) {
			frappe.show_alert({ message: __("Add items to the cart first"), indicator: "orange" });
			return;
		}
		const d = new frappe.ui.Dialog({
			title: __("Hold order"),
			fields: [{ fieldname: "table", fieldtype: "Data", label: __("Table / Tab No"), reqd: 1, default: frm.doc.bd_table_no || "" }],
			primary_action_label: __("Hold"),
			primary_action: (v) => {
				d.hide();
				frappe.run_serially([
					() => frm.set_value("bd_table_no", v.table),
					() => frm.save(),
					() => frappe.show_alert({ message: __("Order held for {0}", [v.table]), indicator: "green" }),
					() => window.cur_pos.load_new_invoice_on_pos(),
					() => posx_load(),
				]);
			},
		});
		d.show();
	}

	function open_held() {
		const frm = pos_frm();
		if (!frm) return;
		frappe.db.get_list("Sales Invoice", {
			filters: { pos_profile: frm.doc.pos_profile, docstatus: 0, is_pos: 1 },
			fields: ["name", "customer_name", "bd_table_no", "grand_total", "rounded_total", "total_qty", "modified", "owner", "currency"],
			order_by: "modified desc", limit: 50,
		}).then((rows) => {
			const d = new frappe.ui.Dialog({ title: __("Held orders"), size: "large", fields: [{ fieldname: "out", fieldtype: "HTML" }] });
			const out = d.fields_dict.out.$wrapper.get(0);
			out.innerHTML = rows.length ? `<table class="bd-held-table"><thead><tr><th>${esc(__("Table / Tab"))}</th><th>${esc(__("Guest"))}</th>
				<th class="r">${esc(__("Qty"))}</th><th class="r">${esc(__("Amount"))}</th><th>${esc(__("Held by"))}</th><th>${esc(__("Since"))}</th><th></th></tr></thead>
				<tbody>${rows.map((r) => `<tr><td class="t">${esc(r.bd_table_no || "-")}</td><td>${esc(r.customer_name || "")}</td>
					<td class="r">${esc(flt(r.total_qty))}</td><td class="r"><b>${esc(format_currency(r.rounded_total || r.grand_total, r.currency))}</b></td>
					<td>${esc(frappe.user.full_name(r.owner))}</td><td>${esc(frappe.datetime.prettyDate(r.modified))}</td>
					<td class="r"><button type="button" class="btn btn-xs btn-primary" data-name="${esc(r.name)}">${esc(__("Resume"))}</button></td></tr>`).join("")}</tbody></table>`
				: `<div class="text-muted" style="padding:20px 4px">${esc(__("No held orders at this counter."))}</div>`;
			out.addEventListener("click", (e) => {
				const b = e.target.closest("button[data-name]");
				if (!b) return;
				const go = () => { d.hide(); resume_order(b.dataset.name); };
				const cur = pos_frm();
				if (cur && cur.is_new() && (cur.doc.items || []).some((i) => i.item_code)) {
					frappe.confirm(__("The current cart will be replaced. Hold it first if you want to keep it. Continue?"), go);
				} else go();
			});
			d.show();
		});
	}

	function resume_order(name) {
		const pos = window.cur_pos;
		if (!pos || !pos.order_summary || !pos.order_summary.events || !pos.order_summary.events.edit_order) return;
		// ERPNext's own "Edit Order" path (it toggles the recent-order panel, so open it first)
		if (pos.recent_order_list && pos.recent_order_list.$component.is(":hidden")) pos.toggle_recent_order_list(true);
		pos.order_summary.events.edit_order("Sales Invoice", name);
		setTimeout(posx_load, 1500);
	}

	// Shift report (X-report): this cashier's open shift at this counter
	function open_shift_report() {
		const frm = pos_frm();
		if (!frm) return;
		frappe.call({ method: "bigdaddy_hospitality.api.pos_shift_report", args: { pos_profile: frm.doc.pos_profile } }).then((r) => {
			const x = (r && r.message) || {};
			const cur = x.currency || "INR";
			const money = (v) => esc(format_currency(v || 0, cur));
			const bars = (list, label, val, fmt) => {
				const max = Math.max(1, ...list.map((i) => flt(i[val])));
				return list.length ? list.map((i) => `<div class="bd-x-row"><span>${esc(i[label])}</span><b>${fmt(i)}</b>
					<span class="bd-x-bar"><i style="width:${Math.round(flt(i[val]) / max * 100)}%"></i></span></div>`).join("")
					: `<div class="text-muted small">${esc(__("Nothing yet"))}</div>`;
			};
			const d = new frappe.ui.Dialog({ title: __("Shift report"), size: "extra-large", fields: [{ fieldname: "out", fieldtype: "HTML" }] });
			const out = d.fields_dict.out.$wrapper.get(0);
			if (!x.shift_start) {
				out.innerHTML = `<div class="text-muted" style="padding:20px 4px">${esc(__("No open shift for you at this counter."))}</div>`;
			} else {
				out.innerHTML = `<div class="text-muted small" style="margin-bottom:10px">${esc(x.outlet || x.counter)} · ${esc(x.cashier)} · ${esc(__("since {0}", [frappe.datetime.str_to_user(x.shift_start).slice(0, 16)]))}</div>
					<div class="bd-x-grid">
						<div class="bd-x-kpi good"><div class="l">${esc(__("Takings"))}</div><div class="v">${money(x.takings)}</div></div>
						<div class="bd-x-kpi"><div class="l">${esc(__("Bills"))}</div><div class="v">${esc(x.bills)}${x.returns ? ` <small class="text-muted">+${esc(x.returns)} ${esc(__("returns"))}</small>` : ""}</div></div>
						<div class="bd-x-kpi"><div class="l">${esc(__("Average bill"))}</div><div class="v">${money(x.average)}</div></div>
						<div class="bd-x-kpi"><div class="l">${esc(__("Items sold"))}</div><div class="v">${esc(flt(x.qty))}</div></div>
						<div class="bd-x-kpi"><div class="l">${esc(__("Net sales"))}</div><div class="v">${money(x.net)}</div></div>
						<div class="bd-x-kpi"><div class="l">${esc(__("Tax"))}</div><div class="v">${money(x.tax)}</div></div>
						<div class="bd-x-kpi"><div class="l">${esc(__("Discounts"))}</div><div class="v">${money(x.discount)}</div></div>
						<div class="bd-x-kpi"><div class="l">${esc(__("Cash in drawer"))}</div><div class="v">${money(x.expected_cash)}</div></div>
					</div>
					<div class="bd-x-cols">
						<div><div class="bd-x-h">${esc(__("Payments"))}</div>${bars(x.by_mode || [], "mode", "amount", (i) => money(i.amount))}</div>
						<div><div class="bd-x-h">${esc(__("By category"))}</div>${bars(x.by_group || [], "group", "amount", (i) => money(i.amount))}</div>
						<div><div class="bd-x-h">${esc(__("Top sellers"))}</div>${bars(x.top_items || [], "item", "qty", (i) => `${esc(flt(i.qty))} · ${money(i.amount)}`)}</div>
						<div><div class="bd-x-h">${esc(__("Cash check"))}</div>
							<div class="bd-x-row"><span>${esc(__("Opening float"))}</span><b>${money(x.opening_cash)}</b></div>
							<div class="bd-x-row"><span>${esc(__("Cash taken"))}</span><b>${money(flt(x.expected_cash) - flt(x.opening_cash))}</b></div>
							<div class="bd-x-row"><span><b>${esc(__("Should be in drawer"))}</b></span><b>${money(x.expected_cash)}</b></div></div>
					</div>
					<div class="bd-x-note">${esc(__("This is a running report: nothing is closed or posted. Use Close shift at the end of the shift to count cash and post the closing entry."))}</div>`;
				d.set_primary_action(__("Close shift"), () => { d.hide(); window.cur_pos && window.cur_pos.close_pos && window.cur_pos.close_pos(); });
			}
			d.show();
		});
	}

	document.addEventListener("keydown", (e) => {
		if (!on_pos_route() || !window.cur_pos) return;
		if (e.key === "F6") { e.preventDefault(); hold_order(); return; }
		if (e.key === "F7") { e.preventDefault(); open_held(); return; }
		if (e.key === "F8") { e.preventDefault(); open_shift_report(); return; }
		if (e.key === "F2") { e.preventDefault(); window.cur_pos.item_selector?.search_field?.set_focus(); }
		else if (e.key === "F4") { e.preventDefault(); open_guest_pass(); }
		else if (e.key === "F9") { e.preventDefault(); print_kot(); }
	});

	// Workspace link cards: ERPNext puts them three to a row, so 5 cards leave a hole and one long list
	// stretches its whole row. A long list (first or last of the run) goes full width in columns; the rest share rows evenly.
	function balance_ws_links() {
		const main = document.querySelector("#page-Workspaces .layout-main-section");
		const red = main && main.querySelector(".codex-editor__redactor");
		if (!red) return;
		const blocks = [...red.children].filter((b) => b.classList.contains("ce-block"));
		const LK = ["bd-lk-3", "bd-lk-4", "bd-lk-6", "bd-lk-12", "bd-lk-wide"];
		const on = document.body.classList.contains("bd-wsx-on") && !main.classList.contains("edit-mode");
		const plan = new Map();
		if (on) {
			let run = [];
			const flush = () => {
				if (run.length > 1) {
					const n = run.map((b) => b.querySelectorAll(".link-item").length);
					const order = [...n].sort((a, b) => b - a);
					let rest = run;
					if (order[0] >= 8 && order[0] >= 2 * order[1]) {
						const i = n.indexOf(order[0]);
						if (i === 0 || i === run.length - 1) {
							plan.set(run[i], ["bd-lk-12", "bd-lk-wide"]);
							rest = run.filter((_, j) => j !== i);
						}
					}
					const k = rest.length;
					const rows = k <= 4 ? [k] : k % 3 === 0 ? Array(k / 3).fill(3) : k % 4 === 0 ? Array(k / 4).fill(4)
						: k % 3 === 2 ? [...Array((k - 2) / 3).fill(3), 2] : [...Array((k - 4) / 3).fill(3), 4];
					let at = 0;
					rows.forEach((r) => { for (let j = 0; j < r; j++) plan.set(rest[at++], ["bd-lk-" + 12 / r]); });
				}
				run = [];
			};
			blocks.forEach((b) => (b.querySelector(".links-widget-box") ? run.push(b) : flush()));
			flush();
		}
		blocks.forEach((b) => {
			const want = plan.get(b) || [];
			LK.forEach((c) => { if (b.classList.contains(c) !== want.includes(c)) b.classList.toggle(c, want.includes(c)); });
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
		enhance_dashboard_period();
		enhance_dashboard_control_tower();
		enhance_erp_pages();
		balance_ws_links();
		enhance_pos();
		enhance_pos_receipt();
		enhance_pos_extras();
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

// ---- Purchase executives and the Purchase Head: procurement only (frappe.boot.bd_landing is set by the server) -
// Every other desk page, including this home screen, sends them back to the Buying workspace. A UI guard only:
// what they may read or change is still decided by their roles on the server.
(function () {
	const landing = () => frappe.boot && frappe.boot.bd_landing;
	const DOC_VIEWS = ["list", "form", "report", "view", "image", "tree", "kanban", "calendar", "gantt", "dashboard-view"];
	const FREE_VIEWS = ["query-report", "print", "printview", "notifications", "user-profile", "purchase-control-tower"];

	function allowed(route, l) {
		const r = (route || []).map((x) => String(x == null ? "" : x));
		const head = (r[0] || "").toLowerCase();
		const wss = (l.workspaces || [l.workspace]).map((w) => w.toLowerCase());
		const slug = (w) => w.replace(/ /g, "-");
		if (!head) return false;
		if (wss.includes(head) || wss.map(slug).includes(head)) return true;
		if (head === "workspaces") return wss.includes((r[1] || "").toLowerCase());
		if (head === "dashboard-view") return (l.dashboards || []).includes(r[1]); // Purchase Head: Buying Dashboard
		if (DOC_VIEWS.includes(head)) {
			if (head === "form" && r[1] === "User") return r[2] === frappe.session.user;
			return l.doctypes.includes(r[1]);
		}
		return FREE_VIEWS.includes(head);
	}

	function style_once() {
		if (document.getElementById("bd-exec-style")) return;
		const s = document.createElement("style");
		s.id = "bd-exec-style";
		s.textContent = `body.bd-exec .bd-appnav, body.bd-exec .sidebar-header .dropdown-menu,
			body.bd-exec .sidebar-header svg.es-icon:last-child, body.bd-exec .sidebar-header [class*="dropdown-toggle"]::after
			{ display: none !important; }
			body.bd-exec .sidebar-header { pointer-events: none; }`;
		document.head.appendChild(s);
	}

	let sending = false;
	function guard() {
		const l = landing();
		if (!l) return;
		document.body.classList.add("bd-exec");
		style_once();
		const route = frappe.get_route && frappe.get_route();
		if (!route) return; // router not ready yet (null): judge on the next page change; [""] is the desk home
		if (sending || allowed(route, l)) return;
		if (window.location.pathname.replace(/\/$/, "") === l.route) return;
		sending = true;
		window.location.assign(l.route);
	}

	$(document).on("startup", guard);
	$(document).on("page-change", guard);
	if (frappe.router && frappe.router.on) frappe.router.on("change", guard);
	if (frappe.boot && frappe.boot.bd_landing) setTimeout(guard, 0);
})();
