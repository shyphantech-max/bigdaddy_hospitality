// Big Daddy sourcing helpers on RFQ, Supplier Quotation, Supplier and Purchase Order (inactive unless enabled).
(function () {
	const on = () => !!(frappe.boot.bd_procurement && frappe.boot.bd_procurement.enabled);
	const has = (r) => (frappe.user_roles || []).includes(r);
	const head = () => has("BD Purchase Head") || has("System Manager");

	// the supplier's WhatsApp numbers (Primary / Secondary WhatsApp, contacts, mobile); sending: window.bd_whatsapp_send
	const numbers = (supplier) => frappe.xcall("bigdaddy_hospitality.procurement.enhancements.supplier_whatsapp_numbers", { supplier });

	// ---------------------------------------------------------------- RFQ
	// draft RFQs: "Tools" holds only Get Suppliers (add suppliers by Supplier Group / Tag); Link to Material Requests
	// is left out (client, 28 Nov). ERPNext adds these after these handlers run, so the form skips them instead of
	// removing them. Submitted RFQs keep the full Tools menu.
	frappe.ui.form.on("Request for Quotation", {
		setup(frm) {
			if (frm.__bd_no_tools) return;
			frm.__bd_no_tools = true;
			const add = frm.add_custom_button;
			frm.add_custom_button = function (label, click, group) {
				if (group === __("Tools") && frm.doc.docstatus === 0 && label !== __("Get Suppliers")) return $();
				if (group === __("Get Items From") && label === __("Possible Supplier")) {
					arguments[1] = () => possible_suppliers(frm); // several suppliers instead of ERPNext's one
				}
				return add.apply(this, arguments);
			};
		},
	});

	// Get Items From > Possible Supplier with several suppliers: a searchable picker showing, per supplier, how many
	// open requisition lines of this company carry an item they supply (Item > Supplier Items). Items come from
	// ERPNext's mapper, run once per supplier (enhancements.items_from_possible_suppliers drops repeats).
	frappe.dom.set_style(`
.bd-ps-intro{color:var(--text-muted);font-size:var(--text-sm);margin-bottom:12px;line-height:1.5}
.bd-ps-bar{display:flex;gap:8px;align-items:center;margin-bottom:10px}
.bd-ps-bar .bd-ps-search{flex:1}
.bd-ps-bar label{display:flex;align-items:center;gap:6px;margin:0;white-space:nowrap;font-size:var(--text-sm);color:var(--text-muted);cursor:pointer}
.bd-ps-list{border:1px solid var(--border-color);border-radius:10px;max-height:340px;overflow-y:auto}
.bd-ps-row{display:flex;align-items:center;gap:12px;padding:10px 14px;border-bottom:1px solid var(--border-color);cursor:pointer;margin:0}
.bd-ps-row:last-child{border-bottom:0}
.bd-ps-row:hover{background:var(--fg-hover-color)}
.bd-ps-row.on{background:var(--control-bg)}
.bd-ps-row input{margin:0;flex:none}
.bd-ps-row .n{flex:1;min-width:0}
.bd-ps-row .n b{display:block;font-weight:500;color:var(--text-color);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bd-ps-row .n small{color:var(--text-muted)}
.bd-ps-pill{flex:none;font-size:var(--text-xs);padding:2px 10px;border-radius:999px;background:var(--bg-gray);color:var(--text-muted)}
.bd-ps-pill.has{background:var(--bg-green);color:var(--text-on-green)}
.bd-ps-empty{padding:28px 14px;text-align:center;color:var(--text-muted);font-size:var(--text-sm)}
.bd-ps-foot{display:flex;justify-content:space-between;align-items:center;margin-top:10px;font-size:var(--text-sm);color:var(--text-muted)}
.bd-ps-foot a{color:var(--text-muted);text-decoration:underline;cursor:pointer}
.bd-ps-foot b{color:var(--text-color);font-weight:500}`, "bd-possible-suppliers");

	function possible_suppliers(frm) {
		const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
		const picked = new Set();
		let all = [];
		const d = new frappe.ui.Dialog({
			title: __("Select Possible Suppliers"),
			size: "large",
			fields: [
				{ fieldname: "picker", fieldtype: "HTML" },
				{ fieldname: "add_suppliers", fieldtype: "Check", label: __("Also add the selected suppliers to the Suppliers table"), default: 1 },
			],
			primary_action_label: __("Get Items"),
			primary_action(v) {
				const sups = [...picked];
				if (!sups.length) return frappe.show_alert({ message: __("Select at least one supplier"), indicator: "orange" });
				d.hide();
				get_items(frm, sups, v.add_suppliers);
			},
		});
		const $p = d.fields_dict.picker.$wrapper.html(`
			<div class="bd-ps-intro">${esc(__("Tick the suppliers you want quotes from. Items of open purchase requisitions that they supply are added to this RFQ."))}</div>
			<div class="bd-ps-bar">
				<input type="text" class="form-control bd-ps-search" placeholder="${esc(__("Search supplier or group"))}">
				<label><input type="checkbox" class="bd-ps-only"> ${esc(__("Only with matching items"))}</label>
			</div>
			<div class="bd-ps-list"><div class="bd-ps-empty">${esc(__("Loading suppliers ..."))}</div></div>
			<div class="bd-ps-foot"><span class="bd-ps-sum"></span><a class="bd-ps-clear">${esc(__("Clear selection"))}</a></div>`);

		function summary() {
			const lines = all.filter((s) => picked.has(s.name)).reduce((t, s) => t + (s.lines || 0), 0);
			$p.find(".bd-ps-sum").html(picked.size
				? `<b>${picked.size}</b> ${esc(picked.size === 1 ? __("supplier selected") : __("suppliers selected"))}` +
					` · ${esc(__("up to {0} item lines", [lines]))}`
				: esc(__("No supplier selected")));
			$p.find(".bd-ps-clear").toggle(picked.size > 0);
			d.set_primary_action(picked.size ? __("Get Items ({0})", [picked.size]) : __("Get Items"), d.primary_action);
		}
		function render() {
			const q = ($p.find(".bd-ps-search").val() || "").toLowerCase().trim();
			const only = $p.find(".bd-ps-only").is(":checked");
			const rows = all.filter((s) => (!only || s.lines) &&
				(!q || [s.supplier_name, s.name, s.supplier_group].some((x) => (x || "").toLowerCase().includes(q))));
			$p.find(".bd-ps-list").html(rows.length ? rows.map((s) => `
				<label class="bd-ps-row ${picked.has(s.name) ? "on" : ""}" data-name="${esc(s.name)}">
					<input type="checkbox" ${picked.has(s.name) ? "checked" : ""}>
					<span class="n"><b>${esc(s.supplier_name || s.name)}</b>
						<small>${esc([s.supplier_group, s.supplier_name && s.supplier_name !== s.name ? s.name : ""].filter(Boolean).join(" · "))}</small></span>
					<span class="bd-ps-pill ${s.lines ? "has" : ""}">${esc(s.lines
						? (s.lines === 1 ? __("1 open line") : __("{0} open lines", [s.lines])) : __("No open lines"))}</span>
				</label>`).join("") : `<div class="bd-ps-empty">${esc(__("No suppliers match"))}</div>`);
		}
		$p.on("input", ".bd-ps-search", render);
		$p.on("change", ".bd-ps-only", render);
		$p.on("change", ".bd-ps-row input", function () {
			const $row = $(this).closest(".bd-ps-row"), name = $row.attr("data-name");
			this.checked ? picked.add(name) : picked.delete(name);
			$row.toggleClass("on", this.checked);
			summary();
		});
		$p.on("click", ".bd-ps-clear", () => { picked.clear(); render(); summary(); });

		d.show();
		summary();
		frappe.xcall("bigdaddy_hospitality.procurement.enhancements.possible_supplier_options", { company: frm.doc.company })
			.then((list) => {
				all = list || [];
				$p.find(".bd-ps-only").prop("checked", all.some((s) => s.lines)); // matching suppliers first, when any
				render();
				setTimeout(() => $p.find(".bd-ps-search").trigger("focus"), 200);
			});
	}

	function get_items(frm, sups, add_suppliers) {
		frm.doc.items = (frm.doc.items || []).filter((r) => r.item_code); // drop the empty starter row
		const before = frm.doc.items.length;
		frappe.call({
			type: "POST",
			method: "frappe.model.mapper.map_docs",
			args: {
				method: "bigdaddy_hospitality.procurement.enhancements.items_from_possible_suppliers",
				source_names: sups,
				target_doc: frm.doc,
			},
			freeze: true,
			freeze_message: __("Getting items ..."),
		}).then((r) => {
			if (!r.message) return;
			frappe.model.sync(r.message);
			if (add_suppliers) {
				frm.doc.suppliers = (frm.doc.suppliers || []).filter((s) => s.supplier);
				const have = new Set(frm.doc.suppliers.map((s) => s.supplier));
				sups.filter((s) => !have.has(s)).forEach((s) => {
					const row = frm.add_child("suppliers", { supplier: s });
					frm.script_manager.trigger("supplier", row.doctype, row.name);
				});
			}
			frm.dirty();
			frm.refresh();
			const added = (frm.doc.items || []).length - before;
			frappe.show_alert({
				message: added > 0 ? __("{0} item lines added", [added])
					: __("No open requisition lines for the selected suppliers' items"),
				indicator: added > 0 ? "green" : "orange",
			});
		});
	}
	frappe.ui.form.on("Request for Quotation", {
		setup(frm) {
			if (!on()) return;
			frm.set_query("supplier", "suppliers", () => ({ filters: { bd_supplier_status: ["!=", "Blocked"], disabled: 0 } }));
			frm.set_query("bd_location", () => ({ filters: { company: frm.doc.company, is_active: 1 } }));
		},
		refresh(frm) {
			if (!on()) return;
			// ERPNext's "Get Items From" (Material Request / Opportunity / Possible Supplier) stays (client, 28 Nov)
			if (frm.doc.docstatus === 0) {
				frm.add_custom_button(__("Add Prospective Supplier"), () => {
					const d = new frappe.ui.Dialog({
						title: __("Prospective Supplier"),
						fields: [
							{ fieldname: "supplier_name", fieldtype: "Data", label: __("Supplier Name"), reqd: 1 },
							{ fieldname: "email", fieldtype: "Data", options: "Email", label: __("Email") },
							{ fieldname: "mobile", fieldtype: "Data", options: "Phone", label: __("Mobile") },
							{ fieldname: "gstin", fieldtype: "Data", label: __("GSTIN (if registered)") },
							{ fieldname: "supplier_group", fieldtype: "Link", options: "Supplier Group", label: __("Category") },
						],
						primary_action_label: __("Add"),
						primary_action(v) {
							frappe.xcall("bigdaddy_hospitality.procurement.sourcing.quick_prospect", v).then((name) => {
								d.hide();
								const row = frm.add_child("suppliers", { supplier: name, email_id: v.email });
								frm.refresh_field("suppliers");
								frm.script_manager.trigger("supplier", row.doctype, row.name);
							});
						},
					});
					d.show();
				});
			}
			if (frm.doc.docstatus === 1) {
				frm.add_custom_button(
					__("Quotation Comparison"),
					() =>
						frappe.new_doc("BD Quotation Comparison", {
							company: frm.doc.company,
							bd_location: frm.doc.bd_location,
							request_for_quotation: frm.doc.name,
						}),
					__("Create")
				);
				frm.add_custom_button(__("Quotation Template (Excel)"), () => {
					window.open(
						`/api/method/bigdaddy_hospitality.procurement.excel.download_quotation_template?rfq=${encodeURIComponent(frm.doc.name)}`
					);
				}, __("Tools"));
				frm.add_custom_button(__("Import Quotation (Excel)"), () => {
					new frappe.ui.FileUploader({
						allow_multiple: false,
						restrictions: { allowed_file_types: [".xlsx"] },
						on_success(file) {
							frappe
								.xcall("bigdaddy_hospitality.procurement.excel.import_quotation", { rfq: frm.doc.name, file_url: file.file_url })
								.then((sq) => frappe.set_route("Form", "Supplier Quotation", sq));
						},
					});
				}, __("Tools"));
			}
			(frappe.boot.bd_features && frappe.boot.bd_features.enabled ? [] : frm.doc.suppliers || []).forEach((s) => {
				if (!s.supplier) return; // with the enhancements on, the WhatsApp buttons sit on the suppliers table
				frm.add_custom_button(s.supplier_name || s.supplier, () => {
					numbers(s.supplier).then((phones) => {
						const items = (frm.doc.items || []).map((i) => `- ${i.item_name || i.item_code}: ${i.qty} ${i.uom}`).join("\n");
						window.bd_whatsapp_send({ phones, supplier_name: s.supplier_name || s.supplier,
							text: __("Dear {0},\nRequest for Quotation {1}. Please quote by {2} for:\n{3}\nThank you.", [
								s.supplier_name || s.supplier,
								frm.doc.name,
								frappe.datetime.str_to_user(frm.doc.bd_submission_deadline || frm.doc.schedule_date || ""),
								items,
							]) }, s.supplier);
					});
				}, __("WhatsApp"));
			});
		},
		validate(frm) {
			if (on() && frm.doc.bd_submission_deadline && frm.doc.bd_submission_deadline < frm.doc.transaction_date) {
				frappe.throw(__("Quotation deadline cannot be before the RFQ date"));
			}
		},
	});

	// ---------------------------------------------------------------- Supplier
	frappe.ui.form.on("Supplier", {
		refresh(frm) {
			if (!on() || frm.is_new()) return;
			const c = { Registered: "green", Prospective: "orange", Blocked: "red" }[frm.doc.bd_supplier_status || "Prospective"];
			frm.dashboard.add_indicator(__(frm.doc.bd_supplier_status || "Prospective"), c);
			const admin = head() || has("BD Implementation Team") || has("Purchase Master Manager");
			frm.set_df_property("bd_supplier_status", "read_only", admin ? 0 : 1);
			if (admin && frm.doc.bd_supplier_status !== "Registered") {
				frm.add_custom_button(__("Register Supplier"), () => {
					frappe.prompt(
						{ fieldname: "remarks", fieldtype: "Small Text", label: __("Registration remarks (documents checked)") },
						(v) =>
							frappe
								.xcall("bigdaddy_hospitality.procurement.sourcing.register_supplier", { supplier: frm.doc.name, remarks: v.remarks })
								.then(() => frm.reload_doc()),
						__("Register {0}", [frm.doc.supplier_name])
					);
				}).addClass("btn-primary");
			}
		},
	});

	// ---------------------------------------------------------------- Supplier Quotation
	frappe.ui.form.on("Supplier Quotation", {
		setup(frm) {
			if (on()) frm.set_query("supplier", () => ({ filters: { bd_supplier_status: ["!=", "Blocked"] } }));
		},
		refresh(frm) {
			if (!on()) return;
			frm.remove_custom_button(__("Purchase Order"), __("Create"));
			frm.remove_custom_button(__("Material Request"), __("Get Items From"));
		},
	});

	// ---------------------------------------------------------------- Purchase Order
	frappe.ui.form.on("Purchase Order", {
		setup(frm) {
			if (on()) frm.set_query("supplier", () => ({ filters: { bd_supplier_status: "Registered", disabled: 0 } }));
		},
		refresh(frm) {
			if (!on()) return;
			frm.remove_custom_button(__("Material Request"), __("Get Items From"));
			frm.remove_custom_button(__("Supplier Quotation"), __("Get Items From"));
			frm.remove_custom_button(__("Update Items"));
			if (frm.doc.bd_quotation_comparison) {
				frm.dashboard.add_indicator(__("From comparison {0}", [frm.doc.bd_quotation_comparison]), "blue");
			}
			if (frm.doc.supplier && frm.doc.docstatus === 1) {
				frm.add_custom_button(__("WhatsApp Supplier"), () => {
					numbers(frm.doc.supplier).then((phones) => window.bd_whatsapp_send({ phones, supplier_name: frm.doc.supplier_name,
						text: __("Dear {0},\nPurchase Order {1} dated {2}, value {3}, has been issued. The signed PDF follows by e-mail.", [
							frm.doc.supplier_name, frm.doc.name, frappe.datetime.str_to_user(frm.doc.transaction_date),
							format_currency(frm.doc.grand_total, frm.doc.currency)]) }, frm.doc.supplier));
				});
			}
		},
	});
})();

