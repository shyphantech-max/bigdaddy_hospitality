// Big Daddy procurement: header company / location selector, approval remarks, print lock-down.
// Inactive unless BD Procurement Settings > Enabled is on for this site (frappe.boot.bd_procurement.enabled).
(function () {
	const ctx = () => (frappe.boot && frappe.boot.bd_procurement) || {};
	const on = () => !!ctx().enabled;

	// ---------------------------------------------------------------- remarks before a workflow action
	// Frappe reloads the document for the action, so the remark is handed to the server first.
	window.bd_workflow_remarks = function (frm) {
		const action = frm.selected_workflow_action;
		if (!on() || !action || frm.is_new()) return Promise.resolve();
		const required = ["Reject", "Return for Correction"].includes(action);
		const optional = ["Approve", "Send for Approval", "Resubmit"].includes(action);
		if (!required && !optional) return Promise.resolve();
		frappe.dom.unfreeze();
		return new Promise((resolve, reject) => {
			let confirmed = false;
			const d = new frappe.ui.Dialog({
				title: __("{0}: {1}", [__(action), frm.doc.name]),
				fields: [
					{
						fieldname: "remarks",
						fieldtype: "Small Text",
						label: required ? __("Reason (required)") : __("Remarks (optional)"),
						reqd: required ? 1 : 0,
					},
				],
				primary_action_label: __(action),
				primary_action(v) {
					confirmed = true;
					d.hide();
					frappe
						.xcall("bigdaddy_hospitality.procurement.approval.set_action_remarks", {
							doctype: frm.doctype,
							name: frm.doc.name,
							remarks: v.remarks || "",
						})
						.then(() => {
							frappe.dom.freeze();
							resolve();
						}, reject);
				},
			});
			d.onhide = () => {
				if (!confirmed) reject();
			};
			d.show();
		});
	};

	// ---------------------------------------------------------------- approval progress on a form
	window.bd_show_approval_progress = function (frm) {
		if (!on() || frm.is_new()) return;
		frappe
			.xcall("bigdaddy_hospitality.procurement.approval.approval_status", { doctype: frm.doctype, name: frm.doc.name })
			.then((s) => {
				if (!s || !s.levels || !s.levels.length) return;
				const html = s.levels
					.map((l) => {
						const cls = l.done ? "green" : l.workflow_state === s.state ? "orange" : "gray";
						const who = l.done ? ` · ${frappe.utils.escape_html(l.by || "")}` : "";
						return `<span class="indicator-pill ${cls}" title="${frappe.utils.escape_html(l.role)}">L${l.level} ${frappe.utils.escape_html(__(l.level_label))}${who}</span>`;
					})
					.join(" ");
				frm.dashboard.set_headline_alert(
					`<div class="bd-approval-progress">${__("Approvals")}: ${html}</div>`,
					"blue"
				);
			});
	};

	// ---------------------------------------------------------------- header selector
	function selector_label(c) {
		const comp = (c.companies || []).find((x) => x.name === c.company);
		const loc = comp && (comp.locations || []).find((l) => l.name === c.location);
		return comp ? `${comp.code}${loc ? " · " + loc.location_name : ""}` : __("Select company");
	}

	function render_selector() {
		const c = ctx();
		if (!on() || !c.companies || !c.companies.length) return;
		$(".bd-context-switch").remove();
		const items = c.companies
			.map((comp) => {
				const locs = (comp.locations || []).length
					? comp.locations
					: [{ name: "", location_name: __("(no location)") }];
				return (
					`<div class="dropdown-header">${frappe.utils.escape_html(comp.name)}</div>` +
					locs
						.map(
							(l) =>
								`<a class="dropdown-item bd-ctx-item${comp.name === c.company && l.name === c.location ? " active" : ""}"
								data-company="${frappe.utils.escape_html(comp.name)}" data-location="${frappe.utils.escape_html(l.name || "")}">
								${frappe.utils.escape_html(l.location_name)}${l.gstin ? ` <small class="text-muted">${l.gstin}</small>` : ""}</a>`
						)
						.join("")
				);
			})
			.join('<div class="dropdown-divider"></div>');
		const $el = $(`<li class="nav-item dropdown bd-context-switch">
			<button class="btn btn-sm btn-default dropdown-toggle bd-context-btn" data-toggle="dropdown" aria-haspopup="true"
				aria-expanded="false" title="${__("Company and location you are working in")}">
				${frappe.utils.icon("organization", "sm")} <span class="bd-context-label">${frappe.utils.escape_html(selector_label(c))}</span>
			</button>
			<div class="dropdown-menu dropdown-menu-right bd-context-menu">${items}</div>
		</li>`);
		// Frappe 16 desk: under the app switcher in the sidebar; older layouts: the top navbar
		const $side = $(".body-sidebar .body-sidebar-top").first();
		const $nav = $(".navbar .navbar-nav, header .navbar-nav").first();
		if ($side.length) {
			$el.removeClass("nav-item").addClass("bd-context-side").css({ padding: "4px 8px 8px", listStyle: "none" });
			$el.find(".bd-context-btn").addClass("btn-block text-left").css({ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" });
			$el.css({ position: "relative" });
			$el.find(".bd-context-btn").attr("data-display", "static");  // no popper flip: open under the button
			$el.find(".dropdown-menu").removeClass("dropdown-menu-right").css({ left: "8px", right: "auto", minWidth: "300px",
				maxHeight: "70vh", overflowY: "auto", zIndex: 1050 });
			$side.append($el);
			// the sidebar clips overflow: float the open menu above the page, under the button
			$el.on("shown.bs.dropdown", () => {
				const r = $el.find(".bd-context-btn")[0].getBoundingClientRect();
				$el.find(".dropdown-menu").css({ position: "fixed", top: r.bottom + 4 + "px", left: r.left + "px", transform: "none" });
			});
		} else if ($nav.length) {
			$nav.prepend($el);
		} else {
			return;
		}
		$el.on("click", ".bd-ctx-item", function (e) {
			e.preventDefault();
			const company = $(this).attr("data-company");
			const location = $(this).attr("data-location") || null;
			frappe
				.xcall("bigdaddy_hospitality.procurement.context.set_context", { company, location })
				.then((res) => {
					frappe.boot.bd_procurement = Object.assign(frappe.boot.bd_procurement, res);
					frappe.defaults.set_user_default_local("company", company);
					frappe.defaults.set_user_default_local("bd_location", location || "");
					frappe.show_alert({ message: __("Working in {0}", [selector_label(res)]), indicator: "green" });
					setTimeout(() => window.location.reload(), 400);
				});
		});
	}

	// ---------------------------------------------------------------- print view lock-down
	function lock_print_view() {
		if (!on() || ctx().is_implementation) return;
		const route = frappe.get_route();
		if (!route || route[0] !== "print") return;
		setTimeout(() => {
			$(".print-preview-sidebar")
				.find('[data-fieldname="print_format"], [data-fieldname="letterhead"]')
				.closest(".frappe-control, .form-group")
				.hide();
			$(".print-preview-sidebar .print-page-settings, .print-preview-sidebar .print-sidebar-heading")
				.filter(function () {
					return $(this).text().trim() === __("Style");
				})
				.hide();
			$('[data-label="Customize"], .btn-print-edit, .btn-new-print-format, .btn-print-settings').hide();
		}, 400);
	}

	$(document).on("startup", render_selector);
	$(document).on("page-change", () => {
		if (on() && !$(".bd-context-switch").length) render_selector();  // the sidebar re-renders per workspace
		lock_print_view();
	});
	frappe.router && frappe.router.on && frappe.router.on("change", lock_print_view);
})();

// ---- Assign To: a professional assignment note for procurement documents (instead of just the title) ------------
(function () {
	const D = frappe.ui.form.AssignToDialog;
	if (!D || D.__bd_note) return;
	D.__bd_note = true;
	const DOCS = {
		"Material Request": (d) => ({ "Purchase": __("Purchase Requisition"), "Manufacture": __("Work Order Requisition") }[d.material_request_type] || __("Material Indent")),
		"Request for Quotation": () => __("Request for Quotation"),
		"Supplier Quotation": () => __("Supplier Quotation"),
		"Purchase Order": () => __("Purchase Order"),
		"BD Quotation Comparison": () => __("Quotation Comparison"),
		"BD Tender": () => __("Tender"),
		"BD Rate Contract": () => __("Rate Contract"),
	};
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const name_of = (u) => (u && frappe.user_info(u).fullname) || u || "";
	const date = (v) => (v ? frappe.datetime.str_to_user(v) : "");
	function details(d) {
		const rows = [[__("Company"), d.company]];
		if (d.doctype === "Material Request") {
			rows.push([__("Department"), d.bd_department], [__("Requested by"), name_of(d.bd_requested_by || d.owner)],
				[__("Priority"), d.bd_priority === "Urgent" ? `<b>${esc(__("URGENT"))}</b>${d.bd_urgency_justification ? " – " + esc(d.bd_urgency_justification) : ""}` : esc(__(d.bd_priority || "Regular"))],
				[__("Delivery location"), d.set_warehouse]);
		} else if (d.doctype === "Request for Quotation") {
			rows.push([__("RFQ deadline"), date(d.bd_submission_deadline)], [__("Suppliers"), (d.suppliers || []).map((s) => s.supplier_name || s.supplier).join(", ")],
				[__("Quotations"), d.bd_quotes_received]);
		} else if (d.doctype === "Purchase Order" || d.doctype === "Supplier Quotation") {
			rows.push([__("Supplier"), d.supplier_name || d.supplier], [__("Value"), format_currency(d.grand_total, d.currency)]);
			if (d.doctype === "Supplier Quotation") rows.push([__("Valid till"), date(d.valid_till)]);
		} else if (d.doctype === "BD Tender") {
			rows.push([__("Tender"), d.tender_title], [__("Category / period"), [d.tender_category, d.tender_period].filter(Boolean).join(" · ")],
				[__("Bids close"), date(d.closing_date)], [__("Status"), __(d.status)]);
		} else if (d.doctype === "BD Quotation Comparison") {
			rows.push([__("RFQ"), d.request_for_quotation], [__("Suppliers compared"), d.quotation_count], [__("Status"), __(d.status)]);
		} else if (d.doctype === "BD Rate Contract") {
			rows.push([__("Supplier"), d.supplier_name], [__("Valid"), `${date(d.valid_from)} – ${date(d.valid_to)}`], [__("Status"), __(d.status)]);
		}
		const lines = rows.filter((r) => r[1] !== undefined && r[1] !== null && r[1] !== "")
			.map(([k, v]) => `<b>${esc(k)}:</b> ${String(v).startsWith("<") ? v : esc(v)}`);
		return `<p>${lines.join("<br>")}</p>`;
	}

	function items(d, only) {
		const rows = (d.items || []).filter((i) => i.item_code && (!only || only.includes(i.name)));
		if (!rows.length || d.doctype === "BD Quotation Comparison") return "";
		const specs = Object.fromEntries((d.bd_specifications || []).map((s) => [s.spec_key, s.technical_specifications]));
		const tender = d.doctype === "BD Tender";
		// three columns: the editor gives every column the same width, so keep the item details together in one cell
		const head = [__("Item"), tender ? __("Estimated quantity") : __("Quantity")].concat(tender ? [__("Specification")] : []);
		const td = (v) => `<td>${v}</td>`;
		const body = rows.slice(0, 25).map((i, n) => {
			const spec = specs[i.bd_spec_key] || i.bd_technical_specifications || i.specifications || "";
			const qty = tender ? i.estimated_qty : i.qty;
			// one line per cell: the editor turns a line break inside a cell into another column
			const item = `<b>${n + 1}. ${esc(i.item_name || i.item_code)}</b> (${esc(i.item_code)})${!tender && spec ? ` – ${esc(spec)}` : ""}`;
			return "<tr>" + td(item) + td(esc(`${qty != null ? qty : ""} ${i.uom || ""}`.trim()))
				+ (tender ? td(esc(spec)) : "") + "</tr>";
		}).join("");
		return `<p><b>${esc(__("Items"))}</b></p><table><tbody><tr>${head.map((h) => td(`<b>${esc(h)}</b>`)).join("")}</tr>${body}</tbody></table>`
			+ (rows.length > 25 ? `<p>${esc(__("... and {0} more lines in the document.", [rows.length - 25]))}</p>` : "");
	}

	// signature of the person assigning: name, designation, department, company, e-mail, mobile (from their user)
	let SIG = null;
	const NAMES = {};
	const CTX = "bigdaddy_hospitality.procurement.enhancements.assignment_context";
	const load_ctx = (users) => {
		const missing = (users || []).filter((u) => !(u in NAMES));
		if (SIG && !missing.length) return Promise.resolve();
		return frappe.xcall(CTX, { users: missing }).then((r) => {
			SIG = r.me || {};
			Object.assign(NAMES, r.names || {});
		}).catch(() => (SIG = SIG || {}));
	};
	function signature(d) {
		const u = SIG || {};
		const lines = [`<b>${esc(u.full_name || frappe.session.user_fullname || name_of(frappe.session.user))}</b>`];
		const role = [u.bd_designation, u.bd_department].filter(Boolean).join(" · ");
		if (role) lines.push(esc(role));
		if (d.company) lines.push(esc(d.company));
		const contact = [u.email || frappe.session.user ? `${esc(__("Email"))}: ${esc(u.email || frappe.session.user)}` : "",
			u.mobile_no || u.phone ? `${esc(__("Mobile"))}: ${esc(u.mobile_no || u.phone)}` : ""].filter(Boolean).join(" · ");
		if (contact) lines.push(contact);
		return `<p>${esc(__("Regards,"))}</p><p>${lines.join("<br>")}</p>`;
	}

	function note(dlg, frm, users, due, only) {
		const d = frm.doc;
		const what = DOCS[d.doctype](d);
		const first = (u) => {  // the person's first name, never the login e-mail
			const full = NAMES[u] || (frappe.user_info(u) || {}).fullname || "";
			return full && full !== u && !full.includes("@") ? full.split(" ")[0] : (u || "").split("@")[0].split(/[._]/)[0].replace(/^./, (c) => c.toUpperCase());
		};
		const greet = users.length ? users.map(first).join(", ") : __("Team");
		const gap = "<p><br></p>";
		const ask = d.doctype === "Material Request" && d.bd_requested_by && d.bd_requested_by !== frappe.session.user
			&& !users.includes(d.bd_requested_by) ? " " + esc(__("For any clarification, contact {0}.", [name_of(d.bd_requested_by)])) : "";
		return [`<p>Dear ${esc(greet)},</p>`,
			only ? `<p>${esc(only.length === 1 ? __("The following item of") : __("The following {0} items of", [only.length]))} ${esc(what)} <b>${esc(d.name)}</b> ${esc(only.length === 1 ? __("has been assigned to you for action.") : __("have been assigned to you for action."))}</p>`
				: `<p>${esc(what)} <b>${esc(d.name)}</b> has been assigned to you for action.</p>`,
			(() => {  // the task's own priority and deadline, as chosen in this dialog
				const pr = dlg.get_value("priority");
				const bits = [pr ? `<b>${esc(__("Task priority"))}:</b> ${pr === "High" ? `<b>${esc(__(pr))}</b>` : esc(__(pr))}` : "",
					due ? `<b>${esc(__("Complete by"))}:</b> ${esc(date(due))}` : ""].filter(Boolean);
				return bits.length ? `<p>${bits.join(" &nbsp;·&nbsp; ")}</p>` : "";
			})(),
			details(d), items(d, only),
			`<p>${due ? esc(__("Please review and complete the next step by {0}.", [date(due)])) : esc(__("Please review and take the next step."))}${ask}</p>`,
			signature(d)].filter(Boolean).join(gap);
	}

	// item-wise assignment: documents with item lines can be assigned per line
	const ITEM_DOCS = ["Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order"];
	const METHOD = "bigdaddy_hospitality.procurement.assignments.add";
	const track = () => !!(frappe.boot.bd_features && frappe.boot.bd_features.track_tasks);
	const item_wise = (me) => track() && me.frm && ITEM_DOCS.includes(me.frm.doctype) && !me.bulk_assign && (me.frm.doc.items || []).some((i) => i.item_code);
	const orig_fields = D.prototype.get_fields;
	D.prototype.get_fields = function () {
		const fields = orig_fields.call(this);
		if (!item_wise(this)) return fields;
		const pre = this.bd_rows || [];
		const at = fields.length - 2; // before the comment section
		fields.splice(at, 0, { fieldtype: "Section Break" },
			{ label: __("Assign for"), fieldtype: "Select", fieldname: "bd_scope", options: [__("Whole document"), "Selected items"].map((v, n) =>
				({ value: n ? "Selected items" : "Whole document", label: n ? __("Selected items") : __("Whole document") })),
				default: pre.length ? "Selected items" : "Whole document",
				description: __("Choose selected items to give different lines to different people. Each person's task tracks only those lines.") },
			{ label: __("Items"), fieldtype: "MultiCheck", fieldname: "bd_items", columns: 1, depends_on: "eval:doc.bd_scope=='Selected items'",
				options: this.frm.doc.items.filter((i) => i.item_code).map((i) => ({
					label: `${i.idx}. ${i.item_name || i.item_code} (${i.item_code}) – ${i.qty} ${i.uom || ""}`, value: i.name, checked: pre.includes(i.name) })) });
		return fields;
	};

	const orig = D.prototype.set_description_from_doc;
	D.prototype.set_description_from_doc = function () {
		const me = this;
		const frm = me.frm;
		if (!frm || !DOCS[frm.doctype] || me.bulk_assign) return orig.call(me);
		const d = frm.doc;
		if (item_wise(me)) {
			me.method = METHOD;
			// one owner per line: lines already with someone cannot be ticked
			me.__bd_mark = () => {
				const $w = $(me.dialog.fields_dict.bd_items.wrapper);
				Object.entries(me.__bd_taken || {}).forEach(([row, who]) => {
					const $c = $w.find(`:checkbox[data-unit="${row}"]`);
					if (!$c.length || $c.prop("disabled")) return;
					$c.prop("checked", false).prop("disabled", true);
					$w.find(`.label-area[data-unit="${row}"]`).addClass("text-muted")
						.append(` <span class="indicator-pill gray bd-taken" style="margin-left:4px">${frappe.utils.escape_html(__("with {0}", [who]))}</span>`);
				});
			};
			frappe.xcall("bigdaddy_hospitality.procurement.assignments.taken_lines", { doctype: frm.doctype, name: frm.docname }).then((taken) => {
				me.__bd_taken = taken || {};
				me.__bd_mark();
			}).catch(() => {});
		}
		const only = () => (me.dialog.fields_dict.bd_items && me.dialog.get_value("bd_scope") === "Selected items"
			? me.dialog.get_value("bd_items") || [] : null);
		const due = d.doctype === "Material Request" ? d.schedule_date : d.doctype === "Request for Quotation" ? d.bd_submission_deadline
			: d.doctype === "BD Tender" ? d.closing_date : d.schedule_date || null;
		if (due && me.dialog.get_value("date") == null) me.dialog.set_value("date", due);
		me.dialog.set_value("priority", d.bd_priority === "Urgent" ? "High" : (me.dialog.get_value("priority") || "Medium"));
		const plain = (h) => frappe.utils.html2text(h || "").replace(/\s+/g, " ").trim();
		let last = null; // the note as the editor shows it (the editor reformats what it is given)
		const write = () => {
			const cur = plain(me.dialog.get_value("description"));
			if (last !== null && cur && cur !== last) return; // edited by hand: leave it
			const rows = only();
			me.dialog.set_value("description", note(me.dialog, frm, me.dialog.get_value("assign_to") || [], me.dialog.get_value("date") || due,
				rows && rows.length ? rows : null));
			setTimeout(() => (last = plain(me.dialog.get_value("description"))), 250);
		};
		write();
		load_ctx([]).then(() => setTimeout(write, 0)); // add the designation / contact once known
		// the people picker does not always fire a change event: watch it (and the date) while the dialog is open
		let seen = "";
		const tick = setInterval(() => {
			me.__bd_mark && me.__bd_mark(); // the checklist is redrawn when "Assign for" changes
			const now = JSON.stringify([me.dialog.get_value("assign_to") || [], me.dialog.get_value("date") || "",
				me.dialog.get_value("priority") || "", only()]);
			if (now !== seen) {
				seen = now;
				load_ctx(me.dialog.get_value("assign_to") || []).then(write); // names of newly added people first
			}
		}, 400);
		const prev_hide = me.dialog.onhide;
		me.dialog.onhide = function () {
			clearInterval(tick);
			if (prev_hide) prev_hide.apply(this, arguments);
		};
	};
})();


// ---- Assign sidebar: names, not e-mails, for people assigned in this session (not in the loaded user info yet) ----
(function () {
	const A = frappe.ui.form.AssignmentClass;
	if (!A || A.__bd_names) return;
	A.__bd_names = true;
	const orig = A.prototype.get_assignment_row;
	A.prototype.get_assignment_row = function (assignment, in_dialogue) {
		const row = orig.call(this, assignment, in_dialogue);
		const shown = frappe.user.full_name(assignment);
		if (!shown || shown === assignment || String(shown).includes("@")) {
			frappe.xcall("bigdaddy_hospitality.procurement.enhancements.assignment_context", { users: [assignment] }).then((r) => {
				const name = (r.names || {})[assignment];
				if (!name || name === assignment) return;
				frappe.update_user_info && frappe.update_user_info({ [assignment]: { fullname: name, name: assignment } });
				$(row).find(".assignee > span:not(.avatar)").text(name);
				$(row).find(".avatar").attr("title", name);
			});
		}
		return row;
	};
})();

// ---- Tasks on procurement documents: one window per person (from the sidebar names and the Status tab) ----
window.bd_tasks = (function () {
	const M = "bigdaddy_hospitality.procurement.assignments";
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const date = (v) => (v ? frappe.datetime.str_to_user(v) : "");
	const COLOR = { Done: "green", Pending: "orange", Overdue: "red", Cancelled: "gray", Unassigned: "gray" };
	const pill = (state) => `<span class="indicator-pill ${COLOR[state] || "gray"}">${esc(__(state === "Done" ? "Completed" : state))}</span>`;
	const load = (frm) => frappe.xcall(`${M}.task_status`, { doctype: frm.doctype, name: frm.docname });
	const changed = (frm) => frm.reload_doc();

	function transfer(frm, t) {
		const d = new frappe.ui.Dialog({
			title: __("Transfer task of {0}", [t.user_name]),
			fields: [
				{ fieldtype: "HTML", options: `<p class="text-muted">${esc(t.items ? __("Items: {0}", [t.items]) : __("Whole document"))}
					· ${esc(__("Complete by {0}", [date(t.date)]))}</p>` },
				{ label: __("Transfer to"), fieldname: "to_user", fieldtype: "Link", options: "User", reqd: 1,
					get_query: () => ({ query: "frappe.core.doctype.user.user.user_query", filters: { ignore_user_type: 0 } }) },
				{ label: __("Reason"), fieldname: "reason", fieldtype: "Small Text",
					description: __("Shown to the new person and recorded on the document.") },
			],
			primary_action_label: __("Transfer"),
			primary_action(v) {
				frappe.xcall(`${M}.transfer_task`, { todo: t.name, to_user: v.to_user, reason: v.reason }).then(() => {
					d.hide();
					frappe.show_alert({ message: __("Task transferred"), indicator: "green" });
					changed(frm);
				});
			},
		});
		d.show();
	}

	function act(frm, t, status) {
		frappe.xcall(`${M}.set_task_status`, { todo: t.name, status }).then(() => {
			frappe.show_alert({ message: status === "Closed" ? __("Task marked as completed") : __("Task reopened"), indicator: "green" });
			changed(frm);
		});
	}

	function card(t) {
		const btn = (a, label, cls = "btn-default") => `<button class="btn btn-xs ${cls}" data-act="${a}" data-todo="${esc(t.name)}">${esc(label)}</button>`;
		const open = t.state === "Pending" || t.state === "Overdue";
		const acts = [
			t.can_update && open ? btn("done", __("Mark completed"), "btn-primary") : "",
			t.can_update && open ? btn("transfer", __("Transfer")) : "",
			t.can_update && t.state === "Done" ? btn("reopen", __("Reopen")) : "",
			t.can_open ? btn("todo", __("Open ToDo")) : "",
		].filter(Boolean).join(" ");
		return `<div class="bd-task-card">
			<div class="bd-task-top">${frappe.avatar(t.user, "avatar-small")}<div class="bd-task-who"><b>${esc(t.user_name)}</b>
				<div class="text-muted small">${esc(__("Assigned by {0} on {1}", [t.by, frappe.datetime.str_to_user(t.assigned_on)]))}</div></div>${pill(t.state)}</div>
			<div class="bd-task-meta">
				<span><b>${esc(__("Scope"))}:</b> ${esc(t.items ? __("Items – {0}", [t.items]) : __("Whole document"))}</span>
				<span><b>${esc(__("Priority"))}:</b> ${esc(__(t.priority || "Medium"))}</span>
				<span><b>${esc(__("Complete by"))}:</b> ${esc(date(t.date))}</span>
				${t.state === "Done" ? `<span><b>${esc(__("Completed"))}:</b> ${esc(frappe.datetime.str_to_user(t.updated_on))}</span>` : ""}
			</div>
			<details class="bd-task-note"><summary>${esc(__("Assignment note"))}</summary><div class="ql-editor read-mode">${t.description || ""}</div></details>
			<div class="bd-task-acts">${acts}</div></div>`;
	}

	function bind($el, frm, tasks, after) {
		$el.off("click.bdtask").on("click.bdtask", "[data-act]", function () {
			const t = tasks.find((x) => x.name === this.dataset.todo);
			if (!t) return;
			after && after();
			const a = this.dataset.act;
			if (a === "done") act(frm, t, "Closed");
			else if (a === "reopen") act(frm, t, "Open");
			else if (a === "transfer") transfer(frm, t);
			else if (a === "todo") frappe.set_route("Form", "ToDo", t.name);
		});
	}

	function open(frm, user) {
		if (!(frappe.boot.bd_features && frappe.boot.bd_features.track_tasks)) return;
		load(frm).then((r) => {
			const tasks = r.tasks.filter((t) => t.user === user && t.state !== "Cancelled");
			const name = (tasks[0] && tasks[0].user_name) || frappe.user.full_name(user);
			const d = new frappe.ui.Dialog({ title: __("Tasks of {0} – {1}", [name, frm.docname]), size: "large",
				fields: [{ fieldtype: "HTML", fieldname: "body" }] });
			const $b = d.fields_dict.body.$wrapper;
			$b.html(tasks.length ? tasks.map(card).join("") : `<p class="text-muted">${esc(!r.track && user !== frappe.session.user
				? __("You can see your own tasks and the tasks you assigned. The Purchase Head sees the full status.")
				: __("No task for this person on this document."))}</p>`);
			bind($b, frm, tasks, () => d.hide());
			d.show();
		});
	}
	return { load, open, card, bind, transfer, act, pill, esc, date };
})();

frappe.dom.set_style(`
.bd-task-card{border:1px solid var(--border-color);border-radius:10px;padding:12px 14px;margin-bottom:10px;background:var(--card-bg)}
.bd-task-top{display:flex;align-items:center;gap:10px}.bd-task-who{flex:1;min-width:0}
.bd-task-meta{display:flex;flex-wrap:wrap;gap:6px 18px;margin:10px 0 4px;font-size:var(--text-sm)}
.bd-task-note summary{cursor:pointer;color:var(--text-muted);font-size:var(--text-sm)}
.bd-task-note .ql-editor{padding:8px 0;max-height:320px;overflow:auto}
.bd-task-acts{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
.form-sidebar .assignments .assignee.bd-clickable{cursor:pointer}.form-sidebar .assignments .assignee.bd-clickable:hover span:not(.avatar){text-decoration:underline}
.timeline-content table{display:block;max-width:100%;overflow-x:auto}
`);

// sidebar: click a name to open that person's tasks; keep the Status tab in step with assignment changes
(function () {
	const A = frappe.ui.form.AssignmentClass, T = frappe.ui.form.AssignTo;
	const DOCS = ["Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order", "BD Quotation Comparison",
		"BD Tender", "BD Rate Contract"];
	if (A && !A.__bd_click) {
		A.__bd_click = true;
		const orig = A.prototype.get_assignment_row;
		A.prototype.get_assignment_row = function (assignment, in_dialogue) {
			const row = orig.call(this, assignment, in_dialogue);
			const frm = this.frm;
			// task window only for the people who assign work (Purchase Head / managers)
			if (frm && DOCS.includes(frm.doctype) && frappe.boot.bd_features && frappe.boot.bd_features.track_tasks) {
				$(row).find(".assignee").addClass("bd-clickable").attr("title", __("Open task")).on("click", (e) => {
					e.stopPropagation();
					window.bd_tasks.open(frm, assignment);
				});
			}
			return row;
		};
	}
	if (T && !T.__bd_sync) {
		T.__bd_sync = true;
		const orig = T.prototype.render;
		T.prototype.render = function (assignments) {
			// one row per person, even when they hold several tasks (whole document + item lines)
			const seen = new Set();
			const out = orig.call(this, (assignments || []).filter((x) => !seen.has(x.owner) && seen.add(x.owner)));
			const frm = this.frm;
			if (frm && frm.bd_render_status && !frm.is_new()) {
				clearTimeout(frm.__bd_status_t);
				frm.__bd_status_t = setTimeout(() => frm.bd_render_status(), 300);
			}
			return out;
		};
	}
})();


// ---- Approvals: who it is waiting with, history with remarks, reason to reject; exact times in the timeline ----
(function () {
	const M = "bigdaddy_hospitality.procurement.approvals";
	const DOCS = ["Material Request", "Purchase Order"];
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const when = (dt) => (dt ? frappe.datetime.str_to_user(dt).slice(0, 16) : "");
	const ago = (dt) => (dt ? frappe.datetime.prettyDate(dt) : "");
	const COLOR = { Success: "green", Danger: "red", Warning: "orange", Primary: "blue", Info: "cyan", Inverse: "gray" };
	const colour = (style, state) => COLOR[style] || (/reject/i.test(state || "") ? "red" : /approv|submit/i.test(state || "") ? "green" : /pending/i.test(state || "") ? "orange" : "gray");

	frappe.dom.set_style(`
.bd-apv{display:flex;align-items:center;gap:14px;flex-wrap:wrap;box-sizing:border-box;max-width:calc(100% - 30px);
 margin:14px 15px 6px;padding:12px 16px;border:1px solid var(--border-color);border-radius:10px;background:var(--card-bg)}
.bd-apv>.indicator-pill{flex:none;align-self:flex-start;margin-top:2px}
.bd-apv .who{flex:1 1 320px;min-width:0;font-size:var(--text-sm);line-height:1.5}
.bd-apv .who .l1{display:flex;flex-wrap:wrap;align-items:center;gap:6px;color:var(--text-color)}
.bd-apv .who .l2{color:var(--text-muted);margin-top:4px}
.bd-apv .who .muted{color:var(--text-muted)}
.bd-apv .chip{display:inline-flex;align-items:center;gap:5px;padding:1px 9px 1px 2px;border:1px solid var(--border-color);border-radius:999px;white-space:nowrap;font-weight:500}
.bd-apv .chip .muted{font-weight:400}
.bd-apv .note{display:block;color:var(--orange-600,#c0701f);margin-top:4px}.bd-apv .note.ok{color:var(--green-600,#16794c)}
.bd-apv .quote{display:block;margin-top:4px;color:var(--text-color);font-style:italic}
.bd-apv>button{flex:none;white-space:nowrap;margin-left:auto}
@media (max-width:720px){.bd-apv>button{margin-left:0}}
.bd-apv-tl{list-style:none;margin:0;padding:0 0 0 6px}
.bd-apv-tl li{position:relative;padding:0 0 18px 26px;border-left:2px solid var(--border-color)}.bd-apv-tl li:last-child{border-left-color:transparent;padding-bottom:0}
.bd-apv-tl .dot{position:absolute;left:-8px;top:2px;width:14px;height:14px;border-radius:50%;border:3px solid var(--card-bg);box-shadow:0 0 0 1px var(--border-color)}
.bd-apv-tl .dot.green{background:var(--green-500,#28a745)}.bd-apv-tl .dot.red{background:var(--red-500,#e24c4c)}.bd-apv-tl .dot.orange{background:var(--orange-500,#f39c12)}
.bd-apv-tl .dot.blue,.bd-apv-tl .dot.cyan{background:var(--blue-500,#2490ef)}.bd-apv-tl .dot.gray{background:var(--gray-500,#98a2b3)}
.bd-apv-tl .h{font-weight:600}.bd-apv-tl .m{font-size:var(--text-sm);color:var(--text-muted)}
.bd-apv-tl .r{margin-top:6px;padding:6px 10px;border-radius:8px;background:var(--subtle-fg,var(--control-bg));font-size:var(--text-sm)}
.bd-apv-tl li.next .h{color:var(--text-muted)}
.bd-abs-time{color:var(--text-muted);font-size:inherit;white-space:nowrap}.bd-abs-time::before{content:"· "}
.form-sidebar .bd-abs-time{display:block}.form-sidebar .bd-abs-time::before{content:""}
`, "bd-approval-style");

	function history_dialog(frm, r) {
		const items = r.history.map((h) => `<li><span class="dot ${h.kind === "created" ? "blue" : colour(h.style, h.state)}"></span>
			<div class="h">${esc(h.kind === "created" ? __("Created") : h.action ? `${h.action} → ${h.state}` : h.state)}</div>
			<div class="m">${esc(h.by)}${h.designation ? ` · ${esc(h.designation)}` : ""} · ${esc(when(h.at))} (${esc(ago(h.at))})</div>
			${h.remarks ? `<div class="r">${esc(h.remarks)}</div>` : ""}</li>`);
		if (r.waiting) items.push(`<li class="next"><span class="dot orange"></span><div class="h">${esc(__("Waiting for approval"))}</div>
			<div class="m">${r.approvers.length ? esc(r.approvers.map((a) => a.name + (a.designation ? ` (${a.designation})` : "")).join(", "))
				: esc(__("No approver has access to this document yet."))}${r.waiting_days != null ? ` · ${esc(__("waiting {0}", [r.waiting_days < 1 ? __("{0} h", [Math.max(1, Math.round(r.waiting_days * 24))]) : __("{0} days", [Math.round(r.waiting_days)])]))}` : ""}</div></li>`);
		const d = new frappe.ui.Dialog({ title: __("Approval history – {0}", [frm.docname]), size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "b", options: `<ul class="bd-apv-tl">${items.join("")}</ul>` }] });
		d.show();
	}

	function render(frm) {
		const host = $(frm.layout.wrapper);
		host.find(".bd-apv").remove();
		if (frm.is_new() || !frm.doc.workflow_state) return;
		frappe.xcall(`${M}.approval_status`, { doctype: frm.doctype, name: frm.docname }).then((r) => {
			host.find(".bd-apv").remove();
			if (!r) return;
			const last = r.history[r.history.length - 1];
			let who;
			const chip = (a) => `<span class="chip">${frappe.avatar(a.user, "avatar-xs")}${esc(a.name)}${a.designation ? ` <span class="muted">· ${esc(a.designation)}</span>` : ""}</span>`;
			const stamp = (dt) => `${esc(when(dt))} · ${esc(ago(dt))}`;
			if (r.waiting) {
				who = `<div class="l1"><span>${esc(__("Waiting for approval by"))}</span>${r.approvers.length ? r.approvers.map(chip).join("")
						: `<b>${esc(__("no approver with access yet"))}</b>`}</div>
					<div class="l2">${esc(__("Sent by {0}", [r.sent_by || ""]))} · ${stamp(r.sent_at)}</div>`
					+ (r.self_blocked ? `<span class="note">${esc(__("You created this document, so another approver has to approve it."))}</span>` : "")
					+ (r.can_act ? `<span class="note ok">${esc(__("You can approve or reject it from the Actions menu."))}</span>` : "");
			} else if (last && last.kind !== "created") {
				who = `<div class="l1"><span>${esc(__(last.state))} ${esc(__("by"))}</span>${chip({ user: last.user || "", name: last.by, designation: last.designation })}</div>
					<div class="l2">${stamp(last.at)}</div>${last.remarks ? `<span class="quote">“${esc(last.remarks)}”</span>` : ""}`;
			} else {
				who = `<div class="l1 muted">${esc(__("Not sent for approval yet."))}</div>`;
			}
			const c = colour(r.style, r.state);
			const $bar = $(`<div class="bd-apv ${c}"><span class="indicator-pill ${c}">${esc(__(r.state))}</span>
				<div class="who">${who}</div><button class="btn btn-sm btn-default">${frappe.utils.icon("history", "sm")} ${esc(__("Approval history"))} (${r.history.length})</button></div>`);
			$bar.find("button").on("click", () => history_dialog(frm, r));
			host.prepend($bar);
		}).catch(() => {});
	}

	// remark for every workflow step; a reason is required to reject
	function ask(frm) {
		const action = frm.selected_workflow_action || "";
		const reject = /reject/i.test(action), approve = /approv/i.test(action);
		return new Promise((resolve, reject_) => {
			frappe.dom.unfreeze();
			let done = false;
			const d = new frappe.ui.Dialog({
				title: __("{0}: {1}", [__(action), frm.docname]),
				fields: [{ fieldtype: "Small Text", fieldname: "remarks", reqd: reject ? 1 : 0,
					label: reject ? __("Reason for rejecting") : approve ? __("Approval remarks (optional)") : __("Note for the approver (optional)"),
					description: reject ? __("The requester sees this reason.") : __("Saved in the approval history.") }],
				primary_action_label: __(action),
				primary_action(v) {
					frappe.xcall(`${M}.set_remark`, { doctype: frm.doctype, name: frm.docname, action, remarks: v.remarks || "",
						from_state: frm.doc.workflow_state }).then(() => {
						done = true;
						d.hide();
						frappe.dom.freeze();
						resolve();
					});
				},
			});
			d.onhide = () => { if (!done) reject_(new Error("cancelled")); };
			d.show();
		});
	}

	DOCS.forEach((dt) => frappe.ui.form.on(dt, {
		refresh: render,
		before_workflow_action: ask,
		after_workflow_action: render,
	}));

	// exact time beside "4 minutes ago" in the activity timeline
	if (window.comment_when && !window.comment_when.__bd) {
		const orig = window.comment_when;
		window.comment_when = frappe.datetime.comment_when = function (datetime, mini) {
			const html = orig.apply(this, arguments);
			if (mini || !datetime) return html;
			return `${html} <span class="bd-abs-time">${esc(when(datetime))}</span>`;
		};
		window.comment_when.__bd = true;
	}
})();

