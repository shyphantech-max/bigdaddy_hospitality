// Big Daddy home screen (the app launcher at /desk after login).
// Adds a branded welcome banner, live figures for today (read from the database through
// bigdaddy_hospitality.api.home_summary, permission-filtered), quick actions the user is allowed
// to take, and a heading over Frappe's own app cards. Shipped as a plain static file with its own
// styles so it needs no asset build.
(function () {
	const STYLE_ID = "bd-home-style";
	const EMBLEM = "/assets/bigdaddy_hospitality/images/bd-emblem.png";

	const CSS = `
#page-desktop .desktop-container::before,
#page-desktop .icons-container::before { content: none !important; display: none !important; }
#page-desktop .desktop-container { padding-top: 28px !important; }
#page-desktop .icons-container { max-width: 1120px !important; }
.bd-home { max-width: 1120px; margin: 0 auto 8px; font-family: inherit; }
.bd-hero {
	position: relative; overflow: hidden; display: flex; align-items: center; justify-content: space-between;
	gap: 24px; padding: 32px 36px; border-radius: 18px; color: #fff;
	background:
		radial-gradient(ellipse at 85% 10%, rgba(211,173,60,.28) 0%, rgba(211,173,60,0) 45%),
		radial-gradient(ellipse at 0% 100%, rgba(162,78,234,.35) 0%, rgba(162,78,234,0) 50%),
		linear-gradient(120deg, #1d1430 0%, #33235c 55%, #452f78 100%);
}
.bd-hero-text { position: relative; z-index: 1; min-width: 0; }
.bd-hero-eyebrow { font-size: 12px; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; color: #e9cf7c; }
.bd-hero h1 { margin: 8px 0 6px; font-size: 30px; line-height: 1.2; font-weight: 700; letter-spacing: -.02em; color: #fff; }
.bd-hero p { margin: 0; font-size: 15px; color: rgba(255,255,255,.78); }
.bd-hero-emblem { position: relative; z-index: 1; width: 128px; height: 128px; flex: none;
	background: url(${EMBLEM}) center / contain no-repeat; filter: drop-shadow(0 8px 24px rgba(0,0,0,.35)); }
.bd-section-title { margin: 28px 0 12px; font-size: 13px; font-weight: 600; letter-spacing: .08em;
	text-transform: uppercase; color: #6b6878; }
.bd-figures { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; }
.bd-figure { display: block; padding: 18px 20px; background: #fff; border: 1px solid #e9e7f0; border-radius: 14px;
	color: inherit; text-decoration: none; transition: border-color .15s ease; }
.bd-figure:hover, .bd-figure:focus-visible { border-color: #452f78; text-decoration: none; }
.bd-figure-label { font-size: 12px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; color: #6b6878; }
.bd-figure-value { margin-top: 8px; font-size: 26px; font-weight: 700; letter-spacing: -.01em; line-height: 1.15; }
.bd-figure.is-loading .bd-figure-value { width: 60%; height: 26px; border-radius: 6px; background: #efedf4; }
.bd-actions { display: flex; flex-wrap: wrap; gap: 10px; }
.bd-action { display: inline-flex; align-items: center; gap: 8px; padding: 10px 16px; background: #fff;
	border: 1px solid #e9e7f0; border-radius: 10px; color: #1f1a2e; font-size: 14px; font-weight: 500;
	cursor: pointer; transition: border-color .15s ease, color .15s ease; }
.bd-action:hover, .bd-action:focus-visible { border-color: #452f78; color: #452f78; }
.bd-action .bd-plus { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 6px;
	background: #f1edf9; color: #452f78; font-weight: 700; font-size: 15px; line-height: 1; }
.bd-action.is-primary { background: #452f78; border-color: #452f78; color: #fff; }
.bd-action.is-primary:hover { background: #3a2766; color: #fff; }
.bd-action.is-primary .bd-plus { background: rgba(255,255,255,.18); color: #fff; }
@media (max-width: 900px) { .bd-figures { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 700px) {
	.bd-hero { padding: 24px; }
	.bd-hero h1 { font-size: 24px; }
	.bd-hero-emblem { width: 72px; height: 72px; }
}
`;

	const esc = (s) => frappe.utils.escape_html(String(s ?? ""));

	function greeting() {
		const h = new Date().getHours();
		return h < 12 ? __("Good morning") : h < 17 ? __("Good afternoon") : __("Good evening");
	}

	function quick_actions() {
		const can = (dt) => frappe.model && frappe.model.can_create && frappe.model.can_create(dt);
		const list = [];
		if (frappe.workspaces && frappe.workspaces["management-dashboard"]) {
			list.push({ label: __("Management Dashboard"), primary: true, go: () => frappe.set_route("management-dashboard") });
		}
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
		return list;
	}

	function render(container) {
		const first = (frappe.session.user_fullname || "").trim() || __("there");
		const today = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });

		const home = document.createElement("section");
		home.className = "bd-home";
		home.innerHTML = `
			<div class="bd-hero">
				<div class="bd-hero-text">
					<div class="bd-hero-eyebrow">${esc(today)}</div>
					<h1>${esc(greeting())}, ${esc(first)}</h1>
					<p>${esc(__("Here is what is happening at Big Daddy today."))}</p>
				</div>
				<div class="bd-hero-emblem" role="img" aria-label="Big Daddy"></div>
			</div>
			<div class="bd-figures-wrap"></div>
			<div class="bd-actions-wrap"></div>
			<div class="bd-section-title">${esc(__("Your apps"))}</div>`;
		container.insertBefore(home, container.querySelector(".icons-container"));

		const actions = quick_actions();
		if (actions.length) {
			const wrap = home.querySelector(".bd-actions-wrap");
			wrap.innerHTML = `<div class="bd-section-title">${esc(__("Quick actions"))}</div><div class="bd-actions"></div>`;
			const row = wrap.querySelector(".bd-actions");
			for (const a of actions) {
				const b = document.createElement("button");
				b.type = "button";
				b.className = "bd-action" + (a.primary ? " is-primary" : "");
				b.innerHTML = `<span class="bd-plus" aria-hidden="true">${a.primary ? "&#8599;" : "+"}</span>${esc(a.label)}`;
				b.addEventListener("click", a.go);
				row.appendChild(b);
			}
		}

		const figs = home.querySelector(".bd-figures-wrap");
		figs.innerHTML = `<div class="bd-section-title">${esc(__("Today at a glance"))}</div>
			<div class="bd-figures">${'<div class="bd-figure is-loading"><div class="bd-figure-label">&nbsp;</div><div class="bd-figure-value"></div></div>'.repeat(4)}</div>`;
		frappe.call({ method: "bigdaddy_hospitality.api.home_summary", type: "GET" }).then((r) => {
			const data = (r && r.message) || [];
			if (!data.length) { figs.innerHTML = ""; return; }
			const grid = figs.querySelector(".bd-figures");
			grid.innerHTML = "";
			for (const f of data) {
				const a = document.createElement("a");
				a.className = "bd-figure";
				a.href = f.route;
				const value = f.currency ? format_currency(f.value, f.currency, 0) : format_number(f.value, null, 0);
				a.innerHTML = `<div class="bd-figure-label">${esc(__(f.label))}</div>
					<div class="bd-figure-value" style="color:${esc(f.color || "#1f1a2e")}">${esc(value)}</div>`;
				grid.appendChild(a);
			}
		}).catch(() => { figs.innerHTML = ""; });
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
