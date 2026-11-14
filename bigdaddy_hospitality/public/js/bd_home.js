// Big Daddy home screen (the app launcher at /desk after login).
// Full-width layout: branded welcome banner, today's live figures, a 7-day sales chart, a
// "needs your attention" list, quick actions and the app cards. All data comes from
// bigdaddy_hospitality.api.home_summary, evaluated with the signed-in user's permissions.
// Shipped as a plain static file with its own styles, so it needs no asset build.
(function () {
	const STYLE_ID = "bd-home-style";
	const EMBLEM = "/assets/bigdaddy_hospitality/images/bd-emblem.png";

	const CSS = `
/* the launcher's sticky top bar is transparent by default, so content showed through it on scroll */
#page-desktop .desktop-navbar { background: #fff !important; border-bottom: 1px solid #e9e7f0; }
#page-desktop .desktop-container::before,
#page-desktop .icons-container::before { content: none !important; display: none !important; }
#page-desktop .desktop-container { padding: 24px 32px 48px !important; }
#page-desktop .icons-container { max-width: none !important; width: 100% !important; }
#page-desktop .icons { grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)) !important; }
.bd-home { width: 100%; margin: 0 0 4px; }
.bd-hero {
	position: relative; overflow: hidden; display: flex; align-items: center; justify-content: space-between;
	gap: 24px; padding: 30px 36px; border-radius: 18px; color: #fff;
	background:
		radial-gradient(ellipse at 88% 0%, rgba(211,173,60,.30) 0%, rgba(211,173,60,0) 45%),
		radial-gradient(ellipse at 0% 100%, rgba(162,78,234,.35) 0%, rgba(162,78,234,0) 50%),
		linear-gradient(120deg, #1d1430 0%, #33235c 55%, #452f78 100%);
}
.bd-hero-text { min-width: 0; }
.bd-hero-eyebrow { font-size: 12px; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; color: #e9cf7c; }
.bd-hero h1 { margin: 8px 0 6px; font-size: 30px; line-height: 1.2; font-weight: 700; letter-spacing: -.02em; color: #fff; }
.bd-hero p { margin: 0; font-size: 15px; color: rgba(255,255,255,.78); }
.bd-hero-cta { margin-top: 18px; display: inline-flex; align-items: center; gap: 8px; padding: 10px 16px;
	border-radius: 10px; border: 1px solid rgba(233,207,124,.55); background: rgba(255,255,255,.08); color: #fff;
	font-size: 14px; font-weight: 600; cursor: pointer; transition: background .15s ease, border-color .15s ease; }
.bd-hero-cta:hover, .bd-hero-cta:focus-visible { background: rgba(255,255,255,.16); border-color: #e9cf7c; }
.bd-hero-emblem { width: 132px; height: 132px; flex: none;
	background: url(${EMBLEM}) center / contain no-repeat; filter: drop-shadow(0 8px 24px rgba(0,0,0,.35)); }
.bd-section-title { margin: 26px 0 12px; font-size: 13px; font-weight: 600; letter-spacing: .08em;
	text-transform: uppercase; color: #6b6878; }
.bd-figures { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; }
.bd-card { background: #fff; border: 1px solid #e9e7f0; border-radius: 14px; transition: border-color .15s ease; }
a.bd-card:hover, a.bd-card:focus-visible { border-color: #452f78; text-decoration: none; }
.bd-figure { display: block; padding: 18px 20px; color: inherit; text-decoration: none; }
.bd-figure-label { font-size: 12px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; color: #6b6878; }
.bd-figure-value { margin-top: 8px; font-size: 26px; font-weight: 700; letter-spacing: -.01em; line-height: 1.15; }
.bd-figure.is-loading .bd-figure-value { width: 60%; height: 26px; border-radius: 6px; background: #efedf4; }
.bd-split { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); gap: 16px; }
.bd-panel { padding: 20px 22px; min-height: 300px; display: flex; flex-direction: column; min-width: 0; }
.bd-panel-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
.bd-panel-title { font-size: 15px; font-weight: 600; color: #1f1a2e; }
.bd-panel-sub { font-size: 12px; color: #9a97a6; }
.bd-panel-total { font-size: 22px; font-weight: 700; color: #452f78; margin-top: 6px; }
.bd-chart { flex: 1; margin: 8px -8px 0; min-height: 220px; overflow: hidden; }
.bd-list { list-style: none; margin: 12px 0 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.bd-list a { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 14px;
	border: 1px solid #efedf4; border-radius: 10px; color: #1f1a2e; font-size: 14px; text-decoration: none;
	transition: border-color .15s ease; }
.bd-list a:hover, .bd-list a:focus-visible { border-color: #452f78; text-decoration: none; }
.bd-count { min-width: 28px; padding: 2px 8px; border-radius: 999px; background: #f1edf9; color: #452f78;
	font-size: 13px; font-weight: 700; text-align: center; }
.bd-empty { flex: 1; display: grid; place-items: center; text-align: center; color: #6b6878; font-size: 14px; }
.bd-empty b { display: block; color: #1e8449; font-size: 16px; margin-bottom: 4px; }
.bd-actions { display: flex; flex-wrap: wrap; gap: 10px; }
.bd-action { display: inline-flex; align-items: center; gap: 8px; padding: 10px 16px; background: #fff;
	border: 1px solid #e9e7f0; border-radius: 10px; color: #1f1a2e; font-size: 14px; font-weight: 500;
	cursor: pointer; transition: border-color .15s ease, color .15s ease; }
.bd-action:hover, .bd-action:focus-visible { border-color: #452f78; color: #452f78; }
.bd-plus { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 6px;
	background: #f1edf9; color: #452f78; font-weight: 700; font-size: 15px; line-height: 1; }
@media (max-width: 1100px) { .bd-split { grid-template-columns: 1fr; } }
@media (max-width: 900px) { .bd-figures { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 700px) {
	#page-desktop .desktop-container { padding: 16px !important; }
	.bd-hero { padding: 22px; }
	.bd-hero h1 { font-size: 24px; }
	.bd-hero-emblem { width: 72px; height: 72px; }
}
`;

	const esc = (s) => frappe.utils.escape_html(String(s ?? ""));
	const money = (v, cur) => format_currency(v, cur || "INR", 0);

	function greeting() {
		const h = new Date().getHours();
		return h < 12 ? __("Good morning") : h < 17 ? __("Good afternoon") : __("Good evening");
	}

	function quick_actions() {
		const can = (dt) => frappe.model && frappe.model.can_create && frappe.model.can_create(dt);
		const list = [];
		if (can("Guest Pass")) list.push({ label: __("New Guest Pass"), go: () => frappe.new_doc("Guest Pass") });
		if (can("Material Request")) {
			list.push({ label: __("New Purchase Requisition"),
				go: () => frappe.new_doc("Material Request", { material_request_type: "Purchase" }) });
			list.push({ label: __("New Material Indent"),
				go: () => frappe.new_doc("Material Request", { material_request_type: "Material Transfer" }) });
		}
		if (can("Stock Entry")) list.push({ label: __("New Issue Voucher"),
			go: () => frappe.new_doc("Stock Entry", { stock_entry_type: "Material Transfer" }) });
		if (can("Purchase Receipt")) list.push({ label: __("New Goods Receipt"), go: () => frappe.new_doc("Purchase Receipt") });
		if (can("Sales Invoice")) list.push({ label: __("New Sales Invoice"), go: () => frappe.new_doc("Sales Invoice") });
		if (can("Customer")) list.push({ label: __("New Customer"), go: () => frappe.new_doc("Customer") });
		return list;
	}

	function render(container) {
		const name = (frappe.session.user_fullname || "").trim() || __("there");
		const today = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
		const has_dashboard = frappe.workspaces && frappe.workspaces["management-dashboard"];

		const home = document.createElement("section");
		home.className = "bd-home";
		home.innerHTML = `
			<div class="bd-hero">
				<div class="bd-hero-text">
					<div class="bd-hero-eyebrow">${esc(today)}</div>
					<h1>${esc(greeting())}, ${esc(name)}</h1>
					<p>${esc(__("Here is what is happening at Big Daddy today."))}</p>
					${has_dashboard ? `<button type="button" class="bd-hero-cta">${esc(__("Open Management Dashboard"))} &rarr;</button>` : ""}
				</div>
				<div class="bd-hero-emblem" role="img" aria-label="Big Daddy"></div>
			</div>
			<div class="bd-figures-wrap">
				<div class="bd-section-title">${esc(__("Today at a glance"))}</div>
				<div class="bd-figures">${'<div class="bd-card bd-figure is-loading"><div class="bd-figure-label">&nbsp;</div><div class="bd-figure-value"></div></div>'.repeat(4)}</div>
			</div>
			<div class="bd-split-wrap"></div>
			<div class="bd-actions-wrap"></div>
			<div class="bd-section-title">${esc(__("Your apps"))}</div>`;
		container.insertBefore(home, container.querySelector(".icons-container"));

		const cta = home.querySelector(".bd-hero-cta");
		if (cta) cta.addEventListener("click", () => frappe.set_route("management-dashboard"));

		const actions = quick_actions();
		if (actions.length) {
			const wrap = home.querySelector(".bd-actions-wrap");
			wrap.innerHTML = `<div class="bd-section-title">${esc(__("Quick actions"))}</div><div class="bd-actions"></div>`;
			const row = wrap.querySelector(".bd-actions");
			for (const a of actions) {
				const b = document.createElement("button");
				b.type = "button";
				b.className = "bd-action";
				b.innerHTML = `<span class="bd-plus" aria-hidden="true">+</span>${esc(a.label)}`;
				b.addEventListener("click", a.go);
				row.appendChild(b);
			}
		}

		frappe.call({ method: "bigdaddy_hospitality.api.home_summary", type: "GET" }).then((r) => {
			const data = (r && r.message) || {};
			render_figures(home, data.figures || []);
			render_split(home, data.trend, data.attention || []);
		}).catch(() => { home.querySelector(".bd-figures-wrap").innerHTML = ""; });
	}

	function render_figures(home, figures) {
		const wrap = home.querySelector(".bd-figures-wrap");
		if (!figures.length) { wrap.innerHTML = ""; return; }
		const grid = wrap.querySelector(".bd-figures");
		grid.innerHTML = "";
		for (const f of figures) {
			const a = document.createElement("a");
			a.className = "bd-card bd-figure";
			a.href = f.route;
			const value = f.currency ? money(f.value, f.currency) : format_number(f.value, null, 0);
			a.innerHTML = `<div class="bd-figure-label">${esc(__(f.label))}</div>
				<div class="bd-figure-value" style="color:${esc(f.color || "#1f1a2e")}">${esc(value)}</div>`;
			grid.appendChild(a);
		}
	}

	function render_split(home, trend, attention) {
		const wrap = home.querySelector(".bd-split-wrap");
		const parts = [];
		if (trend) {
			const total = trend.values.reduce((a, b) => a + (b || 0), 0);
			parts.push(`<div class="bd-card bd-panel">
				<div class="bd-panel-head"><div class="bd-panel-title">${esc(__("Sales, last 7 days"))}</div>
				<div class="bd-panel-sub">${esc(__("Submitted invoices, all outlets"))}</div></div>
				<div class="bd-panel-total">${esc(money(total, trend.currency))}</div>
				<div class="bd-chart"></div></div>`);
		}
		const items = attention.map((a) => `<li><a href="${esc(a.route)}"><span>${esc(__(a.label))}</span>
			<span class="bd-count">${esc(a.count)}</span></a></li>`).join("");
		parts.push(`<div class="bd-card bd-panel">
			<div class="bd-panel-head"><div class="bd-panel-title">${esc(__("Needs your attention"))}</div></div>
			${items ? `<ul class="bd-list">${items}</ul>`
				: `<div class="bd-empty"><div><b>${esc(__("All caught up"))}</b>${esc(__("Nothing is waiting for you right now."))}</div></div>`}
			</div>`);
		wrap.innerHTML = `<div class="bd-section-title">${esc(__("Activity"))}</div>
			<div class="bd-split" style="${trend ? "" : "grid-template-columns:1fr"}">${parts.join("")}</div>`;

		if (trend && frappe.Chart) {
			new frappe.Chart(wrap.querySelector(".bd-chart"), {
				type: "bar",
				height: 230,
				colors: ["#452f78"],
				data: { labels: trend.labels, datasets: [{ name: __("Sales"), values: trend.values }] },
				barOptions: { spaceRatio: 0.45 },
				axisOptions: { xIsSeries: true, shortenYAxisNumbers: 1 },
				tooltipOptions: { formatTooltipY: (v) => money(v, trend.currency) },
			});
		}
	}

	function ensure() {
		if (!document.getElementById(STYLE_ID)) {
			const s = document.createElement("style");
			s.id = STYLE_ID;
			s.textContent = CSS;
			document.head.appendChild(s);
		}
		const container = document.querySelector("#page-desktop .desktop-container");
		if (container && container.querySelector(".icons-container") && !container.querySelector(".bd-home")) {
			render(container);
		}
	}

	let queued = false;
	const schedule = () => {
		if (queued) return;
		queued = true;
		requestAnimationFrame(() => { queued = false; ensure(); });
	};
	const start = () => {
		ensure();
		new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true });
	};
	if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
	else start();
})();