// ---- "Show all activity": off = activity hidden, on = everything; always offered, remembered per browser ----
(function () {
	const KEY = "bd-show-activity";
	const pref = () => { try { return localStorage.getItem(KEY) !== "0"; } catch (e) { return true; } };
	const save = (on) => { try { localStorage.setItem(KEY, on ? "1" : "0"); } catch (e) { /* storage unavailable */ } };
	let patched = false;

	function patch(tl) {
		const P = Object.getPrototypeOf(tl);
		if (patched || !P || !P.prepare_timeline_contents) return;
		patched = true;
		const orig_prepare = P.prepare_timeline_contents;
		P.prepare_timeline_contents = function () {
			if (this.only_communication) return; // switched off: nothing in the activity list
			return orig_prepare.apply(this, arguments);
		};
		const orig_render = P.render_timeline_items;
		P.render_timeline_items = function () {
			const out = orig_render.apply(this, arguments);
			if (this.only_communication && this.timeline_items_wrapper) {
				const info = this.doc_info || (this.frm && this.frm.get_docinfo()) || {};
				const n = (info.comments || []).length, m = (info.communications || []).length;
				const hidden = [n ? __("{0} comments", [n]) : "", m ? __("{0} emails", [m]) : ""].filter(Boolean).join(", ");
				this.timeline_items_wrapper.html(`<div class="text-muted small" style="padding:6px 0 12px">${frappe.utils.escape_html(
					hidden ? __("Activity is hidden ({0}). Switch on Show all activity to see it.", [hidden]) : __("Activity is hidden. Switch on Show all activity to see it."))}</div>`);
			}
			return out;
		};
		P.toggle_show_all_activity = function () {
			this.timeline_wrapper.find(".timeline-item .show-all-activity").show(); // always offer the switch
		};
	}

	$(document).on("form-refresh", (e, frm) => {
		const tl = frm && frm.timeline;
		if (!tl || !tl.timeline_wrapper) return;
		patch(tl);
		const on = pref();
		const $sw = tl.timeline_wrapper.find(".show-all-activity input[type=checkbox]");
		$sw.closest(".show-all-activity").show();
		if (!tl.__bd_bound) {
			tl.__bd_bound = true;
			$sw.on("change.bd", function () { save(this.checked); });
		}
		if (tl.only_communication !== !on || $sw.prop("checked") !== on) {
			tl.only_communication = !on;
			$sw.prop("checked", on);
			tl.render_timeline_items();
		}
	});
})();


