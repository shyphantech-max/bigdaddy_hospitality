// Big Daddy: Material Request shown and handled as two separate documents,
// Purchase Requisition (type Purchase) and Material Indent (Material Transfer / Material Issue).
// Inactive unless the procurement controls are enabled for the site.
(function () {
	const on = () => !!(frappe.boot.bd_procurement && frappe.boot.bd_procurement.enabled);
	const is_pr = (frm) => frm.doc.material_request_type === "Purchase";
	const label = (frm) => (is_pr(frm) ? __("Purchase Requisition") : __("Material Indent"));
	const roles = () => frappe.user_roles || [];
	const has = (r) => roles().includes(r);

	function tidy(frm) {
		frm.page.set_title(frm.is_new() ? __("New {0}", [label(frm)]) : `${label(frm)} ${frm.doc.name}`);
		// ERPNext shortcuts that would bypass assignment / comparison / commercial approval
		const drop = [
			[__("Bill of Materials"), __("Get Items From")],
			[__("Sales Order"), __("Get Items From")],
			[__("Product Bundle"), __("Get Items From")],
			[__("Purchase Order"), __("Create")],
			[__("Request for Quotation"), __("Create")],
			[__("Supplier Quotation"), __("Create")],
			[__("Pick List"), __("Create")],
			[__("Work Order"), __("Create")],
		];
		drop.forEach(([b, g]) => frm.remove_custom_button(b, g));
		frm.toggle_display("bd_purpose", is_pr(frm));
		// ERPNext's own form script relabels / reveals these at runtime: re-apply after it
		["naming_series", "bd_requisition_type", "buying_price_list", "price_list", "scan_barcode", "letter_head"].forEach((f) => {
			if (!frm.fields_dict[f]) return;
			frm.set_df_property(f, "hidden", 1);
			frm.toggle_display(f, false);
		});
		frm.set_df_property("set_warehouse", "label", __("Delivery Location (Store)"));
		// ERPNext's transaction controller shows the series on new documents after form scripts run
		setTimeout(() => frm.fields_dict.naming_series && frm.toggle_display("naming_series", false), 50);
		frm.toggle_display("set_from_warehouse", frm.doc.material_request_type === "Material Transfer");
		frm.set_df_property("set_from_warehouse", "hidden", frm.doc.material_request_type !== "Material Transfer");
		if (frm.fields_dict.items) {
			frm.fields_dict.items.grid.update_docfield_property("bd_supplier", "hidden", 1);
		}
	}

	function new_item_shortcut(frm) {
		if (!frappe.boot.bd_procurement.can_create_item || frm.doc.docstatus !== 0) return;
		frm.add_custom_button(__("New Item"), () => {
			frappe.new_doc("Item", {}, (doc) => {
				// quick entry closes back on the requisition: add the new item as a line
				if (doc && doc.name) {
					const row = frm.add_child("items", { item_code: doc.name });
					frm.refresh_field("items");
					frm.script_manager.trigger("item_code", row.doctype, row.name);
				}
			});
		});
	}

	function availability_button(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Stock Availability"), () => {
			frappe.xcall("bigdaddy_hospitality.procurement.requisition.get_availability", { name: frm.doc.name }).then((rows) => {
				const color = { full: "green", partial: "orange", none: "red", na: "gray" };
				const text = { full: __("Available"), partial: __("Partly available"), none: __("Not in store"), na: __("Non-stock") };
				const html = `<table class="table table-sm"><thead><tr><th>${__("Code")}</th><th class="text-right">${__("Need")}</th>
					<th class="text-right">${__("In Store")}</th><th>${__("Store")}</th><th></th></tr></thead><tbody>${rows
					.map((r) => `<tr><td>${frappe.utils.escape_html(r.item_code)}</td><td class="text-right">${r.qty}</td>
						<td class="text-right">${r.available}</td><td>${frappe.utils.escape_html(r.store || "")}</td>
						<td><span class="indicator-pill ${color[r.status]}">${text[r.status]}</span></td></tr>`)
					.join("")}</tbody></table>`;
				frappe.msgprint({ title: __("Stock Availability"), message: html, wide: true });
			});
		});
		if (is_pr(frm) && frm.doc.docstatus === 0 && ["Draft", "Returned for Correction", "", undefined].includes(frm.doc.workflow_state)) {
			frm.add_custom_button(__("Split by Stock"), () => {
				frappe.confirm(
					__("Move the quantities the store already holds to a new Material Indent, and keep only the shortfall on this requisition?"),
					() =>
						frappe.xcall("bigdaddy_hospitality.procurement.requisition.split_by_stock", { name: frm.doc.name }).then((r) => {
							frappe.show_alert({ message: __("Material Indent {0} created", [r.indent]), indicator: "green" });
							if (r.requisition) frm.reload_doc();
							else frappe.set_route("Form", "Material Request", r.indent);
						})
				);
			});
		}
	}

	function budget_button(frm) {
		const fin = ["BD Finance Approver", "Accounts Manager", "BD Operations Head", "BD Corporate Management", "BD Ownership",
			"BD Department Head", "System Manager"];
		if (frm.is_new() || !is_pr(frm) || !fin.some(has)) return;
		frm.add_custom_button(__("Budget Position"), () => {
			frappe.xcall("bigdaddy_hospitality.procurement.budget.get_budget_position", { name: frm.doc.name }).then((rows) => {
				const fmt = (v) => format_currency(v || 0, frappe.defaults.get_default("currency"));
				const html = rows
					.map((l) =>
						l.has_budget
							? `<tr class="${l.exceeds ? "text-danger" : ""}"><td>${frappe.utils.escape_html(l.cost_center)}<br><small>${frappe.utils.escape_html(l.account)}</small></td>
								<td class="text-right">${fmt(l.allocated)}</td><td class="text-right">${fmt(l.actual)}</td>
								<td class="text-right">${fmt(l.committed)}</td><td class="text-right">${fmt(l.available)}</td>
								<td class="text-right">${fmt(l.this_document)}</td><td class="text-right">${l.utilisation}%</td></tr>`
							: `<tr><td>${frappe.utils.escape_html(l.cost_center)}<br><small>${frappe.utils.escape_html(l.account)}</small></td>
								<td colspan="6" class="text-muted">${__("No budget set for this cost centre and account")}</td></tr>`
					)
					.join("");
				frappe.msgprint({
					title: __("Budget Position"),
					wide: true,
					message: `<table class="table table-sm"><thead><tr><th>${__("Cost Centre / Account")}</th><th class="text-right">${__("Allocated")}</th>
						<th class="text-right">${__("Actual")}</th><th class="text-right">${__("Committed")}</th><th class="text-right">${__("Available")}</th>
						<th class="text-right">${__("This Requisition")}</th><th class="text-right">${__("Utilisation")}</th></tr></thead><tbody>${html}</tbody></table>`,
				});
			});
		});
	}

	function assign_button(frm) {
		if (!is_pr(frm) || frm.doc.docstatus !== 1 || frm.doc.workflow_state !== "Approved") return;
		if (!(has("BD Purchase Head") || has("System Manager"))) return;
		if (frm.doc.bd_assignment_status === "Assigned") return;
		frm.add_custom_button(__("Assign to Purchaser"), () => open_assign_dialog(frm)).addClass("btn-primary");
	}

	function open_assign_dialog(frm) {
		frappe.xcall("bigdaddy_hospitality.procurement.assignment.get_assignable_lines", { material_request: frm.doc.name }).then((lines) => {
			lines = lines.filter((l) => l.unassigned_qty > 0);
			if (!lines.length) return frappe.msgprint(__("Every line is already assigned"));
			const d = new frappe.ui.Dialog({
				title: __("Assign {0}", [frm.doc.name]),
				size: "extra-large",
				fields: [
					{ fieldtype: "HTML", fieldname: "help", options: `<p class="text-muted">${__("Tick the lines to assign. Leave a line's purchaser empty to use the common purchaser below; a team without a purchaser lets its members claim the line.")}</p>` },
					{
						fieldtype: "Table",
						fieldname: "lines",
						label: __("Lines"),
						cannot_add_rows: 1,
						in_place_edit: 1,
						data: lines.map((l) => ({
							line: l.name,
							item: `${l.item_code}: ${l.item_name || ""}`,
							qty: l.unassigned_qty,
							uom: l.uom,
							purchase_team: l.suggested_team,
						})),
						fields: [
							{ fieldtype: "Data", fieldname: "line", label: "Line", hidden: 1 },
							{ fieldtype: "Data", fieldname: "item", label: __("Item"), read_only: 1, in_list_view: 1, columns: 3 },
							{ fieldtype: "Float", fieldname: "qty", label: __("Qty"), in_list_view: 1, columns: 1 },
							{ fieldtype: "Data", fieldname: "uom", label: __("UOM"), read_only: 1, in_list_view: 1, columns: 1 },
							{ fieldtype: "Link", fieldname: "assigned_to", label: __("Purchaser"), options: "User", in_list_view: 1, columns: 2,
								get_query: () => ({ query: "frappe.core.doctype.user.user.user_query", filters: { ignore_user_type: 1 } }) },
							{ fieldtype: "Link", fieldname: "purchase_team", label: __("Team"), options: "BD Purchase Team", in_list_view: 1, columns: 2 },
							{ fieldtype: "Date", fieldname: "target_date", label: __("Target"), in_list_view: 1, columns: 1 },
						],
					},
					{ fieldtype: "Section Break", label: __("Common to all ticked lines") },
					{ fieldtype: "Link", fieldname: "assigned_to", label: __("Purchaser"), options: "User" },
					{ fieldtype: "Link", fieldname: "purchase_team", label: __("Purchase Team"), options: "BD Purchase Team" },
					{ fieldtype: "Column Break" },
					{ fieldtype: "Date", fieldname: "target_date", label: __("Target Completion"), default: frappe.datetime.add_days(frappe.datetime.get_today(), 7) },
					{ fieldtype: "Select", fieldname: "priority", label: __("Priority"), options: "Regular\nUrgent", default: frm.doc.bd_priority || "Regular" },
					{ fieldtype: "Section Break" },
					{ fieldtype: "Small Text", fieldname: "instructions", label: __("Instructions") },
				],
				primary_action_label: __("Assign"),
				primary_action(v) {
					const ticked = d.fields_dict.lines.grid.get_selected_children();
					const chosen = (ticked.length ? ticked : v.lines || []).map((r) => ({
						name: r.line,
						qty: r.qty,
						assigned_to: r.assigned_to,
						purchase_team: r.purchase_team,
						target_date: r.target_date,
					}));
					frappe
						.xcall("bigdaddy_hospitality.procurement.assignment.assign", {
							material_request: frm.doc.name,
							lines: chosen,
							assigned_to: v.assigned_to,
							purchase_team: v.purchase_team,
							target_date: v.target_date,
							priority: v.priority,
							instructions: v.instructions,
						})
						.then((tasks) => {
							d.hide();
							frappe.show_alert({ message: __("{0} task(s) created", [tasks.length]), indicator: "green" });
							frm.reload_doc();
						});
				},
			});
			d.show();
		});
	}

	function validate_front(frm) {
		const t = frm.doc.transaction_date;
		(frm.doc.items || []).forEach((r) => {
			if (r.schedule_date && t && r.schedule_date < t) {
				frappe.throw(__("Row {0}: Required By cannot be before the requisition date", [r.idx]));
			}
		});
		if (frm.doc.bd_priority === "Urgent" && !(frm.doc.bd_urgency_justification || "").trim()) {
			frappe.throw(__("Urgent priority needs a justification"));
		}
	}

	frappe.ui.form.on("Material Request", {
		setup(frm) {
			if (!on()) return;
			frm.set_query("bd_location", () => ({ filters: { company: frm.doc.company, is_active: 1 } }));
			frm.set_query("set_warehouse", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
		},
		onload(frm) {
			if (!on() || !frm.is_new()) return;
			const c = frappe.boot.bd_procurement;
			// the company / location the user selected in the header wins over the global default
			if (c.company && frm.doc.company !== c.company) frm.set_value("company", c.company);
			// after the company handler (which clears the location) settles
			setTimeout(() => {
				if (c.location && !frm.doc.bd_location) frm.set_value("bd_location", c.location);
				if (c.department && !frm.doc.bd_department) frm.set_value("bd_department", c.department);
			}, 300);
			if (!frm.doc.bd_priority) frm.set_value("bd_priority", "Regular");
		},
		refresh(frm) {
			if (!on()) return;
			tidy(frm);
			new_item_shortcut(frm);
			availability_button(frm);
			budget_button(frm);
			assign_button(frm);
			bd_show_approval_progress(frm);
			if (frm.doc.bd_assignment_status && frm.doc.docstatus === 1) {
				const c = { Unassigned: "red", "Partially Assigned": "orange", Assigned: "green" }[frm.doc.bd_assignment_status];
				frm.dashboard.add_indicator(__("Assignment: {0}", [__(frm.doc.bd_assignment_status)]), c);
			}
		},
		material_request_type(frm) {
			if (on()) setTimeout(() => tidy(frm), 0);  // after ERPNext's handler for the same field
		},
		company(frm) {
			if (!on() || !frm.doc.bd_location) return;
			frappe.db.get_value("BD Location", frm.doc.bd_location, "company").then((r) => {
				if ((r.message || {}).company !== frm.doc.company) frm.set_value("bd_location", null);
			});
		},
		validate(frm) {
			if (on()) validate_front(frm);
		},
		before_workflow_action(frm) {
			return bd_workflow_remarks(frm);
		},
	});

	frappe.ui.form.on("Material Request Item", {
		schedule_date(frm, cdt, cdn) {
			const r = locals[cdt][cdn];
			if (on() && r.schedule_date && frm.doc.transaction_date && r.schedule_date < frm.doc.transaction_date) {
				frappe.model.set_value(cdt, cdn, "schedule_date", frm.doc.schedule_date || frm.doc.transaction_date);
				frappe.show_alert({ message: __("Required By cannot be before the requisition date"), indicator: "orange" });
			}
		},
	});
})();

