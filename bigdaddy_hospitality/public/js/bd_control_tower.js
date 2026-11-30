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
				<div class="bd-tab-head bd-ct-head" data-pane="overview analytics suppliers payments action">
					<div><div class="bd-section-label">${__("Control Tower")}</div>
						<div class="bd-ct-sub">${__("Orders, deliveries and payments, kept in step with the ERP")}</div></div>
					<div class="bd-ct-links">
						<a href="/desk/bd-control-tower-po">${icon("shopping-cart")}${__("PO tracker")}</a>
						<a href="/desk/bd-control-tower-pr">${icon("clipboard-list")}${__("PR register")}</a>
						<a href="/desk/bd-vendor-contract">${icon("file-check")}${__("Vendor contracts")}</a>
						<a href="/desk/query-report/BD%20Purchase%20Control%20Tower">${icon("file-text")}${__("Detailed report")}</a>
					</div>
				</div>
				<div class="bd-ct-filters" data-pane="overview analytics suppliers payments action"></div>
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

		mom_text(m) {
			if (!m) return __("Purchase orders booked, by PO date");
			const ch = m.change_pct;
			// the first days of a month say little: show last month's total until the 7th
			if (m.day < 7) return __("This month so far {0} · {1}: {2} ({3})", [this.money(m.this_value, true), m.last_label, this.money(m.last_value, true), pos_n(m.last_pos)]);
			const chg = ch == null ? "" : ` (${ch > 0 ? "+" : ""}${ch}%)`;
			return __("This month so far {0} vs {1} on the same days of {2}{3}", [this.money(m.this_value, true), this.money(m.last_mtd_value, true), m.last_label, chg]);
		}
		pipeline(steps) {
			if (!steps.length) return "";
			return `<div class="bd-ct-curhead"><span class="bd-ct-cur-l">${esc(__("Requisition to payment"))}</span>
					<span class="bd-ct-cur-note">${esc(__("Documents at each step in the ERP. Click a step to open them."))}</span></div>
				<div class="bd-card bd-ct-flow"><ol class="bd-ct-steps" style="grid-template-columns: repeat(${steps.length}, minmax(0, 1fr))">${steps.map((x, i) => {
					const ic = { "Material Request": "clipboard-list", "Request for Quotation": "send", "Supplier Quotation": "file-text", "Purchase Order": "shopping-cart",
						"Purchase Receipt": "package-check", "Purchase Invoice": "receipt-text", "Payment Entry": "wallet" }[x.doctype] || "circle";
					const sub = !x.count ? __("Not used yet") : x.drafts ? __("{0} in draft", [x.drafts]) : __("All submitted");
					return `<li class="${x.count ? "on" : "zero"}${i && steps[i - 1].count && x.count ? " link" : ""}">
						<a href="#" data-go='${esc(JSON.stringify({ route: ["List", x.doctype], filters: x.filters }))}' title="${esc(__("Open {0}", [x.label]))}">
							<span class="ic">${icon(ic)}</span><span class="no">${esc(__("Step {0}", [i + 1]))}</span>
							<span class="n">${esc(x.count)}</span><span class="l">${esc(x.label)}</span>
							<span class="s${x.drafts ? " dr" : ""}">${esc(sub)}</span></a></li>`;
				}).join("")}</ol></div>`;
		}
		suppliers_html(d, reg) {
			const dl = d.delivery || {}, c = d.contracts || {};
			const pct = (v) => (v == null ? "–" : `${v}%`);
			const rows = (d.vendors || []).map((v) => `<tr data-href='${esc(JSON.stringify(v.supplier ? ["Form", "Supplier", v.supplier] : ["List", "BD Control Tower PO"]))}'>
				<td class="nm" title="${esc(v.vendor)}">${esc(v.vendor)}</td><td class="r">${v.pos}</td><td class="r">${esc(this.money(v.value, true))}</td>
				<td><div class="bd-ct-share"><span style="width:${Math.min(100, v.share)}%"></span></div><span class="sv">${v.share}%</span></td>
				<td class="r">${v.on_time_pct == null ? "–" : `<span class="bd-badge ${v.on_time_pct >= 90 ? "green" : v.on_time_pct >= 70 ? "orange" : "red"}">${v.on_time_pct}%</span>`}</td>
				<td class="r">${v.avg_landing == null ? "–" : esc(v.avg_landing === 1 ? __("1 day") : __("{0} days", [v.avg_landing]))}</td>
				<td class="r">${v.overdue ? `<span class="bd-badge red">${v.overdue}</span>` : "0"}</td>
				<td class="r">${v.outstanding ? esc(this.money(v.outstanding, true)) : "–"}</td></tr>`).join("");
			return `<div class="bd-ct-sec" data-pane="suppliers">
				<div class="bd-ct-curhead"><span class="bd-ct-cur-l">${esc(__("Suppliers"))}</span>
					<span class="bd-ct-cur-note">${esc(__("Spend, delivery and dues by supplier"))}</span></div>
				<div class="bd-kpis">
					${this.kpi("users", __("Active suppliers"), esc(d.vendor_count || 0), __("With orders in this view"), { route: ["List", "Supplier"], filters: { disabled: 0 } })}
					${this.kpi("chart-pie", __("Top 5 share"), esc(pct(d.top5_share)), __("Of PO value with 5 suppliers"), null, d.top5_share > 60 ? "warn" : "")}
					${this.kpi("badge-check", __("On-time delivery"), esc(pct(dl.on_time_pct)), dl.measured ? __("{0} of {1} delivered on time", [dl.on_time, dl.measured]) : __("No delivered orders yet"), reg({ delivery_status: "Delivered" }), dl.on_time_pct != null && dl.on_time_pct < 80 ? "warn" : "good")}
					${this.kpi("truck", __("Late deliveries"), esc(dl.late || 0), dl.late ? __("Avg {0} days late", [dl.avg_delay]) : __("None so far"), null, dl.late ? "warn" : "")}
					${this.kpi("file-check", __("Vendor contracts"), esc(c.total || 0), esc(c.expiring ? __("{0} active · {1} expiring · {2} expired", [c.active || 0, c.expiring, c.expired || 0]) : __("{0} active · {1} expired", [c.active || 0, c.expired || 0]))
						+ (c.group ? "<br>" + esc(__("Group list: {0} ({1} in use)", [c.group, c.group_in_use])) : ""), { route: ["List", "BD Vendor Contract"], filters: { scope: "Unit" } }, c.expired ? "warn" : "")}
				</div>
				${this.suppliers_more(d)}
				${this.panel(__("Supplier scorecard"), __("Top suppliers by PO value. Click a row to open the supplier."), "", rows ? `<div class="bd-ct-tablewrap"><table class="bd-ct-table">
					<thead><tr><th>${__("Supplier")}</th><th class="r">${__("POs")}</th><th class="r">${__("PO value")}</th><th>${__("Share")}</th>
						<th class="r">${__("On time")}</th><th class="r">${__("Avg landing")}</th><th class="r">${__("Overdue")}</th><th class="r">${__("Outstanding")}</th></tr></thead>
					<tbody>${rows}</tbody></table></div>` : `<div class="bd-empty">${__("No suppliers in this view")}</div>`, "bd-ct-mt")}
			</div>`;
		}
		ring(label, pct, sub, go) {
			const v = pct == null ? null : Math.max(0, Math.min(100, pct));
			const tone = v == null ? "none" : v >= 85 ? "good" : v >= 60 ? "warn" : "crit";
			const C = 2 * Math.PI * 34;
			return `<a href="#" class="bd-card bd-ct-ring"${go ? ` data-go='${esc(JSON.stringify(go))}'` : ""} title="${esc(label)}">
				<div class="rg"><svg viewBox="0 0 84 84" aria-hidden="true"><circle cx="42" cy="42" r="34" class="trk"></circle>
					${v == null ? "" : `<circle cx="42" cy="42" r="34" class="val ${tone}" stroke-dasharray="${((C * v) / 100).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 42 42)"></circle>`}</svg>
					<span class="rv ${tone}">${v == null ? "–" : `${Math.round(v)}%`}</span></div>
				<div class="rt"><div class="rl">${esc(label)}</div><div class="rs">${esc(sub)}</div></div></a>`;
		}
		overview_html(d, k, reg, prl, rep) {
			const o = d.overview || {}, bl = d.billing || {}, dl = d.delivery || {}, pr = d.pr || {}, bills = o.bills || {};
			const pr_pct = pr.lines ? Math.round((pr.received * 100) / pr.lines) : null;
			const appr = k.total_pos ? Math.round(((k.total_pos - k.pending_approvals) * 100) / k.total_pos) : null;
			return `<div class="bd-ct-curhead"><span class="bd-ct-cur-l">${esc(__("Health check"))}</span>
					<span class="bd-ct-cur-note">${esc(__("Green from 85%, orange from 60%. Click a ring to see the orders behind it."))}</span></div>
				<div class="bd-ct-rings">
					${this.ring(__("On-time delivery"), dl.on_time_pct, dl.measured ? __("{0} of {1} on time", [dl.on_time, dl.measured]) : __("No deliveries yet"), reg({ delivery_status: "Delivered" }))}
					${this.ring(__("Delivered orders billed"), bl.billed_pct, __("{0} still unbilled", [bl.not_billed_pos || 0]), reg({ delivery_status: "Delivered" }))}
					${this.ring(__("Bills paid"), bills.paid_pct, __("{0} of {1}", [this.money(bills.paid || 0, true), this.money(bills.invoiced || 0, true)]), rep("Payment Advice"))}
					${this.ring(__("PR lines received"), pr_pct, __("{0} of {1} lines", [pr.received || 0, pr.lines || 0]), prl({ line_status: "Received" }))}
					${this.ring(__("Orders approved"), appr, __("{0} waiting", [k.pending_approvals || 0]), { route: ["List", "Purchase Order"], filters: { workflow_state: "Pending Approval", docstatus: 0 } })}
				</div>
				<div class="bd-ct-three">
					${this.panel(__("Delivery status"), __("Every order, by where the goods are"), pos_n(k.total_pos), `<div class="bd-ct-donut" data-dn="delivery"></div>`)}
					${this.panel(__("Spend by company"), __("PO value per group company"), this.money(k.total_amount, true), `<div class="bd-ct-donut" data-dn="company"></div>`)}
					${this.panel(__("Billed money"), __("Paid, not yet due and overdue"), this.money(bills.invoiced || 0, true), `<div class="bd-ct-donut" data-dn="bills"></div>`)}
				</div>`;
		}
		draw_overview(d) {
			const o = d.overview || {}, b = o.bills || {};
			// colours: the dataviz reference palette (validated); status meaning for delivery and bills
			const STATUS = { Delivered: "#008a17", "Partially Delivered": "#f2a600", Pending: "#257de0" };
			this.donut("delivery", (o.delivery_mix || []).map((x) => ({ label: x.label, value: x.value, color: STATUS[x.key] || "#9aa5b1" })), (v) => pos_n(v));
			const CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"];
			this.donut("company", (d.companies || []).map((x, i) => ({ label: x.label, value: Math.round(x.value), color: CAT[i % CAT.length] })), (v) => this.money(v, true));
			this.donut("bills", [{ label: __("Paid"), value: Math.round(b.paid || 0), color: "#008a17" }, { label: __("Not yet due"), value: Math.round(b.not_due || 0), color: "#257de0" },
				{ label: __("Overdue"), value: Math.round(b.overdue || 0), color: "#ec4647" }].filter((x) => x.value > 0), (v) => this.money(v, true));
		}
		donut(key, data, fmt) {
			const el = this.$w.find(`[data-dn="${key}"]`)[0];
			if (!el) return;
			if (!data.length) { el.innerHTML = `<div class="bd-empty">${__("Nothing to show for this period")}</div>`; return; }
			const total = data.reduce((a, x) => a + x.value, 0) || 1;
			// SVG donut: thin ring, 2px gaps between slices, total in the middle, hover for each slice
			const R = 58, C = 2 * Math.PI * R, gap = data.length > 1 ? 2.5 : 0;
			let at = 0;
			const segs = data.map((x) => {
				const len = (C * x.value) / total;
				const seg = `<circle cx="80" cy="80" r="${R}" class="sg" stroke="${x.color}" stroke-dasharray="${Math.max(0.6, len - gap).toFixed(2)} ${C.toFixed(2)}"
					stroke-dashoffset="${(-at).toFixed(2)}" transform="rotate(-90 80 80)"><title>${esc(`${x.label}: ${fmt(x.value)} (${Math.round((x.value * 100) / total)}%)`)}</title></circle>`;
				at += len;
				return seg;
			}).join("");
			el.innerHTML = `<div class="bd-ct-dn"><div class="bd-ct-dn-ring"><svg viewBox="0 0 160 160" role="img" aria-label="${esc(data.map((x) => `${x.label} ${fmt(x.value)}`).join(", "))}">
					<circle cx="80" cy="80" r="${R}" class="tk"></circle>${segs}</svg>
					<div class="mid"><b>${esc(fmt(total))}</b><span>${esc(__("total"))}</span></div></div>
				<ul class="bd-ct-legend">${data.map((x) => `<li><span class="sw" style="background:${x.color}"></span>
				<span class="lb" title="${esc(x.label)}">${esc(x.label)}</span><span class="vl">${esc(fmt(x.value))}</span><span class="pc">${Math.round((x.value * 100) / total)}%</span></li>`).join("")}</ul></div>`;
		}
		compact(v) {
			const a = Math.abs(v || 0), sym = (this.cur || "INR") === "INR" ? "₹" : "";
			if ((this.cur || "INR") !== "INR") return this.money(v, true);
			if (a >= 1e7) return `${sym}${(v / 1e7).toFixed(2).replace(/\.?0+$/, "")} Cr`;
			if (a >= 1e5) return `${sym}${(v / 1e5).toFixed(1).replace(/\.0$/, "")} L`;
			if (a >= 1e3) return `${sym}${(v / 1e3).toFixed(1).replace(/\.0$/, "")}k`;
			return `${sym}${Math.round(v || 0)}`;
		}
		columns(key, data, o = {}) {
			const el = this.$w.find(`[data-col="${key}"]`)[0];
			if (!el) return;
			const val = (x) => (o.money ? x.value : x.count) || 0;
			if (!data.length || !data.some((x) => val(x))) { el.innerHTML = `<div class="bd-empty">${__("Nothing to show for this period")}</div>`; return; }
			const max = Math.max(...data.map(val)) || 1;
			const fmt = (x) => (o.money ? this.compact(val(x)) : String(val(x)));
			el.innerHTML = `<div class="bd-ct-cols" style="grid-template-columns: repeat(${data.length}, minmax(0, 1fr))">${data.map((x) => {
				const h = val(x) ? Math.max(3, (100 * val(x)) / max) : 0;
				const tip = `${x.label}: ${o.money ? this.money(val(x)) : val(x)}${o.money && x.count != null ? " · " + pos_n(x.count) : ""}${x.share != null ? " · " + x.share + "% " + __("of value") : ""}`;
				return `<div class="k-col" title="${esc(tip)}"><div class="k-val">${val(x) ? esc(fmt(x)) : ""}</div>
					<div class="k-trk"><span class="k-bar ${x.tone || o.tone || ""}" style="height:${h}%"></span></div>
					<div class="k-lbl">${esc(x.label)}</div>${o.sub ? `<div class="k-sub">${esc(o.sub(x))}</div>` : ""}</div>`;
			}).join("")}</div>`;
		}
		area(key, w) {
			const el = this.$w.find(`[data-ch="${key}"]`)[0];
			if (!el) return;
			if (!w.some((x) => x.value)) { el.innerHTML = `<div class="bd-empty">${__("Nothing to show for this period")}</div>`; return; }
			const max = Math.max(...w.map((x) => x.value)) * 1.1 || 1, n = w.length;
			const X = (i) => ((i + 0.5) * 100) / n, Y = (v) => 100 - (v * 100) / max;
			const pts = w.map((x, i) => `${X(i).toFixed(2)},${Y(x.value).toFixed(2)}`).join(" ");
			const cols = `grid-template-columns: repeat(${n}, minmax(0, 1fr))`;
			el.innerHTML = `<div class="bd-ct-area"><div class="plot"><span class="ymax">${esc(this.money(max / 1.1, true))}</span>
				<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polygon class="ar" points="${X(0).toFixed(2)},100 ${pts} ${X(n - 1).toFixed(2)},100"></polygon>
					<polyline class="ln" points="${pts}"></polyline></svg>
				<div class="hits" style="${cols}">${w.map((x) => `<div class="hit"><span class="dot" style="top:${Y(x.value).toFixed(2)}%"></span>
					<span class="tip" style="bottom:calc(${(100 - Y(x.value)).toFixed(2)}% + 10px)">${esc(__("Week of {0}", [x.label]))}: ${esc(this.money(x.value, true))} · ${esc(pos_n(x.count))}</span></div>`).join("")}</div></div>
				<div class="xl" style="${cols}">${w.map((x, i) => `<span>${i % 2 === 0 || n <= 8 ? esc(x.label) : ""}</span>`).join("")}</div></div>`;
		}
		coverage(rows) {
			if (!rows.length) return `<div class="bd-empty">${__("No delivered orders yet")}</div>`;
			return `<div class="bd-ct-cov">${rows.map((x) => {
				const tone = x.pct >= 85 ? "good" : x.pct >= 60 ? "warn" : "crit";
				return `<div class="rw" title="${esc(`${x.label}: ${this.money(x.billed)} billed of ${this.money(x.delivered)} delivered`)}"><div class="l">${esc(x.label)}</div>
					<div class="t"><span class="${tone}" style="width:${Math.max(1.5, x.pct)}%"></span></div><div class="p ${tone}">${x.pct}%</div>
					<div class="s">${esc(__("{0} of {1} delivered POs unbilled · {2} delivered", [x.unbilled_pos, x.pos, this.money(x.delivered, true)]))}</div></div>`;
			}).join("")}</div>`;
		}
		actions_more(d) {
			const ac = d.actions || {};
			const ago = (n) => (n == null ? "" : n === 0 ? __("today") : n === 1 ? __("1 day") : __("{0} days", [n]));
			const appr = this.list(ac.approvals || [], (r) => r.vendor_name || r.po_no, (r) => [r.po_no, this.money(r.po_amount), r.buyer_manager].filter(Boolean).join(" · "),
				(r) => `<span class="bd-badge ${r.days > 7 ? "red" : r.days > 2 ? "orange" : "grey"}">${esc(ago(r.days))}</span>`, __("Nothing waiting for approval"));
			const fol = this.list(d.followups || [], (r) => r.vendor_name || r.po_no, (r) => [r.po_no, r.buyer_manager].filter(Boolean).join(" · "),
				(r) => `<span class="bd-badge orange">${esc(frappe.datetime.str_to_user(r.next_followup_date))}</span>`, __("No follow-ups due"));
			const urg = (ac.urgent || []).length ? `<ul class="bd-rows">${ac.urgent.map((u) => `<li><a href="${u.material_request ? "/desk/material-request/" + encodeURIComponent(u.material_request) : "/desk/bd-control-tower-pr/" + encodeURIComponent(u.name)}">
				<span class="bd-row-main"><span class="bd-row-title">${esc(u.item_name || u.pr_no)}</span><div class="bd-row-sub">${esc([u.material_request || u.pr_no, `${u.pending_qty || 0} ${u.uom || ""}`.trim(), u.department].filter(Boolean).join(" · "))}</div></span>
				<span class="bd-badge ${u.days > 14 ? "red" : "orange"}">${esc(ago(u.days))}</span></a></li>`).join("")}</ul>`
				: `<div class="bd-empty"><b>${__("All clear")}</b>${__("No urgent lines waiting.")}</div>`;
			return `<div class="bd-ct-sec" data-pane="action">
				<div class="bd-ct-three">
					${this.panel(__("Waiting for approval"), __("{0} POs · {1}, oldest first", [ac.approvals_count || 0, this.money(ac.approvals_value || 0, true)]), "", appr)}
					${this.panel(__("Follow-ups due"), __("Supplier follow-ups due today or earlier"), "", fol)}
					${this.panel(__("Urgent requisition lines"), __("Marked urgent, not yet received, oldest first"), "", urg)}
				</div>
			</div>`;
		}
		analytics_top(d) {
			const a = (d.analytics || {}).stats || {}, w = (d.analytics || {}).weekly || [];
			const last4 = w.slice(-5, -1).reduce((t, x) => t + x.value, 0) / 4;
			const big = a.max_ref ? { route: a.max_is_po ? ["Form", "Purchase Order", a.max_ref] : ["Form", "BD Control Tower PO", a.max_ref] } : null;
			return `<div class="bd-ct-sec" data-pane="analytics">
				<div class="bd-kpis">
					${this.kpi("calculator", __("Average PO"), esc(this.money(a.avg || 0, true)), __("Median {0} · {1}", [this.money(a.median || 0, true), pos_n(a.count || 0)]))}
					${this.kpi("trophy", __("Largest PO"), esc(this.money(a.max || 0, true)), a.max_vendor || "", big)}
					${this.kpi("chart-pie", __("Top 20% of orders"), esc(a.top20_share == null ? "–" : a.top20_share + "%"), __("of PO value, in {0}", [pos_n(a.top20_n || 0)]), null, a.top20_share > 80 ? "warn" : "")}
					${this.kpi("trending-up", __("Weekly run-rate"), esc(this.money(last4 || 0, true)), __("Average of the last 4 full weeks"))}
					${this.kpi("timer", __("Requisition to landing"), esc(this.days_txt(a.lead_avg)), __("Average, PR raised to goods landed"))}
				</div>
			</div>`;
		}
		analytics_more(d) {
			const h = (d.analytics || {}).heat || {};
			const heat = (h.rows || []).length ? `<div class="bd-ct-tablewrap"><table class="bd-ct-heat"><thead><tr><th></th>${h.cols.map((c, i) =>
				`<th title="${esc(h.cols_full[i])}">${esc(c)}</th>`).join("")}<th class="tot">${__("Total")}</th></tr></thead><tbody>${h.rows.map((r, i) => {
					const vals = h.values[i], tot = vals.reduce((a, v) => a + v, 0);
					return `<tr><th class="rh" title="${esc(r)}">${esc(r)}</th>${vals.map((v, j) => {
						const pct = h.max ? Math.round((v * 100) / h.max) : 0;
						const bg = v ? `background: color-mix(in srgb, #452f78 ${Math.max(8, pct)}%, var(--bd-card)); color: ${pct > 50 ? "#fff" : "var(--bd-text)"};` : "";
						return `<td style="${bg}" title="${esc(`${r} · ${h.cols_full[j]}: ${this.money(v)}`)}">${v ? esc(this.money(v, true)) : "–"}</td>`;
					}).join("")}<td class="tot">${esc(this.money(tot, true))}</td></tr>`;
				}).join("")}</tbody></table></div>` : `<div class="bd-empty">${__("Nothing to show for this period")}</div>`;
			return `<div class="bd-ct-sec" data-pane="analytics">
				<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Weekly PO value"), __("Last 12 weeks, by PO date"), "", `<div class="bd-chart" data-ch="weekly"></div>`)}
					${this.panel(__("Order size mix"), __("Number of POs by order value · share of total value below"), "", `<div data-col="sizes"></div>`)}
				</div>
				<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("PR → PO lead time"), __("How many orders took how long to raise"), "", `<div data-col="tats"></div>`)}
					${this.panel(__("Buyer workload"), __("Open and completed orders per buyer"), "", `<div data-st="load"></div>`)}
				</div>
				${this.panel(__("Spend map: category × company"), __("PO value per purchase category and company. Darker means more spend."), "", heat, "bd-ct-mt")}
			</div>`;
		}
		suppliers_more(d) {
			const abc = (d.analytics || {}).abc || [], sx = d.suppliers_x || {};
			const tone = { A: "#452f78", B: "#8a7cb5", C: "#cfc8e6" };
			const tiles = abc.map((x) => `<div class="bd-ct-abc-t"><span class="k" style="background:${tone[x.cls]};${x.cls === "C" ? "color:#452f78" : ""}">${x.cls}</span>
				<div><div class="v">${esc(__("{0} suppliers", [x.suppliers]))}</div><div class="s">${esc(__("{0}% of spend · {1}", [x.share, this.money(x.value, true)]))}</div>
				<div class="nm" title="${esc(x.names.join(", "))}">${esc(x.names.slice(0, 3).join(", "))}${x.suppliers > 3 ? "…" : ""}</div></div></div>`).join("");
			const bar = `<div class="bd-ct-abc-bar">${abc.map((x) => `<span style="width:${x.share}%;background:${tone[x.cls]}" title="${esc(`${x.cls}: ${x.share}%`)}"></span>`).join("")}</div>`;
			return `<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Supplier ABC (80/20)"), __("A: the suppliers that make 80% of spend. B: the next 15%. C: the rest."), "", `${bar}<div class="bd-ct-abc">${tiles}</div>`)}
					${this.panel(__("Delivery performance"), __("Every order, by delivery against its expected date"), "", `<div class="bd-ct-donut" data-dn="dperf"></div>`)}
				</div>
				<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Supplier base"), __("{0} repeat suppliers carry {1}% of spend", [sx.repeat || 0, sx.repeat_value_share == null ? 0 : sx.repeat_value_share]), "", `<div class="bd-ct-donut" data-dn="base"></div>`)}
					${this.panel(__("Spend under contract"), __("Share of PO value placed with suppliers that hold a live vendor contract"), "", `<div class="bd-ct-big">
						<div class="n ${sx.contract_share ? "" : "warn"}">${esc((sx.contract_share || 0) + "%")}</div>
						<div class="t">${sx.contract_share ? esc(__("{0} with {1} contracted suppliers", [this.money(sx.contract_value, true), sx.contract_suppliers])) :
							esc(__("None of the suppliers ordered from in this view has a live vendor contract. Contracted suppliers: {0}.", [(d.contracts || {}).active || 0]))}</div>
						<a class="bd-link" href="/desk/bd-vendor-contract">${esc(__("Open vendor contracts"))} &rarr;</a></div>`)}
				</div>`;
		}
		payments_more_top(d) {
			return `<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Due week by week"), __("Outstanding by the week it falls due; overdue first"), "", `<div data-col="weeks"></div>`)}
					${this.panel(__("Outstanding by company"), __("What each company owes"), "", `<div class="bd-ct-donut" data-dn="owe_co"></div>`)}
				</div>`;
		}
		payments_more_bottom(d) {
			const p = d.payments_x || {};
			const age = p.avg_age == null ? __("No unpaid bills with a date") : __("Unpaid bills are {0} old on average; the oldest is {1} ({2})", [this.days_txt(p.avg_age), this.days_txt(p.oldest_days), p.oldest_vendor || ""]);
			return `<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Overdue by supplier"), age, "", `<div data-ch="od_sup"></div>`)}
					${this.panel(__("Payment health"), __("Billed money: paid, not yet due and overdue"), "", `<div class="bd-ct-donut" data-dn="bills2"></div>`)}
				</div>`;
		}
		draw_more(d) {
			const an = d.analytics || {}, sx = d.suppliers_x || {}, px = d.payments_x || {}, b = (d.overview || {}).bills || {};
			this.area("weekly", an.weekly || []);
			const ax = d.advance_x || {}, sp = ax.split || {};
			this.donut("adv_split", [{ label: __("Adjusted against bills"), value: Math.round(sp.adjusted || 0), color: "#008a17" },
				{ label: __("Goods in, bill pending"), value: Math.round(sp.awaiting_bill || 0), color: "#f2a600" },
				{ label: __("Goods not received yet"), value: Math.round(sp.awaiting_goods || 0), color: "#ec4647" }].filter((x) => x.value), (v) => this.money(v, true));
			this.columns("adv_co", ax.by_company || [], { money: true });
			this.columns("sizes", an.sizes || [], { sub: (x) => `${x.share}%` });
			this.columns("tats", (an.tats || []).map((x, i) => Object.assign({ tone: i >= 4 ? "crit" : i >= 3 ? "warn" : "" }, x)));
			this.columns("weeks", px.weeks || [], { money: true });
			// buyer workload: open vs completed, stacked
			const st = this.$w.find('[data-st="load"]')[0];
			if (st) {
				const rows = (d.buyers_perf || []).filter((x) => x.pos).slice(0, 10);
				const max = Math.max(1, ...rows.map((x) => x.pos));
				st.innerHTML = rows.length ? `<div class="bd-ct-key"><span><i style="background:#f47230"></i>${__("Open")}</span><span><i style="background:#257de0"></i>${__("Completed")}</span></div>
					<div class="bd-ct-bars">${rows.map((x) => { const done = x.pos - x.open;
						return `<div class="br" title="${esc(`${x.buyer}: ${x.open} ${__("open")}, ${done} ${__("completed")}`)}"><div class="l">${esc(x.buyer)}</div>
						<div class="t bd-ct-stack" style="background:transparent">${x.open ? `<span style="width:${(x.open * 100) / max}%;background:#f47230"></span>` : ""}${done ? `<span style="width:${(done * 100) / max}%;background:#257de0"></span>` : ""}</div>
						<div class="v">${x.open} / ${x.pos}</div></div>`; }).join("")}</div>` : `<div class="bd-empty">${__("No orders in this view")}</div>`;
			}
			const m = sx.delivery_mix || {};
			this.donut("dperf", [{ label: __("On time"), value: m.on_time || 0, color: "#008a17" }, { label: __("Delivered late"), value: m.late || 0, color: "#f2a600" },
				{ label: __("Overdue, not delivered"), value: m.overdue || 0, color: "#ec4647" }, { label: __("On track"), value: m.on_track || 0, color: "#257de0" },
				{ label: __("No dates to measure"), value: m.no_date || 0, color: "#9aa5b1" }].filter((x) => x.value), (v) => pos_n(v));
			this.donut("base", [{ label: __("Repeat suppliers (2+ POs)"), value: sx.repeat || 0, color: "#257de0" },
				{ label: __("One-off suppliers"), value: sx.one_off || 0, color: "#f47230" }].filter((x) => x.value), (v) => (v === 1 ? __("1 supplier") : __("{0} suppliers", [v])));
			const CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"];
			this.donut("owe_co", (px.by_company || []).map((x, i) => ({ label: x.label, value: Math.round(x.value), color: CAT[i % CAT.length] })), (v) => this.money(v, true));
			this.bars("od_sup", px.overdue_by_supplier || [], { money: true, tone: () => "crit" });
			this.donut("bills2", [{ label: __("Paid"), value: Math.round(b.paid || 0), color: "#008a17" }, { label: __("Not yet due"), value: Math.round(b.not_due || 0), color: "#257de0" },
				{ label: __("Overdue"), value: Math.round(b.overdue || 0), color: "#ec4647" }].filter((x) => x.value), (v) => this.money(v, true));
		}
		days_txt(v) {
			return v == null ? "–" : v === 1 ? __("1 day") : __("{0} days", [v]);
		}
		table(cols, rows, empty) {
			if (!rows.length) return `<div class="bd-empty">${esc(empty)}</div>`;
			return `<div class="bd-ct-tablewrap"><table class="bd-ct-table"><thead><tr>${cols.map((c) => `<th class="${c.r ? "r" : ""}">${esc(c.label)}</th>`).join("")}</tr></thead>
				<tbody>${rows.map((r) => `<tr${r._href ? ` data-href='${esc(JSON.stringify(r._href))}'` : ""}>${cols.map((c) => `<td class="${c.r ? "r" : ""}${c.cls ? " " + c.cls : ""}">${c.html(r)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
		}
		team_html(d) {
			const flag = (n, tone) => (n ? `<span class="bd-badge ${tone}">${n}</span>` : "0");
			const tat = (v, warn) => (v == null ? "–" : `<span class="${v > warn ? "bd-ct-warnv" : ""}">${esc(this.days_txt(v))}</span>`);
			const buyers = (d.buyers_perf || []).map((b) => Object.assign({ _href: ["List", "BD Control Tower PO", { buyer_manager: b.buyer }] }, b));
			return `<div class="bd-ct-sec" data-pane="analytics">
				<div class="bd-ct-two bd-ct-mt bd-ct-wide">
					${this.panel(__("Buyer performance"), __("Orders, speed and open work per buyer. Click a row for that buyer's orders."), "", this.table([
						{ label: __("Buyer"), cls: "nm", html: (b) => esc(b.buyer) },
						{ label: __("POs"), r: 1, html: (b) => b.pos },
						{ label: __("PO value"), r: 1, html: (b) => esc(this.money(b.value, true)) },
						{ label: __("Open"), r: 1, html: (b) => b.open },
						{ label: __("PR → PO"), r: 1, html: (b) => tat(b.tat, 15) },
						{ label: __("PO → landing"), r: 1, html: (b) => tat(b.landing, 10) },
						{ label: __("Overdue"), r: 1, html: (b) => flag(b.overdue, "red") },
						{ label: __("Follow-ups due"), r: 1, html: (b) => flag(b.followups, "orange") },
					], buyers, __("No orders in this view")))}
					${this.panel(__("Lead time by category"), __("Average days, requisition to goods landing"), "", this.table([
						{ label: __("Category"), cls: "nm", html: (c) => esc(c.category) },
						{ label: __("POs"), r: 1, html: (c) => c.pos },
						{ label: __("PR → PO"), r: 1, html: (c) => tat(c.tat, 15) },
						{ label: __("PO → landing"), r: 1, html: (c) => tat(c.landing, 10) },
						{ label: __("Total"), r: 1, html: (c) => `<b>${esc(this.days_txt(c.total))}</b>` },
					], d.lead_times || [], __("No orders in this view")))}
				</div>
			</div>`;
		}
		advances_html(d, reg) {
			const a = d.advances || {}, bl = d.billing || {};
			const n = (x) => pos_n(x || 0);
			const due = (r) => (r.delivery_overdue_days ? `<span class="bd-badge red">${r.delivery_overdue_days} ${__("days late")}</span>`
				: r.expected_delivery_date ? `<span class="bd-badge grey">${esc(__("Due {0}", [frappe.datetime.str_to_user(r.expected_delivery_date)]))}</span>` : `<span class="bd-badge grey">${__("No date")}</span>`);
			const over = (a.over_po || []).length ? `<div class="bd-ct-alert">${icon("triangle-alert")}<div><b>${esc(__("{0} paid in advance above the order value", [n(a.over_po.length)]))}</b>
				<div>${a.over_po.slice(0, 3).map((r) => `<a href="${r.purchase_order ? "/desk/purchase-order/" + encodeURIComponent(r.purchase_order) : "/desk/bd-control-tower-po/" + encodeURIComponent(r.name)}">${esc(r.po_no)}</a>
					${esc(r.vendor_name || "")}: ${esc(__("advance {0} on a PO of {1}", [this.money(r.advance_paid), this.money(r.po_amount)]))}`).join(" · ")}</div>
				<div class="bd-ct-alert-sub">${esc(__("Correct the register, or recover the excess from the supplier."))}</div></div></div>` : "";
			return `<div class="bd-ct-sec" data-pane="advances">
				<div class="bd-ct-curhead"><span class="bd-ct-cur-l">${esc(__("Advances"))}</span>
					<span class="bd-ct-cur-note">${esc(__("Money paid before goods or bills, and how much is still exposed"))}</span></div>
				${over}
				<div class="bd-kpis">
					${this.kpi("hand-coins", __("Advance paid"), esc(this.money(a.total || 0, true)), a.pct_of_po == null ? n(a.pos) : __("{0} · {1}% of PO value", [n(a.pos), a.pct_of_po]), reg({ advance_paid: [">", 0] }))}
					${this.kpi("package-open", __("Advance at risk"), esc(this.money(a.exposed || 0, true)), __("{0} not delivered yet", [n(a.exposed_pos)]), reg({ advance_paid: [">", 0], delivery_status: ["!=", "Delivered"] }), a.exposed ? "warn" : "")}
					${this.kpi("triangle-alert", __("Advance on late orders"), esc(this.money(a.exposed_overdue || 0, true)), __("{0} past the delivery date", [n(a.exposed_overdue_pos)]), reg({ advance_paid: [">", 0], delivery_overdue_days: [">", 0] }), a.exposed_overdue ? "crit" : "good")}
					${this.kpi("receipt-text", __("Advance not yet billed"), esc(this.money(a.unbilled || 0, true)), __("{0} without a bill to adjust it", [n(a.unbilled_pos)]), reg({ advance_paid: [">", 0], invoice_value: ["in", [0, null]] }), a.unbilled ? "warn" : "")}
					${this.kpi("file-text", __("Orders on advance terms"), esc(a.terms_pos || 0), __("{0} PO value", [this.money(a.terms_value || 0, true)]), reg({ payment_terms: ["like", "%advance%"] }))}
				</div>
				<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Where the advance stands"), __("Every rupee paid in advance, by what has happened since"), this.money(a.total || 0, true), `<div class="bd-ct-donut" data-dn="adv_split"></div>`)}
					${this.panel(__("Advance by company"), __("Advance paid per group company"), "", `<div data-col="adv_co"></div>`)}
				</div>
				<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Advance at risk"), __("Advance paid, goods not received. Most overdue first."), this.money(a.exposed || 0, true), this.list(a.risk || [], (r) => r.vendor_name || r.po_no,
						(r) => [r.po_no, __("advance {0} of {1}", [this.money(r.advance_paid), this.money(r.po_amount)])].join(" · "), due, __("No advance waiting on goods")))}
					${this.panel(__("Advances by supplier"), __("Who holds our money"), "", `<div data-ch="adv_sup"></div>`)}
				</div>
				<div class="bd-ct-curhead"><span class="bd-ct-cur-l">${esc(__("Billing"))}</span>
					<span class="bd-ct-cur-note">${esc(__("Goods received against bills booked"))}</span></div>
				<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Delivered, bill pending"), bl.delivered_pos ? __("{0} of {1} delivered orders have no bill · {2}% billed by value", [bl.not_billed_pos, bl.delivered_pos, bl.billed_pct == null ? 0 : bl.billed_pct]) : __("No delivered orders yet"),
						this.money(bl.not_billed_value || 0, true), this.list(bl.rows || [], (r) => r.vendor_name || r.po_no, (r) => [r.po_no, this.money(r.po_amount)].filter(Boolean).join(" · "),
						() => `<span class="bd-badge orange">${__("No bill")}</span>`, __("Every delivered order is billed")))}
					${this.panel(__("Payment terms mix"), __("PO value by payment terms. Advance terms in orange."), "", `<div data-ch="terms"></div>`)}
				</div>
				${this.panel(__("Billing coverage by company"), __("Delivered value that has a bill booked against it"), "", this.coverage(d.billing_by_company || []), "bd-ct-mt")}
			</div>`;
		}
		payments_html(d, k, reg, rep) {
			const cash = d.cash || [], m = d.msme || {};
			const b = (i) => cash[i] || { value: 0, count: 0 };
			const bills = (n) => (n === 1 ? __("1 bill") : __("{0} bills", [n]));
			const msme_rows = (m.rows || []).length ? this.list(m.rows, (r) => r.vendor_name || r.po_no, (r) => [r.po_no, this.money(r.outstanding_amount)].filter(Boolean).join(" · "),
				(r) => `<span class="bd-badge red">${r.days} ${__("days")}</span>`, "")
				: `<div class="bd-empty"><b>${__("All clear")}</b>${esc(__("No dues to MSME suppliers older than {0} days.", [m.limit || 45]))}</div>`;
			return `<div class="bd-ct-sec" data-pane="payments">
				<div class="bd-ct-curhead"><span class="bd-ct-cur-l">${esc(__("Payments"))}</span>
					<span class="bd-ct-cur-note">${esc(__("What falls due, and when"))}</span></div>
				<div class="bd-kpis">
					${this.kpi("siren", __("Overdue amount"), esc(this.money(b(0).value, true)), bills(b(0).count), reg({ payment_overdue_days: [">", 0] }), b(0).value ? "crit" : "")}
					${this.kpi("calendar-clock", __("Due in 7 days"), esc(this.money(b(1).value, true)), bills(b(1).count), rep("Payment Advice"), b(1).value ? "warn" : "")}
					${this.kpi("calendar-days", __("Due in 8-30 days"), esc(this.money(b(2).value, true)), bills(b(2).count), rep("Payment Advice"))}
					${this.kpi("shield-alert", __("MSME dues > {0} days", [m.limit || 45]), esc(this.money(m.late_amount || 0, true)), !m.suppliers ? __("No MSME suppliers marked") : m.bills ? __("{0} of {1} to MSME suppliers", [m.late || 0, bills(m.bills)]) : __("Nothing owed to MSME suppliers"), { route: ["List", "Supplier"], filters: { bd_msme_no: ["is", "set"] } }, m.late ? "crit" : "good")}
					${this.kpi("calendar-x", __("No due date"), esc(this.money(b(6).value, true)), b(6).count ? __("{0}: set the payment terms", [bills(b(6).count)]) : __("Every bill has a due date"), reg({ outstanding_amount: [">", 0], payment_due_date: ["is", "not set"] }), b(6).count ? "warn" : "")}
				</div>
				${this.payments_more_top(d)}
				<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Cash-out forecast"), __("Outstanding by when it falls due"), this.money(k.outstanding, true), `<div data-ch="cash"></div>`)}
					${this.panel(__("Outstanding by ageing"), __("Days past the payment due date"), this.money(k.outstanding, true), `<div data-ch="ageing"></div>`)}
				</div>
				<div class="bd-ct-two bd-ct-mt">
					${this.panel(__("Outstanding by supplier"), __("Who we owe the most"), "", `<div data-ch="owed"></div>`)}
					${this.panel(__("MSME suppliers past {0} days", [m.limit || 45]), __("MSMED Act: pay MSME suppliers within 45 days"), "", msme_rows)}
				</div>
				${this.payments_more_bottom(d)}
			</div>`;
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
			const cur_tot = (d.by_currency || []).reduce((a, x) => a + (x.amount_inr || 0), 0);
			const cur_strip = (d.by_currency || []).length > 1 || (d.by_currency || []).some((x) => x.currency !== "INR") ? `
				<div class="bd-ct-curhead"><span class="bd-ct-cur-l">${esc(__("By currency"))}</span>
					${d.all_currencies ? `<span class="bd-ct-cur-note">${esc(__("Totals above are in INR. Click a currency to see it on its own."))}</span>`
						: `<button type="button" class="bd-ct-cur-all" data-cur="All">${esc(__("Show all currencies"))}</button>`}</div>
				<div class="bd-ct-curgrid" role="list" aria-label="${esc(__("By currency"))}">
					${(d.by_currency || []).map((x) => {
						const share = cur_tot && x.amount_inr != null ? (x.amount_inr * 100) / cur_tot : null;
						const shown = share == null ? "" : share > 0 && share < 1 ? "<1%" : `${Math.round(share)}%`;
						return `<a href="#" class="bd-card bd-ct-cur-c" data-cur="${esc(x.currency)}" role="listitem" title="${esc(__("Show only {0}", [x.currency]))}">
						<div class="ch"><span class="bd-ico bd-ct-sym">${esc(sym(x.currency).trim() || x.currency.slice(0, 1))}</span>
							<span class="cc">${esc(x.currency)}</span>${shown ? `<span class="sh">${esc(__("{0} of spend", [shown]))}</span>` : ""}</div>
						<div class="cv">${esc(own(x.amount, x.currency))}</div>
						<div class="cs">${esc(pos_n(x.pos))}${x.currency !== "INR" && x.amount_inr != null ? " · ≈ " + esc(this.money(x.amount_inr, true)) : ""}</div>
						${share == null ? "" : `<div class="cb"><span style="width:${Math.max(1.5, share).toFixed(1)}%"></span></div>`}</a>`;
					}).join("")}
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
				${this.overview_html(d, k, reg, prl, rep)}
				${cur_strip}
				${this.pipeline(d.pipeline || [])}
				</div>
				${this.analytics_top(d)}
				<div class="bd-body" data-pane="analytics action">
					<div class="bd-col bd-left">
						${this.panel(__("PO value by month"), this.mom_text(d.mom), this.money(k.total_amount), `<div class="bd-chart" data-ch="monthly"></div>`)}
						<div class="bd-ct-two">
							${this.panel(__("PO value by buyer"), __("Top buyers"), "", `<div data-ch="buyers"></div>`)}
							${this.panel(__("PO value by category"), __("Purchase categories"), "", `<div data-ch="categories"></div>`)}
						</div>
						<div class="bd-ct-two">
							${this.panel(__("PO value by company"), __("Each group company"), "", `<div data-ch="companies"></div>`)}
							${this.panel(__("PO value by department"), __("Who is buying"), "", `<div data-ch="departments"></div>`)}
						</div>
						<div class="bd-ct-two">
							${this.panel(__("POs by status"), __("Where every order stands"), "", `<div data-ch="status"></div>`)}
							${this.panel(__("Top suppliers"), __("By PO value"), "", `<div data-ch="suppliers_top"></div>`)}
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
				</div>
				${this.actions_more(d)}
				${this.analytics_more(d)}
				${this.team_html(d)}
				${this.suppliers_html(d, reg)}
				${this.payments_html(d, k, reg, rep)}
				${this.advances_html(d, reg)}`;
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
			this.draw_overview(d);
			this.draw_more(d);
			this.bars("companies", d.companies || [], { money: true });
			this.bars("departments", d.departments || [], { money: true });
			this.bars("suppliers_top", d.suppliers_top || [], { money: true });
			this.bars("cash", d.cash || [], { money: true, tone: (x) => x.tone || "" });
			this.bars("owed", d.owed || [], { money: true, tone: () => "warn" });
			this.bars("adv_sup", (d.advances || {}).by_supplier || [], { money: true });
			this.bars("terms", d.terms || [], { money: true, tone: (x) => (/advance/i.test(x.label) ? "warn" : "") });
			this.$w.find(".bd-ct-body [data-href]").on("click", (e) => {
				if ($(e.target).closest("a").length) return;
				frappe.set_route(...JSON.parse(e.currentTarget.dataset.href));
			});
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
	.bd-ct-mt { margin-top: 16px; }
	.bd-ct-sec .bd-ct-curhead:first-child { margin-top: 20px; }
	/* column charts */
	.bd-ct-cols { display: grid; gap: 10px; align-items: end; margin-top: 16px; }
	.bd-ct-cols .k-col { display: flex; flex-direction: column; align-items: stretch; min-width: 0; }
	.bd-ct-cols .k-val { font-size: 11.5px; font-weight: 600; color: var(--bd-text); text-align: center; min-height: 18px; white-space: nowrap; font-variant-numeric: tabular-nums;
		overflow: hidden; text-overflow: ellipsis; }
	.bd-ct-cols .k-trk { height: 180px; display: flex; align-items: flex-end; justify-content: center; border-bottom: 1px solid var(--bd-border);
		background: repeating-linear-gradient(to top, transparent 0 44px, var(--bd-border-soft) 44px 45px); }
	.bd-ct-cols .k-bar { display: block; width: 64%; max-width: 44px; background: #452f78; border-radius: 4px 4px 0 0; transition: height .4s ease; }
	.bd-ct-cols .k-col:hover .k-bar { filter: brightness(1.15); }
	.bd-ct-cols .k-bar.warn { background: var(--bd-orange); } .bd-ct-cols .k-bar.crit { background: var(--bd-red); }
	.bd-ct-cols .k-lbl { font-size: 11px; color: var(--bd-text-2); text-align: center; margin-top: 8px; line-height: 1.25; overflow-wrap: anywhere; }
	.bd-ct-cols .k-sub { font-size: 11px; color: var(--bd-subtle); text-align: center; margin-top: 2px; }
	/* area chart */
	.bd-ct-area { position: relative; margin-top: 14px; }
	.bd-ct-area .plot { position: relative; height: 190px; border-bottom: 1px solid var(--bd-border);
		background: repeating-linear-gradient(to top, transparent 0 47px, var(--bd-border-soft) 47px 48px); }
	.bd-ct-area svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
	.bd-ct-area .ln { fill: none; stroke: #452f78; stroke-width: 2; vector-effect: non-scaling-stroke; }
	.bd-ct-area .ar { fill: #452f78; opacity: .12; }
	.bd-ct-area .hits { position: absolute; inset: 0; display: grid; }
	.bd-ct-area .hit { position: relative; }
	.bd-ct-area .hit .dot { position: absolute; left: 50%; width: 8px; height: 8px; margin: -4px 0 0 -4px; border-radius: 50%; background: #452f78;
		box-shadow: 0 0 0 2px var(--bd-card); }
	.bd-ct-area .hit:hover { background: color-mix(in srgb, #452f78 6%, transparent); }
	.bd-ct-area .hit .tip { display: none; position: absolute; bottom: calc(100% + 6px); left: 50%; transform: translateX(-50%); white-space: nowrap; z-index: 3;
		background: var(--bd-text); color: var(--bd-card); font-size: 11.5px; padding: 5px 8px; border-radius: 6px; }
	.bd-ct-area .hit:hover .tip { display: block; }
	.bd-ct-area .xl { display: grid; margin-top: 8px; }
	.bd-ct-area .xl span { font-size: 11px; color: var(--bd-text-2); text-align: center; white-space: nowrap; }
	.bd-ct-area .ymax { position: absolute; top: -2px; left: 0; font-size: 11px; color: var(--bd-subtle); background: var(--bd-card); padding-right: 6px; z-index: 2; }
	/* long titles in lists: cut with an ellipsis, never under the badge */
	.bd-ct .bd-rows a { gap: 12px; }
	.bd-ct .bd-rows .bd-row-main { min-width: 0; flex: 1 1 auto; }
	.bd-ct .bd-rows .bd-row-title { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.bd-ct .bd-rows .bd-row-sub { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.bd-ct .bd-rows .bd-badge, .bd-ct .bd-rows .bd-count { flex: none; }
	/* billing coverage */
	.bd-ct-cov { display: flex; flex-direction: column; gap: 14px; margin-top: 14px; }
	.bd-ct-cov .rw { display: grid; grid-template-columns: 90px minmax(0, 1fr) 56px; align-items: center; column-gap: 12px; }
	.bd-ct-cov .l { font-size: 13px; font-weight: 600; color: var(--bd-text); }
	.bd-ct-cov .t { height: 12px; background: var(--bd-sunken); border-radius: 6px; overflow: hidden; }
	.bd-ct-cov .t span { display: block; height: 100%; border-radius: 6px; }
	.bd-ct-cov .t .good { background: var(--bd-green); } .bd-ct-cov .t .warn { background: var(--bd-orange); } .bd-ct-cov .t .crit { background: var(--bd-red); }
	.bd-ct-cov .p { font-size: 13px; font-weight: 700; text-align: right; font-variant-numeric: tabular-nums; }
	.bd-ct-cov .p.good { color: var(--bd-green); } .bd-ct-cov .p.warn { color: var(--bd-orange); } .bd-ct-cov .p.crit { color: var(--bd-red); }
	.bd-ct-cov .s { grid-column: 2 / 4; font-size: 11.5px; color: var(--bd-subtle); margin-top: 4px; }
	/* heat map */
	.bd-ct-heat { width: 100%; border-collapse: separate; border-spacing: 4px; font-size: 12.5px; min-width: 640px; margin-top: 6px; }
	.bd-ct-heat th { font-size: 11px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: var(--bd-muted); padding: 4px 8px; text-align: center; }
	.bd-ct-heat th.rh { text-align: left; text-transform: none; letter-spacing: 0; font-size: 12.5px; color: var(--bd-text); max-width: 220px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.bd-ct-heat td { text-align: center; padding: 10px 6px; border-radius: 6px; background: var(--bd-sunken); color: var(--bd-muted); font-variant-numeric: tabular-nums; white-space: nowrap; }
	.bd-ct-heat td.tot, .bd-ct-heat th.tot { background: transparent; color: var(--bd-text); font-weight: 700; }
	/* stacked bars, legend key */
	.bd-ct-key { display: flex; gap: 16px; margin-top: 10px; font-size: 12px; color: var(--bd-text-2); }
	.bd-ct-key i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }
	.bd-ct-stack { display: flex; gap: 2px; }
	.bd-ct-stack span { display: block; height: 100%; border-radius: 3px; }
	/* supplier ABC */
	.bd-ct-abc-bar { display: flex; gap: 2px; height: 14px; border-radius: 6px; overflow: hidden; margin-top: 16px; }
	.bd-ct-abc-bar span { display: block; height: 100%; }
	.bd-ct-abc { display: flex; flex-direction: column; gap: 14px; margin-top: 16px; }
	.bd-ct-abc-t { display: flex; gap: 12px; align-items: flex-start; }
	.bd-ct-abc-t .k { width: 30px; height: 30px; border-radius: 8px; color: #fff; font-weight: 700; display: flex; align-items: center; justify-content: center; flex: none; }
	.bd-ct-abc-t .v { font-size: 14px; font-weight: 700; color: var(--bd-text); }
	.bd-ct-abc-t .s { font-size: 12px; color: var(--bd-text-2); margin-top: 1px; }
	.bd-ct-abc-t .nm { font-size: 12px; color: var(--bd-subtle); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 420px; }
	.bd-ct-big { padding: 18px 0 4px; }
	.bd-ct-big .n { font-size: 44px; font-weight: 800; color: var(--bd-accent); line-height: 1; letter-spacing: -.02em; }
	.bd-ct-big .n.warn { color: var(--bd-orange); }
	.bd-ct-big .t { font-size: 13px; color: var(--bd-text-2); margin-top: 12px; line-height: 1.5; max-width: 460px; }
	.bd-ct-big .bd-link { display: inline-block; margin-top: 14px; font-size: 13px; font-weight: 600; }
	/* requisition-to-payment stepper */
	.bd-ct-flow { margin-top: 12px; padding: 22px 12px 18px; }
	.bd-ct-steps { list-style: none; margin: 0; padding: 0; display: grid; }
	.bd-ct-steps li { position: relative; min-width: 0; }
	.bd-ct-steps li + li::before { content: ""; position: absolute; top: 21px; right: calc(50% + 26px); width: calc(100% - 52px); height: 2px;
		background: var(--bd-border); border-radius: 2px; }
	.bd-ct-steps li.link::before { background: #452f78; }
	.bd-ct-steps a { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 2px; padding: 0 6px 4px; border-radius: 12px;
		color: inherit; text-decoration: none !important; }
	.bd-ct-steps a:hover .ic { border-color: var(--bd-accent); box-shadow: 0 0 0 4px var(--bd-sunken); }
	.bd-ct-steps .ic { width: 44px; height: 44px; border-radius: 50%; display: flex; align-items: center; justify-content: center; margin-bottom: 8px;
		background: #452f78; color: #fff; border: 2px solid #452f78; transition: box-shadow .15s ease; position: relative; z-index: 1; }
	.bd-ct-steps .ic svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
	.bd-ct-steps li.zero .ic { background: var(--bd-card); color: var(--bd-muted); border: 2px dashed var(--bd-border); }
	.bd-ct-steps .no { font-size: 10.5px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--bd-muted); }
	.bd-ct-steps .n { font-size: 24px; font-weight: 700; color: var(--bd-text); line-height: 1.2; font-variant-numeric: tabular-nums; }
	.bd-ct-steps li.zero .n { color: var(--bd-muted); }
	.bd-ct-steps .l { font-size: 13px; font-weight: 600; color: var(--bd-text); max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.bd-ct-steps .s { font-size: 11.5px; color: var(--bd-subtle); margin-top: 2px; }
	.bd-ct-steps .s.dr { color: var(--bd-orange); font-weight: 600; }
	@media (max-width: 900px) { .bd-ct-steps { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; row-gap: 18px; } .bd-ct-steps li::before { display: none; } }
	/* by currency: tiles across the full width */
	.bd-ct-curgrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; margin-top: 12px; }
	.bd-ct-cur-c { display: block; padding: 18px 20px; color: inherit; text-decoration: none !important; }
	.bd-ct-cur-c:hover { border-color: var(--bd-accent); }
	.bd-ct-cur-c .ch { display: flex; align-items: center; gap: 10px; }
	.bd-ct-cur-c .cc { font-size: 12px; font-weight: 600; letter-spacing: .04em; color: var(--bd-muted); }
	.bd-ct-cur-c .sh { margin-left: auto; font-size: 12px; font-weight: 600; color: var(--bd-accent); background: var(--bd-sunken); padding: 3px 10px; border-radius: 999px; }
	.bd-ct-cur-c .cv { margin-top: 12px; font-size: 24px; font-weight: 700; color: var(--bd-text); letter-spacing: -.01em; font-variant-numeric: tabular-nums; }
	.bd-ct-cur-c .cs { margin-top: 4px; font-size: 12px; color: var(--bd-subtle); }
	.bd-ct-cur-c .cb { margin-top: 14px; height: 6px; background: var(--bd-sunken); border-radius: 4px; overflow: hidden; }
	.bd-ct-cur-c .cb span { display: block; height: 100%; background: #452f78; border-radius: 4px; }
	.bd-ct-tablewrap { overflow-x: auto; margin-top: 10px; }
	.bd-ct-table { width: 100%; border-collapse: collapse; font-size: 13px; min-width: 760px; }
	.bd-ct-table th { font-size: 11px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: var(--bd-muted); text-align: left;
		padding: 8px 10px; border-bottom: 1px solid var(--bd-border); white-space: nowrap; }
	.bd-ct-table td { padding: 10px; border-bottom: 1px solid var(--bd-border-soft); color: var(--bd-text); white-space: nowrap; font-variant-numeric: tabular-nums; }
	.bd-ct-table tbody tr { cursor: pointer; } .bd-ct-table tbody tr:hover td { background: var(--bd-sunken); }
	.bd-ct-table tbody tr:last-child td { border-bottom: 0; }
	.bd-ct-table .r { text-align: right; }
	.bd-ct-table td.nm { max-width: 280px; overflow: hidden; text-overflow: ellipsis; font-weight: 600; }
	.bd-ct-share { display: inline-block; width: 90px; height: 8px; background: var(--bd-sunken); border-radius: 4px; overflow: hidden; vertical-align: middle; }
	.bd-ct-share span { display: block; height: 100%; background: #452f78; }
	.bd-ct-table .sv { margin-left: 8px; font-size: 12px; color: var(--bd-text-2); }
	.bd-ct-wide { grid-template-columns: minmax(0, 1fr); }
	.bd-ct-warnv { color: var(--bd-orange); font-weight: 600; }
	.bd-ct-alert { display: flex; gap: 12px; align-items: flex-start; margin-top: 12px; padding: 14px 16px; border-radius: 12px;
		background: var(--bd-red-bg); border: 1px solid color-mix(in srgb, var(--bd-red) 30%, transparent); color: var(--bd-text); font-size: 13px; line-height: 1.5; }
	.bd-ct-alert > svg { width: 18px; height: 18px; flex: none; margin-top: 2px; fill: none; stroke: var(--bd-red); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
	.bd-ct-alert b { color: var(--bd-red); } .bd-ct-alert a { font-weight: 600; color: var(--bd-text); text-decoration: underline; }
	.bd-ct-alert-sub { color: var(--bd-subtle); font-size: 12px; margin-top: 2px; }

	/* overview: more air between and inside the cards */
	.bd-ct .bd-kpis { gap: 16px; margin-top: 16px; }
	.bd-ct .bd-kpi { padding: 18px 20px; }
	.bd-ct .bd-ct-curhead { margin-top: 28px; }
	.bd-ct .bd-ct-two, .bd-ct .bd-body { gap: 20px; }
	.bd-ct .bd-panel { padding: 20px 22px; }
	.bd-ct-rings { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 16px; margin-top: 12px; }
	.bd-ct-ring { display: flex; align-items: center; gap: 14px; padding: 16px 18px; text-decoration: none !important; color: inherit; cursor: pointer; min-width: 0; }
	.bd-ct-ring:hover { border-color: var(--bd-accent); }
	.bd-ct-ring .rg { position: relative; width: 64px; height: 64px; flex: none; }
	.bd-ct-ring svg { width: 64px; height: 64px; display: block; }
	.bd-ct-ring circle { fill: none; stroke-width: 8; }
	.bd-ct-ring .trk { stroke: var(--bd-sunken); }
	.bd-ct-ring .val { stroke-linecap: round; transition: stroke-dasharray .6s ease; }
	.bd-ct-ring .val.good { stroke: var(--bd-green); } .bd-ct-ring .val.warn { stroke: var(--bd-orange); } .bd-ct-ring .val.crit { stroke: var(--bd-red); }
	.bd-ct-ring .rv { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; font-size: 15px; font-weight: 700; color: var(--bd-text); font-variant-numeric: tabular-nums; }
	.bd-ct-ring .rt { min-width: 0; }
	.bd-ct-ring .rl { font-size: 13px; font-weight: 600; color: var(--bd-text); line-height: 1.3; }
	.bd-ct-ring .rs { font-size: 12px; color: var(--bd-subtle); margin-top: 4px; line-height: 1.35; }
	.bd-ct-three { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; margin-top: 20px; }
	.bd-ct-donut { margin-top: 14px; }
	.bd-ct-dn { display: flex; flex-direction: column; align-items: stretch; gap: 18px; }
	.bd-ct-dn .bd-ct-dn-ring { margin: 0 auto; }
	.bd-ct-dn-ring { position: relative; width: 150px; height: 150px; flex: none; }
	.bd-ct-dn-ring svg { width: 150px; height: 150px; display: block; }
	.bd-ct-dn-ring circle { fill: none; stroke-width: 18; }
	.bd-ct-dn-ring .tk { stroke: var(--bd-sunken); }
	.bd-ct-dn-ring .sg { transition: stroke-width .15s ease; cursor: default; }
	.bd-ct-dn-ring .sg:hover { stroke-width: 24; }
	.bd-ct-dn-ring .mid { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; pointer-events: none; }
	.bd-ct-dn-ring .mid b { font-size: 15px; font-weight: 700; color: var(--bd-text); font-variant-numeric: tabular-nums; }
	.bd-ct-dn-ring .mid span { font-size: 11px; color: var(--bd-subtle); margin-top: 2px; }
	.bd-ct-dn .bd-ct-legend { flex: 1; min-width: 0; margin: 0; }
	.bd-ct-legend { list-style: none; margin: 4px 0 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
	.bd-ct-legend li { display: grid; grid-template-columns: 10px minmax(0, 1fr) auto 34px; align-items: center; gap: 10px; font-size: 12.5px; }
	.bd-ct-legend .sw { width: 10px; height: 10px; border-radius: 3px; }
	.bd-ct-legend .lb { color: var(--bd-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.bd-ct-legend .vl { color: var(--bd-text); font-weight: 600; font-variant-numeric: tabular-nums; }
	.bd-ct-legend .pc { color: var(--bd-subtle); text-align: right; font-variant-numeric: tabular-nums; }
	@media (max-width: 1280px) { .bd-ct-rings { grid-template-columns: repeat(3, minmax(0, 1fr)); } .bd-ct-three { grid-template-columns: minmax(0, 1fr); } }
	@media (max-width: 700px) { .bd-ct-rings { grid-template-columns: minmax(0, 1fr); } }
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