// Company-wise numbering: the series is chosen on the server, so keep the Series field hidden. ERPNext's
// transaction controller re-shows it on new documents, so re-hide it whenever the site setting hides it.
["Request for Quotation", "Supplier Quotation", "Purchase Order"].forEach((dt) =>
	frappe.ui.form.on(dt, {
		refresh(frm) {
			const df = frappe.meta.get_docfield(frm.doctype, "naming_series");
			if (df && df.hidden && frm.fields_dict.naming_series) {
				frm.toggle_display("naming_series", false);
				setTimeout(() => frm.toggle_display("naming_series", false), 50);
			}
		},
	})
);

// ---- RFQ / Supplier Quotation enhancements (client feedback 27 Nov 2026; frappe.boot.bd_features.enabled) ----
(function () {
	const F = () => (frappe.boot.bd_features && frappe.boot.bd_features.enabled ? frappe.boot.bd_features : null);
	const COMPARE = "bigdaddy_hospitality.procurement.enhancements.open_comparison";

	function compare(rfq) {
		frappe.xcall(COMPARE, { rfq }).then((name) => frappe.set_route("Form", "BD Quotation Comparison", name));
	}

	const WA_ICON = `<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor" aria-hidden="true"><path d="M.057 24l1.687-6.163a11.867 11.867 0 01-1.587-5.946C.16 5.335 5.495 0 12.05 0a11.817 11.817 0 018.413 3.488 11.824 11.824 0 013.48 8.414c-.003 6.557-5.338 11.892-11.893 11.892a11.9 11.9 0 01-5.688-1.448L.057 24zm6.597-3.807c1.676.995 3.276 1.591 5.392 1.592 5.448 0 9.886-4.434 9.889-9.885.002-5.462-4.415-9.89-9.881-9.892-5.452 0-9.887 4.434-9.889 9.884-.001 2.225.651 3.891 1.746 5.634l-.999 3.648 3.742-.981zm11.387-5.464c-.074-.124-.272-.198-.57-.347-.297-.149-1.758-.868-2.031-.967-.272-.099-.47-.149-.669.149-.198.297-.768.967-.941 1.165-.173.198-.347.223-.644.074-.297-.149-1.255-.462-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.297-.347.446-.521.151-.172.2-.296.3-.495.099-.198.05-.372-.025-.521-.075-.148-.669-1.611-.916-2.206-.242-.579-.487-.501-.669-.51l-.57-.01c-.198 0-.52.074-.792.372s-1.04 1.016-1.04 2.479 1.065 2.876 1.213 3.074c.149.198 2.095 3.2 5.076 4.487.709.306 1.263.489 1.694.626.712.226 1.36.194 1.872.118.571-.085 1.758-.719 2.006-1.413.248-.695.248-1.29.173-1.414z"/></svg>`;

	function open_whatsapp(frm, supplier) {
		frappe.xcall("bigdaddy_hospitality.procurement.enhancements.rfq_whatsapp", { rfq: frm.doc.name, supplier })
			.then((r) => window.bd_whatsapp_send(r, supplier)); // numbers from the supplier (bd_procurement.js)
	}

	function render_whatsapp(frm) {
		const wrap = frm.fields_dict.suppliers && frm.fields_dict.suppliers.$wrapper;
		if (!wrap) return;
		wrap.find(".bd-wa").remove();
		const rows = (frm.doc.suppliers || []).filter((s) => s.supplier);
		if (frm.doc.docstatus !== 1 || !rows.length) return;
		const esc = (x) => frappe.utils.escape_html(x || "");
		const el = $(`<div class="bd-wa"><span class="bd-wa-l">${esc(__("Send on WhatsApp (message + RFQ PDF link)"))}</span>
			${rows.map((s) => `<button type="button" class="btn btn-xs bd-wa-btn" data-supplier="${esc(s.supplier)}">${WA_ICON}<span>${esc(s.supplier_name || s.supplier)}</span></button>`).join("")}
			<style>.bd-wa{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0 0 10px}
			.bd-wa-l{font-size:12px;color:var(--text-muted);margin-right:4px}
			.bd-wa-btn{display:inline-flex;align-items:center;gap:6px;background:#25D366;color:#fff;border:0;border-radius:999px;padding:4px 12px}
			.bd-wa-btn:hover{background:#1ebe5b;color:#fff}</style></div>`);
		el.on("click", ".bd-wa-btn", (e) => open_whatsapp(frm, e.currentTarget.dataset.supplier));
		wrap.prepend(el);
	}

	// e-mail: a readable preview for one supplier instead of the template code; "Edit message" shows the code
	const MSG_FIELDS = ["subject", "mfs_html", "message_for_supplier"];
	function render_email_preview(frm, supplier) {
		const anchor = frm.fields_dict.mfs_html || frm.fields_dict.message_for_supplier;
		if (!anchor) return;
		const editing = false; // the preview is the message; wording is changed in the e-mail template
		MSG_FIELDS.forEach((f) => frm.fields_dict[f] && frm.toggle_display(f, editing && (f !== "mfs_html" || frm.doc.use_html) && (f !== "message_for_supplier" || !frm.doc.use_html)));
		if (frm.fields_dict.html_llwp) frm.toggle_display("html_llwp", editing); // template-variable help only while editing the code
		let box = $(frm.wrapper).find(".bd-mail");
		if (!box.length) {
			box = $(`<div class="bd-mail"><div class="bd-mail-h"><b>${__("E-mail preview")}</b>
				<select class="form-control input-xs bd-mail-sup"></select>
				<a class="bd-mail-edit small" target="_blank" rel="noopener" style="margin-left:auto"></a></div>
				<div class="bd-mail-subj"></div><iframe class="bd-mail-body" sandbox title="${__("E-mail preview")}"></iframe>
				<style>.bd-mail{border:1px solid var(--border-color);border-radius:10px;padding:12px;margin:8px auto 14px;max-width:880px;background:var(--card-bg)}
				.bd-mail-h{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:8px}.bd-mail-sup{width:auto;max-width:260px}
				.bd-mail-subj{font-weight:600;margin-bottom:8px}.bd-mail-body{width:100%;height:420px;border:1px solid var(--border-color);border-radius:6px;background:#fff}
				.bd-mail-empty{color:var(--text-muted)}</style></div>`);
			// after the Email Details section: Frappe hides a section whose fields are all hidden
			const sec = (frm.fields_dict.email_template || anchor).$wrapper.closest(".form-section");
			if (sec.length) sec.after(box); else anchor.$wrapper.before(box);
			box.on("change", ".bd-mail-sup", (e) => render_email_preview(frm, e.target.value));

		}
		const tpl = frm.doc.email_template;
		box.find(".bd-mail-edit").toggle(!!tpl && frappe.model.can_write("Email Template"))
			.attr("href", tpl ? frappe.utils.get_form_link("Email Template", tpl) : "#").text(__("Edit template"));
		setTimeout(() => MSG_FIELDS.forEach((f) => frm.fields_dict[f] && frm.toggle_display(f, false)), 0); // after ERPNext's own toggles
		frappe.xcall("bigdaddy_hospitality.procurement.enhancements.rfq_email_preview", { doc: frm.doc, supplier: supplier || frm.__bd_mail_sup || null }).then((r) => {
			const sel = box.find(".bd-mail-sup");
			if (r.empty) {
				sel.hide();
				box.find(".bd-mail-subj").html(`<span class="bd-mail-empty">${frappe.utils.escape_html(r.empty)}</span>`);
				box.find(".bd-mail-body").hide();
				return;
			}
			frm.__bd_mail_sup = r.supplier;
			sel.html(r.suppliers.map(([v, l]) => `<option value="${frappe.utils.escape_html(v)}" ${v === r.supplier ? "selected" : ""}>${frappe.utils.escape_html(__("As {0} sees it", [l]))}</option>`).join("")).toggle(r.suppliers.length > 1);
			box.find(".bd-mail-subj").text(r.subject);
			box.find(".bd-mail-body").show().attr("srcdoc", `<div style="font:14px/1.55 -apple-system,Segoe UI,Arial,sans-serif;color:#1d1430;padding:4px 8px">${r.message}</div>`);
		});
	}
	// Required Date (header and lines) cannot be before the RFQ date
	function rfq_date_limits(frm) {
		if (!frm.doc.transaction_date) return;
		const min = frappe.datetime.str_to_obj(frm.doc.transaction_date);
		const hd = frm.fields_dict.schedule_date && frm.fields_dict.schedule_date.datepicker;
		if (hd) hd.update({ minDate: min });
		const g = frm.fields_dict.items && frm.fields_dict.items.grid;
		if (g) g.update_docfield_property("schedule_date", "datepicker_options", { minDate: min });
	}
	// the earliest date the items are needed (header Required Date or any line)
	function needed_by(frm) {
		const ds = [frm.doc.schedule_date].concat((frm.doc.items || []).filter((i) => i.item_code).map((i) => i.schedule_date)).filter(Boolean).sort();
		return ds[0] || null;
	}
	function deadline_limits(frm) {
		const dp = frm.fields_dict.bd_submission_deadline && frm.fields_dict.bd_submission_deadline.datepicker;
		if (!dp) return;
		const need = needed_by(frm);
		dp.update({ minDate: frm.doc.transaction_date ? frappe.datetime.str_to_obj(frm.doc.transaction_date) : "",
			maxDate: need ? frappe.datetime.str_to_obj(need) : "" });
	}
	function late_deadline(frm) {
		const d = frm.doc.bd_submission_deadline, need = needed_by(frm);
		return d && need && frappe.datetime.get_day_diff(d, need) > 0 ? need : null;
	}
	function warn_deadline(frm, need, after_items) {
		frappe.msgprint({ title: __("RFQ Deadline"), indicator: "orange", message: after_items
			? __("The items are needed by {0}, so the RFQ deadline was moved to {0}. Suppliers must quote before the items are needed.", [frappe.datetime.str_to_user(need)])
			: __("RFQ Deadline {0} is not possible: the items are needed by {1}. Suppliers must quote before the items are needed, so choose {1} or earlier.",
				[frappe.datetime.str_to_user(frm.doc.bd_submission_deadline), frappe.datetime.str_to_user(need)]) });
	}
	// called when the lines change (e.g. filled from a requisition): pull the deadline back if needed
	window.bd_rfq_fit_deadline = function (frm) {
		const need = late_deadline(frm);
		deadline_limits(frm);
		if (!need) return;
		const to = frm.doc.transaction_date && frappe.datetime.get_day_diff(need, frm.doc.transaction_date) < 0 ? frm.doc.transaction_date : need;
		frm.set_value("bd_submission_deadline", to);
		warn_deadline(frm, to, true);
	};
	function too_early(frm, value) {
		return value && frm.doc.transaction_date && frappe.datetime.get_day_diff(value, frm.doc.transaction_date) < 0;
	}
	function warn_early(frm, value) {
		frappe.msgprint({ title: __("Required Date"), indicator: "orange",
			message: __("Required Date {0} cannot be before the RFQ date {1}. Choose {1} or later.",
				[frappe.datetime.str_to_user(value), frappe.datetime.str_to_user(frm.doc.transaction_date)]) });
	}
	const preview_soon = (frm) => { clearTimeout(frm.__bd_mail_t); frm.__bd_mail_t = setTimeout(() => render_email_preview(frm), 400); };

	frappe.ui.form.on("Request for Quotation", {
		email_template(frm) { if (F()) setTimeout(() => preview_soon(frm), 600); },
		bd_submission_deadline(frm) { if (F()) preview_soon(frm); },
		schedule_date(frm) {
			if (!F()) return;
			if (too_early(frm, frm.doc.schedule_date)) { warn_early(frm, frm.doc.schedule_date); frm.set_value("schedule_date", null); return; }
			const d = frm.doc.bd_submission_deadline, r = frm.doc.schedule_date;
			if (d && r && frappe.datetime.get_day_diff(d, r) > 0) {
				frappe.msgprint({ title: __("Required Date"), indicator: "orange", message: __("Required Date {0} is before the RFQ deadline {1}. Suppliers must quote before the items are needed: choose {1} or later, or bring the deadline forward first.",
					[frappe.datetime.str_to_user(r), frappe.datetime.str_to_user(d)]) });
				frm.set_value("schedule_date", null);
				return;
			}
			deadline_limits(frm);
			preview_soon(frm); // the e-mail's "Required by" follows the selected Required Date
		},
		transaction_date(frm) { if (F()) rfq_date_limits(frm); },
		mfs_html(frm) { if (F() && frm.__bd_edit_msg) preview_soon(frm); },
		message_for_supplier(frm) { if (F() && frm.__bd_edit_msg) preview_soon(frm); },
		suppliers_add(frm) { if (F()) preview_soon(frm); },
		suppliers_remove(frm) { if (F()) preview_soon(frm); },
		items_remove(frm) { if (F()) preview_soon(frm); },
	});
	frappe.ui.form.on("Request for Quotation Supplier", { supplier(frm) { if (F()) preview_soon(frm); } });
	frappe.ui.form.on("Request for Quotation Item", { item_code(frm) { if (F()) setTimeout(() => preview_soon(frm), 800); }, qty(frm) { if (F()) preview_soon(frm); },
		schedule_date(frm, cdt, cdn) {
			const r = locals[cdt][cdn];
			if (F() && too_early(frm, r.schedule_date)) { warn_early(frm, r.schedule_date); frappe.model.set_value(cdt, cdn, "schedule_date", frm.doc.schedule_date && !too_early(frm, frm.doc.schedule_date) ? frm.doc.schedule_date : frm.doc.transaction_date); return; }
			const d = frm.doc.bd_submission_deadline;
			if (F() && d && r.schedule_date && frappe.datetime.get_day_diff(d, r.schedule_date) > 0) {
				frappe.msgprint({ title: __("Required Date"), indicator: "orange", message: __("Line {0}: Required Date {1} is before the RFQ deadline {2}; it was set to {2}.",
					[r.idx, frappe.datetime.str_to_user(r.schedule_date), frappe.datetime.str_to_user(d)]) });
				frappe.model.set_value(cdt, cdn, "schedule_date", d);
			}
			if (F()) deadline_limits(frm);
		} });

	frappe.ui.form.on("Request for Quotation", {
		onload(frm) {
			if (F() && frm.is_new() && !frm.doc.bd_submission_deadline) {
				frm.set_value("bd_submission_deadline", frappe.datetime.add_days(frm.doc.transaction_date || frappe.datetime.get_today(), 7));
			}
			if (F() && frm.is_new() && frm.doc.email_template && !frm.doc.mfs_html) frm.trigger("email_template");
		},
		refresh(frm) {
			if (!F()) return;
			render_whatsapp(frm);
			render_email_preview(frm);
			const dp = frm.fields_dict.bd_submission_deadline && frm.fields_dict.bd_submission_deadline.datepicker;
			if (dp && frm.doc.transaction_date) dp.update({ minDate: frappe.datetime.str_to_obj(frm.doc.transaction_date) });
			rfq_date_limits(frm);
			deadline_limits(frm);
			const d = frm.doc.bd_submission_deadline;
			if (frm.doc.docstatus === 1 && d) {
				const left = frappe.datetime.get_day_diff(d, frappe.datetime.get_today());
				const got = frm.doc.bd_quotes_received || "";
				if (left < 0) frm.dashboard.set_headline_alert(`<span class="indicator red">${frappe.utils.escape_html(__("RFQ deadline passed on {0}", [frappe.datetime.str_to_user(d)]))} · ${frappe.utils.escape_html(got)}</span>`);
				else frm.dashboard.set_headline_alert(`<span class="indicator ${left <= 1 ? "orange" : "blue"}">${frappe.utils.escape_html(__("RFQ deadline {0} ({1} days left)", [frappe.datetime.str_to_user(d), left]))} · ${frappe.utils.escape_html(got)}</span>`);
			}
			if (frm.doc.docstatus === 1) {
				// one "Quotations" menu on the RFQ toolbar (2 Dec 2026): template, upload, manual entry, then compare (added
				// last, by the Quotations block below, so the menu follows the order of the work)
				frappe.bd_rfq_compare = compare;
			}
		},
		transaction_date(frm) {
			if (F() && frm.doc.bd_submission_deadline && frm.doc.bd_submission_deadline < frm.doc.transaction_date) frm.set_value("bd_submission_deadline", frm.doc.transaction_date);
			frm.trigger("refresh");
		},
		bd_submission_deadline(frm) {
			if (F() && frm.doc.bd_submission_deadline && frm.doc.transaction_date && frm.doc.bd_submission_deadline < frm.doc.transaction_date) {
				frappe.show_alert({ message: __("RFQ Deadline cannot be before the RFQ date"), indicator: "orange" });
				frm.set_value("bd_submission_deadline", frm.doc.transaction_date);
				return;
			}
			const need = F() && late_deadline(frm);
			if (need) {
				warn_deadline(frm, need, false);
				frm.set_value("bd_submission_deadline", need);
			}
		},
	});

	frappe.ui.form.on("Supplier Quotation", {
		refresh(frm) {
			if (!F()) return;
			const tidy = () => {
				frm.remove_custom_button(__("Quotation"), __("Create")); // a customer quotation: not part of buying
				frm.remove_custom_button(__("Purchase Order"), __("Create")); // orders come from the approved comparison
			};
			tidy();
			setTimeout(tidy, 100);
			const rfq = (frm.doc.items || []).map((i) => i.request_for_quotation).find(Boolean);
			if (frm.doc.docstatus === 1 && rfq) {
				frm.add_custom_button(__("Compare Supplier Quotations"), () => compare(rfq)).addClass("btn-primary");
			}
		},
	});
	// ---------------------------------------------------------------- RFQ revoke (30 Nov 2026)
	// Submitted RFQ: purchase executives "Request Revoke" (reason), the Purchase Head approves / rejects, or revokes
	// on their own. Revoking cancels the RFQ and opens an editable copy (same number + "-1"). Server: rfq_revoke.py.
	const RV = "bigdaddy_hospitality.procurement.rfq_revoke.";
	const role = (r) => (frappe.user_roles || []).includes(r);
	const can_revoke = () => frappe.session.user === "Administrator" || role("BD Purchase Head") || role("Purchase Manager") || role("System Manager");
	const who = (u) => frappe.utils.escape_html(frappe.user.full_name(u) || u || "");
	const when = (d) => (d ? frappe.datetime.str_to_user(d).slice(0, 16) : "");
	const say = (t) => frappe.utils.escape_html(t || "");

	function revoke_dialog(frm, requested) {
		const d = new frappe.ui.Dialog({
			title: requested ? __("Approve revoke of {0}", [frm.doc.name]) : __("Revoke {0}", [frm.doc.name]),
			fields: [
				{ fieldtype: "HTML", options: `<p class="text-muted" style="margin-bottom:12px">${__("The RFQ is cancelled and an editable copy ({0}) opens with all its data. Edit it and submit it again; tell suppliers who already received the RFQ about the change.", [say(frm.doc.name + "-1")])}</p>` },
				{ fieldname: "reason", fieldtype: "Small Text", label: requested ? __("Note (optional)") : __("Reason (optional)") },
			],
			primary_action_label: requested ? __("Approve and Revoke") : __("Revoke and Edit"),
			primary_action(v) {
				d.disable_primary_action();
				frappe.xcall(RV + "revoke", { rfq: frm.doc.name, reason: v.reason || "" })
					.then((r) => { d.hide(); frappe.show_alert({ message: __("Revoked. Edit {0} and submit it again.", [r.name]), indicator: "green" }); frappe.set_route("Form", "Request for Quotation", r.name); })
					.catch(() => d.enable_primary_action());
			},
		});
		d.show();
	}

	function request_dialog(frm) {
		const d = new frappe.ui.Dialog({
			title: __("Request revoke of {0}", [frm.doc.name]),
			fields: [
				{ fieldtype: "HTML", options: `<p class="text-muted" style="margin-bottom:12px">${__("The Purchase Head is asked to approve. Once approved, an editable copy of this RFQ opens for you.")}</p>` },
				{ fieldname: "reason", fieldtype: "Small Text", label: __("What needs to change, and why"), reqd: 1 },
			],
			primary_action_label: __("Send Request"),
			primary_action(v) {
				d.disable_primary_action();
				frappe.xcall(RV + "request_revoke", { rfq: frm.doc.name, reason: v.reason })
					.then(() => { d.hide(); frappe.show_alert({ message: __("Revoke request sent to the Purchase Head"), indicator: "green" }); frm.reload_doc(); })
					.catch(() => d.enable_primary_action());
			},
		});
		d.show();
	}

	function reject_dialog(frm) {
		const d = new frappe.ui.Dialog({
			title: __("Reject revoke request"),
			fields: [{ fieldname: "note", fieldtype: "Small Text", label: __("Reason (sent to {0})", [who(frm.doc.bd_revoke_requested_by)]) }],
			primary_action_label: __("Reject"),
			primary_action(v) {
				d.disable_primary_action();
				frappe.xcall(RV + "reject_revoke", { rfq: frm.doc.name, note: v.note || "" })
					.then(() => { d.hide(); frm.reload_doc(); })
					.catch(() => d.enable_primary_action());
			},
		});
		d.show();
	}

	frappe.ui.form.on("Request for Quotation", {
		refresh(frm) {
			const doc = frm.doc;
			if (!frm.fields_dict.bd_revoke_status || frm.is_new()) return;
			const st = doc.bd_revoke_status, head = can_revoke();
			if (doc.docstatus === 2 && doc.bd_revoked_to) {
				frm.set_intro(__("Revoked by {0}. The editable copy is {1}.", [who(doc.bd_revoke_decided_by),
					`<a href="/desk/request-for-quotation/${encodeURIComponent(doc.bd_revoked_to)}">${say(doc.bd_revoked_to)}</a>`]), "blue");
				frm.add_custom_button(__("Open Editable Copy"), () => frappe.set_route("Form", "Request for Quotation", doc.bd_revoked_to));
				return;
			}
			if (doc.docstatus !== 1) return;
			if (st === "Requested") {
				frm.set_intro(__("Revoke requested by {0} on {1}: {2}", [who(doc.bd_revoke_requested_by), when(doc.bd_revoke_requested_on),
					`<i>${say(doc.bd_revoke_reason)}</i>`]) + (head ? "" : " " + __("Waiting for the Purchase Head.")), "orange");
				if (head) {
					frm.add_custom_button(__("Approve Revoke"), () => revoke_dialog(frm, true), __("Revoke"));
					frm.add_custom_button(__("Reject Revoke"), () => reject_dialog(frm), __("Revoke"));
				}
				return;
			}
			if (st === "Rejected") {
				frm.set_intro(__("Revoke request rejected by {0}{1}", [who(doc.bd_revoke_decided_by),
					doc.bd_revoke_note ? ": <i>" + say(doc.bd_revoke_note) + "</i>" : ""]), "red");
			}
			if (head) frm.add_custom_button(__("Revoke and Edit"), () => revoke_dialog(frm, false), __("Revoke"));
			else if (frappe.model.can_write("Request for Quotation")) frm.add_custom_button(__("Request Revoke"), () => request_dialog(frm), __("Revoke"));
		},
	});
})();