// Company-wise numbering: the series is chosen on the server, so keep the Series field hidden. ERPNext's
// transaction controller re-shows it on new documents, so re-hide it whenever the site setting hides it.
["Material Request"].forEach((dt) =>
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

// Requesting Department: only the departments of the requisition's company (each company has its own list).
frappe.ui.form.on("Material Request", {
	setup(frm) {
		if (!frm.fields_dict.bd_department) return;
		frm.set_query("bd_department", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
		if (frm.fields_dict.bd_sub_department) {
			frm.set_query("bd_sub_department", () => ({ filters: { department: frm.doc.bd_department || "", is_active: 1 } }));
		}
	},
	company(frm) {
		if (!frm.doc.bd_department || !frm.doc.company) return;
		frappe.db.get_value("Department", frm.doc.bd_department, "company").then((r) => {
			if (r.message && r.message.company && r.message.company !== frm.doc.company) frm.set_value("bd_department", "");
		});
	},
});

// ---- Requisition enhancements (client feedback 27 Nov 2026; on when frappe.boot.bd_features.enabled) --------
// Regular PR: Required By >= requisition date + N days (default 7); Urgent: reason + evidence (image or notes).
// Purchase history panel per item; one Specifications row per line (linked by bd_spec_key).
(function () {
	const F = () => (frappe.boot.bd_features && frappe.boot.bd_features.enabled ? frappe.boot.bd_features : null);
	const is_pr = (frm) => ["Purchase", "Manufacture"].includes(frm.doc.material_request_type);
	const REQ_OPTIONS = [{ value: "Purchase", label: __("Purchase Requisition") }, { value: "Manufacture", label: __("Work Order Requisition") }];
	const INDENT_OPTIONS = [{ value: "Material Transfer", label: __("Material Indent (transfer from store)") }, { value: "Material Issue", label: __("Material Indent (issue / consumption)") }];
	function purpose_options(frm) {
		const indent = ["Material Transfer", "Material Issue"].includes(frm.doc.material_request_type);
		frm.set_df_property("material_request_type", "options", indent ? INDENT_OPTIONS : REQ_OPTIONS);
	}
	const urgent = (frm) => frm.doc.bd_priority === "Urgent";

	// form title and breadcrumb by purpose (the doctype is Material Request for all three)
	function doc_label(frm) {
		const t = frm.doc.material_request_type;
		return t === "Purchase" ? __("Purchase Requisition") : t === "Manufacture" ? __("Work Order Requisition")
			: ["Material Transfer", "Material Issue"].includes(t) ? __("Material Indent") : __("Material Request");
	}
	function retitle(frm) {
		const label = doc_label(frm);
		const apply = () => {
			frm.page.set_title(frm.is_new() ? __("New {0}", [label]) : frm.doc.name);
			$(frm.page.wrapper).closest(".page-container, body").find(".es-breadcrumbs__label").each((_i, el) => {
				if (el.children.length === 0 && ["Material Request", __("Material Request"), __("Purchase Requisition"),
					__("Work Order Requisition"), __("Material Indent")].includes(el.textContent.trim())) el.textContent = label;
			});
			if (frm.is_new()) document.title = __("New {0}", [label]);
		};
		apply();
		setTimeout(apply, 60);
		setTimeout(apply, 400);
	}

	// Company: a visible dropdown (arrow) listing the companies this user may use; typing still searches
	function company_dropdown(frm) {
		const f = frm.fields_dict.company;
		if (!f || !f.$input || frm.doc.docstatus !== 0 || f.df.read_only) return;
		const box = f.$input.parent();
		if (box.find(".bd-co-dd").length) return;
		box.css("position", "relative");
		const btn = $(`<button type="button" class="bd-co-dd" title="${frappe.utils.escape_html(__("Choose company"))}" aria-label="${frappe.utils.escape_html(__("Choose company"))}">
			<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg></button>
			<style>.bd-co-dd{position:absolute;right:44px;top:50%;transform:translateY(-50%);border:0;background:transparent;color:var(--text-muted);padding:4px 6px;border-radius:6px;z-index:2}
			.bd-co-dd:hover{background:var(--fg-hover-color,rgba(0,0,0,.06));color:var(--text-color)}
			.bd-co-menu{position:absolute;left:0;right:0;top:calc(100% + 4px);z-index:20;background:var(--popover-bg,var(--card-bg));border:1px solid var(--border-color);border-radius:8px;box-shadow:var(--shadow-md,0 6px 18px rgba(0,0,0,.12));padding:4px;max-height:280px;overflow:auto}
			.bd-co-menu button{display:flex;width:100%;align-items:center;gap:8px;text-align:left;border:0;background:transparent;padding:8px 10px;border-radius:6px;font-size:13px;color:var(--text-color)}
			.bd-co-menu button:hover,.bd-co-menu button:focus{background:var(--fg-hover-color,rgba(0,0,0,.06));outline:none}
			.bd-co-menu .tick{width:14px;color:var(--primary)}</style>`);
		f.$input.css("padding-right", "76px"); // room for the dropdown arrow and Frappe's open-record arrow (on hover)
		box.append(btn);
		const close = () => box.find(".bd-co-menu").remove();
		btn.on("click", (e) => {
			e.preventDefault();
			if (box.find(".bd-co-menu").length) return close();
			frappe.db.get_list("Company", { fields: ["name"], limit: 50, order_by: "name asc" }).then((rows) => {
				close();
				const menu = $(`<div class="bd-co-menu" role="listbox">${rows.map((r) => `<button type="button" role="option" data-v="${frappe.utils.escape_html(r.name)}">
					<span class="tick">${r.name === frm.doc.company ? "✓" : ""}</span>${frappe.utils.escape_html(r.name)}</button>`).join("")}</div>`);
				menu.on("click", "button", (ev) => {
					const v = ev.currentTarget.dataset.v;
					close();
					if (v !== frm.doc.company) frm.set_value("company", v);
				});
				box.append(menu);
				menu.find("button").first().trigger("focus");
				setTimeout(() => $(document).one("click", (ev) => { if (!$(ev.target).closest(".bd-co-menu, .bd-co-dd").length) close(); }), 0);
			});
		});
	}
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	// N working days after the requisition date; Sundays are not counted. N comes from the Purchase Category
	// (Routine 7, Bulk 15, Capex 30, Project 45 by default; BD Procurement Settings).
	const days = (frm) => {
		const c = F() && F().category_days;
		return (c && c[frm.doc.bd_purchase_category || "Routine Purchase"]) || F().min_days || 7;
	};
	const cat_label = (frm) => (frm.doc.bd_purchase_category ? __(frm.doc.bd_purchase_category) : __("Regular requisition"));
	const earliest = (frm) => {
		let d = frappe.datetime.str_to_obj(frm.doc.transaction_date || frappe.datetime.get_today());
		let left = days(frm);
		while (left > 0) {
			d = frappe.datetime.add_days(d, 1);
			d = typeof d === "string" ? frappe.datetime.str_to_obj(d) : d;
			if (d.getDay() !== 0) left -= 1;
		}
		return frappe.datetime.obj_to_str(d);
	};

	function set_min_dates(frm) {
		if (!F() || !is_pr(frm)) return;
		const min = urgent(frm) ? frm.doc.transaction_date : earliest(frm);
		const dp = frm.fields_dict.schedule_date && frm.fields_dict.schedule_date.datepicker;
		if (dp && min) dp.update({ minDate: frappe.datetime.str_to_obj(min) });
		const desc = urgent(frm)
			? __("Urgent: earlier dates allowed; the approvers see the reason and evidence.")
			: __("{0}: on or after {1} ({2} working days from the requisition date; Sundays are not counted).", [cat_label(frm), frappe.datetime.str_to_user(min), days(frm)]);
		frm.set_df_property("schedule_date", "description", desc);
	}

	function apply_earliest(frm) {
		if (!F() || !is_pr(frm) || frm.doc.docstatus !== 0 || urgent(frm)) return;
		const min = earliest(frm);
		if (!frm.doc.schedule_date || frm.doc.schedule_date < min) frm.set_value("schedule_date", min);
		(frm.doc.items || []).forEach((r) => {
			if (!r.schedule_date || r.schedule_date < min) frappe.model.set_value(r.doctype, r.name, "schedule_date", frm.doc.schedule_date > min ? frm.doc.schedule_date : min);
		});
	}

	function ask_urgency(frm) {
		const d = new frappe.ui.Dialog({
			title: __("Urgent requisition"),
			fields: [
				{ fieldtype: "HTML", options: `<p class="text-muted">${esc(__("Urgent requisitions may ask for earlier dates. Give the reason, and an image or notes as evidence."))}</p>` },
				{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason for Urgency"), reqd: 1, default: frm.doc.bd_urgency_justification },
				{ fieldname: "image", fieldtype: "Attach Image", label: __("Evidence (image)"), default: frm.doc.bd_urgency_evidence },
				{ fieldname: "notes", fieldtype: "Small Text", label: __("Evidence Notes"), default: frm.doc.bd_urgency_notes },
			],
			primary_action_label: __("Mark Urgent"),
			primary_action(v) {
				if (!v.image && !(v.notes || "").trim()) {
					frappe.msgprint(__("Add evidence: upload an image or write evidence notes."));
					return;
				}
				d.__done = true;
				frm.set_value({ bd_urgency_justification: v.reason, bd_urgency_evidence: v.image || "", bd_urgency_notes: v.notes || "" });
				d.hide();
				set_min_dates(frm);
			},
		});
		d.onhide = () => {
			if (!d.__done && !(frm.doc.bd_urgency_justification && (frm.doc.bd_urgency_evidence || frm.doc.bd_urgency_notes))) {
				frm.set_value("bd_priority", "Regular");
			}
		};
		d.show();
	}

	// ---- purchase history panel
	function render_history(frm) {
		const fd = frm.fields_dict.bd_purchase_history_html;
		if (!F() || !fd || !is_pr(frm)) return;
		const codes = [...new Set((frm.doc.items || []).map((r) => r.item_code).filter(Boolean))];
		if (!codes.length) return fd.$wrapper.html("");
		const key = frm.doc.company + "|" + codes.join(",");
		if (frm.__bd_hist_key === key && frm.__bd_hist) return draw_history(frm, codes);
		frm.__bd_hist_key = key;
		frappe.xcall("bigdaddy_hospitality.procurement.enhancements.get_purchase_history", { company: frm.doc.company, items: codes }).then((r) => {
			frm.__bd_hist = r;
			draw_history(frm, codes);
		});
	}

	function draw_history(frm, codes) {
		const r = frm.__bd_hist, h = r.history || {};
		const names = Object.fromEntries((frm.doc.items || []).map((i) => [i.item_code, i.item_name]));
		const rows = codes.map((c) => {
			const x = h[c];
			if (!x) return `<tr><td>${esc(c)}<div class="small text-muted">${esc(names[c] || "")}</div></td><td colspan="${r.show_rate ? 3 : 2}" class="text-muted">${esc(r.no_history)}</td></tr>`;
			return `<tr><td>${esc(c)}<div class="small text-muted">${esc(names[c] || "")}</div></td>
				${r.show_rate ? `<td class="text-right">${format_currency(x.rate, frappe.defaults.get_default("currency"))}</td>` : ""}
				<td>${esc(x.location || "")}</td><td>${esc(frappe.datetime.str_to_user(x.date))}</td></tr>`;
		}).join("");
		frm.fields_dict.bd_purchase_history_html.$wrapper.html(`<div class="bd-hist">
			<div class="bd-hist-h">${esc(__("Purchase History"))} <span class="text-muted small">${esc(__("latest submitted purchase of this company"))}</span></div>
			<table class="table table-sm table-bordered"><thead><tr><th>${esc(__("Item"))}</th>${r.show_rate ? `<th class="text-right">${esc(__("Last Purchase Price"))}</th>` : ""}
			<th>${esc(__("Last Purchase Location"))}</th><th>${esc(__("Last Purchase Date"))}</th></tr></thead><tbody>${rows}</tbody></table></div>
			<style>.bd-hist{margin-top:8px}.bd-hist-h{font-weight:600;margin-bottom:6px}.bd-hist table{font-size:12px;margin:0}</style>`);
	}

	// ---- specifications: one row per line
	function sync_specs(frm) {
		if (!F() || !is_pr(frm) || frm.doc.docstatus !== 0 || !frm.fields_dict.bd_specifications) return;
		const specs = frm.doc.bd_specifications || [];
		const by_key = {};
		specs.forEach((s) => { if (s.spec_key && !by_key[s.spec_key]) by_key[s.spec_key] = s; });
		const seen = new Set();
		let changed = false;
		const keep = new Set();
		(frm.doc.items || []).forEach((row) => {
			if (!row.bd_spec_key || seen.has(row.bd_spec_key)) {
				row.bd_spec_key = frappe.utils.get_random(12);
				changed = true;
			}
			seen.add(row.bd_spec_key);
			let s = by_key[row.bd_spec_key];
			if (!s) {
				s = frappe.model.add_child(frm.doc, "BD Requisition Specification", "bd_specifications");
				s.spec_key = row.bd_spec_key;
				by_key[row.bd_spec_key] = s;
				changed = true;
			}
			if (s.item_code !== row.item_code || s.item_name !== row.item_name) {
				s.item_code = row.item_code;
				s.item_name = row.item_name;
				changed = true;
			}
			keep.add(s.name);
		});
		(frm.doc.bd_specifications || []).slice().forEach((s) => {
			if (!keep.has(s.name)) {
				frappe.model.clear_doc(s.doctype, s.name);
				changed = true;
			}
		});
		const order = Object.fromEntries((frm.doc.items || []).map((r, i) => [r.bd_spec_key, i]));
		(frm.doc.bd_specifications || []).sort((a, b) => (order[a.spec_key] ?? 999) - (order[b.spec_key] ?? 999)).forEach((s, i) => (s.idx = i + 1));
		if (changed) {
			frm.dirty();
			frm.refresh_field("bd_specifications");
			lock_spec_grid(frm);
		}
	}

	// rows come from the item lines: no Add row / Add multiple / delete here, and an empty state that says so
	function lock_spec_grid(frm) {
		const f = frm.fields_dict.bd_specifications;
		const g = f && f.grid;
		if (!g) return;
		g.df.cannot_add_rows = 1;
		g.df.cannot_delete_rows = 1;
		g.cannot_add_rows = true;
		const tidy = () => {
			g.wrapper.find(".grid-add-row, .grid-add-multiple-rows, .grid-upload, .grid-download, .grid-remove-rows, .grid-remove-all-rows").addClass("hidden");
			g.wrapper.find(".grid-empty").html(`<span class="text-muted">${frappe.utils.escape_html(__("Add the items on the Details tab: a specification row appears here for each item line."))}</span>`);
		};
		tidy();
		setTimeout(tidy, 50);
	}

	frappe.ui.form.on("Material Request", {
		onload(frm) {
			if (F() && frm.is_new() && is_pr(frm)) apply_earliest(frm);
		},
		refresh(frm) {
			if (!F()) return;
			purpose_options(frm);
			company_dropdown(frm);
			retitle(frm);
			// no "configure columns" gear on the requisition tables (the header cell stays, so columns keep aligned)
			$(frm.wrapper).addClass("bd-no-colcfg");
			if (!document.getElementById("bd-no-colcfg-style")) {
				$(`<style id="bd-no-colcfg-style">.bd-no-colcfg .grid-heading-row .grid-static-col.pointer{pointer-events:none;cursor:default}
					.bd-no-colcfg .grid-heading-row .grid-static-col.pointer a{visibility:hidden}</style>`).appendTo(document.head);
			}
			// "Get Items From" hidden for now (client, 27 Nov); ERPNext adds it on every refresh
			const no_get_items = () => frm.page.inner_toolbar && frm.page.inner_toolbar
				.find(`.inner-group-button[data-label="${encodeURIComponent(__("Get Items From"))}"]`).remove();
			[0, 100, 500].forEach((t) => setTimeout(no_get_items, t));
			frm.toggle_display(["bd_specifications_tab", "bd_specifications", "bd_purchase_history_html"], is_pr(frm));
			lock_spec_grid(frm);
			if (!F().see_values) frm.toggle_display("buying_price_list", false); // commercial: purchase / finance only
			if (is_pr(frm)) {  // ERPNext relabels the store field on every refresh
				const label = () => {
					frm.set_df_property("set_warehouse", "label", __("Delivery Location (Store)"));
					const g = frm.fields_dict.items && frm.fields_dict.items.grid;
					if (g && g.get_docfield("warehouse") && g.get_docfield("warehouse").label !== __("Location")) {
						g.update_docfield_property("warehouse", "label", __("Location"));
						frm.refresh_field("items");
					}
				};
				label();
				setTimeout(label, 50);
			}
			set_min_dates(frm);
			render_history(frm);
			if (frm.doc.docstatus === 0 && is_pr(frm) && (frm.doc.items || []).some((r) => r.item_code) &&
				(frm.doc.bd_specifications || []).length !== (frm.doc.items || []).length) sync_specs(frm);
			if (urgent(frm) && is_pr(frm)) {
				frm.dashboard.add_indicator(__("Urgent"), "red");
			}
		},
		material_request_type(frm) {
			apply_earliest(frm);
			set_min_dates(frm);
			frm.refresh();
		},
		transaction_date(frm) {
			apply_earliest(frm);
			set_min_dates(frm);
		},
		company(frm) {
			frm.__bd_hist_key = null;
			render_history(frm);
		},
		bd_priority(frm) {
			if (!F()) return;
			if (urgent(frm)) ask_urgency(frm);
			else apply_earliest(frm);
			set_min_dates(frm);
		},
		bd_purchase_category(frm) {
			if (!F()) return;
			apply_earliest(frm);
			set_min_dates(frm);
		},
		bd_department(frm) {
			// the sub-department must sit under the requesting department
			if (!frm.doc.bd_sub_department) return;
			frappe.db.get_value("BD Sub Department", frm.doc.bd_sub_department, "department").then((r) => {
				if ((r.message || {}).department !== frm.doc.bd_department) frm.set_value("bd_sub_department", "");
			});
		},
		schedule_date(frm) {
			if (!F() || !is_pr(frm) || urgent(frm) || !frm.doc.schedule_date) return;
			if (frm.doc.schedule_date < earliest(frm)) {
				frappe.show_alert({ message: __("{0}: Required By is at least {1} working days after the requisition date (Sundays not counted)", [cat_label(frm), days(frm)]), indicator: "orange" });
				frm.set_value("schedule_date", earliest(frm));
			}
		},
		items_remove(frm) {
			sync_specs(frm);
			render_history(frm);
		},
	});

	frappe.ui.form.on("Material Request Item", {
		items_add(frm, cdt, cdn) {
			if (!F() || !is_pr(frm)) return;
			const row = locals[cdt][cdn];
			if (!urgent(frm) && (!row.schedule_date || row.schedule_date < earliest(frm))) {
				row.schedule_date = frm.doc.schedule_date && frm.doc.schedule_date >= earliest(frm) ? frm.doc.schedule_date : earliest(frm);
			}
			sync_specs(frm);
		},
		item_code(frm) {
			if (!F() || !is_pr(frm)) return;
			setTimeout(() => {
				sync_specs(frm);
				render_history(frm);
			}, 300);
		},
		schedule_date(frm, cdt, cdn) {
			if (!F() || !is_pr(frm) || urgent(frm)) return;
			const row = locals[cdt][cdn];
			if (row.schedule_date && row.schedule_date < earliest(frm)) {
				frappe.show_alert({ message: __("Row {0}: Required By is at least {1} working days after the requisition date (Sundays not counted)", [row.idx, days(frm)]), indicator: "orange" });
				frappe.model.set_value(cdt, cdn, "schedule_date", earliest(frm));
			}
		},
	});
})();

// ---- Item search on the requisition line: "Create item ..." at the top of the open dropdown -----------------
// Purchase / stores users who cannot open the Item master get a quick-create (name, group, UOM); the new item is
// flagged for the item master team. Frappe's own "Create a new Item" (for item managers) is moved to the top too.
(function () {
	const C = frappe.ui.form.ControlLink;
	if (!C || C.__bd_quick_item) return;
	C.__bd_quick_item = true;
	const F = () => (frappe.boot.bd_features && frappe.boot.bd_features.enabled ? frappe.boot.bd_features : null);
	const TOP = ["bd_quick_item__link_option", "create_new__link_option"];
	const prev = C.link_options;

	function is_mr_item(control) {
		return control && control.df && control.df.fieldname === "item_code" && control.df.parent === "Material Request Item";
	}

	function to_top(control) {
		const aw = control.awesomplete;
		const list = aw && aw._list;
		if (!Array.isArray(list)) return;
		const top = list.filter((o) => TOP.includes(o.value));
		if (!top.length || TOP.includes(list[0].value)) return;
		const rest = list.filter((o) => !TOP.includes(o.value));
		list.splice(0, list.length, ...top, ...rest); // in place: the control's cache shares this array
		aw.evaluate();
	}

	function quick_item(control, term) {
		const row = control.doc;
		const d = new frappe.ui.Dialog({
			title: __("New Item"),
			fields: [
				{ fieldname: "item_name", fieldtype: "Data", label: __("Item Name"), reqd: 1, default: term },
				{ fieldname: "item_group", fieldtype: "Link", options: "Item Group", label: __("Item Group"), reqd: 1,
					get_query: () => ({ filters: { is_group: 0 } }), default: F().item_group || "" },
				{ fieldname: "cb", fieldtype: "Column Break" },
				{ fieldname: "stock_uom", fieldtype: "Link", options: "UOM", label: __("Unit (UOM)"), reqd: 1, default: "Nos" },
				{ fieldname: "is_stock_item", fieldtype: "Check", label: __("Kept in stock"), default: 1 },
				{ fieldname: "sb", fieldtype: "Section Break" },
				{ fieldname: "description", fieldtype: "Small Text", label: __("Description / specification") },
			],
			primary_action_label: __("Create and use"),
			primary_action(v) {
				frappe.xcall("bigdaddy_hospitality.procurement.enhancements.quick_create_item", v).then((r) => {
					d.hide();
					if (row && row.doctype) {
						frappe.model.set_value(row.doctype, row.name, "item_code", r.item_code);
					} else {
						control.set_value(r.item_code);
					}
					frappe.show_alert({ message: __("Item {0} created; the item master team will review it", [r.item_code]), indicator: "green" });
				});
			},
		});
		d.show();
	}

	C.link_options = function (control) {
		let out = (prev && prev(control)) || [];
		const f = F();
		if (f && is_mr_item(control)) {
			const term = (control.$input && control.$input.val() || "").trim();
			if (f.quick_item && term.length >= 2 && !frappe.model.can_create("Item")) {
				out = out.concat([{
					html: `<span class="link-option">${frappe.utils.icon("plus", "sm", "", "margin-right: 5px;")} ${frappe.utils.escape_html(__("Create item \"{0}\"", [term]))}</span>`,
					label: __("Create item \"{0}\"", [term]),
					value: "bd_quick_item__link_option",
					action() { quick_item(control, term); },
				}]);
			}
			setTimeout(() => to_top(control), 0);
		}
		return out;
	};
})();

// ---- Status tab: task tracking (requisition-wise and item-wise) and progress, in place of Connections ----------
(function () {
	const F = () => (frappe.boot.bd_features && frappe.boot.bd_features.enabled ? frappe.boot.bd_features : null);
	const STYLE = `
.bd-st-hide-links .form-links{display:none!important}
.bd-st-no-tab .form-tabs li:has(> [data-fieldname=connections_tab]){display:none!important}
.bd-st{display:flex;flex-direction:column;gap:16px;padding:4px 0 12px}
.bd-st-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.bd-st-head h4{margin:0;font-size:var(--text-lg);font-weight:600}.bd-st-head .text-muted{font-size:var(--text-sm)}
.bd-st-btns{display:flex;gap:6px;flex-wrap:wrap}
.bd-st-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.bd-st-card{border:1px solid var(--border-color);border-radius:10px;padding:12px 14px;background:var(--card-bg);cursor:pointer}
.bd-st-card.on{border-color:var(--primary);box-shadow:0 0 0 1px var(--primary)}
.bd-st-card .n{font-size:24px;font-weight:600;line-height:1.2}.bd-st-card .l{color:var(--text-muted);font-size:var(--text-sm)}
.bd-st-card.red .n{color:var(--red-600,#e03636)}.bd-st-card.orange .n{color:var(--orange-600,#d9730d)}.bd-st-card.green .n{color:var(--green-600,#16794c)}
.bd-st-bar{height:8px;border-radius:6px;background:var(--gray-200,var(--control-bg));overflow:hidden;display:flex}
.bd-st-bar i{display:block;height:100%}
.bd-st-box{border:1px solid var(--border-color);border-radius:10px;background:var(--card-bg);overflow:hidden}
.bd-st-box>.t{padding:10px 14px;font-weight:600;border-bottom:1px solid var(--border-color);display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.bd-st-box>.t .text-muted{font-weight:400;font-size:var(--text-sm)}
.bd-st-box table{width:100%;margin:0;font-size:var(--text-sm)}
.bd-st-box th{color:var(--text-muted);font-weight:500;background:var(--subtle-fg,var(--control-bg));white-space:nowrap}
.bd-st-box td,.bd-st-box th{padding:8px 12px;border-top:1px solid var(--border-color);vertical-align:middle}
.bd-st-box tr:first-child th{border-top:0}
.bd-st-scroll{overflow-x:auto}
.bd-st-flow{display:flex;gap:0;overflow-x:auto;padding:14px}
.bd-st-step{flex:1;min-width:120px;text-align:center;position:relative}
.bd-st-step:not(:last-child):after{content:"";position:absolute;top:14px;left:calc(50% + 16px);right:calc(-50% + 16px);height:2px;background:var(--border-color)}
.bd-st-step.done:not(:last-child):after{background:var(--green-500,#28a745)}
.bd-st-dot{width:28px;height:28px;border-radius:50%;margin:0 auto 6px;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600;
 background:var(--control-bg);color:var(--text-muted);border:2px solid var(--border-color)}
.bd-st-step.done .bd-st-dot{background:var(--green-500,#28a745);border-color:var(--green-500,#28a745);color:#fff}
.bd-st-step.now .bd-st-dot{border-color:var(--primary);color:var(--primary)}
.bd-st-step .l{font-size:var(--text-sm);font-weight:500}.bd-st-step .d{font-size:11px;color:var(--text-muted)}
.bd-st-step .d a{color:var(--text-color)}
.bd-st-who{display:flex;flex-wrap:wrap;gap:4px}
.bd-st-chip{display:inline-flex;align-items:center;gap:4px;border-radius:999px;padding:1px 8px 1px 2px;border:1px solid var(--border-color);font-size:12px;cursor:pointer;white-space:nowrap}
.bd-st-chip i{width:8px;height:8px;border-radius:50%;display:inline-block}
.bd-st-q{min-width:110px}.bd-st-q .bd-st-bar{height:6px;margin-top:3px}
.bd-st-grid{display:grid;grid-template-columns:minmax(0,2fr) minmax(260px,1fr);gap:16px;align-items:start}
.bd-st-item{min-width:260px}
.bd-st-prow{padding:10px 14px;border-top:1px solid var(--border-color);display:flex;flex-direction:column;gap:6px}.bd-st-prow:first-child{border-top:0}
.bd-st-cnts{display:flex;flex-wrap:wrap;gap:6px}
.bd-st-cnt{font-size:12px;border:1px solid var(--border-color);border-radius:999px;padding:1px 8px;color:var(--text-muted);white-space:nowrap}.bd-st-pl{display:inline-flex;align-items:center;gap:6px}
@media (max-width:991px){.bd-st-grid{grid-template-columns:1fr}}
.bd-st-filter{display:flex;gap:4px;flex-wrap:wrap}.bd-st-filter .btn.on{background:var(--primary);color:#fff;border-color:var(--primary)}
.bd-st-tasks{padding:12px 14px}
.bd-st-empty{padding:18px 14px;color:var(--text-muted);text-align:center}
.bd-st-link{cursor:pointer;color:var(--text-color)}.bd-st-link:hover{text-decoration:underline}`;
	const DOT = { Done: "var(--green-500,#28a745)", Pending: "var(--orange-500,#f39c12)", Overdue: "var(--red-500,#e24c4c)" };

	function assign(frm, rows) {
		const dlg = new frappe.ui.form.AssignToDialog({
			method: "frappe.desk.form.assign_to.add", doctype: frm.doctype, docname: frm.docname, frm, bd_rows: rows || [],
			callback: (r) => frm.assign_to && frm.assign_to.render(r.message),
		});
		dlg.dialog.show();
	}

	function render(frm, r, filter) {
		const T = window.bd_tasks, esc = T.esc, date = T.date;
		const s = r.summary, total = s.total || 0, pct = (n) => (total ? Math.round((100 * n) / total) : 0);
		const head = `<div class="bd-st-head"><div><h4>${esc(__("Task & progress status"))}</h4>
			<div class="text-muted">${esc(__("Who is doing what on {0}, line by line, and how far the purchase has moved.", [frm.docname]))}</div></div>
			<div class="bd-st-btns">${r.can_assign ? `<button class="btn btn-primary btn-sm" data-st="assign">${esc(__("Assign requisition"))}</button>
			<button class="btn btn-default btn-sm" data-st="assign-items">${esc(__("Assign items"))}</button>` : ""}
			<button class="btn btn-default btn-sm" data-st="refresh">${frappe.utils.icon("refresh", "sm")}</button></div></div>`;
		const card = (k, label, n, color) => `<div class="bd-st-card ${color} ${filter === k ? "on" : ""}" data-filter="${k}"><div class="n">${n}</div><div class="l">${esc(label)}</div></div>`;
		const cards = `<div class="bd-st-cards">${card("all", __("Total tasks"), total, "")}${card("Pending", __("Pending"), s.Pending, "orange")}
			${card("Overdue", __("Overdue"), s.Overdue, "red")}${card("Done", __("Completed"), s.Done, "green")}
			<div class="bd-st-card" style="cursor:default"><div class="n">${pct(s.Done)}%</div><div class="l">${esc(__("Tasks completed"))}</div>
			<div class="bd-st-bar" style="margin-top:6px"><i style="width:${pct(s.Done)}%;background:${DOT.Done}"></i><i style="width:${pct(s.Overdue)}%;background:${DOT.Overdue}"></i><i style="width:${pct(s.Pending)}%;background:${DOT.Pending}"></i></div></div></div>`;

		// purchase progress: requisition -> RFQ -> quotations -> comparison -> PO -> goods received
		const approved = frm.doc.docstatus === 1;
		const steps = [{ label: __("Requisition"), docs: [], done: approved, note: frm.doc.workflow_state || __(frm.doc.status) }]
			.concat((r.linked || []).map((l) => ({ label: l.label, doctype: l.doctype, docs: l.docs, done: l.docs.some((d) => d.docstatus === 1) })));
		const last_done = steps.map((x) => x.done).lastIndexOf(true);
		const flow = `<div class="bd-st-box"><div class="t">${esc(__("Purchase progress"))}<span class="text-muted">${esc(__("Ordered {0}% · Received {1}%", [Math.round(r.per_ordered), Math.round(r.per_received)]))}</span></div>
			<div class="bd-st-flow">${steps.map((x, n) => `<div class="bd-st-step ${x.done ? "done" : n === last_done + 1 ? "now" : ""}">
				<div class="bd-st-dot">${x.done ? "✓" : n + 1}</div><div class="l">${esc(x.label)}</div>
				<div class="d">${x.docs.length ? x.docs.slice(0, 3).map((d) => `<a href="${frappe.utils.get_form_link(x.doctype, d.name)}">${esc(d.name.split("/").slice(-1)[0])}</a>`).join(", ")
					+ (x.docs.length > 3 ? ` +${x.docs.length - 3}` : "") : esc(x.note || (n === last_done + 1 ? __("Next") : "–"))}</div></div>`).join("")}</div></div>`;

		const chip = (a) => `<span class="bd-st-chip" data-user-name="${esc(a.name)}" title="${esc(__(a.state))}${a.date ? " · " + esc(date(a.date)) : ""}"><i style="background:${DOT[a.state] || "#999"}"></i>${esc(a.name)}</span>`;
		const items = `<div class="bd-st-box"><div class="t">${esc(__("Item-wise status"))}<span class="text-muted">${esc(__("{0} lines", [r.items.length]))}</span></div>
			<div class="bd-st-scroll"><table><tr><th>#</th><th>${esc(__("Item"))}</th><th>${esc(__("Qty"))}</th><th>${esc(__("Assigned to"))}</th>
			<th>${esc(__("Ordered / received"))}</th><th>${esc(__("Task"))}</th><th></th></tr>
			${r.items.map((i) => {
				const o = i.stock_qty ? Math.min(100, Math.round((100 * i.ordered) / i.stock_qty)) : 0, rc = i.stock_qty ? Math.min(100, Math.round((100 * i.received) / i.stock_qty)) : 0;
				const who = i.assignees.length ? `<div class="bd-st-who">${i.assignees.map(chip).join("")}</div>`
					: `<span class="text-muted">${esc(i.covered_by_whole ? __("Under requisition task") : __("Not assigned"))}</span>`;
				return `<tr><td>${i.idx}</td><td class="bd-st-item"><b>${esc(i.item_name || i.item_code)}</b><div class="text-muted small">${esc(i.item_code)}${i.schedule_date ? " · " + esc(__("by {0}", [date(i.schedule_date)])) : ""}</div></td>
				<td style="white-space:nowrap">${esc(i.qty)} ${esc(i.uom || "")}</td><td>${who}</td>
				<td class="bd-st-q"><span class="small">${esc(i.ordered)} / ${esc(i.received)}</span><div class="bd-st-bar"><i style="width:${rc}%;background:${DOT.Done}"></i><i style="width:${Math.max(0, o - rc)}%;background:var(--blue-400,#5e9bf0)"></i></div></td>
				<td>${i.state === "Unassigned" ? `<span class="indicator-pill gray">${esc(i.covered_by_whole ? __("Requisition") : __("Unassigned"))}</span>` : T.pill(i.state)}</td>
				<td>${r.can_assign && !i.assignees.length ? `<button class="btn btn-xs btn-default" data-st="assign-row" data-row="${esc(i.row)}">${esc(__("Assign"))}</button>` : ""}</td></tr>`;
			}).join("")}</table></div></div>`;

		// one row per person; the counts wrap instead of being cut off on narrow screens
		const cnt = (n, label, color) => `<span class="bd-st-cnt" style="${n ? `color:${color};border-color:${color}` : ""}"><b>${n}</b> ${esc(label)}</span>`;
		const people = `<div class="bd-st-box"><div class="t">${esc(__("By person"))}<span class="text-muted">${esc(__("{0} people", [r.people.length]))}</span></div>
			${r.people.length ? `<div class="bd-st-ppl">${r.people.map((p) => `<div class="bd-st-prow">
				<span class="bd-st-link bd-st-pl" data-user="${esc(p.user)}">${frappe.avatar(p.user, "avatar-small")} <b>${esc(p.name)}</b></span>
				<div class="bd-st-cnts">${cnt(p.Pending, __("Pending"), DOT.Pending)}${cnt(p.Overdue, __("Overdue"), DOT.Overdue)}${cnt(p.Done, __("Done"), DOT.Done)}</div></div>`).join("")}</div>`
			: `<div class="bd-st-empty">${esc(__("No one has been assigned yet."))}</div>`}</div>`;

		const shown = r.tasks.filter((t) => t.state !== "Cancelled" && (filter === "all" || t.state === filter));
		const fbtn = (k, label) => `<button class="btn btn-xs btn-default ${filter === k ? "on" : ""}" data-filter="${k}">${esc(label)}</button>`;
		const tasks = `<div class="bd-st-box"><div class="t">${esc(__("Tasks"))}<div class="bd-st-filter">${fbtn("all", __("All"))}${fbtn("Pending", __("Pending"))}
			${fbtn("Overdue", __("Overdue"))}${fbtn("Done", __("Completed"))}</div></div>
			<div class="bd-st-tasks">${shown.length ? shown.map(T.card).join("") : `<div class="bd-st-empty">${esc(total ? __("No task in this view.") : __("No tasks yet. Use Assign requisition, or Assign items to give lines to different people."))}</div>`}</div></div>`;

		const $w = frm.get_field("bd_status_html").$wrapper;
		$w.html(`<div class="bd-st">${head}${cards}${flow}${items}<div class="bd-st-grid">${tasks}${people}</div></div>`);
		T.bind($w, frm, r.tasks);
		$w.find("[data-filter]").on("click", function () { render(frm, r, this.dataset.filter === filter && filter !== "all" ? "all" : this.dataset.filter); });
		$w.find("[data-user]").on("click", function () { T.open(frm, this.dataset.user); });
		$w.find(".bd-st-chip").on("click", function () {
			const t = r.tasks.find((x) => x.user_name === this.dataset.userName);
			t && T.open(frm, t.user);
		});
		$w.find("[data-st]").on("click", function () {
			const a = this.dataset.st;
			if (a === "assign") assign(frm, []);
			else if (a === "assign-items") assign(frm, r.items.filter((i) => i.state === "Unassigned").map((i) => i.row));
			else if (a === "assign-row") assign(frm, [this.dataset.row]);
			else frm.bd_render_status();
		});
	}

	frappe.ui.form.on("Material Request", {
		refresh(frm) {
			if (!F() || !frm.get_field("bd_status_html") || !window.bd_tasks) return;
			if (!F().track_tasks) { // the Status tab is for the people who assign work (Purchase Head / managers)
				// assigned requisition: locked for executives while a task is open (the server refuses changes as well)
				const open = ((frm.get_docinfo() || {}).assignments || []).map((a) => a.owner);
				if (!frm.is_new() && open.length) {
					frm.disable_form();
					const mine = frm.doc.__onload && frm.doc.__onload.bd_my_lines;
					frm.set_intro(__("Assigned to {0}. This requisition is locked while the task is open; ask the Purchase Head for any change.",
						[[...new Set(open)].map((u) => frappe.user.full_name(u)).join(", ")]) + (mine ? " " + __("Showing the {0} of {1} item lines assigned to you.",
						[mine.shown, mine.total]) : ""), "orange");
				}
				frappe.dom.set_style(STYLE, "bd-status-tab-style");
				$(frm.wrapper).addClass("bd-st-hide-links");
				frm.toggle_display("bd_status_html", false);
				const tab = (frm.layout.tabs || []).find((t) => t.df && t.df.fieldname === "connections_tab");
				if (tab) {
					tab.df.hidden = 1;
					tab.hide ? tab.hide() : tab.tab_link.addClass("hide");
					if (tab.is_active && tab.is_active()) frm.layout.tabs[0].set_active();
				}
				$(frm.wrapper).addClass("bd-st-no-tab");
				return;
			}
			frappe.dom.set_style(STYLE, "bd-status-tab-style");
			$(frm.wrapper).addClass("bd-st-hide-links"); // the Status tab shows the linked documents itself
			let filter = "all";
			frm.bd_render_status = () => {
				if (frm.is_new()) {
					frm.get_field("bd_status_html").$wrapper.html(`<div class="bd-st-empty">${__("Save the requisition to assign and track its tasks.")}</div>`);
					return;
				}
				window.bd_tasks.load(frm).then((r) => render(frm, r, filter)).catch(() => {});
			};
			frm.bd_render_status();
		},
	});
})();

// ---- Client meeting, 30 Nov 2026 --------------------------------------------------------------------------
// * Create > Purchase Order: confirm that RFQ / quotations / comparison are bypassed, and why (kept on the order
//   and in the BD Direct Purchase Orders report).
// * An assigned requisition is processed only by its assignee(s) or the Purchase Head: nobody else gets "Create".
// * Stop / Re-open: the Purchase Head's decision, explained, with a reason on the timeline.
(function () {
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const is_req = (frm) => ["Purchase", "Manufacture"].includes(frm.doc.material_request_type);
	const HEAD_ROLES = ["BD Purchase Head", "Purchase Manager", "System Manager"];
	const head = () => frappe.session.user === "Administrator" || HEAD_ROLES.some((r) => (frappe.user_roles || []).includes(r));
	const CREATE = [__("Purchase Order"), __("Request for Quotation"), __("Supplier Quotation")];

	function confirm_bypass(frm, go) {
		const d = new frappe.ui.Dialog({
			title: __("Bypass the comparison?"),
			fields: [
				{ fieldtype: "HTML", options: `<div class="alert alert-warning" style="margin-bottom:12px">
					<b>${esc(__("You are creating a Purchase Order directly from {0}.", [frm.doc.name]))}</b><br>
					${esc(__("This skips the RFQ, supplier quotations and the quotation comparison / commercial approval. The order will be marked \"Comparison Bypassed\" and shown in the BD Direct Purchase Orders report."))}</div>` },
				{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason for bypassing comparison"), reqd: 1,
					description: __("e.g. single-source item, rate contract price, emergency breakdown, repeat order at the last price") },
			],
			primary_action_label: __("Yes, create Purchase Order"),
			primary_action(v) {
				d.hide();
				frappe.flags.bd_bypass = { mr: frm.doc.name, reason: (v.reason || "").trim(), at: Date.now() };
				go();
			},
			secondary_action_label: __("Cancel"),
			secondary_action: () => d.hide(),
		});
		d.show();
	}

	function stop_dialog(frm, status, original) {
		if (!head()) {
			frappe.msgprint(__("Only the Purchase Head can stop or re-open a requisition."));
			return;
		}
		const stop = status === "Stopped";
		const d = new frappe.ui.Dialog({
			title: stop ? __("Stop {0}?", [frm.doc.name]) : __("Re-open {0}?", [frm.doc.name]),
			fields: [
				{ fieldtype: "HTML", options: `<p>${esc(stop
					? __("Stop puts purchasing on hold: no RFQ, quotation or Purchase Order can be raised against the remaining quantity until it is re-opened. Documents already raised are not affected. Use it when the need is on hold or no longer required.")
					: __("Re-open lets purchasing continue on the quantity still to order."))}</p>` },
				{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: stop ? 1 : 0 },
			],
			primary_action_label: stop ? __("Stop") : __("Re-open"),
			primary_action(v) {
				d.hide();
				frappe.call({
					method: "erpnext.stock.doctype.material_request.material_request.update_status",
					args: { name: frm.doc.name, status, reason: v.reason || "" },
					freeze: true,
					callback: (r) => { if (!r.exc) frm.reload_doc(); },
				});
			},
		});
		d.show();
	}

	function wrap(frm) {
		const ev = frm.events;
		if (!ev || frm.__bd_wrapped_30nov) return;
		frm.__bd_wrapped_30nov = true;
		const make_po = ev.make_purchase_order;
		if (make_po) ev.make_purchase_order = (f) => confirm_bypass(f, () => make_po(f));
		const upd = ev.update_status;
		if (upd) ev.update_status = (f, status) => (is_req(f) ? stop_dialog(f, status, upd) : upd(f, status));
	}

	frappe.ui.form.on("Material Request", {
		refresh(frm) {
			wrap(frm);
			if (frm.is_new() || frm.doc.docstatus !== 1 || !is_req(frm)) return;
			if (!head()) {
				frm.remove_custom_button(__("Stop"));
				frm.remove_custom_button(__("Re-open"));
			}
			frappe.xcall("bigdaddy_hospitality.procurement.ownership.processing_rights", { name: frm.doc.name }).then((r) => {
				if (!r || r.allowed) return;
				CREATE.forEach((b) => frm.remove_custom_button(b, __("Create")));
				frm.set_intro(__("Assigned to {0}. Only the assignee or the Purchase Head can raise an RFQ or Purchase Order from it.",
					[r.names]), "orange");
			}).catch(() => {});
		},
	});
})();

// ---- "⋯" menu / Ctrl+B: "New Purchase Requisition" (or Material Indent), not "New Material Request" -----------
// The new document is of the same kind as the one open (client, 1 Dec 2026).
(function () {
	const T = frappe.ui.form.Toolbar;
	if (!T || T.prototype.__bd_new_label) return;
	T.prototype.__bd_new_label = true;
	const add_new = T.prototype.add_new;
	T.prototype.add_new = function () {
		if (!this.frm || this.frm.doctype !== "Material Request") return add_new.apply(this, arguments);
		const p = this.frm.perm[0];
		if (!(p && p.create) || this.frm.meta.issingle || this.frm.meta.in_create) return;
		const type = this.frm.doc.material_request_type;
		const indent = ["Material Transfer", "Material Issue"].includes(type);
		const label = indent ? __("Material Indent") : type === "Manufacture" ? __("Work Order Requisition") : __("Purchase Requisition");
		this.page.add_menu_item(__("New {0}", [label]), () => {
			frappe.route_options = { material_request_type: type || "Purchase" };
			frappe.new_doc("Material Request", true);
		}, true, { shortcut: "Ctrl+B", condition: () => !this.frm.is_new() });
	};
})();

// Purchase Control Tower (1 Dec 2026): this requisition's lines in the PR register (kept in step automatically)
frappe.ui.form.on("Material Request", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus !== 1 || !["Purchase", "Manufacture"].includes(frm.doc.material_request_type)) return;
		frappe.xcall("bigdaddy_hospitality.procurement.control_tower_sync.control_tower_of", { doctype: "Material Request", name: frm.doc.name })
			.then((r) => {
				if (r && r.pr_lines) frm.add_custom_button(__("Control Tower"),
					() => frappe.set_route("List", "BD Control Tower PR", { material_request: frm.doc.name }), __("View"));
			}).catch(() => {});
	},
});