// ---- Company: a visible dropdown on RFQ, supplier quotation and purchase order (same as the requisition) ----
(function () {
	// a dropdown arrow inside a Link field; load() gives [{value, description?}] (default: the companies)
	const companies = () => frappe.db.get_list("Company", { fields: ["name"], limit: 50, order_by: "name asc" })
		.then((rows) => rows.map((r) => ({ value: r.name })));
	// rows may carry a group (a heading is shown when it changes); pick(frm, value, row) replaces set_value
	function company_dropdown(frm, fieldname = "company", load = companies, pick = null) {
		const f = frm.fields_dict[fieldname];
		if (!f || !f.$input || frm.doc.docstatus !== 0 || f.df.read_only) return;
		const box = f.$input.parent();
		if (box.find(".bd-co-dd").length) return;
		box.css("position", "relative");
		const btn = $(`<button type="button" class="bd-co-dd" title="${frappe.utils.escape_html(__("Choose company"))}" aria-label="${frappe.utils.escape_html(__("Choose company"))}">
			<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg></button>
			<style>.bd-co-menu .opt{display:block;min-width:0}.bd-co-menu .opt small{display:block;color:var(--text-muted);font-size:12px;white-space:normal}
			.bd-co-menu .none{padding:8px 10px;color:var(--text-muted);font-size:13px}
			.bd-co-menu .grp{padding:10px 10px 4px;color:var(--text-muted);font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.04em}
			.bd-co-menu .grp:not(:first-child){border-top:1px solid var(--border-color);margin-top:4px}
			.bd-co-dd{position:absolute;right:44px;top:50%;transform:translateY(-50%);border:0;background:transparent;color:var(--text-muted);padding:4px 6px;border-radius:6px;z-index:2}
			.bd-co-dd:hover{background:var(--fg-hover-color,rgba(0,0,0,.06));color:var(--text-color)}
			.bd-co-menu{position:absolute;left:0;right:0;top:calc(100% + 4px);z-index:20;background:var(--popover-bg,var(--card-bg));border:1px solid var(--border-color);border-radius:8px;box-shadow:var(--shadow-md,0 6px 18px rgba(0,0,0,.12));padding:4px;max-height:360px;overflow:auto}
			.bd-co-menu button{display:flex;width:100%;align-items:center;gap:8px;text-align:left;border:0;background:transparent;padding:8px 10px;border-radius:6px;font-size:13px;color:var(--text-color)}
			.bd-co-menu button:hover,.bd-co-menu button:focus{background:var(--fg-hover-color,rgba(0,0,0,.06));outline:none}
			.bd-co-menu .tick{width:14px;color:var(--primary)}</style>`);
		f.$input.css("padding-right", "76px"); // room for the dropdown arrow and Frappe's open-record arrow (on hover)
		box.append(btn);
		const close = () => box.find(".bd-co-menu").remove();
		btn.on("click", (e) => {
			e.preventDefault();
			if (box.find(".bd-co-menu").length) return close();
			Promise.resolve(load(frm)).then((rows) => {
				close();
				const esc = frappe.utils.escape_html;
				let last = null;
				const menu = $(`<div class="bd-co-menu" role="listbox">${(rows || []).map((r, i) => {
					const head = r.group && r.group !== last ? `<div class="grp">${esc(r.group)}</div>` : "";
					last = r.group || last;
					return `${head}<button type="button" role="option" data-i="${i}">
					<span class="tick">${r.value === frm.doc[fieldname] ? "✓" : ""}</span><span class="opt">${esc(r.label || r.value)}${
						r.description ? `<small>${esc(r.description)}</small>` : ""}</span></button>`;
				}).join("") || `<div class="none">${esc(__("Nothing to choose"))}</div>`}</div>`);
				menu.on("click", "button", (ev) => {
					const row = rows[+ev.currentTarget.dataset.i];
					close();
					if (pick) pick(frm, row.value, row);
					else if (row.value !== frm.doc[fieldname]) frm.set_value(fieldname, row.value);
				});
				box.append(menu);
				menu.find("button").first().trigger("focus");
				setTimeout(() => $(document).one("click", (ev) => { if (!$(ev.target).closest(".bd-co-menu, .bd-co-dd").length) close(); }), 0);
			});
		});
	}
	window.bd_company_dropdown = company_dropdown;
	const on = () => frappe.boot.bd_features && frappe.boot.bd_features.enabled;
	["Request for Quotation", "Supplier Quotation", "Purchase Order"].forEach((dt) => frappe.ui.form.on(dt, {
		refresh(frm) { if (on()) setTimeout(() => company_dropdown(frm), 0); },
	}));
	// Address & Contact tab: Shipping Company and both addresses get the same dropdown; addresses of the RFQ company
	// (billing) / the shipping company, each with street, city, PIN and GSTIN
	// the address first, then its company: the Shipping Company handler keeps an address that belongs to the company
	const ship_to = (frm, value, row) => {
		if (value === frm.doc.shipping_address && row.group === (frm.doc.bd_shipping_company || frm.doc.company)) return;
		frm.set_value("shipping_address", value).then(() => {
			if (row.group && row.group !== frm.doc.bd_shipping_company) frm.set_value("bd_shipping_company", row.group);
		});
	};
	const addresses = (company) => (frm) => (company(frm)
		? frappe.xcall("bigdaddy_hospitality.procurement.enhancements.company_addresses", { company: company(frm) }) : []);
	frappe.ui.form.on("Request for Quotation", {
		refresh(frm) {
			if (!on()) return;
			setTimeout(() => {
				company_dropdown(frm, "bd_shipping_company");
				company_dropdown(frm, "billing_address", addresses((f) => f.doc.company));
				// Shipping Address: every site of every group company (grouped); picking one also sets Shipping Company
				company_dropdown(frm, "shipping_address", (f) => frappe.xcall(
					"bigdaddy_hospitality.procurement.enhancements.group_addresses", { first: f.doc.company }), ship_to);
			}, 0);
		},
	});
})();

