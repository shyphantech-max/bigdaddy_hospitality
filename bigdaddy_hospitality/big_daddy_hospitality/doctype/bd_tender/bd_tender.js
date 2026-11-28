// E-tender: stage tracker, invitations (WhatsApp / e-mail), bid template + import, sealed bids, bid opening,
// corrigenda, ranked evaluation with award, rate contracts.
const BD_T = "bigdaddy_hospitality.big_daddy_hospitality.doctype.bd_tender.bd_tender";
const BD_C = "bigdaddy_hospitality.procurement.contracts";
const BD_TWO = "Two-envelope (technical, then rate)";

function bdt_head(frm) {
	const r = frappe.user_roles || [];
	return frappe.session.user === "Administrator" || ["BD Purchase Head", "Purchase Manager", "System Manager"].some((x) => r.includes(x));
}
function bdt_closed(frm) {
	return frm.doc.closing_date && frappe.datetime.get_day_diff(frappe.datetime.get_today(), frm.doc.closing_date) > 0;
}
function bdt_published(frm) {
	return frm.doc.start_date && frappe.datetime.get_day_diff(frappe.datetime.get_today(), frm.doc.start_date) >= 0;
}
const bdt_esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
const bdt_cur = (v) => format_currency(v || 0, frappe.defaults.get_default("currency"));