// New Purchase Requisition: show the number it will get (company short form, e.g. GGHPL-PR-00112) next to the title;
// it changes as soon as another company is chosen (client, 1 Dec 2026).
(function () {
	function show(frm) {
		if (!frm.is_new() || frm.doc.material_request_type !== "Purchase" || !frm.doc.company) return;
		frappe.xcall("bigdaddy_hospitality.procurement.naming.next_number", { company: frm.doc.company, material_request_type: "Purchase" }, "GET")
			.then((n) => { if (n && frm.is_new()) frm.page.set_indicator(__("No. on save: {0}", [n]), "blue"); })
			.catch(() => {});
	}
	frappe.ui.form.on("Material Request", {
		refresh: show,
		company(frm) { setTimeout(() => show(frm), 50); },
		material_request_type(frm) { setTimeout(() => show(frm), 50); },
	});
})();

// Requested By shows the person's full name ("Abhishek Joshi"), not the login id; the stored value stays the user id
// (client, 2 Dec 2026). The field is read-only: it is the signed-in user who raised the requisition.
(function () {
	const names = {};
	const name_of = (uid) => {
		if (!uid) return "";
		if (names[uid]) return names[uid];
		const info = frappe.user_info ? frappe.user_info(uid) : null;
		return info && info.fullname && info.fullname !== uid ? info.fullname : null;
	};
	function install(frm) {
		const df = frappe.meta.get_docfield("Material Request", "bd_requested_by");
		if (df && !df.__bd_name) {
			df.__bd_name = true;
			df.formatter = (value) => frappe.utils.escape_html(name_of(value) || value || "");
		}
		const uid = frm && frm.doc && frm.doc.bd_requested_by;
		if (uid && !name_of(uid)) {
			frappe.db.get_value("User", uid, "full_name").then((r) => {
				const n = r && r.message && r.message.full_name;
				if (n) {
					names[uid] = n;
					frm.refresh_field("bd_requested_by");
				}
			});
		}
	}
	frappe.ui.form.on("Material Request", {
		setup: install,
		onload: install,
		refresh(frm) {
			install(frm);
			frm.refresh_field("bd_requested_by");
		},
		bd_requested_by: install,
	});
})();