// ---- RFQ: "Purchase Requisition" field above Company fills the items; ERPNext's "Get Items From" stays too (client, 28 Nov) ----
(function () {
	const on = () => frappe.boot.bd_features && frappe.boot.bd_features.enabled;
	const MAP = "erpnext.stock.doctype.material_request.material_request.make_request_for_quotation";
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));

	frappe.dom.set_style(`
.bd-rq{margin:26px 0 14px;border:1px solid var(--border-color);border-radius:10px;padding:10px 14px;font-size:var(--text-sm);line-height:1.6;background:var(--card-bg)}
.bd-rq.empty{margin:26px 0 12px;border:0;padding:4px 2px 0;background:transparent;min-height:28px;display:block;text-align:left;
 color:var(--text-muted);line-height:1.45}
.bd-rq .t{display:flex;align-items:center;justify-content:space-between;gap:8px;font-weight:600;color:var(--text-color)}
.bd-rq .t a{color:var(--text-color)}.bd-rq .t a:hover{color:var(--primary)}
.bd-rq .m{color:var(--text-muted)}.bd-rq .m b{color:var(--text-color);font-weight:500}
.frappe-control[data-fieldname=bd_direct_reason] textarea{height:72px !important;min-height:72px}`, "bd-rfq-req-style");

	function summary(frm) {
		const f = frm.get_field("bd_material_request"), box = frm.get_field("bd_requisition_info");
		if (!f || !box) return;
		frm.set_df_property("bd_material_request", "description", "");
		f.$input && f.$input.attr("placeholder", __("Select an approved requisition"));
		const mr = frm.doc.bd_material_request;
		if (frm.doc.bd_rfq_source === "Direct") {
			box.$wrapper.html(`<div class="bd-rq empty">${esc(__("Direct RFQ: add the items below yourself. The reason stays with the RFQ for audit."))}</div>`);
			return;
		}
		if (!mr) {
			const hint = __("Items, locations and specifications fill in automatically.");
			box.$wrapper.html(`<div class="bd-rq empty">${esc(hint)}</div>`);
			return;
		}
		frappe.db.get_value("Material Request", mr, ["bd_requested_by", "owner", "schedule_date", "bd_priority", "bd_department", "set_warehouse"]).then((r) => {
			const m = (r && r.message) || {};
			const who = m.bd_requested_by || m.owner;
			return (who ? frappe.xcall("bigdaddy_hospitality.procurement.enhancements.assignment_context", { users: [who] })
				.then((c) => ((c && c.names) || {})[who] || who).catch(() => who) : Promise.resolve("")).then((name) => ({ m, name }));
		}).then(({ m, name }) => {
			if (frm.doc.bd_material_request !== mr) return;
			const lines = (frm.doc.items || []).filter((i) => i.material_request === mr).length;
			const pri = m.bd_priority === "Urgent" ? "red" : "gray";
			box.$wrapper.html(`<div class="bd-rq">
				<div class="t"><a href="${esc(frappe.utils.get_form_link("Material Request", mr))}" target="_blank" rel="noopener">${esc(mr)} ↗</a>
					${m.bd_priority ? `<span class="indicator-pill ${pri}">${esc(__(m.bd_priority))}</span>` : ""}</div>
				<div class="m">${esc(__("Requested by"))} <b>${esc(name)}</b>${m.bd_department ? ` · ${esc(m.bd_department)}` : ""}</div>
				<div class="m">${m.schedule_date ? `${esc(__("Needed by"))} <b>${esc(frappe.datetime.str_to_user(m.schedule_date))}</b> · ` : ""}${m.set_warehouse ? `${esc(__("Deliver to"))} <b>${esc(m.set_warehouse)}</b> · ` : ""}<b>${lines}</b> ${esc(__("lines on this RFQ"))}</div></div>`);
		});
	}

	function fill(frm) {
		const mr = frm.doc.bd_material_request;
		summary(frm);
		if (!mr || frm.doc.docstatus !== 0) return;
		frappe.db.get_value("Material Request", mr, "company").then((r) => {
			const company = r && r.message && r.message.company;
			const go = () => {
				// a requisition RFQ carries exactly the requisition's lines
				if ((frm.doc.items || []).some((i) => i.material_request === mr)) {
					frm.doc.items = frm.doc.items.filter((i) => i.material_request === mr);
					frm.refresh_field("items");
					return frappe.show_alert({ message: __("Lines of {0} are already here.", [mr]), indicator: "blue" });
				}
				frm.doc.items = [];
				frappe.call({ method: "frappe.model.mapper.map_docs", args: { method: MAP, source_names: JSON.stringify([mr]), target_doc: frm.doc },
					freeze: true, freeze_message: __("Getting items of {0}…", [mr]) }).then((res) => {
					if (!res || !res.message) return;
					frappe.model.sync(res.message);
					frm.refresh_fields();
					frm.dirty();
					summary(frm);
					lock_items(frm);
					window.bd_rfq_fit_deadline && window.bd_rfq_fit_deadline(frm);
					// the requisition's internal remarks must not go to suppliers: terms come only from the chosen templates
					if (!(frm.doc.bd_terms || []).length) frm.set_value("terms", "");
					else frm.script_manager.trigger("bd_terms");
					frappe.show_alert({ message: __("{0} lines from {1}", [(frm.doc.items || []).filter((i) => i.material_request === mr).length, mr]), indicator: "green" });
				});
			};
			if (company && company !== frm.doc.company) frm.set_value("company", company).then(go); else go();
		});
	}

	// Source = Purchase Requisition: the lines are the requisition's (no adding, removing or editing)
	function lock_items(frm) {
		const f = frm.fields_dict.items;
		if (!f || !f.grid) return;
		const locked = frm.doc.bd_rfq_source === "Purchase Requisition" && frm.doc.docstatus === 0 && !!frm.doc.bd_material_request;
		frm.set_df_property("items", "read_only", 0);
		f.grid.cannot_add_rows = locked;
		f.grid.df.cannot_delete_rows = locked;
		// only the quantity stays editable on requisition lines
		(frappe.get_meta("Request for Quotation Item").fields || []).forEach((df) => {
			if (["Section Break", "Column Break", "Tab Break"].includes(df.fieldtype) || df.fieldname === "qty") return;
			if (locked) f.grid.update_docfield_property(df.fieldname, "read_only", 1);
			else if (frm.__bd_ro_set) f.grid.update_docfield_property(df.fieldname, "read_only", df.read_only || 0);
		});
		frm.__bd_ro_set = locked;
		frm.set_df_property("items", "description", locked
			? __("These lines come from {0}. You can lower a quantity, but not raise it above the requisition; other details are fixed.", [frm.doc.bd_material_request]) : "");
		if (locked) {
			frappe.xcall("bigdaddy_hospitality.procurement.enhancements.rfq_line_limits", { material_request: frm.doc.bd_material_request })
				.then((lim) => { frm.__bd_qty_max = lim || {}; }).catch(() => {});
		}
		f.grid.refresh();
	}
	window.bd_rfq_lock_items = lock_items;
	frappe.ui.form.on("Request for Quotation Item", {
		qty(frm, cdt, cdn) {
			const r = locals[cdt][cdn];
			if (frm.doc.bd_rfq_source !== "Purchase Requisition" || !r.material_request_item || !frm.__bd_qty_max) return;
			const max = frm.__bd_qty_max[r.material_request_item];
			if (max == null) return;
			if (flt(r.qty) > max + 0.0001 || flt(r.qty) <= 0) {
				frappe.msgprint({ title: __("Quantity"), indicator: "orange", message: flt(r.qty) <= 0
					? __("Line {0} ({1}): the quantity must be more than 0. It was set back to {2}.", [r.idx, r.item_code, max])
					: __("Line {0} ({1}): {2} is more than requisition {3} asks for ({4}). You can lower the quantity, not raise it; it was set back to {4}.",
						[r.idx, r.item_code, r.qty, frm.doc.bd_material_request, max]) });
				frappe.model.set_value(cdt, cdn, "qty", max);
			}
		},
	});

	frappe.ui.form.on("Request for Quotation", {
		setup(frm) {
			frm.set_query("bd_material_request", () => ({ filters: { docstatus: 1, material_request_type: "Purchase",
				status: ["not in", ["Stopped", "Cancelled", "Ordered"]], per_ordered: ["<", 100] } }));
		},
		refresh(frm) {
			if (!on()) return;
			summary(frm);
			lock_items(frm);
		},
		validate(frm) {
			// items pulled with Get Items From > Material Request: their requisition fills the (mandatory) header field
			// before the form's mandatory check. Set on the doc, not set_value: the field's handler would re-fill the items.
			if (!on() || frm.doc.bd_rfq_source === "Direct" || frm.doc.bd_material_request) return;
			const mrs = [...new Set((frm.doc.items || []).map((r) => r.material_request).filter(Boolean))];
			if (mrs.length === 1) frm.doc.bd_material_request = mrs[0];
		},
		bd_material_request: fill,
		bd_rfq_source(frm) {
			lock_items(frm);
			if (frm.doc.bd_rfq_source !== "Direct") return summary(frm);
			const req = (frm.doc.items || []).filter((i) => i.material_request);
			const go = () => {
				frm.doc.items = (frm.doc.items || []).filter((i) => !i.material_request);
				frm.refresh_field("items");
				frm.set_value("bd_material_request", null).then(() => lock_items(frm));
				summary(frm);
			};
			if (!req.length) return go();
			frappe.confirm(__("A direct RFQ has no requisition. Remove the {0} lines taken from {1}?", [req.length, frm.doc.bd_material_request || __("the requisition")]),
				go, () => frm.set_value("bd_rfq_source", "Purchase Requisition"));
		},
	});
})();