// RFQ > Create > Supplier Quotation (client, 2 Dec 2026): choose several suppliers at once; one draft Supplier Quotation
// is made per supplier (a supplier that already has one for this RFQ keeps it). Replaces ERPNext's single-supplier dialog.
(function () {
	function make(frm) {
		const rows = (frm.doc.suppliers || []).filter((r) => r.supplier);
		if (!rows.length) return frappe.msgprint(__("Add the suppliers to this Request for Quotation first."));
		frappe.xcall("bigdaddy_hospitality.procurement.sourcing.rfq_quotations", { rfq: frm.doc.name }).then((have) => {
			have = have || {};
			const esc = frappe.utils.escape_html;
			const options = rows.map((r) => {
				const sq = (have[r.supplier] || [])[0];
				const note = sq
					? `<span class="text-muted small">(${esc(__("quotation {0} already made", [sq.name]))})</span>`
					: `<span class="text-muted small">(${esc(__("no quotation yet"))})</span>`;
				return { label: `${esc(r.supplier_name || r.supplier)} ${note}`, value: r.supplier, checked: !sq };
			});
			const all_done = options.every((o) => !o.checked);
			const d = new frappe.ui.Dialog({
				title: __("Create Supplier Quotation"),
				fields: [
					{ fieldtype: "HTML", fieldname: "hint", options: `<p class="text-muted small mb-2">${all_done
						? __("Every supplier on this RFQ already has a quotation. Open them from Connections, or tick a supplier to open theirs.")
						: __("Tick the suppliers to make a draft quotation for: one is made for each, ready for their rates.")}</p>` },
					{ fieldtype: "MultiCheck", fieldname: "suppliers", label: __("Suppliers"), reqd: 1, columns: 1, options },
				],
				primary_action_label: __("Create"),
				primary_action(values) {
					const picked = values.suppliers || [];
					if (!picked.length) return frappe.msgprint(__("Select at least one supplier."));
					d.hide();
					frappe.call({
						method: "bigdaddy_hospitality.procurement.sourcing.make_supplier_quotations",
						args: { rfq: frm.doc.name, suppliers: picked },
						freeze: true,
						freeze_message: __("Creating supplier quotations..."),
					}).then((r) => {
						// stay on the RFQ (client, 2 Dec 2026): a short confirmation, and the quotations are under
						// Connections > Supplier Quotation on this RFQ
						const out = r.message || [];
						const made = out.filter((x) => x.created).length;
						const kept = out.length - made;
						const msg = made
							? __("{0} supplier quotation(s) created for this RFQ", [made]) + (kept ? " · " + __("{0} already there", [kept]) : "")
							: __("These suppliers already have a quotation for this RFQ");
						frappe.show_alert({ message: msg, indicator: made ? "green" : "blue" }, 6);
						frm.reload_doc();
					});
				},
			});
			d.show();
		});
	}
	// ERPNext's own handler is replaced (not added to), so only this dialog opens; re-applied whenever an RFQ form
	// loads, since this file can load before ERPNext's RFQ script (it is shared with other forms)
	const swap = () => {
		const h = frappe.ui.form.handlers && frappe.ui.form.handlers["Request for Quotation"];
		if (h) h.make_supplier_quotation = [make];
	};
	swap();
	frappe.ui.form.on("Request for Quotation", { setup: swap, onload: swap, refresh: swap });
})();