// Contracts panel on a Routine Purchase requisition (client, 2 Dec 2026; server: procurement/contract_lookup.py):
// for each line, the rate contract (supplier, agreed rate, validity, balance) or the vendor contracts that cover it.
(function () {
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const date = (d) => (d ? frappe.datetime.str_to_user(d) : "");
	let timer = null;
	function render(frm) {
		const f = frm.fields_dict.bd_contract_html;
		if (!f) return;
		const routine = frm.doc.material_request_type === "Purchase" && (frm.doc.bd_purchase_category || "Routine Purchase") === "Routine Purchase";
		const items = (frm.doc.items || []).filter((r) => r.item_code);
		if (!routine || !items.length || !frm.doc.company) {
			f.$wrapper.html("");
			return;
		}
		frappe.xcall("bigdaddy_hospitality.procurement.contract_lookup.requisition_contracts", {
			company: frm.doc.company,
			transaction_date: frm.doc.transaction_date,
			purchase_category: frm.doc.bd_purchase_category,
			items: items.map((r) => ({ item_code: r.item_code, item_name: r.item_name, uom: r.uom, bd_supplier: r.bd_supplier })),
		}).then((res) => {
			if (!res || !res.routine) return f.$wrapper.html("");
			const money = (v) => format_currency(v, frappe.defaults.get_default("currency") || "INR");
			let covered = 0;
			const rows = items.map((r) => {
				const info = (res.items || {})[r.item_code] || {};
				const rc = info.rate_contract;
				const vcs = info.vendor_contracts || [];
				let body;
				if (rc) {
					covered++;
					const rate = res.values && rc.rate != null ? `<b>${esc(money(rc.rate))}</b> / ${esc(rc.uom || r.uom)}` : "";
					const bal = rc.contracted_qty ? ` · ${esc(__("balance"))} ${esc(rc.balance_qty)} ${esc(rc.uom || "")}` : "";
					body = `<span class="indicator-pill green no-indicator-dot">${esc(__("Rate contract"))}</span>
						<b>${esc(rc.supplier_name || rc.supplier)}</b> ${rate}
						<div class="text-muted small"><a href="/desk/bd-rate-contract/${encodeURIComponent(rc.name)}" target="_blank" rel="noopener">${esc(rc.name)} ↗</a> · ${esc(__("valid till"))} ${esc(date(rc.valid_to))}${bal}${rc.payment_terms ? " · " + esc(rc.payment_terms) : ""}</div>`;
				} else if (vcs.length) {
					covered++;
					body = vcs.map((v) => `<div class="mb-1"><span class="indicator-pill blue no-indicator-dot">${esc(__("Vendor contract"))}</span>
						<b>${esc(v.vendor_name || v.supplier)}</b> <a href="/desk/bd-vendor-contract/${encodeURIComponent(v.name)}" target="_blank" rel="noopener" title="${esc(__("Open contract"))}">${esc(v.contract_no || v.name)} ↗</a>
						<div class="text-muted small">${esc(v.items_covered || v.category || "")} · ${esc(__("valid till"))} ${esc(date(v.valid_till))}${v.days_left != null ? ` (${esc(__("{0} days left", [v.days_left]))})` : ""} · ${esc(v.scope || "")}${v.match === "items covered" ? " · " + esc(__("matched on items covered")) : v.match === "contract item" ? " · " + esc(__("item listed in the contract")) : ""}</div>${v.match === "contract item" && res.values && v.agreed_rate ? `<div class="small">${esc(__("Agreed rate"))}: <b>${esc(money(v.agreed_rate))}</b> / ${esc(v.agreed_uom || r.uom)}</div>` : ""}</div>`).join("");
				} else {
					body = `<span class="indicator-pill orange no-indicator-dot">${esc(__("No contract"))}</span>
						<span class="text-muted small">${esc(__("RFQ / quotations needed"))}</span>`;
				}
				return `<tr><td style="width:34%"><b>${esc(r.item_code)}</b><div class="text-muted small">${esc(r.item_name || "")}</div></td><td>${body}</td></tr>`;
			}).join("");
			f.$wrapper.html(`<div class="bd-contracts" style="margin:24px 0 40px;padding-bottom:8px">
				<div style="margin-bottom:8px"><b>${esc(__("Contracts"))}</b> <span class="text-muted small">${esc(__("Routine Purchase: {0} of {1} lines under contract", [covered, items.length]))}</span></div>
				<table class="table table-bordered table-sm mb-0" style="font-size:13px;margin-top:0"><thead><tr><th>${esc(__("Item"))}</th><th>${esc(__("Contract in force on {0}", [date(res.today)]))}</th></tr></thead>
				<tbody>${rows}</tbody></table></div>`);
		}).catch(() => f.$wrapper.html(""));
	}
	// Estimated Value shown as lines are added (computed on the server exactly as on save; nothing is saved)
	function estimate(frm) {
		if (frm.doc.docstatus !== 0 || frm.doc.material_request_type !== "Purchase" || !frm.fields_dict.bd_estimated_value) return;
		if (!(frm.doc.items || []).some((r) => r.item_code)) return;
		frappe.xcall("bigdaddy_hospitality.procurement.contract_lookup.estimate", { doc: frm.doc }).then((r) => {
			if (!r || r.estimated_value == null) return;
			if (frm.doc.bd_estimated_value == null || flt(frm.doc.bd_estimated_value) !== flt(r.estimated_value)) {
				frm.doc.bd_estimated_value = r.estimated_value; // display only: the server sets it again on save
				frm.refresh_field("bd_estimated_value");
			}
			frm.toggle_display("bd_estimated_value", true);
		}).catch(() => {});
	}
	const later = (frm) => {
		clearTimeout(timer);
		timer = setTimeout(() => {
			render(frm);
			estimate(frm);
		}, 400);
	};
	frappe.ui.form.on("Material Request", {
		refresh: later,
		bd_purchase_category: later,
		company: later,
		transaction_date: later,
		items_remove: later,
	});
	frappe.ui.form.on("Material Request Item", { item_code: (frm) => later(frm), uom: (frm) => later(frm), bd_supplier: (frm) => later(frm),
		qty: (frm) => later(frm) });
})();