// ---- RFQ suppliers: pick an existing supplier or add a new (prospective) one from the same dropdown ----
(function () {
	const C = frappe.ui.form.ControlLink;
	if (!C || C.__bd_quick_supplier) return;
	C.__bd_quick_supplier = true;
	const F = () => (frappe.boot.bd_features && frappe.boot.bd_features.enabled ? frappe.boot.bd_features : null);
	const KEY = "bd_quick_supplier__link_option";
	const PARENTS = ["Request for Quotation Supplier"];
	const prev = C.link_options;
	const is_rfq_supplier = (c) => c && c.df && c.df.fieldname === "supplier" && PARENTS.includes(c.df.parent);

	function to_top(control) {
		const aw = control.awesomplete, list = aw && aw._list;
		if (!Array.isArray(list) || !list.length || list[0].value === KEY || list[0].value === "bd_full_supplier__link_option") return;
		const mine = list.filter((o) => o.value === KEY || o.value === "bd_full_supplier__link_option");
		if (!mine.length) return;
		const rest = list.filter((o) => o.value !== KEY && o.value !== "bd_full_supplier__link_option" && o.value !== "create_new__link_option");
		list.splice(0, list.length, ...mine, ...rest);
		aw.evaluate();
	}

	// quick add right in the field: the typed name becomes the supplier (the e-mail goes in the row's Email ID)
	function quick_supplier(control, term) {
		const row = control.doc, frm = control.frm || cur_frm;
		if (!term) return;
		frappe.xcall("bigdaddy_hospitality.procurement.enhancements.quick_create_supplier", { supplier_name: term, reference: frm && frm.docname }).then((r) => {
			if (row && row.doctype) frappe.model.set_value(row.doctype, row.name, "supplier", r.supplier);
			else control.set_value(r.supplier);
			frappe.utils.add_link_title && frappe.utils.add_link_title("Supplier", r.supplier, r.supplier_name);
		});
	}

	// full Supplier form (approved at once): for people allowed to create suppliers; back on the RFQ after saving
	function full_form(control, term) {
		frappe.model.with_doctype("Supplier", () => {
			const doc = frappe.model.get_new_doc("Supplier");
			if (term) doc.supplier_name = term;
			const frm = control.frm || cur_frm;
			frappe._from_link = { field_obj: control, doc: control.doc, set_route_args: ["Form", frm.doctype, frm.docname], scrollY: $(document).scrollTop() };
			frappe.set_route("Form", "Supplier", doc.name);
		});
	}
	const opt = (value, label, action) => ({ value, label, action,
		html: `<span class="link-option">${frappe.utils.icon("plus", "sm", "", "margin-right: 5px;")} ${frappe.utils.escape_html(label)}</span>` });

	// leaving the cell with a typed name: use the supplier of that name, or quick-add it (instead of "did not match")
	const orig_validate = C.prototype.validate_link_and_fetch;
	C.prototype.validate_link_and_fetch = function (value) {
		const f = F();
		const typed = (value || "").trim();
		if (!f || !f.quick_item || !is_rfq_supplier(this) || !typed) return orig_validate.call(this, value);
		return frappe.db.exists("Supplier", typed).then((ex) => {
			if (ex) return orig_validate.call(this, value);
			return frappe.db.get_value("Supplier", { supplier_name: typed }, "name").then((r) => {
				const found = r && r.message && r.message.name;
				if (found) return found;
				if (typed.length < 3) return orig_validate.call(this, value);
				const frm = this.frm || cur_frm;
				return frappe.xcall("bigdaddy_hospitality.procurement.enhancements.quick_create_supplier", { supplier_name: typed, reference: frm && frm.docname })
					.then((res) => {

						frappe.utils.add_link_title && frappe.utils.add_link_title("Supplier", res.supplier, res.supplier_name);
						return res.supplier;
					})
					.catch(() => orig_validate.call(this, value));
			});
		});
	};

	// the row's Contact: a typed name the supplier does not have is added to the supplier
	const is_rfq_contact = (c) => c && c.df && c.df.fieldname === "contact" && PARENTS.includes(c.df.parent);
	const orig_validate2 = C.prototype.validate_link_and_fetch;
	C.prototype.validate_link_and_fetch = function (value) {
		const f = F(), typed = (value || "").trim(), row = this.doc;
		if (!f || !f.quick_item || !is_rfq_contact(this) || !typed || !row || !row.supplier) return orig_validate2.call(this, value);
		return frappe.db.exists("Contact", typed).then((ex) => {
			if (ex) return orig_validate2.call(this, value);
			const keep = row.email_id || "";
			return frappe.xcall("bigdaddy_hospitality.procurement.enhancements.quick_supplier_contact",
				{ supplier: row.supplier, contact_name: typed, email_id: keep }).then((r) => {
				frappe.utils.add_link_title && frappe.utils.add_link_title("Contact", r.contact, r.full_name);
				const mail = keep || r.email_id || "";
				if (mail) setTimeout(() => frappe.model.set_value(row.doctype, row.name, "email_id", mail), 400); // after ERPNext fetches the contact's e-mail
				return r.contact;
			});
		}).catch(() => orig_validate2.call(this, value));
	};

	C.link_options = function (control) {
		let out = (prev && prev(control)) || [];
		const f = F();
		if (f && f.quick_item && is_rfq_supplier(control)) {
			const term = ((control.$input && control.$input.val()) || "").trim();
			const t = term.length >= 2 ? term : "";
			const mine = [];
			if (frappe.model.can_create("Supplier")) {
				mine.push(opt("bd_full_supplier__link_option", t ? __("Add \"{0}\" on the full supplier form", [t]) : __("Add supplier on the full form"), () => full_form(control, t)));
			}
			if (t) mine.push(opt(KEY, f.track_tasks ? __("Quick add \"{0}\"", [t]) : __("Quick add \"{0}\" (needs approval)", [t]), () => quick_supplier(control, t)));
			out = out.concat(mine);
			setTimeout(() => to_top(control), 0);
		}
		return out;
	};
})();


