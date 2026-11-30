// Purchase Control Tower block (client, 1 Dec 2026): orders, deliveries and payments from the Control Tower register,
// kept in step with the ERP. Not a separate area: it is mounted inside the Procurement home (Buying workspace) and the
// Purchase Dashboard (bd_home.js enhance_erp_pages), under their own cards. It follows the page's period chips and
// links every figure to the ERP documents (or the register) behind it. Built from the home screen's components.
//   window.bd_control_tower.mount(element)
(function () {
	if (window.bd_control_tower) return;

	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const pos_n = (n) => (n === 1 ? __("1 PO") : __("{0} POs", [n]));
	const orders_n = (n) => (n === 1 ? __("1 purchase order") : __("{0} purchase orders", [n]));
	const icon = (n) => `<svg aria-hidden="true"><use href="#icon-${n}"></use></svg>`;

	// the page's period chips (bd_home.js, stored as "bd-home-period"): same presets, same keys
	function home_range() {
		let p;
		try { p = JSON.parse(localStorage.getItem("bd-home-period") || "null") || { key: "default" }; } catch (e) { p = { key: "default" }; }
		if (p.key === "custom") return p.from && p.to ? [p.from, p.to] : null;
		const t = frappe.datetime.str_to_obj(frappe.datetime.get_today());
		const y = t.getFullYear(), m = t.getMonth(), fy = m >= 3 ? y : y - 1;
		const add = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
		const R = { today: [t, t], yesterday: [add(t, -1), add(t, -1)], last7: [add(t, -6), t], month: [new Date(y, m, 1), t],
			last_month: [new Date(y, m - 1, 1), new Date(y, m, 0)], quarter: [new Date(y, Math.floor(m / 3) * 3, 1), t],
			fy: [new Date(fy, 3, 1), t], last_fy: [new Date(fy - 1, 3, 1), new Date(fy, 2, 31)], last12: [new Date(y, m - 11, 1), t] }[p.key];
		return R ? R.map((d) => frappe.datetime.obj_to_str(d)) : null;  // "Live" (default): every order
	}

	class BDControlTower {
		constructor(el) {
			this.$w = $(el).addClass("bd-ct");
			frappe.dom.set_style(CSS, "bd-ct-block-style");
			this.$w.html(`
				<div class="bd-tab-head bd-ct-head" data-pane="overview analytics action">
					<div><div class="bd-section-label">${__("Control Tower")}</div>
						<div class="bd-ct-sub">${__("Orders, deliveries and payments, kept in step with the ERP")}</div></div>
					<div class="bd-ct-links">
						<a href="/desk/bd-control-tower-po">${icon("shopping-cart")}${__("PO tracker")}</a>
						<a href="/desk/bd-control-tower-pr">${icon("clipboard-list")}${__("PR register")}</a>
						<a href="/desk/bd-vendor-contract">${icon("file-check")}${__("Vendor contracts")}</a>
						<a href="/desk/query-report/BD%20Purchase%20Control%20Tower">${icon("file-text")}${__("Detailed report")}</a>
					</div>
				</div>
				<div class="bd-ct-filters" data-pane="overview analytics action"></div>
				<div class="bd-ct-body"><div class="bd-kpis">${'<div class="bd-card bd-kpi is-loading"><div class="bd-kpi-value"></div></div>'.repeat(5)}</div></div>`);
			this.filters();
			this.load();
			// the page's period chips changed: follow them
			this._on = (e) => {
				if (!this.$w[0].isConnected) return $(document).off("click", this._on);
				if ($(e.target).closest(".bd-pchip, .bd-apply").length && !$(e.target).closest(".bd-ct").length) setTimeout(() => this.load(), 250);
			};
			$(document).on("click", this._on);
		}

		money(v, short) {
			const cur = this.cur || "INR";
			if (short && Math.abs(v || 0) >= 1e5 && cur === "INR") {
				const cr = Math.abs(v) >= 1e7;
				return `₹${(v / (cr ? 1e7 : 1e5)).toLocaleString("en-IN", { maximumFractionDigits: 2 })} ${cr ? "Cr" : "L"}`;
			}
			return format_currency(v || 0, cur, 0);
		}

		filters() {
			const $f = this.$w.find(".bd-ct-filters");
			const mk = (df) => {
				const c = frappe.ui.form.make_control({ df: Object.assign({ change: () => this.load() }, df),
					parent: $(`<div class="bd-ct-f"><div class="bd-ct-fl">${esc(df.label)}</div></div>`).appendTo($f), render_input: true });
				c.refresh();
				return c;
			};
			this.f = {
				company: mk({ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", placeholder: __("All companies") }),
				buyer: mk({ fieldname: "buyer", label: __("Buyer"), fieldtype: "Select", options: [""] }),
				department: mk({ fieldname: "department", label: __("Department"), fieldtype: "Select", options: [""] }),
				currency: mk({ fieldname: "currency", label: __("Currency"), fieldtype: "Select",
					options: [{ value: "All", label: __("All currencies (in INR)") }, { value: "INR", label: "INR" }] }),
			};
			this.f.currency.set_value("All");
		}

		args() {
			const a = {};
			Object.entries(this.f).forEach(([k, c]) => { const v = c.get_value(); if (v) a[k] = v; });
			const r = home_range();
			if (r) { a.from_date = r[0]; a.to_date = r[1]; }
			return a;
		}
		load() {
			clearTimeout(this._t);
			this._t = setTimeout(() => frappe.xcall("bigdaddy_hospitality.procurement.control_tower_dash.get_data", this.args(), "GET")
				.then((d) => this.$w[0].isConnected && this.render(d)).catch(() => {}), 120);
		}

		kpi(ic, label, value, sub, go, tone) {
			const tag = go ? "a" : "div";
			const href = go ? ` href="#" data-go='${esc(JSON.stringify(go))}'` : "";
			return `<${tag} class="bd-card bd-kpi"${href}>
				<div class="bd-kpi-top"><span class="bd-ico${tone ? " " + tone : ""}">${icon(ic)}</span><span class="bd-kpi-label">${esc(label)}</span></div>
				<div class="bd-kpi-value${tone ? " " + tone : ""}">${value}</div><div class="bd-kpi-delta">${sub || "&nbsp;"}</div></${tag}>`;
		}
		attention(rows) {
			const live = rows.filter((r) => r.count);
			if (!live.length) return `<div class="bd-empty"><b>${__("All clear")}</b>${__("Nothing needs attention right now.")}</div>`;
			return `<ul class="bd-rows">${live.map((r) => `<li><a href="#" data-go='${esc(JSON.stringify(r.go))}'>
				<span class="bd-row-main"><span class="bd-row-title">${esc(r.label)}</span>${r.sub ? `<div class="bd-row-sub">${esc(r.sub)}</div>` : ""}</span>
				<span class="bd-count${r.tone ? " " + r.tone : ""}">${r.count}</span></a></li>`).join("")}</ul>`;
		}
		list(rows, title_fn, sub_fn, badge_fn, empty) {
			if (!rows.length) return `<div class="bd-empty">${esc(empty)}</div>`;
			return `<ul class="bd-rows">${rows.map((r) => {
				const href = r.purchase_order ? `/desk/purchase-order/${encodeURIComponent(r.purchase_order)}` : `/desk/bd-control-tower-po/${encodeURIComponent(r.name)}`;
				return `<li><a href="${href}"><span class="bd-row-main"><span class="bd-row-title">${esc(title_fn(r))}</span>
					<div class="bd-row-sub">${esc(sub_fn(r))}</div></span>${badge_fn(r)}</a></li>`;
			}).join("")}</ul>`;
		}
		panel(title, sub, total, body, extra) {
			return `<div class="bd-card bd-panel${extra ? " " + extra : ""}"><div class="bd-panel-head"><div><div class="bd-panel-title">${esc(title)}</div>
				${sub ? `<div class="bd-panel-sub">${esc(sub)}</div>` : ""}</div>${total ? `<div class="bd-panel-total">${total}</div>` : ""}</div>${body}</div>`;
		}

		render(d) {
			this.cur = d.currency;
			const k = d.kpi;
			if (!this._opts) {
				[[this.f.buyer, d.options.buyers], [this.f.department, d.options.departments]].forEach(([c, o]) => { c.df.options = [""].concat(o); c.refresh(); });
				const cur = this.f.currency.get_value() || "All";
				this.f.currency.df.options = [{ value: "All", label: __("All currencies (in INR)") }].concat((d.currencies || []).map((c) => ({ value: c, label: c })));
				this.f.currency.refresh();
				this.f.currency.set_value(cur);
				this._opts = true;
			}
			const sym = (c) => (c === "INR" ? "₹" : c === "USD" ? "$" : c === "EUR" ? "€" : c === "GBP" ? "£" : c + " ");
			const own = (v, c) => (c === "INR" ? this.money(v, true) : String(format_currency(v || 0, c, 0)).replace(/^([^\d\s-]+)\s+/, "$1"));
			const cur_strip = (d.by_currency || []).length > 1 || (d.by_currency || []).some((x) => x.currency !== "INR") ? `
				<div class="bd-ct-curhead"><span class="bd-ct-cur-l">${esc(__("By currency"))}</span>
					${d.all_currencies ? `<span class="bd-ct-cur-note">${esc(__("Totals above are in INR. Click a currency to see it on its own."))}</span>`
						: `<button type="button" class="bd-ct-cur-all" data-cur="All">${esc(__("Show all currencies"))}</button>`}</div>
				<div class="bd-kpis bd-ct-cur" role="list" aria-label="${esc(__("By currency"))}">
					${(d.by_currency || []).map((x) => `<a href="#" class="bd-card bd-kpi bd-ct-cur-c" data-cur="${esc(x.currency)}" role="listitem"
						title="${esc(__("Show only {0}", [x.currency]))}">
						<div class="bd-kpi-top"><span class="bd-ico bd-ct-sym">${esc(sym(x.currency).trim() || x.currency.slice(0, 1))}</span>
							<span class="bd-kpi-label">${esc(x.currency)}</span></div>
						<div class="bd-kpi-value">${esc(own(x.amount, x.currency))}</div>
						<div class="bd-kpi-delta">${esc(pos_n(x.pos))}${x.currency !== "INR" && x.amount_inr != null ? " · ≈ " + esc(this.money(x.amount_inr, true)) : ""}</div></a>`).join("")}
				</div>` : "";
			// links: the ERP documents where the ERP holds the answer, the register for tracking-only figures
			const po_list = (filters) => ({ route: ["List", "Purchase Order"], filters });
			const reg = (filters) => ({ route: ["List", "BD Control Tower PO"], filters });
			const prl = (filters) => ({ route: ["List", "BD Control Tower PR"], filters });
			const rep = (view) => ({ route: ["query-report", "BD Purchase Control Tower"], filters: { view } });
			const days = (v) => (v == null ? "–" : `${v} ${__("days")}`);
			const html = `
				<div class="bd-ct-kpiset" data-pane="overview">
				<div class="bd-kpis">
					${this.kpi("shopping-cart", __("PO value"), this.money(k.total_amount, true), d.all_currencies && (d.by_currency || []).length > 1
						? __("{0} orders · {1}", [k.total_pos, d.by_currency.map((x) => x.currency).join(" + ")]) : orders_n(k.total_pos), reg({}))}
					${this.kpi("hourglass", __("Open PO value"), this.money(k.open_value, true), __("Not closed or cancelled"), po_list({ status: ["in", ["To Receive and Bill", "To Receive", "To Bill"]] }))}
					${this.kpi("triangle-alert", __("Overdue deliveries"), k.overdue_deliveries, __("Past the expected date"), reg({ delivery_overdue_days: [">", 0] }), k.overdue_deliveries ? "crit" : "")}
					${this.kpi("package-check", __("Delivered / closed"), `${k.fully_delivered} / ${k.closed}`, __("{0} partially delivered", [k.partially_delivered]), reg({ po_status: ["in", ["Fully Delivered", "Closed"]] }), "good")}
					${this.kpi("timer", __("Avg PR → PO"), days(k.tat_pr_po), __("PO → landing {0}", [days(k.tat_landing)]))}
				</div>
				<div class="bd-kpis">
					${this.kpi("receipt-text", __("Invoice value"), this.money(k.invoice_value, true), __("Bills received"), rep("Payment Advice"))}
					${this.kpi("wallet", __("Outstanding"), this.money(k.outstanding, true), __("{0} due this month", [this.money(k.due_this_month, true)]), rep("Payment Advice"), k.outstanding ? "warn" : "")}
					${this.kpi("hand-coins", __("Advance paid"), this.money(k.advance_paid, true), __("Paid against orders"), { route: ["List", "Payment Entry"], filters: { party_type: "Supplier", docstatus: 1 } })}
					${this.kpi("siren", __("Overdue payments"), k.overdue_payments, __("Past the payment due date"), reg({ payment_overdue_days: [">", 0] }), k.overdue_payments ? "crit" : "")}
					${this.kpi("clipboard-list", __("PR lines pending"), d.pr.pending, __("{0} of {1} lines; {2} urgent", [d.pr.pending, d.pr.lines, d.pr.urgent_pending]), prl({ line_status: "Pending" }), d.pr.urgent_pending ? "warn" : "")}
				</div>
				${cur_strip}
				</div>
				<div class="bd-body">
					<div class="bd-col bd-left">
						${this.panel(__("PO value by month"), __("Purchase orders booked, by PO date"), this.money(k.total_amount), `<div class="bd-chart" data-ch="monthly"></div>`)}
						<div class="bd-ct-two">
							${this.panel(__("PO value by buyer"), __("Top buyers"), "", `<div data-ch="buyers"></div>`)}
							${this.panel(__("PO value by category"), __("Purchase categories"), "", `<div data-ch="categories"></div>`)}
						</div>
						<div class="bd-ct-two">
							${this.panel(__("POs by status"), __("Where every order stands"), "", `<div data-ch="status"></div>`)}
							${this.panel(__("Outstanding by ageing"), __("Days past the payment due date"), this.money(k.outstanding, true), `<div data-ch="ageing"></div>`)}
						</div>
					</div>
					<div class="bd-col bd-right">
						${this.panel(__("Needs your attention"), "", "", this.attention([
							{ label: __("POs awaiting approval"), count: k.pending_approvals, go: po_list({ workflow_state: "Pending Approval", docstatus: 0 }) },
							{ label: __("Pending deliveries"), count: k.pending_deliveries, go: po_list({ status: ["in", ["To Receive and Bill", "To Receive"]] }) },
							{ label: __("Overdue deliveries"), count: k.overdue_deliveries, go: reg({ delivery_overdue_days: [">", 0] }), tone: "crit" },
							{ label: __("Follow-ups due"), count: k.followups_due, go: rep("Follow-ups Due") },
							{ label: __("Overdue payments"), count: k.overdue_payments, go: reg({ payment_overdue_days: [">", 0] }), tone: "crit" },
							{ label: __("Open invoices"), count: d.advice_count, go: rep("Payment Advice") },
							{ label: __("Urgent PR lines not received"), count: d.pr.urgent_pending, go: prl({ priority: "Urgent", line_status: ["!=", "Received"] }), tone: "crit" },
							{ label: __("Vendor contracts expiring (30 days)"), count: (d.contracts || {}).expiring, go: { route: ["List", "BD Vendor Contract"], filters: { status: "Expiring Soon" } } },
							{ label: __("Vendor contracts expired"), count: (d.contracts || {}).expired, go: { route: ["List", "BD Vendor Contract"], filters: { status: "Expired" } }, tone: "crit" },
						]))}
						${this.panel(__("Overdue deliveries"), __("Longest overdue first"), "", this.list(d.overdue.slice(0, 5), (r) => r.po_no,
							(r) => [r.vendor_name, r.buyer_manager].filter(Boolean).join(" · "),
							(r) => `<span class="bd-badge red">${r.delivery_overdue_days} ${__("days")}</span>`, __("No overdue deliveries")))}
						${this.panel(__("Open invoices"), __("Outstanding to pay"), "", this.list(d.advice, (r) => r.vendor_name || r.po_no,
							(r) => [r.po_no, this.money(r.outstanding_amount)].filter(Boolean).join(" · "),
							(r) => (r.payment_overdue_days ? `<span class="bd-badge red">${r.payment_overdue_days} ${__("days")}</span>` : `<span class="bd-badge grey">${__("Not due")}</span>`),
							__("No open invoices")), "bd-recent")}
					</div>
				</div>`;
			this.$w.find(".bd-ct-body").html(html);
			this.$w.find(".bd-ct-body [data-cur]").on("click", (e) => { e.preventDefault(); this.f.currency.set_value(e.currentTarget.dataset.cur); });
			this.$w.find(".bd-ct-body [data-go]").on("click", (e) => {
				e.preventDefault();
				const g = JSON.parse(e.currentTarget.dataset.go);
				frappe.route_options = g.filters;
				frappe.set_route(...g.route);
			});
			this.chart("monthly", d.monthly);
			this.bars("buyers", d.buyers, { money: true });
			this.bars("categories", d.categories, { money: true });
			this.bars("status", d.status, { unit: __("POs") });
			this.bars("ageing", d.ageing, { money: true, tone: (_x, i) => (i === 0 ? "calm" : i >= 3 ? "crit" : "warn") });
		}

		chart(key, data) {
			const el = this.$w.find(`[data-ch="${key}"]`)[0];
			if (!el) return;
			if (!data.length || !data.some((x) => x.value)) { el.innerHTML = `<div class="bd-empty">${__("Nothing to show for this period")}</div>`; return; }
			new frappe.Chart(el, {
				data: { labels: data.map((x) => x.label), datasets: [{ name: __("PO value"), values: data.map((x) => x.value) }] },
				type: "bar", height: 240, colors: ["#452f78"], barOptions: { spaceRatio: 0.5 },
				axisOptions: { xAxisMode: "tick", yAxisMode: "span", shortenYAxisNumbers: 1 },
				tooltipOptions: { formatTooltipY: (v) => this.money(v) },
			});
		}

		bars(key, data, o = {}) {
			const el = this.$w.find(`[data-ch="${key}"]`)[0];
			if (!el) return;
			if (!data.length || !data.some((x) => x.value)) { el.innerHTML = `<div class="bd-empty">${__("Nothing to show for this period")}</div>`; return; }
			const max = Math.max(...data.map((x) => x.value || 0)) || 1;
			el.innerHTML = `<div class="bd-ct-bars">${data.map((x, i) => {
				const pct = Math.max(1.5, (100 * (x.value || 0)) / max);
				const val = o.money ? this.money(x.value, true) : (o.unit === __("POs") ? pos_n(x.value) : `${x.value} ${o.unit || ""}`);
				const tip = o.money ? `${this.money(x.value)}${x.count != null ? " · " + pos_n(x.count) : ""}` : val;
				return `<div class="br" title="${esc(x.label + ": " + tip)}"><div class="l">${esc(x.label)}</div>
					<div class="t"><span class="f ${o.tone ? o.tone(x, i) : ""}" style="width:${pct}%"></span></div><div class="v">${esc(val)}</div></div>`;
			}).join("")}</div>`;
		}
	}

	const CSS = `
	.bd-ct { margin: 8px 0 24px; }
	.bd-ct-dash { padding: 0 3px; box-sizing: border-box; }  /* line up with the dashboard's own cards */
	.bd-ct-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-top: 8px; }
	.bd-ct-head .bd-section-label { margin: 0; }
	.bd-ct-sub { font-size: 12px; color: var(--bd-subtle); margin-top: 2px; }
	.bd-ct-links { display: flex; flex-wrap: wrap; gap: 6px; }
	.bd-ct-links a { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px; border: 1px solid var(--bd-border);
		background: var(--bd-card); color: var(--bd-text-2); font-size: 12.5px; text-decoration: none; }
	.bd-ct-links a:hover { border-color: var(--bd-accent); color: var(--bd-accent); text-decoration: none; }
	.bd-ct-links svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
	.bd-ct-filters { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-top: 12px; }
	.bd-ct-f { min-width: 0; }
	.bd-ct-fl { font-size: 11px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: var(--bd-muted); margin: 0 0 4px 2px; }
	.bd-ct-filters .frappe-control, .bd-ct-filters .form-group { margin: 0 !important; }
	.bd-ct-filters .control-label, .bd-ct-filters .help-box { display: none; }
	.bd-ct-filters input, .bd-ct-filters select { background: var(--bd-card) !important; border: 1px solid var(--bd-border) !important;
		border-radius: 10px !important; height: 36px; font-size: 13px; }
	.bd-ct .bd-kpis { margin-top: 12px; grid-template-columns: repeat(5, minmax(0, 1fr)); }
	.bd-ct a.bd-kpi { cursor: pointer; }
	.bd-ct .bd-kpi-top { align-items: flex-start; }
	.bd-ct .bd-kpi-label { white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.3; min-height: 32px; display: flex; align-items: center; }
	.bd-ct .bd-kpi-delta { white-space: normal; }
	.bd-ct .bd-ico.warn { background: var(--bd-orange-bg); color: var(--bd-orange); }
	.bd-ct .bd-ico.crit { background: var(--bd-red-bg); color: var(--bd-red); }
	.bd-ct .bd-ico.good { background: var(--bd-green-bg); color: var(--bd-green); }
	.bd-ct .bd-kpi-value.crit { color: var(--bd-red); }
	.bd-ct .bd-kpi-value.warn { color: var(--bd-orange); }
	.bd-ct .bd-count.crit { background: var(--bd-red-bg); color: var(--bd-red); }
	.bd-ct .bd-body { margin-top: 16px; align-items: stretch; }
	.bd-ct-curhead { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-top: 20px; }
	.bd-ct-cur-l { font-size: 12px; font-weight: 600; letter-spacing: .07em; text-transform: uppercase; color: var(--bd-muted); }
	.bd-ct-cur-note { font-size: 12px; color: var(--bd-subtle); }
	.bd-ct .bd-kpis.bd-ct-cur { margin-top: 10px; }
	.bd-ct-cur-c { cursor: pointer; }
	.bd-ct-sym { font-size: 15px; font-weight: 700; line-height: 1; }
	.bd-ct-cur-all { appearance: none; border: 1px solid var(--bd-border); background: var(--bd-card); color: var(--bd-accent); border-radius: 999px;
		padding: 5px 12px; font-size: 12.5px; cursor: pointer; }
	.bd-ct-cur-all:hover { border-color: var(--bd-accent); }
	@media (min-width: 1001px) {
		.bd-ct .bd-body > .bd-right { height: 0; min-height: 100%; }
		.bd-ct .bd-right .bd-recent { flex: 1 1 0; min-height: 170px; display: flex; flex-direction: column; overflow: hidden; }
		.bd-ct .bd-right .bd-recent .bd-rows { flex: 1 1 0; overflow-y: auto; margin-right: -8px; padding-right: 8px; }
		.bd-ct .bd-left > .bd-ct-two:last-child { flex: 1; }
		.bd-ct .bd-left > .bd-ct-two:last-child > .bd-panel { height: 100%; }
	}
	.bd-ct-two { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
	@media (max-width: 1280px) { .bd-ct .bd-kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
	@media (max-width: 1000px) { .bd-ct .bd-body, .bd-ct-two { grid-template-columns: 1fr; } }
	@media (max-width: 900px) { .bd-ct-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
	@media (max-width: 600px) { .bd-ct .bd-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
	.bd-ct-bars { margin-top: 14px; display: flex; flex-direction: column; gap: 10px; }
	.bd-ct-bars .br { display: grid; grid-template-columns: minmax(80px, 36%) 1fr auto; align-items: center; gap: 10px; font-size: 12.5px; }
	.bd-ct-bars .l { color: var(--bd-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.bd-ct-bars .t { height: 10px; background: var(--bd-sunken); border-radius: 4px; overflow: hidden; }
	.bd-ct-bars .f { display: block; height: 100%; background: #452f78; border-radius: 0 4px 4px 0; }
	.bd-ct-bars .f.calm { background: #8a7cb5; } .bd-ct-bars .f.warn { background: var(--bd-orange); } .bd-ct-bars .f.crit { background: var(--bd-red); }
	.bd-ct-bars .v { color: var(--bd-text); font-variant-numeric: tabular-nums; font-weight: 600; min-width: 64px; text-align: right; }`;

	window.BDControlTower = BDControlTower;
	window.bd_control_tower = {
		mount(el) {
			if (!el || el.__bd_ct) return el && el.__bd_ct;
			el.__bd_ct = new BDControlTower(el);
			return el.__bd_ct;
		},
	};
})();