frappe.ui.form.on("BD Tender", {
	setup(frm) {
		frm.set_query("bd_location", () => ({ filters: { company: frm.doc.company, is_active: 1 } }));
		frm.set_query("supplier", "suppliers", () => ({ filters: { disabled: 0 } }));
		frm.set_query("supplier", "bids", () => ({ filters: { name: ["in", (frm.doc.suppliers || []).map((s) => s.supplier)] } }));
		frm.set_query("item_code", "bids", () => ({ filters: { name: ["in", (frm.doc.items || []).map((i) => i.item_code)] } }));
	},
	refresh(frm) {
		if (window.bd_show_approval_progress) bd_show_approval_progress(frm);
		frm.events.stage_bar(frm);
		const opened = !!frm.doc.bids_opened_on;
		frm.toggle_display(["bids"], opened);
		frm.set_df_property("bids", "cannot_add_rows", opened ? 1 : 0);
		if (frm.is_new()) return;
		const draft = frm.doc.docstatus === 0;
		// invitations
		if (draft && (frm.doc.suppliers || []).length) {
			(frm.doc.suppliers || []).forEach((s) => {
				frm.add_custom_button(s.supplier, () => frm.events.whatsapp(frm, s.supplier), __("Invite on WhatsApp"));
			});
			frm.add_custom_button(__("E-mail invitation"), () => {
				new frappe.views.CommunicationComposer({ doc: frm.doc, frm, subject: `Tender ${frm.doc.name}: ${frm.doc.tender_title}`,
					recipients: (frm.doc.suppliers || []).map((s) => s.email).filter(Boolean).join(", "), attach_document_print: true,
					email_template: "BD Tender Invitation" });
			}, __("Invite on WhatsApp"));
		}
		// bids
		if (draft && !opened) {
			frm.add_custom_button(__("Bid template (Excel)"), () =>
				window.open(`/api/method/${BD_C}.download_bid_template?tender=${encodeURIComponent(frm.doc.name)}`), __("Bids"));
			frm.add_custom_button(__("Import a bid (Excel)"), () => {
				new frappe.ui.FileUploader({ allow_multiple: false, restrictions: { allowed_file_types: [".xlsx"] },
					on_success(file) {
						frappe.xcall(`${BD_C}.import_bid`, { tender: frm.doc.name, file_url: file.file_url }).then((r) => {
							frappe.show_alert({ message: __("Bid of {0} recorded ({1} lines)", [r.supplier, r.lines]), indicator: "green" });
							frm.reload_doc();
						});
					} });
			}, __("Bids"));
			frm.add_custom_button(__("Record a bid"), () => frm.events.record_bid(frm), __("Bids"));
		}
		if (draft && !opened && bdt_closed(frm) && bdt_head(frm)) {
			frm.add_custom_button(__("Open Bids"), () => {
				frappe.confirm(__("Open the sealed bids now? Opening is logged with your name and time; quoted rates cannot change afterwards."), () =>
					frappe.xcall(`${BD_T}.open_bids`, { name: frm.doc.name }).then((r) => {
						frappe.show_alert({ message: __("Bids opened: {0} supplier(s)", [r.suppliers]), indicator: "green" });
						frm.reload_doc();
					}));
			}).addClass("btn-primary");
		}
		if (draft && !opened && bdt_published(frm) && bdt_head(frm)) {
			frm.add_custom_button(__("Issue Corrigendum"), () => frm.events.corrigendum(frm));
		}
		if (opened && draft && bdt_head(frm)) {
			frm.add_custom_button(__("Award L1 for every item"), () => frm.events.award_l1(frm));
		}
		frm.events.render_evaluation(frm);
		frm.events.render_contracts(frm);
	},
	get_consumption(frm) {
		frm.call("refresh_consumption").then(() => {
			frm.dirty();
			frm.refresh_field("items");
		});
	},
	stage_bar(frm) {
		const d = frm.doc;
		const steps = [["Draft", __("Draft")], ["Open", __("Open for bids")], ["Closed", __("Closed (sealed)")], ["Bids Opened", __("Bids opened")],
			["Awarded", __("Awarded")]];
		const order = ["Draft", "Open", "Closed", "Bids Opened", "Pending Award Approval", "Awarded", "Expired"];
		const at = Math.min(order.indexOf(d.status || "Draft"), 5);
		const pos = (s) => order.indexOf(s);
		const days = d.closing_date ? frappe.datetime.get_day_diff(d.closing_date, frappe.datetime.get_today()) : null;
		const note = d.status === "Open" && days !== null ? __("{0} day(s) left to bid · closes {1}", [days, frappe.datetime.str_to_user(d.closing_date)])
			: d.status === "Closed" ? __("Closed on {0}: open the bids to evaluate", [frappe.datetime.str_to_user(d.closing_date)])
			: d.bids_opened_on ? __("Opened {0} by {1}", [frappe.datetime.str_to_user(d.bids_opened_on), d.bids_opened_by || ""]) : "";
		const html = `<div class="bdt-stages">${steps.map(([s, l]) => `<div class="bdt-step ${pos(s) < at ? "done" : pos(s) === at || (s === "Awarded" && at >= 4) ? "now" : ""}"><span></span>${bdt_esc(l)}</div>`).join("")}</div>
			${note ? `<div class="bdt-note">${bdt_esc(note)}</div>` : ""}
			<style>.bdt-stages{display:flex;flex-wrap:wrap;gap:6px}.bdt-step{display:flex;align-items:center;gap:6px;font-size:12px;padding:4px 10px;border-radius:999px;background:var(--subtle-fg);color:var(--text-muted)}
			.bdt-step span{width:8px;height:8px;border-radius:50%;background:var(--gray-400,#bbb)}.bdt-step.done{color:var(--text-color)}.bdt-step.done span{background:var(--green-500,#2e9d5b)}
			.bdt-step.now{background:var(--primary);color:#fff}.bdt-step.now span{background:#fff}.bdt-note{margin-top:6px;font-size:12px;color:var(--text-muted)}</style>`;
		frm.dashboard.set_headline(html);
	},
	whatsapp(frm, supplier) {
		frappe.xcall(`${BD_C}.tender_whatsapp`, { tender: frm.doc.name, supplier }).then((r) => {
			const go = (phone) => {
				const digits = (phone || "").replace(/\D/g, "");
				window.open(`https://wa.me/${digits.length === 10 ? "91" + digits : digits}?text=${encodeURIComponent(r.text)}`, "_blank", "noopener");
			};
			if (r.phone) return go(r.phone);
			frappe.prompt({ fieldname: "phone", fieldtype: "Data", options: "Phone", reqd: 1, label: __("WhatsApp number of {0}", [r.supplier_name]) },
				(v) => go(v.phone), __("No mobile number on the supplier"), __("Open WhatsApp"));
		});
	},
	record_bid(frm) {
		const d = new frappe.ui.Dialog({
			title: __("Record a bid"), size: "large",
			fields: [
				{ fieldname: "supplier", fieldtype: "Select", label: __("Supplier"), reqd: 1, options: (frm.doc.suppliers || []).map((s) => s.supplier) },
				{ fieldname: "rates", fieldtype: "Table", label: __("Rates"), cannot_add_rows: true, in_place_edit: true,
					data: (frm.doc.items || []).map((i) => ({ item_code: i.item_code, rate: 0, gst_rate: 0 })),
					fields: [
						{ fieldname: "item_code", fieldtype: "Link", options: "Item", label: __("Item"), in_list_view: 1, read_only: 1, columns: 4 },
						{ fieldname: "rate", fieldtype: "Currency", label: __("Rate"), in_list_view: 1, columns: 2 },
						{ fieldname: "gst_rate", fieldtype: "Percent", label: __("GST %"), in_list_view: 1, columns: 1 },
						{ fieldname: "brand", fieldtype: "Data", label: __("Brand"), in_list_view: 1, columns: 2 },
					] },
			],
			primary_action_label: __("Record"),
			primary_action(v) {
				const lines = (v.rates || []).filter((r) => flt(r.rate) > 0);
				if (!lines.length) return frappe.msgprint(__("Enter at least one rate"));
				frm.doc.bids = (frm.doc.bids || []).filter((b) => b.supplier !== v.supplier);
				lines.forEach((r) => {
					const b = frm.add_child("bids");
					Object.assign(b, { supplier: v.supplier, item_code: r.item_code, rate: r.rate, gst_rate: r.gst_rate, brand: r.brand });
				});
				d.hide();
				frm.save();
			},
		});
		d.show();
	},
	corrigendum(frm) {
		const opts = { closing_date: "Date", pre_bid_date: "Date", valid_from: "Date", valid_to: "Date", emd_amount: "Currency",
			technical_requirements: "Small Text", commercial_requirements: "Small Text", payment_terms: "Small Text" };
		const d = new frappe.ui.Dialog({
			title: __("Issue Corrigendum"),
			fields: [
				{ fieldname: "fieldname", fieldtype: "Select", label: __("Change"), reqd: 1, default: "closing_date",
					options: Object.keys(opts).map((f) => ({ value: f, label: __(frappe.meta.get_label("BD Tender", f)) })),
					onchange() { ["v_Date", "v_Currency", "v_Small Text"].forEach((k) => d.set_df_property(k, "hidden", k !== "v_" + opts[d.get_value("fieldname")])); } },
				{ fieldname: "v_Date", fieldtype: "Date", label: __("New value") },
				{ fieldname: "v_Currency", fieldtype: "Currency", label: __("New value"), hidden: 1 },
				{ fieldname: "v_Small Text", fieldtype: "Small Text", label: __("New value"), hidden: 1 },
				{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason (shown in the corrigendum log)"), reqd: 1 },
			],
			primary_action_label: __("Issue"),
			primary_action(v) {
				const value = v["v_" + opts[v.fieldname]];
				frappe.xcall(`${BD_T}.issue_corrigendum`, { name: frm.doc.name, fieldname: v.fieldname, value, reason: v.reason }).then(() => {
					d.hide();
					frappe.show_alert({ message: __("Corrigendum issued"), indicator: "green" });
					frm.reload_doc();
				});
			},
		});
		d.show();
	},
	award(frm, bidname) {
		const bid = (frm.doc.bids || []).find((b) => b.name === bidname);
		if (!bid) return;
		const apply = () => {
			(frm.doc.bids || []).filter((b) => b.item_code === bid.item_code).forEach((b) => frappe.model.set_value(b.doctype, b.name, "awarded", b.name === bid.name ? 1 : 0));
			frm.dirty();
			frm.save();
		};
		if (bid.rank === 1) return apply();
		frappe.prompt({ fieldname: "j", fieldtype: "Small Text", reqd: 1, label: __("Award justification"),
			description: __("{0} is ranked L{1} for {2}.", [bid.supplier, bid.rank || "-", bid.item_code]) }, (v) => {
			const note = `${bid.item_code} → ${bid.supplier} (L${bid.rank || "-"}): ${v.j}`;
			frm.set_value("evaluation_notes", [frm.doc.evaluation_notes, note].filter(Boolean).join("\n"));
			apply();
		}, __("Award to a non-L1 bidder"), __("Award"));
	},
	award_l1(frm) {
		const items = [...new Set((frm.doc.bids || []).map((b) => b.item_code))];
		items.forEach((code) => {
			const l1 = (frm.doc.bids || []).filter((b) => b.item_code === code && b.rank === 1)[0];
			(frm.doc.bids || []).filter((b) => b.item_code === code).forEach((b) => frappe.model.set_value(b.doctype, b.name, "awarded", l1 && b.name === l1.name ? 1 : 0));
		});
		frm.dirty();
		frm.save();
	},
	render_evaluation(frm) {
		const fd = frm.fields_dict.evaluation_html;
		if (!fd || frm.is_new()) return;
		frappe.xcall(`${BD_T}.tender_evaluation`, { name: frm.doc.name }).then((r) => {
			if (r.sealed) {
				fd.$wrapper.html(`<div class="bdt-sealed"><b>🔒 ${bdt_esc(__("Bids are sealed"))}</b><div>${bdt_esc(__("{0} bid line(s) received from {1} supplier(s). Rates are shown after the Purchase Head opens the bids, once the tender closes on {2}.",
					[r.bids, r.suppliers, frappe.datetime.str_to_user(frm.doc.closing_date)]))}</div></div>
					<style>.bdt-sealed{border:1px dashed var(--border-color);border-radius:10px;padding:14px;color:var(--text-muted)}.bdt-sealed b{color:var(--text-color)}</style>`);
				return;
			}
			const can_award = frm.doc.docstatus === 0 && bdt_head(frm);
			const two = r.method === BD_TWO;
			const pill = (n) => (n ? `<span class="bdq-rank bdq-r${Math.min(n, 3)}">L${n}</span>` : `<span class="bdq-rank bdq-part">${bdt_esc(__("not ranked"))}</span>`);
			const cards = r.items.map((it) => `<div class="bdq-card"><div class="bdq-card-h"><div><b>${bdt_esc(it.item_code)}</b> · ${bdt_esc(it.item_name)}
				<span class="text-muted">· ${bdt_esc(__("estimated {0} {1}", [it.qty || 0, it.uom || ""]))}</span></div>
				${it.bids.find((b) => b.awarded) ? `<span class="bdq-chip is-sel">✓ ${bdt_esc(it.bids.find((b) => b.awarded).supplier_name)}</span>` : `<span class="bdq-chip">${bdt_esc(__("not awarded"))}</span>`}</div>
				<div class="bdq-scroll"><table class="bdq-t"><thead><tr><th></th><th>${bdt_esc(__("Supplier"))}</th><th class="r">${bdt_esc(__("Quoted"))}</th><th class="r">${bdt_esc(__("Negotiated"))}</th>
				<th class="r">${bdt_esc(__("GST"))}</th><th class="r">${bdt_esc(__("Landed rate"))}</th><th class="r">${bdt_esc(__("vs L1"))}</th><th class="r">${bdt_esc(__("Est. value"))}</th>
				<th>${bdt_esc(__("Brand"))}</th>${two ? `<th>${bdt_esc(__("Technical"))}</th>` : ""}${r.emd ? `<th>${bdt_esc(__("EMD"))}</th>` : ""}<th></th></tr></thead><tbody>
				${it.bids.map((b) => `<tr class="${b.rank === 1 ? "bdq-best" : ""}"><td>${pill(b.rank)}</td><td><b>${bdt_esc(b.supplier_name)}</b>${b.remarks ? `<div class="text-muted small">${bdt_esc(b.remarks)}</div>` : ""}</td>
					<td class="r">${bdt_cur(b.rate)}</td><td class="r">${b.negotiated_rate ? bdt_cur(b.negotiated_rate) : "—"}</td><td class="r">${b.gst_rate || 0}%</td>
					<td class="r"><b>${bdt_cur(b.landed_rate)}</b></td><td class="r">${b.above == null ? "—" : b.above < 0.05 ? `<span class="bdq-good">${bdt_esc(__("L1"))}</span>` : "+" + b.above.toFixed(1) + "%"}</td>
					<td class="r">${bdt_cur(b.value)}</td><td>${bdt_esc(b.brand || "—")}</td>
					${two ? `<td>${b.technical === "Qualified" ? `<span class="bdq-good">${bdt_esc(__("Qualified"))}</span>` : `<span class="bdq-chip is-warn">${bdt_esc(__(b.technical))}</span>`}${b.tech_remarks ? `<div class="text-muted small">${bdt_esc(b.tech_remarks)}</div>` : ""}</td>` : ""}
					${r.emd ? `<td>${b.emd ? `<span class="bdq-good">✓</span>` : `<span class="bdq-chip is-warn">${bdt_esc(__("not received"))}</span>`}</td>` : ""}
					<td>${can_award && b.rank ? `<button type="button" class="btn btn-xs ${b.awarded ? "btn-primary" : "btn-default"} bdt-award" data-bid="${bdt_esc(b.name)}">${b.awarded ? "✓ " + bdt_esc(__("Awarded")) : bdt_esc(__("Award"))}</button>`
						: b.awarded ? `<b>✓ ${bdt_esc(__("Awarded"))}</b>` : ""}</td></tr>`).join("")}</tbody></table></div></div>`).join("");
			const el = $(`<div class="bd-matrix"><div class="text-muted small" style="margin-bottom:8px">${bdt_esc(__("Bids opened {0} by {1}. Landed rate = final rate (negotiated or quoted) + GST; L1 is the lowest{2}.",
				[frappe.datetime.str_to_user(r.opened_on), r.opened_by, two ? __(" among technically qualified bidders") : ""]))}</div>${cards}</div>`);
			el.on("click", ".bdt-award", (e) => frm.events.award(frm, e.currentTarget.dataset.bid));
			fd.$wrapper.html(el);
			fd.$wrapper.append(bdt_styles());
		});
	},
	render_contracts(frm) {
		const fd = frm.fields_dict.contracts_html;
		if (!fd) return;
		frm.toggle_display(["sb_contracts", "contracts_html"], frm.doc.docstatus === 1);
		if (frm.doc.docstatus !== 1) return;
		frappe.db.get_list("BD Rate Contract", { filters: { tender: frm.doc.name }, fields: ["name", "supplier_name", "status", "valid_to", "contract_value", "utilisation"], limit: 50 }).then((rows) => {
			fd.$wrapper.html(rows.length ? `<table class="table table-sm table-bordered" style="font-size:12.5px"><thead><tr><th>${bdt_esc(__("Contract"))}</th><th>${bdt_esc(__("Supplier"))}</th><th>${bdt_esc(__("Status"))}</th><th>${bdt_esc(__("Valid to"))}</th><th class="text-right">${bdt_esc(__("Value"))}</th><th class="text-right">${bdt_esc(__("Used"))}</th></tr></thead><tbody>
				${rows.map((c) => `<tr><td><a href="/desk/bd-rate-contract/${encodeURIComponent(c.name)}">${bdt_esc(c.name)}</a></td><td>${bdt_esc(c.supplier_name)}</td><td>${bdt_esc(__(c.status))}</td><td>${bdt_esc(frappe.datetime.str_to_user(c.valid_to))}</td><td class="text-right">${bdt_cur(c.contract_value)}</td><td class="text-right">${(c.utilisation || 0).toFixed(0)}%</td></tr>`).join("")}</tbody></table>`
				: `<div class="text-muted">${bdt_esc(__("No contracts yet."))}</div>`);
		});
	},
	before_workflow_action(frm) {
		return window.bd_workflow_remarks ? bd_workflow_remarks(frm) : Promise.resolve();
	},
});

function bdt_styles() {
	return `<style>
	.bdq-card{border:1px solid var(--border-color);border-radius:10px;background:var(--card-bg);margin-bottom:12px;overflow:hidden}
	.bdq-card-h{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--border-color)}
	.bdq-scroll{overflow-x:auto}table.bdq-t{width:100%;border-collapse:collapse;font-size:12.5px;margin:0}
	.bdq-t th,.bdq-t td{padding:7px 10px;border-bottom:1px solid var(--border-color);vertical-align:top;text-align:left}
	.bdq-t thead th{background:var(--subtle-fg);font-weight:600}.bdq-t .r{text-align:right;font-variant-numeric:tabular-nums}
	.bdq-rank{display:inline-block;min-width:26px;text-align:center;font-size:11px;font-weight:700;border-radius:6px;padding:1px 6px;background:var(--gray-200,#eee)}
	.bdq-r1{background:var(--green-500,#2e9d5b);color:#fff}.bdq-r2{background:var(--blue-100,#dbe8fb);color:var(--blue-700,#1f4f9c)}
	.bdq-part{background:var(--orange-100,#fde8d0);color:var(--orange-700,#9a4a00)}
	.bdq-chip{display:inline-block;font-size:11.5px;border-radius:999px;padding:2px 9px;background:var(--gray-100,#f2f2f2);color:var(--text-muted)}
	.bdq-chip.is-sel{background:var(--primary);color:#fff}.bdq-chip.is-warn{background:var(--orange-100,#fde8d0);color:var(--orange-700,#9a4a00)}
	.bdq-good{color:var(--green-600,#23834a);font-weight:600}.bdq-best td{background:var(--green-highlight-color,#e9f7ef)}
	.bdq-t td.r,.bdq-t th.r{white-space:nowrap}.bdq-t td:nth-child(2){min-width:170px}.bdq-t td:last-child{white-space:nowrap}
	</style>`;
}