// ---- RFQ suppliers: e-mail all / none at once; how many will be e-mailed; warning when e-mail is not set up ----
(function () {
	const on = () => frappe.boot.bd_features && frappe.boot.bd_features.enabled;
	let ready = null;
	function count(frm) {
		const rows = (frm.doc.suppliers || []).filter((r) => r.supplier);
		const mail = rows.filter((r) => r.send_email);
		const no_id = mail.filter((r) => !r.email_id).map((r) => r.supplier_name || r.supplier);
		let txt = rows.length ? __("{0} of {1} suppliers will be e-mailed.", [mail.length, rows.length]) : "";
		if (no_id.length) txt += " " + __("No e-mail address for: {0}.", [no_id.join(", ")]);
		if (ready === false && mail.length) txt += " " + __("E-mail is not set up on this system yet; the RFQ can still be submitted and sent by WhatsApp.");
		frm.set_df_property("suppliers", "description", frappe.utils.escape_html(txt));
	}
	function buttons(frm) {
		const g = frm.fields_dict.suppliers && frm.fields_dict.suppliers.grid;
		if (!g || frm.doc.docstatus === 2) return;
		g.wrapper.find(".bd-mail-all").remove();
		const set = (v) => {
			const picked = g.get_selected_children ? g.get_selected_children() : [];
			((picked && picked.length) ? picked : (frm.doc.suppliers || [])).forEach((r) => {
				if (r.supplier) frappe.model.set_value(r.doctype, r.name, "send_email", v);
			});
			setTimeout(() => count(frm), 100);
		};
		const relabel = () => {
			const n = (g.get_selected_children ? g.get_selected_children() : []).length;
			const label = (v, text) => {
				const b = g.wrapper.find(`.bd-mail-all[data-v="${v}"]`), l = b.find(".es-button__label");
				(l.length ? l : b).text(text);
			};
			label(1, n ? __("E-mail selected ({0})", [n]) : __("E-mail all suppliers"));
			label(0, n ? __("No e-mail for selected") : __("E-mail none"));
		};
		g.wrapper.off("change.bdmail").on("change.bdmail", ".grid-row-check", () => setTimeout(relabel, 0));
		// same row and same look as "Add row"
		const row = g.wrapper.find(".grid-footer .grid-buttons").first();
		const add = row.find(".grid-add-row").first();
		if (!row.length || !add.length) return;
		[[1, __("E-mail all suppliers")], [0, __("E-mail none")]].forEach(([v, label]) => {
			const b = add.clone(false).removeClass("grid-add-row hidden").addClass("bd-mail-all").attr("data-v", v);
			b.find(".es-button__label").length ? b.find(".es-button__label").text(label) : b.text(label);
			b.on("click", (e) => { e.preventDefault(); set(v); });
			row.append(b);
		});
		relabel();
	}
	frappe.ui.form.on("Request for Quotation", {
		refresh(frm) {
			if (!on()) return;
			const go = () => { buttons(frm); count(frm); };
			if (ready === null) frappe.xcall("bigdaddy_hospitality.procurement.enhancements.rfq_email_ready").then((r) => { ready = !!(r && r.ready); go(); }).catch(go);
			else go();
		},
	});
	frappe.ui.form.on("Request for Quotation Supplier", {
		send_email: (frm) => count(frm),
		email_id(frm, cdt, cdn) {
			count(frm);
			const r = locals[cdt][cdn];
			if (r.supplier && r.email_id) {
				const typed = r.email_id;
				frappe.xcall("bigdaddy_hospitality.procurement.enhancements.quick_supplier_email", { supplier: r.supplier, email_id: typed, contact: r.contact || null })
					.then((res) => {
						if (res && res.contact && !r.contact) {
							frappe.utils.add_link_title && frappe.utils.add_link_title("Contact", res.contact, res.full_name);
							frappe.model.set_value(cdt, cdn, "contact", res.contact).then(() => { if (r.email_id !== typed) frappe.model.set_value(cdt, cdn, "email_id", typed); });
						}
					}).catch(() => {});
			}
		}, supplier: (frm) => setTimeout(() => count(frm), 300),
		suppliers_add: (frm) => count(frm), suppliers_remove: (frm) => count(frm),
	});
})();