// Supplier Quotations (client, 2 Dec 2026; server: procurement/vendor_quotes.py): from the RFQ, either upload the vendor's
// filled Excel (Upload Vendor Quotation) or Create > Supplier Quotation and enter the vendor's rates by hand.
(function () {
	const full = () => frappe.session.user === "Administrator" || ["System Manager", "BD Implementation Team"].some((r) => frappe.user.has_role(r));
	frappe.ui.form.on("Request for Quotation", {
		refresh(frm) {
			if (frm.doc.docstatus !== 1) return;
			const tidy = () => {
				frm.remove_custom_button(__("Import Quotation (Excel)"), __("Tools")); // = Upload Vendor Quotation
				frm.remove_custom_button(__("Quotation Template (Excel)"), __("Tools")); // = Download Quotation Template
			};
			tidy();
			setTimeout(tidy, 300);
			const Q = __("Quotations");
			// the Supplier Quotation entry of ERPNext's Create menu is "Enter Rates Manually" in the Quotations menu
			frm.remove_custom_button(__("Supplier Quotation"), __("Create"));
			setTimeout(() => frm.remove_custom_button(__("Supplier Quotation"), __("Create")), 300);
			frm.add_custom_button(__("Download Quotation Template"), () => {
				// the Excel the vendor fills in (one per RFQ; send it by mail / WhatsApp)
				window.open(`/api/method/bigdaddy_hospitality.procurement.excel.download_quotation_template?rfq=${encodeURIComponent(frm.doc.name)}`);
			}, Q);
			frm.add_custom_button(__("Upload Vendor Quotation"), () => {
					new frappe.ui.FileUploader({
						allow_multiple: false,
						restrictions: { allowed_file_types: [".xlsx"] },
						on_success(file) {
							frappe.xcall("bigdaddy_hospitality.procurement.excel.import_quotation", { rfq: frm.doc.name, file_url: file.file_url })
								.then((sq) => {
									frappe.show_alert({ message: __("Vendor quotation {0} saved from the file", [sq]), indicator: "green" }, 6);
									frm.reload_doc();
								});
						},
					});
				}, Q);
			frm.add_custom_button(__("Enter Rates Manually"), () => frm.trigger("make_supplier_quotation"), Q);
			if (frappe.bd_rfq_compare) frm.add_custom_button(__("Compare Supplier Quotations"), () => frappe.bd_rfq_compare(frm.doc.name), Q);
			frm.page.set_inner_btn_group_as_primary(Q);
		},
	});
	// Supplier Quotation form (client, 2 Dec 2026): figures can be entered by hand or come from the vendor's file; the form
	// says which, and changes made by hand after the vendor's file are written to the timeline (vendor_quotes.py)
	frappe.ui.form.on("Supplier Quotation", {
		refresh(frm) {
			if (frm.doc.docstatus !== 0) return;
			if (frm.doc.bd_vendor_file) {
				frm.set_intro(__("Rates from the vendor's file. Any figure changed by hand is recorded in the timeline."), "blue");
			} else if (!frm.is_new()) {
				frm.set_intro(__("Enter the vendor's rates by hand, or upload the vendor's filled Excel on the RFQ (Upload Vendor Quotation)."), "blue");
			}
		},
	});
})();
