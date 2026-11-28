// Techno-commercial comparison: supplier league table, per-item cards ranked L1/L2/L3 by landed cost (lowest
// highlighted, never auto-selected), item-wise selection with justification, commercial approval, then POs.
const BD_QC = "bigdaddy_hospitality.big_daddy_hospitality.doctype.bd_quotation_comparison.bd_quotation_comparison";

function bd_qc_approved(frm) {
	return frm.doc.docstatus === 1 && (frm.doc.workflow_state === "Approved" || !frm.doc.workflow_state);
}

function bd_qc_editable(frm) {
	return frm.doc.docstatus === 0 && !!(frm.has_perm ? frm.has_perm("write") : true);
}

frappe.ui.form.on("BD Quotation Comparison", {
	setup(frm) {
		frm.set_query("request_for_quotation", () => ({ filters: { docstatus: 1, company: frm.doc.company } }));
		frm.set_query("bd_location", () => ({ filters: { company: frm.doc.company, is_active: 1 } }));
	},
	onload(frm) {
		if (frm.is_new() && frm.doc.request_for_quotation && !(frm.doc.items || []).length) {
			frm.trigger("get_quotations");
		}
	},
	refresh(frm) {
		frm.trigger("render_matrix");
		if (window.bd_show_approval_progress) bd_show_approval_progress(frm);
		if (bd_qc_approved(frm) && frm.doc.status !== "Ordered") {
			frm.add_custom_button(__("Create Purchase Orders"), () => {
				frappe.xcall(`${BD_QC}.make_purchase_orders`, { name: frm.doc.name }).then((pos) => {
					frappe.show_alert({ message: __("Draft Purchase Order(s): {0}", [pos.join(", ")]), indicator: "green" });
					if (pos.length === 1) frappe.set_route("Form", "Purchase Order", pos[0]);
					else frappe.set_route("List", "Purchase Order", { bd_quotation_comparison: frm.doc.name });
				});
			}).addClass("btn-primary");
		}
		if (!frm.is_new()) {
			frm.add_custom_button(__("Comparison PDF"), () => {
				const q = new URLSearchParams({ doctype: frm.doctype, name: frm.doc.name, format: "BD Quotation Comparison", no_letterhead: 1 });
				window.open(`/api/method/frappe.utils.print_format.download_pdf?${q}`);
			});
		}
		if (frm.doc.docstatus === 0 && !frm.doc.workflow_state && !frm.is_new()) {
			frm.set_intro(__("Select a supplier for each item, save, then Submit for commercial approval. Purchase Orders are raised only after approval."), "blue");
		}
	},
	get_quotations(frm) {
		frm.call("get_quotations").then(() => {
			frm.dirty();
			frm.refresh();
		});
	},
	render_matrix(frm) {
		const rows = frm.doc.items || [];
		const wrap = frm.fields_dict.items.$wrapper;
		wrap.find(".bd-matrix").remove();
		if (!rows.length) return;
		const supplier_ids = [...new Set(rows.map((r) => r.supplier))];
		const names = frm.__bd_supplier_names || {};
		const missing = supplier_ids.filter((s) => !(s in names));
		if (missing.length) {
			frappe.db.get_list("Supplier", { filters: { name: ["in", missing] }, fields: ["name", "supplier_name"], limit: 100 }).then((list) => {
				frm.__bd_supplier_names = Object.assign(names, Object.fromEntries(missing.map((s) => [s, s])),
					Object.fromEntries(list.map((x) => [x.name, x.supplier_name])));
				frm.trigger("render_matrix");
			});
			return;
		}
		const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
		const cur = (v) => format_currency(v || 0, frappe.defaults.get_default("currency"));
		const pct = (v) => `${v >= 0 ? "+" : ""}${v.toFixed(1)}%`;
		const editable = bd_qc_editable(frm);
		const full = !!frm.__bd_full;
		const keyOf = (r) => r.material_request_item || r.item_code;
		const groups = [...new Set(rows.map(keyOf))].map((key) => {
			const offers = rows.filter((r) => keyOf(r) === key).sort((a, b) => (a.landed_unit_cost || 0) - (b.landed_unit_cost || 0));
			const low = offers[0].landed_unit_cost || 0;
			offers.forEach((o) => {
				// equal landed cost per unit = equal rank (a tie is L1 for both)
				o.__rank = 1 + offers.filter((x) => (x.landed_unit_cost || 0) < (o.landed_unit_cost || 0) - 0.005).length;
				o.__above = low ? ((o.landed_unit_cost - low) / low) * 100 : 0;
			});
			return { key, offers, first: offers[0], selected: offers.find((o) => o.recommended) };
		});
		const n_items = groups.length;

		// supplier league table: complete bids ranked by total landed cost
		const league = supplier_ids.map((s) => {
			const mine = rows.filter((r) => r.supplier === s);
			const total = mine.reduce((a, r) => a + (r.landed_cost || 0), 0);
			const leads = mine.map((r) => r.lead_time_days).filter(Boolean);
			return {
				s, total, quoted: mine.length, complete: mine.length === n_items,
				lead: leads.length ? Math.round(leads.reduce((a, b) => a + b, 0) / leads.length) : null,
				l1: mine.filter((r) => r.__rank === 1).length,
				dev: mine.filter((r) => r.technical_deviation || r.commercial_deviation).length,
				terms: mine[0].payment_terms || "", credit: mine[0].credit_days, rating: mine[0].supplier_rating,
				selected: mine.filter((r) => r.recommended).length,
			};
		}).sort((a, b) => (b.complete - a.complete) || (a.total - b.total));
		const best_total = (league.find((l) => l.complete) || league[0]).total;
		const stars = (v) => (v ? "★".repeat(Math.round(v * 5)) + "☆".repeat(5 - Math.round(v * 5)) : `<span class="text-muted">${__("not rated")}</span>`);
		const rank_pill = (r) => `<span class="bdq-rank bdq-r${Math.min(r, 3)}">L${r}</span>`;

		const d = frm.doc;
		const selected_value = rows.filter((r) => r.recommended).reduce((a, r) => a + (r.landed_cost || 0), 0);
		const chosen = groups.filter((g) => g.selected).length;
		const over_low = selected_value - groups.filter((g) => g.selected).reduce((a, g) => a + (g.first.landed_cost || 0), 0);

		const summary = `<div class="bdq-sum">
			<div><span>${esc(__("Suppliers compared"))}</span><b>${d.quotation_count || supplier_ids.length}</b><small>${d.min_quotations ? esc(__("minimum {0}", [d.min_quotations])) : ""}</small></div>
			<div><span>${esc(__("Lowest landed value"))}</span><b>${cur(d.lowest_value)}</b><small>${esc(__("best offer per item"))}</small></div>
			<div class="${chosen ? "is-on" : ""}"><span>${esc(__("Selected"))}</span><b>${cur(selected_value)}</b><small>${esc(__("{0} of {1} items", [chosen, n_items]))}${chosen && over_low > 0.5 ? " · " + esc(__("{0} above lowest", [cur(over_low)])) : ""}</small></div>
			${d.estimated_value ? `<div><span>${esc(__("Requisition estimate"))}</span><b>${cur(d.estimated_value)}</b><small>${d.recommended_value ? esc(pct(d.variance_percent || 0) + " " + __("vs selected")) : esc(__("from purchase history"))}</small></div>` : ""}
		</div>`;

		const tools = `<div class="bdq-tools">
			${editable ? `<button type="button" class="btn btn-sm btn-primary bdq-pick-low">${esc(__("Select lowest for every item"))}</button>
				<button type="button" class="btn btn-sm btn-default bdq-clear" ${chosen ? "" : "disabled"}>${esc(__("Clear selection"))}</button>` : ""}
			<label class="bdq-toggle"><input type="checkbox" class="bdq-full" ${full ? "checked" : ""}> ${esc(__("Show all parameters"))}</label>
		</div>`;

		const league_html = `<div class="bdq-card"><div class="bdq-card-h"><b>${esc(__("Supplier ranking"))}</b><span class="text-muted">${esc(__("complete bids first, by total landed cost"))}</span></div>
			<div class="bdq-scroll"><table class="bdq-t"><thead><tr><th></th><th>${esc(__("Supplier"))}</th><th class="r">${esc(__("Items quoted"))}</th>
			<th class="r">${esc(__("Total landed"))}</th><th class="r">${esc(__("vs best bid"))}</th><th class="r">${esc(__("Lowest on"))}</th>
			<th class="r">${esc(__("Avg lead time"))}</th><th>${esc(__("Payment / credit"))}</th><th>${esc(__("Deviations"))}</th><th>${esc(__("Rating"))}</th></tr></thead>
			<tbody>${league.map((l, i) => `<tr class="${i === 0 && l.complete ? "bdq-best" : ""}">
				<td>${l.complete ? rank_pill(i + 1) : `<span class="bdq-rank bdq-part">${esc(__("partial"))}</span>`}</td>
				<td><b>${esc(names[l.s] || l.s)}</b>${l.selected ? `<div class="bdq-chip is-sel">${esc(__("selected for {0} item(s)", [l.selected]))}</div>` : ""}</td>
				<td class="r">${l.quoted} / ${n_items}</td><td class="r"><b>${cur(l.total)}</b></td>
				<td class="r">${l.complete && best_total ? (l.total - best_total < 0.5 ? `<span class="bdq-good">${esc(__("best"))}</span>` : esc(pct(((l.total - best_total) / best_total) * 100))) : "—"}</td>
				<td class="r">${esc(__("{0} item(s)", [l.l1]))}</td><td class="r">${l.lead ? esc(__("{0} days", [l.lead])) : "—"}</td>
				<td>${esc(l.terms || "—")}${l.credit ? `<div class="text-muted small">${esc(__("{0} days credit", [l.credit]))}</div>` : ""}</td>
				<td>${l.dev ? `<span class="bdq-chip is-warn">${esc(__("{0} line(s)", [l.dev]))}</span>` : `<span class="bdq-good">${esc(__("none"))}</span>`}</td>
				<td class="bdq-stars">${stars(l.rating)}</td></tr>`).join("")}</tbody></table></div></div>`;

		const ROWS = [
			["key", __("Unit price"), (r) => `${cur(r.basic_rate)}${r.discount_percent ? `<div class="text-muted small">${esc(__("{0}% discount", [r.discount_percent]))}</div>` : ""}`],
			["full", __("Brand / model"), (r) => esc([r.brand, r.model, r.capacity].filter(Boolean).join(" / ") || "—")],
			["full", __("Offered specification"), (r) => esc(r.specifications && r.specifications !== r.item_name ? r.specifications : "—")],
			["key", __("GST"), (r) => `${r.gst_rate || 0}%${r.gst_amount ? ` · ${cur(r.gst_amount)}` : ""}`],
			["key", __("Freight + installation + other"), (r) => {
				const t = (r.transport_charges || 0) + (r.installation_charges || 0) + (r.other_charges || 0);
				return full ? `${cur(t)}<div class="text-muted small">${esc(__("freight"))} ${cur(r.transport_charges)} · ${esc(__("install"))} ${cur(r.installation_charges)} · ${esc(__("other"))} ${cur(r.other_charges)}</div>` : cur(t);
			}],
			["total", __("Total landed cost"), (r) => `<b>${cur(r.landed_cost)}</b><div class="text-muted small">${cur(r.landed_unit_cost)} / ${esc(r.uom || __("unit"))}</div>`],
			["key", __("Delivery lead time"), (r) => (r.lead_time_days ? esc(__("{0} days", [r.lead_time_days])) : "—")],
			["key", __("Warranty"), (r) => esc(r.warranty || "—")],
			["key", __("Payment / credit"), (r) => esc([r.payment_terms, r.credit_days ? __("{0} days credit", [r.credit_days]) : ""].filter(Boolean).join(" · ") || "—")],
			["key", __("Deviations"), (r) => {
				const t = [r.technical_deviation && `<span class="bdq-chip is-warn" title="${esc(__("Technical"))}">${esc(r.technical_deviation)}</span>`,
					r.commercial_deviation && `<span class="bdq-chip is-warn" title="${esc(__("Commercial"))}">${esc(r.commercial_deviation)}</span>`].filter(Boolean);
				return t.length ? t.join(" ") : `<span class="bdq-good">${esc(__("none"))}</span>`;
			}],
			["full", __("Supplier rating"), (r) => `<span class="bdq-stars">${stars(r.supplier_rating)}</span>`],
		].filter(([kind]) => full || kind !== "full");

		const cards = groups.map((g) => {
			const f = g.first;
			const sel = g.selected;
			const head = g.offers.map((o) => `<th class="${o.__rank === 1 ? "bdq-low" : ""} ${o.recommended ? "bdq-sel" : ""}">
				<div class="bdq-sup">${rank_pill(o.__rank)} <span>${esc(names[o.supplier] || o.supplier)}</span></div>
				<div class="bdq-sub">${o.__rank === 1 ? `<span class="bdq-good">${esc(__("lowest landed"))}</span>` : esc(pct(o.__above) + " " + __("vs L1"))}</div></th>`).join("");
			const body = ROWS.map(([kind, label, fn]) => `<tr class="${kind === "total" ? "bdq-total" : ""}"><th>${esc(label)}</th>${g.offers.map((o) =>
				`<td class="${o.__rank === 1 ? "bdq-low" : ""} ${o.recommended ? "bdq-sel" : ""}">${fn(o)}</td>`).join("")}</tr>`).join("");
			const pick = `<tr class="bdq-pickrow"><th>${esc(__("Selection"))}</th>${g.offers.map((o) => `<td class="${o.recommended ? "bdq-sel" : ""}">${editable
				? `<button type="button" class="btn btn-xs ${o.recommended ? "btn-primary" : "btn-default"} bdq-pick" data-row="${esc(o.name)}">${o.recommended ? "✓ " + esc(__("Selected")) : esc(__("Select"))}</button>`
				: (o.recommended ? `<b>✓ ${esc(__("Selected"))}</b>` : "")}
				${o.recommended && o.justification ? `<div class="bdq-just">${esc(o.justification)}</div>` : ""}</td>`).join("")}</tr>`;
			return `<div class="bdq-card ${sel ? "is-done" : ""}"><div class="bdq-card-h">
				<div><b>${esc(f.item_code)}</b> · ${esc(f.item_name || "")} <span class="text-muted">· ${f.qty} ${esc(f.uom || "")}${f.material_request ? " · " + esc(f.material_request) : ""}</span></div>
				<div>${sel ? `<span class="bdq-chip is-sel">✓ ${esc(names[sel.supplier] || sel.supplier)} · ${cur(sel.landed_cost)}</span>` : `<span class="bdq-chip">${esc(__("not selected"))}</span>`}</div></div>
				<div class="bdq-scroll"><table class="bdq-t bdq-grid"><thead><tr><th class="bdq-param">${esc(__("Parameter"))}</th>${head}</tr></thead><tbody>${body}${pick}</tbody></table></div></div>`;
		}).join("");

		const el = $(`<div class="bd-matrix">${summary}${tools}${league_html}${cards}
			<div class="text-muted small bdq-foot">${esc(__("L1 = lowest landed cost per unit for that item (highlighted, never selected automatically). A higher-priced offer, one with deviations, or an item with fewer than the minimum quotations needs a justification."))}</div>
			<style>
			.bd-matrix{margin-bottom:16px}
			.bdq-sum{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin-bottom:10px}
			.bdq-sum>div{border:1px solid var(--border-color);border-radius:10px;padding:10px 14px;background:var(--card-bg)}
			.bdq-sum>div.is-on{border-color:var(--primary)}
			.bdq-sum span{display:block;font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:.05em}
			.bdq-sum b{display:block;font-size:18px;font-variant-numeric:tabular-nums;margin:2px 0}
			.bdq-sum small{color:var(--text-muted)}
			.bdq-tools{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:4px 0 12px}
			.bdq-toggle{margin:0 0 0 auto;font-weight:normal;display:flex;align-items:center;gap:6px;cursor:pointer}
			.bdq-card{border:1px solid var(--border-color);border-radius:10px;background:var(--card-bg);margin-bottom:12px;overflow:hidden}
			.bdq-card.is-done{border-color:var(--green-300,#9fd9b7)}
			.bdq-card-h{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--border-color)}
			.bdq-scroll{overflow-x:auto}
			table.bdq-t{width:100%;border-collapse:collapse;font-size:12.5px;margin:0}
			.bdq-t th,.bdq-t td{padding:7px 10px;border-bottom:1px solid var(--border-color);vertical-align:top;text-align:left}
			.bdq-t tbody tr:last-child th,.bdq-t tbody tr:last-child td{border-bottom:0}
			.bdq-t thead th{background:var(--subtle-fg);font-weight:600}
			.bdq-t .r{text-align:right;font-variant-numeric:tabular-nums}
			.bdq-grid tbody th{background:var(--subtle-fg);font-weight:500;color:var(--text-muted);white-space:nowrap;width:190px}
			.bdq-grid td{min-width:170px;font-variant-numeric:tabular-nums}
			.bdq-param{width:190px}
			.bdq-low{background:var(--green-highlight-color,#e9f7ef)}
			.bdq-sel{box-shadow:inset 3px 0 0 var(--primary)}
			.bdq-total td{font-size:13.5px}
			.bdq-sup{display:flex;align-items:center;gap:6px}.bdq-sub{font-weight:normal;font-size:11.5px;color:var(--text-muted);margin-top:2px}
			.bdq-rank{display:inline-block;min-width:26px;text-align:center;font-size:11px;font-weight:700;border-radius:6px;padding:1px 6px;background:var(--gray-200,#eee);color:var(--text-color)}
			.bdq-r1{background:var(--green-500,#2e9d5b);color:#fff}.bdq-r2{background:var(--blue-100,#dbe8fb);color:var(--blue-700,#1f4f9c)}
			.bdq-part{background:var(--orange-100,#fde8d0);color:var(--orange-700,#9a4a00)}
			.bdq-chip{display:inline-block;font-size:11.5px;border-radius:999px;padding:2px 9px;background:var(--gray-100,#f2f2f2);color:var(--text-muted);margin-top:2px}
			.bdq-chip.is-sel{background:var(--primary);color:#fff}.bdq-chip.is-warn{background:var(--orange-100,#fde8d0);color:var(--orange-700,#9a4a00)}
			.bdq-good{color:var(--green-600,#23834a);font-weight:600}
			.bdq-best td{background:var(--green-highlight-color,#e9f7ef)}
			.bdq-stars{color:#c9a227;letter-spacing:1px;white-space:nowrap}
			.bdq-just{font-size:11.5px;color:var(--text-muted);margin-top:4px;max-width:220px}
			.bdq-pickrow td{background:var(--card-bg)}
			.bdq-foot{margin:-2px 0 12px}
			</style></div>`);
		el.on("click", ".bdq-pick", (e) => frm.events.pick_offer(frm, e.currentTarget.dataset.row));
		el.on("click", ".bdq-pick-low", () => frm.events.pick_lowest(frm));
		el.on("click", ".bdq-clear", () => {
			(frm.doc.items || []).forEach((r) => r.recommended && frappe.model.set_value(r.doctype, r.name, "recommended", 0));
			frm.dirty();
			setTimeout(() => frm.trigger("render_matrix"), 50);
		});
		el.on("change", ".bdq-full", (e) => {
			frm.__bd_full = e.target.checked;
			frm.trigger("render_matrix");
		});
		el.prependTo(wrap);
	},
	reasons_for(frm, row) {
		const key = row.material_request_item || row.item_code;
		const group = frm.doc.items.filter((r) => (r.material_request_item || r.item_code) === key);
		const low = Math.min(...group.map((r) => r.landed_unit_cost || 0));
		const reasons = [];
		if ((row.landed_unit_cost || 0) > low + 0.005) reasons.push(__("not the lowest landed cost"));
		if (row.technical_deviation || row.commercial_deviation) reasons.push(__("has deviations"));
		if (frm.doc.min_quotations && new Set(group.map((r) => r.supplier)).size < frm.doc.min_quotations) reasons.push(__("fewer than {0} quotations", [frm.doc.min_quotations]));
		return { group, reasons };
	},
	apply_pick(frm, row, justification) {
		const { group } = frm.events.reasons_for(frm, row);
		group.forEach((r) => frappe.model.set_value(r.doctype, r.name, "recommended", r.name === row.name ? 1 : 0));
		if (justification !== undefined) frappe.model.set_value(row.doctype, row.name, "justification", justification);
	},
	pick_offer(frm, rowname) {
		const row = (frm.doc.items || []).find((r) => r.name === rowname);
		if (!row) return;
		const { reasons } = frm.events.reasons_for(frm, row);
		const done = () => { frm.dirty(); setTimeout(() => frm.trigger("render_matrix"), 50); };
		if (!reasons.length) {
			frm.events.apply_pick(frm, row);
			return done();
		}
		frappe.prompt(
			{ fieldname: "j", fieldtype: "Small Text", reqd: 1, label: __("Selection justification"), default: row.justification,
				description: __("This offer is {0}.", [reasons.join(", ")]) },
			(v) => { frm.events.apply_pick(frm, row, v.j); done(); },
			__("Select {0}", [(frm.__bd_supplier_names || {})[row.supplier] || row.supplier]),
			__("Select")
		);
	},
	pick_lowest(frm) {
		const keyOf = (r) => r.material_request_item || r.item_code;
		const keys = [...new Set((frm.doc.items || []).map(keyOf))];
		const picks = keys.map((k) => (frm.doc.items || []).filter((r) => keyOf(r) === k).sort((a, b) => (a.landed_unit_cost || 0) - (b.landed_unit_cost || 0))[0]);
		const need = picks.filter((p) => frm.events.reasons_for(frm, p).reasons.length);
		const done = () => { frm.dirty(); setTimeout(() => frm.trigger("render_matrix"), 50); };
		if (!need.length) {
			picks.forEach((p) => frm.events.apply_pick(frm, p));
			return done();
		}
		frappe.prompt(
			{ fieldname: "j", fieldtype: "Small Text", reqd: 1, label: __("Justification"),
				description: __("The lowest offer for {0} has deviations or too few quotations. Give the reason for accepting it.",
					[need.map((p) => p.item_code).join(", ")]) },
			(v) => {
				picks.forEach((p) => frm.events.apply_pick(frm, p, need.includes(p) ? v.j : undefined));
				done();
			},
			__("Select lowest for every item"),
			__("Select")
		);
	},
	before_workflow_action(frm) {
		return window.bd_workflow_remarks ? bd_workflow_remarks(frm) : Promise.resolve();
	},
});

frappe.ui.form.on("BD Quotation Comparison Item", {
	recommended(frm) {
		frm.trigger("render_matrix");
	},
});