// ---- Supplier approval: banner and Approve / Reject on the supplier ----
(function () {
	const M = "bigdaddy_hospitality.procurement.suppliers.approve_supplier";
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	window.bd_supplier_decide = function (name, decision, done) {
		const go = (remarks) => frappe.xcall(M, { supplier: name, decision, remarks }).then(() => {
			frappe.show_alert({ message: decision === "Approve" ? __("Supplier approved") : __("Supplier rejected"), indicator: decision === "Approve" ? "green" : "red" });
			done && done();
		});
		if (decision === "Approve") return go("");
		frappe.prompt({ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason for rejecting"), reqd: 1 }, (v) => go(v.remarks),
			__("Reject supplier"), __("Reject"));
	};
	frappe.ui.form.on("Supplier", {
		refresh(frm) {
			const st = frm.doc.bd_approval_status;
			if (!st || frm.is_new()) return;
			const who = frm.doc.bd_approved_by ? frappe.user.full_name(frm.doc.bd_approved_by) : "";
			const when = frm.doc.bd_approved_on ? frappe.datetime.str_to_user(frm.doc.bd_approved_on).slice(0, 16) : "";
			if (st === "Pending Approval") {
				frm.set_intro(esc(__("Added by {0}{1} on {2}. Waiting for the Purchase Head's approval: it can be invited to quote, but no purchase order until approved.",
					[frappe.user.full_name(frm.doc.owner), frm.doc.bd_added_from ? ` (${frm.doc.bd_added_from})` : "", frappe.datetime.str_to_user(frm.doc.creation).slice(0, 16)])), "orange");
				if (frappe.boot.bd_features && frappe.boot.bd_features.track_tasks) {
					frm.add_custom_button(__("Approve supplier"), () => window.bd_supplier_decide(frm.doc.name, "Approve", () => frm.reload_doc())).addClass("btn-primary");
					frm.add_custom_button(__("Reject"), () => window.bd_supplier_decide(frm.doc.name, "Reject", () => frm.reload_doc()));
				}
			} else if (st === "Rejected") {
				frm.set_intro(esc(__("Rejected by {0} on {1}{2}", [who, when, frm.doc.bd_approval_remarks ? `: ${frm.doc.bd_approval_remarks}` : ""])), "red");
			}
		},
	});
})();


// ---- RFQ Terms: several terms templates at once; their text is put together in Terms and Conditions ----
(function () {
	const on = () => frappe.boot.bd_features && frappe.boot.bd_features.enabled;
	const plain = (h) => frappe.utils.html2text(h || "").replace(/\s+/g, " ").trim();
	function rebuild(frm) {
		const names = (frm.doc.bd_terms || []).map((r) => r.terms).filter(Boolean);
		const edited = frm.__bd_terms_built != null && plain(frm.doc.terms) && plain(frm.doc.terms) !== frm.__bd_terms_built;
		const apply = () => {
			if (!names.length) { frm.set_value("terms", ""); frm.__bd_terms_built = ""; return; }
			frappe.db.get_list("Terms and Conditions", { filters: { name: ["in", names] }, fields: ["name", "terms"], limit: 50 }).then((rows) => {
				const by = Object.fromEntries(rows.map((r) => [r.name, r.terms || ""]));
				const html = names.map((n, i) => `<p><b>${i + 1}. ${frappe.utils.escape_html(n)}</b></p>${by[n] || ""}`).join("");
				frm.set_value("terms", html).then(() => setTimeout(() => (frm.__bd_terms_built = plain(frm.doc.terms)), 300));
			});
		};
		// no Yes/No box (client, 28 Nov): picking templates always rebuilds the text. The editor reformats the built text
		// (e.g. "1. ..." into a list), so "edited" can be true without a hand edit; it only adds a note.
		apply();
		if (edited) frappe.show_alert({ message: __("Terms and Conditions rebuilt from the selected templates"), indicator: "blue" });
	}
	frappe.ui.form.on("Request for Quotation", {
		setup(frm) {
			frm.set_query("bd_terms", () => ({ filters: { buying: 1, disabled: 0 } }));
		},
		refresh(frm) {
			if (!on()) return;
			if (frm.__bd_terms_built == null) frm.__bd_terms_built = (frm.doc.bd_terms || []).length ? plain(frm.doc.terms) : null;
		},
		bd_terms(frm) { if (on() && frm.doc.docstatus === 0) rebuild(frm); },
	});
	// picking / removing a template in the field fires these on the child table
	const soon = (frm) => { if (!on() || frm.doc.docstatus !== 0) return; clearTimeout(frm.__bd_terms_t); frm.__bd_terms_t = setTimeout(() => rebuild(frm), 150); };
	frappe.ui.form.on("BD Selected Terms", { bd_terms_add: soon, bd_terms_remove: soon, terms: soon });
})();


// ---- One line per item on requisitions and RFQs: picking an item already on another line is refused ----
(function () {
	const on = () => frappe.boot.bd_features && frappe.boot.bd_features.enabled;
	function check(frm, cdt, cdn) {
		if (!on()) return;
		const r = locals[cdt][cdn];
		if (!r || !r.item_code) return;
		const other = (frm.doc.items || []).find((x) => x.name !== r.name && x.item_code === r.item_code);
		if (!other) return;
		frappe.msgprint({ title: __("Item repeated"), indicator: "orange",
			message: __("{0} is already on line {1}. An item can be added only once: change the quantity on line {1} instead.",
				[`<b>${frappe.utils.escape_html(r.item_name || r.item_code)}</b>`, other.idx]) });
		frappe.model.set_value(cdt, cdn, "item_code", "");
	}
	frappe.ui.form.on("Material Request Item", { item_code: check });
	frappe.ui.form.on("Request for Quotation Item", { item_code: check });
})();


// ---- RFQ Terms and Conditions editor: only Insert link and Insert image in its toolbar (client, 28 Nov) ----
(function () {
	const C = frappe.ui.form.ControlTextEditor;
	if (!C || C.prototype.__bd_terms_toolbar) return;
	C.prototype.__bd_terms_toolbar = true;
	const LIMITED = { "Request for Quotation": ["terms"] };
	const base = C.prototype.get_toolbar_options;
	C.prototype.get_toolbar_options = function () {
		const dt = this.doctype || (this.frm && this.frm.doctype);
		return (LIMITED[dt] || []).includes(this.df && this.df.fieldname) ? [["link", "image"]] : base.apply(this, arguments);
	};
})();


// ---- RFQ shipping company: billing stays with the RFQ company, goods may go to another group company (28 Nov) ----
(function () {
	const on = () => frappe.boot.bd_features && frappe.boot.bd_features.enabled;
	const ship_company = (frm) => frm.doc.bd_shipping_company || frm.doc.company;
	function ship_query(frm) {
		if (!frm.fields_dict.bd_shipping_company) return;
		frm.set_query("shipping_address", () => ({
			query: "frappe.contacts.doctype.address.address.address_query",
			filters: { link_doctype: "Company", link_name: ship_company(frm) },
		}));
	}
	frappe.ui.form.on("Request for Quotation", {
		onload(frm) {
			if (!on() || !frm.fields_dict.bd_shipping_company) return;
			if (!frm.doc.bd_shipping_company && frm.doc.company) frm.doc.bd_shipping_company = frm.doc.company;
		},
		refresh(frm) {
			if (!on()) return;
			setTimeout(() => ship_query(frm), 0); // after ERPNext's own query (RFQ company only)
		},
		company(frm) {
			// a new company: ERPNext puts that company's addresses in billing and shipping; shipping follows it
			if (on() && frm.fields_dict.bd_shipping_company) frm.set_value("bd_shipping_company", frm.doc.company);
		},
		bd_shipping_company(frm) {
			if (!on()) return;
			ship_query(frm);
			const co = frm.doc.bd_shipping_company;
			if (!co) return frm.set_value("bd_shipping_company", frm.doc.company);
			frappe.xcall("erpnext.setup.doctype.company.company.get_billing_shipping_address", {
				name: co, shipping_address: frm.doc.shipping_address,
			}).then((r) => {
				const addr = r && (r.shipping_address || r.primary_address);
				if (addr !== frm.doc.shipping_address) frm.set_value("shipping_address", addr || "");
				if (!addr) frappe.show_alert({ message: __("{0} has no address yet: add one to ship there", [co]), indicator: "orange" });
			});
		},
	});
})();


// ---- RFQ Address & Contact: a Bill To and a Ship To card (company, address, GST details) (client, 28 Nov) ----
(function () {
	const on = () => frappe.boot.bd_features && frappe.boot.bd_features.enabled;
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	frappe.dom.set_style(`
.bd-addr{border:1px solid var(--border-color);border-radius:12px;padding:14px 16px;background:var(--card-bg);margin:2px 0 6px}
.bd-addr .hd{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px}
.bd-addr .co{font-weight:600;color:var(--text-color)}
.bd-addr .tag{flex:none;font-size:var(--text-xs);padding:2px 9px;border-radius:999px;background:var(--bg-gray);color:var(--text-muted)}
.bd-addr .tag.diff{background:var(--bg-blue);color:var(--text-on-blue)}
.bd-addr .ad{color:var(--text-muted);font-size:var(--text-sm);line-height:1.6}
.bd-addr .gst{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px 16px;margin-top:12px;padding-top:12px;border-top:1px solid var(--border-color)}
.bd-addr .gst div{min-width:0}
.bd-addr .gst small{display:block;color:var(--text-muted);font-size:var(--text-xs);margin-bottom:2px}
.bd-addr .gst b{display:block;font-weight:500;color:var(--text-color);font-size:var(--text-sm);overflow:hidden;text-overflow:ellipsis}
.bd-addr.empty{border-style:dashed;color:var(--text-muted);font-size:var(--text-sm);background:transparent}`, "bd-rfq-address-cards");

	// the address template's HTML as plain lines (no empty lines, no tags)
	const lines = (html) => {
		const text = (html || "").replace(/<br\s*\/?>/gi, "\n").replace(/<\/p>/gi, "\n");
		const body = new DOMParser().parseFromString(text, "text/html").body; // inert: nothing in it runs or loads
		return (body.textContent || "").split("\n").map((l) => l.trim()).filter(Boolean);
	};
	const state = (st, gstin) => (st ? st + (gstin && /^\d{2}/.test(gstin) ? ` (${gstin.slice(0, 2)})` : "") : "");
	function card(company, address, display, items, tag) {
		if (!address) return `<div class="bd-addr empty">${esc(__("Pick an address above"))}</div>`;
		const ad = lines(display).map(esc).join("<br>");
		const gst = items.filter(([, v]) => v).map(([k, v]) => `<div><small>${esc(k)}</small><b title="${esc(v)}">${esc(v)}</b></div>`).join("");
		return `<div class="bd-addr"><div class="hd"><span class="co">${esc(company || "")}</span>${tag || ""}</div>
			<div class="ad">${ad || esc(address)}</div>${gst ? `<div class="gst">${gst}</div>` : ""}</div>`;
	}
	function render(frm) {
		if (!on() || !frm.fields_dict.bd_bill_to_card) return;
		const d = frm.doc, ship_co = d.bd_shipping_company || d.company;
		frm.fields_dict.bd_bill_to_card.$wrapper.html(card(d.company, d.billing_address, d.billing_address_display, [
			[__("GSTIN"), d.bd_billing_gstin], [__("GST State"), state(d.bd_billing_gst_state, d.bd_billing_gstin)], [__("PAN"), d.bd_company_pan]]));
		const tag = d.shipping_address && d.shipping_address === d.billing_address ? `<span class="tag">${esc(__("Same as billing"))}</span>`
			: ship_co !== d.company ? `<span class="tag diff">${esc(__("Different company"))}</span>` : "";
		frm.fields_dict.bd_ship_to_card && frm.fields_dict.bd_ship_to_card.$wrapper.html(card(ship_co, d.shipping_address,
			d.shipping_address_display, [[__("GSTIN"), d.bd_shipping_gstin], [__("GST State"), state(d.bd_shipping_gst_state, d.bd_shipping_gstin)]], tag));
	}
	const soon = (frm) => { clearTimeout(frm.__bd_addr_t); frm.__bd_addr_t = setTimeout(() => render(frm), 80); };
	const h = {
		refresh: soon,
		onload(frm) { // a new RFQ gets its company as a default: the fetch only runs when the company changes
			if (on() && frm.fields_dict.bd_billing_company && frm.doc.company && !frm.doc.bd_billing_company) {
				frm.doc.bd_billing_company = frm.doc.company;
			}
		},
	};
	["company", "bd_shipping_company", "billing_address", "shipping_address", "billing_address_display", "shipping_address_display",
		"bd_billing_gstin", "bd_billing_gst_state", "bd_company_pan", "bd_shipping_gstin", "bd_shipping_gst_state"].forEach((f) => (h[f] = soon));
	frappe.ui.form.on("Request for Quotation", h);
})();


// ---- WhatsApp send (RFQ and tender buttons): the supplier's numbers are used automatically (28 Nov) ----
// r = {text, phones: [{number, label}], supplier_name}. One number: WhatsApp opens at once. Several (Primary and
// Secondary WhatsApp, contact numbers): pick one or send to each. None: type it, and it can be kept on the supplier.
(function () {
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const pretty = (n) => (n.length === 12 && n.startsWith("91") ? `+91 ${n.slice(2, 7)} ${n.slice(7)}` : `+${n}`);
	const wa = (n, text) => window.open(`https://wa.me/${n}?text=${encodeURIComponent(text)}`, "_blank", "noopener");
	frappe.dom.set_style(`
.bd-wa-list{display:flex;flex-direction:column;gap:8px}
.bd-wa-row{display:flex;align-items:center;gap:12px;border:1px solid var(--border-color);border-radius:10px;padding:10px 12px}
.bd-wa-row .n{flex:1;min-width:0}.bd-wa-row .n b{display:block;font-weight:500;color:var(--text-color)}
.bd-wa-row .n small{color:var(--text-muted)}
.bd-wa-row .go{display:inline-flex;align-items:center;gap:6px;background:#25D366;color:#fff;border:0;border-radius:999px;padding:5px 14px;font-size:var(--text-sm)}
.bd-wa-row .go:hover{background:#1ebe5b}.bd-wa-row .go.sent{background:var(--bg-gray);color:var(--text-muted)}
.bd-wa-note{color:var(--text-muted);font-size:var(--text-sm);margin-bottom:10px}`, "bd-wa-send");
	window.bd_whatsapp_send = function (r, supplier) {
		const phones = (r.phones && r.phones.length ? r.phones : r.phone ? [{ number: String(r.phone).replace(/\D/g, ""), label: "" }] : []);
		if (phones.length === 1) return wa(phones[0].number, r.text);
		if (phones.length > 1) {
			const d = new frappe.ui.Dialog({ title: __("Send to {0} on WhatsApp", [r.supplier_name || supplier]), fields: [{ fieldname: "list", fieldtype: "HTML" }] });
			d.fields_dict.list.$wrapper.html(`<div class="bd-wa-note">${esc(__("This supplier has more than one number. Send to one, or to each in turn."))}</div>
				<div class="bd-wa-list">${phones.map((p, i) => `<div class="bd-wa-row"><span class="n"><b>${esc(pretty(p.number))}</b><small>${esc(p.label || "")}</small></span>
				<button type="button" class="go" data-i="${i}">${esc(__("Send"))}</button></div>`).join("")}</div>`);
			d.fields_dict.list.$wrapper.on("click", ".go", (e) => {
				const p = phones[+e.currentTarget.dataset.i];
				wa(p.number, r.text);
				$(e.currentTarget).addClass("sent").text(__("Opened"));
			});
			return d.show();
		}
		frappe.prompt([
			{ fieldname: "phone", fieldtype: "Data", options: "Phone", reqd: 1, label: __("WhatsApp number of {0}", [r.supplier_name || supplier]) },
			{ fieldname: "keep", fieldtype: "Check", default: 1, label: __("Save it as the supplier's WhatsApp number") },
		], (v) => {
			const n = (v.phone || "").replace(/\D/g, "");
			wa(n.length === 10 ? "91" + n : n, r.text);
			if (v.keep && supplier) {
				frappe.xcall("bigdaddy_hospitality.procurement.enhancements.save_supplier_whatsapp", { supplier, number: v.phone })
					.then((saved) => saved && frappe.show_alert({ message: __("Saved on {0}", [r.supplier_name || supplier]), indicator: "green" }));
			}
		}, __("No WhatsApp number on the supplier"), __("Open WhatsApp"));
	};
})();
