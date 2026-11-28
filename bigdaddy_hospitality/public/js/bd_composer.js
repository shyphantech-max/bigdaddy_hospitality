// E-mail composer (New Email on any document): Frappe reads the Email Account list for the signature, which users
// without Email Account access (purchase staff and most others) may not do, so they got "Insufficient Permission
// for Email Account". Same lookup and behaviour as Frappe's get_signature, through a server method.
(function () {
	const C = frappe.views && frappe.views.CommunicationComposer;
	if (!C || C.prototype.__bd_signature) return;
	C.prototype.__bd_signature = true;
	C.prototype.get_signature = async function (sender_email) {
		let signature = frappe.boot.user.email_signature;
		if (!signature) {
			let acc = {};
			try {
				acc = (await frappe.xcall("bigdaddy_hospitality.overrides.composer.composer_signature",
					{ sender_email: sender_email || null })) || {};
			} catch (e) {
				acc = {}; // no signature rather than a blocked composer
			}
			signature = acc.signature;
			if (!sender_email && acc.email_id && this.user_email_accounts && this.user_email_accounts.includes(acc.email_id)) {
				this.dialog.set_value("sender", acc.email_id);
			}
		}
		if (!signature && this.__bd_html_sig) {
			// HTML e-mail (RFQ template) and nobody set one (User > Email Signature): a proper signature from the
			// profile and the document's company. Not in the rich-text editor, which cannot keep its layout.
			try {
				signature = await frappe.xcall("bigdaddy_hospitality.overrides.composer.default_signature",
					{ company: (this.doc && this.doc.company) || null });
			} catch (e) {
				signature = "";
			}
		}
		if (!signature) return "";
		if (!frappe.utils.is_html(signature)) signature = signature.replace(/\n/g, "<br>");
		return "<br>" + signature;
	};
})();

// New Email on these documents: their default template (DocType > Default Email Template) is filled in straight
// away instead of Frappe's "use this template?" banner (client, 28 Nov). Replies keep the banner-free reply text.
(function () {
	const C = frappe.views && frappe.views.CommunicationComposer;
	if (!C || C.prototype.__bd_auto_template || !C.prototype.show_template_banner) return;
	C.prototype.__bd_auto_template = true;
	const AUTO = ["Request for Quotation"];
	const METHOD = "frappe.email.doctype.email_template.email_template.get_email_template"; // our override
	function render(c, name) {
		return frappe.xcall(METHOD, { template_name: name, doc: c.doc, sender: c.dialog.get_value("sender") || "",
			recipients: c.dialog.get_value("recipients") || "", supplier: c.__bd_supplier || "" });
	}
	// the template's own closing ("Regards, <name>, <company>") when the sender's signature follows anyway
	const CLOSING = /<p[^>]*>\s*Regards,\s*<br\s*\/?>[\s\S]*?<\/p>\s*$/i;
	// the signature as written in the rich-text editor: one <p> per line and empty lines at the top. E-mail apps
	// (and the preview) put a blank line between paragraphs, so lines sit together and only one gap stays above.
	function tidy_signature(html) {
		if (!has_text(html)) return "";
		const doc = new DOMParser().parseFromString(html, "text/html"); // inert: nothing in it runs or loads
		const root = doc.body;
		const empty = (n) => n && ((n.nodeType === 3 && !n.textContent.trim()) || (n.nodeType === 1 && n.tagName === "BR")
			|| (n.nodeType === 1 && ["P", "DIV"].includes(n.tagName) && !n.textContent.trim() && !n.querySelector("img,table")));
		const strip = (el) => {
			while (el.firstChild && empty(el.firstChild)) el.removeChild(el.firstChild);
			while (el.lastChild && empty(el.lastChild)) el.removeChild(el.lastChild);
		};
		let box = root;
		strip(box);
		while (box.childNodes.length === 1 && box.firstChild.nodeType === 1 && box.firstChild.tagName === "DIV") {
			box = box.firstChild; // e.g. <div class="ql-editor read-mode"> around the lines
			strip(box);
		}
		root.querySelectorAll("p").forEach((el) => { if (!el.style.margin) el.style.margin = "0"; });
		return `<div style="margin-top:20px">${root.innerHTML}</div>`;
	}
	const has_text = (html) => !!frappe.utils.html2text(html || "").trim();
	const body = (c, r) => (c.__bd_signed ? r.message.replace(CLOSING, "") : r.message);
	// what an earlier auto-fill left in a restored draft (Frappe brings back the last unsent text when reopened)
	const OURS = /to quote for the items below|against Request for Quotation/i;
	async function fill(c, name) {
		if (c.__bd_filled) return;
		c.__bd_filled = true;
		const r = await render(c, name);
		if (!r) return;
		c.__bd_html_sig = !!r.use_html;
		const rest = tidy_signature((await c.get_signature(c.dialog.get_value("sender") || undefined)) || ""); // the signature only
		const draft = frappe.utils.html2text(c.get_email_content() || "").replace(frappe.utils.html2text(rest), "").trim();
		if (draft && !OURS.test(draft)) return; // a message written by hand: keep it ("Use template" is still there)
		c.__bd_signed = has_text(rest);
		if (r.use_html) {
			c.dialog.set_df_property("use_html", "hidden", 0);
			await c.dialog.set_value("use_html", 1);
			c.dialog.fields_dict.content.set_value(""); // no stale rich-text copy behind the HTML message
		}
		r.message = body(c, r);
		await c.set_email_content(r.message + rest);
		c.dialog.fields_dict.subject.set_value(r.subject);
		c.dialog.fields_dict.email_template.set_input(name);
		c.__bd_tpl = { name, message: c.get_email_content().slice(0, c.get_email_content().length - rest.length), subject: r.subject };
		follow_recipients(c);
		if (c.dialog.get_value("use_html")) preview(c, true);
		supplier_picker(c);
	}

	// HTML e-mail: show it as the supplier will see it; "Edit HTML" brings back the code editor
	// fits the composer's message area (fixed-height window) and scrolls inside, so nothing below is covered
	frappe.dom.set_style(`
.email-composer-message-area [data-slot="html_content"]:has(.bd-mail-pv){display:flex;flex-direction:column;flex:1;min-height:0}
.email-composer-message-area:has(.bd-mail-pv) > [data-slot="content"]:has(> .hide-control){display:none}
.email-composer-message-area:has(.bd-pv-on){padding-top:12px}
.bd-pv-on{display:flex;flex-direction:column;flex:1;min-height:0}
.bd-mail-pv{display:flex;flex-direction:column;border:1px solid var(--border-color);border-radius:10px;overflow:hidden;background:#fff}
.bd-pv-on > .bd-mail-pv{flex:1;min-height:0}
.bd-mail-pv-bar{flex:none;display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 12px;
 background:var(--subtle-fg,var(--control-bg));border-bottom:1px solid var(--border-color);font-size:var(--text-sm);color:var(--text-muted)}
.bd-mail-pv-bar a{cursor:pointer;color:var(--text-color);font-weight:500;white-space:nowrap}
.bd-mail-pv iframe{display:block;flex:1;min-height:0;width:100%;border:0;background:#fff}
.bd-pv-on > .form-group{display:none}
.frappe-control:not(.bd-pv-on) > .bd-mail-pv{margin:0 0 8px;border-radius:8px}
.frappe-control:not(.bd-pv-on) > .bd-mail-pv iframe{display:none}
.frappe-control:not(.bd-pv-on) > .bd-mail-pv .bd-mail-pv-bar{border-bottom:0}`, "bd-mail-preview");
	function draw(c) {
		const f = c.dialog.fields_dict.html_content, frame = f && f.$wrapper.find(".bd-mail-pv iframe")[0];
		if (!frame) return;
		// no scripts run in the preview (sandbox); it fills the message area and scrolls inside
		frame.srcdoc = `<!doctype html><html><head><meta charset="utf-8"><style>body{margin:16px 18px;font:14px/1.55 -apple-system,
			BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:#1f272e}p{margin:0 0 12px}table{max-width:100%}
			body>:first-child{margin-top:0}</style></head><body>${c.get_email_content()}</body></html>`;
	}
	function preview(c, on) {
		const f = c.dialog.fields_dict.html_content;
		if (!f) return;
		let $pv = f.$wrapper.children(".bd-mail-pv");
		if (!$pv.length) {
			$pv = $(`<div class="bd-mail-pv"><div class="bd-mail-pv-bar"><span>${__("Preview: as the supplier will see it")}</span>
				<a class="bd-mail-pv-edit"></a></div><iframe sandbox title="${__("E-mail preview")}"></iframe></div>`);
			f.$wrapper.prepend($pv);
			$pv.on("click", ".bd-mail-pv-edit", () => preview(c, !f.$wrapper.hasClass("bd-pv-on")));
		}
		f.$wrapper.toggleClass("bd-pv-on", on);
		$pv.find(".bd-mail-pv-edit").text(on ? __("Edit HTML") : __("Show preview"));
		if (on) draw(c);
	}
	// To changed while the template text is untouched: render it again for the supplier now addressed
	function follow_recipients(c) {
		const f = c.dialog.fields_dict.recipients;
		if (!f || f.__bd_follow) return;
		f.__bd_follow = true;
		const prev = f.df.onchange;
		f.df.onchange = function () {
			if (prev) prev.apply(this, arguments);
			if (c.__bd_picking) return;
			if (c.__bd_bulk) { // To edited: still one e-mail per supplier, to their addresses left in To
				const t = bulk_targets(c);
				if (t) return set_bulk(c, t);
				set_bulk(c, null); // an address that is no supplier's, or To emptied: a normal e-mail again
				c.$composer && c.$composer.find(".bd-sup-sel").val("");
			}
			// typed another address: the picked supplier no longer applies unless the address is still one of theirs
			const to = String(c.dialog.get_value("recipients") || "").toLowerCase();
			if (c.__bd_supplier && !(c.__bd_supplier_emails || []).some((e) => to.includes(e.toLowerCase()))) {
				c.__bd_supplier = null;
				c.$composer && c.$composer.find(".bd-sup-sel").val("");
			}
			clearTimeout(c.__bd_tpl_t);
			c.__bd_tpl_t = setTimeout(() => rerender(c), 300);
		};
	}
	async function rerender(c) {
		const t = c.__bd_tpl, now = c.get_email_content();
		if (!t) return;
		if (!now.startsWith(t.message)) { // edited by hand: leave it
			return frappe.show_alert({ message: __("The message was edited, so it was not changed for this supplier"), indicator: "orange" });
		}
		const r = await render(c, t.name);
		if (r) r.message = body(c, r);
		if (!r || r.message === t.message) return;
		const rest = now.slice(t.message.length);
		await c.set_email_content(r.message + rest);
		if (c.dialog.get_value("subject") === t.subject) c.dialog.fields_dict.subject.set_value(r.subject);
		c.__bd_tpl = { name: t.name, message: c.get_email_content().slice(0, c.get_email_content().length - rest.length), subject: r.subject };
		const f = c.dialog.fields_dict.html_content;
		if (f && f.$wrapper.hasClass("bd-pv-on")) draw(c);
	}

	// Supplier picker above To: every e-mail of every supplier on the RFQ; picking one addresses the mail to it
	frappe.dom.set_style(`
.bd-sup-row{display:flex;align-items:center;gap:10px;padding:8px 16px;border-bottom:1px solid var(--border-color)}
.bd-sup-row .bd-sup-l{flex:none;color:var(--text-muted);font-size:var(--text-sm);min-width:56px}
.bd-sup-row select{flex:1;min-width:0;height:30px;border:1px solid var(--border-color);border-radius:8px;background:var(--control-bg);
 color:var(--text-color);font-size:var(--text-sm);padding:0 10px}
.bd-sup-row .bd-sup-n{flex:none;color:var(--text-muted);font-size:var(--text-xs)}`, "bd-supplier-picker");
	// "All suppliers": Send gives each supplier their own e-mail (to their address only), rendered for them
	// per supplier, their addresses that are in To; null when To holds an address of nobody on the RFQ
	function bulk_targets(c) {
		const list = c.__bd_list || [];
		const to = [].concat(c.dialog.get_value("recipients") || []).flatMap((x) => String(x).split(",")).map((x) => x.trim().toLowerCase()).filter(Boolean);
		const known = new Set(list.flatMap((s) => s.emails.map((e) => e.email.toLowerCase())));
		if (!to.length || to.some((x) => !known.has(x))) return null;
		const t = list.map((s) => ({ supplier: s.supplier, supplier_name: s.supplier_name,
			emails: s.emails.map((e) => e.email).filter((e) => to.includes(e.toLowerCase())) })).filter((s) => s.emails.length);
		return t.length ? t : null;
	}
	function set_bulk(c, targets) {
		c.__bd_bulk = targets && targets.length ? targets : null;
		// the composer's visible Send button (Frappe moves the dialog's own one out of sight)
		const btn = c.$composer && c.$composer.find(".email-composer-send-btn");
		if (btn && btn.length) {
			const label = c.__bd_bulk ? __("Send {0} e-mails", [c.__bd_bulk.length]) : __("Send");
			if (frappe.ui.button && frappe.ui.button.dress) frappe.ui.button.dress(btn, { label, variant: "solid" });
			else btn.text(label);
		}
		c.$composer && c.$composer.find(".bd-sup-n").text(c.__bd_bulk ? __("each supplier gets their own e-mail") : "");
	}
	const ask = (msg) => new Promise((ok) => frappe.confirm(msg, () => ok(true), () => ok(false)));
	async function bulk_send(c, v, atts, print_format, letterhead) {
		const targets = c.__bd_bulk, t = c.__bd_tpl, now = c.get_email_content();
		const untouched = !!t && now.startsWith(t.message);
		if (!untouched && !(await ask(__("The message was edited by hand, so it cannot be personalised. Send this same text to each of the {0} suppliers separately?", [targets.length])))) {
			return c.dialog.show();
		}
		const rest = untouched ? now.slice(t.message.length) : "";
		const sent = [], failed = [];
		frappe.dom.freeze(__("Sending {0} e-mails ...", [targets.length]));
		try {
			for (const x of targets) {
				let subject = v.subject, content = now;
				if (untouched) {
					const r = await frappe.xcall(METHOD, { template_name: t.name, doc: c.doc, sender: v.sender || "", recipients: x.emails.join(", "), supplier: x.supplier });
					content = body(c, r) + rest;
					if (v.subject === t.subject) subject = r.subject;
				}
				try {
					await frappe.xcall("frappe.core.doctype.communication.email.make", {
						recipients: x.emails.join(", "), cc: v.cc, bcc: v.bcc, subject, content, doctype: c.doc.doctype, name: c.doc.name,
						send_email: 1, print_format: v.attach_document_print ? print_format || "" : null, sender: v.sender,
						sender_full_name: v.sender ? frappe.user.full_name() : undefined, email_template: v.email_template,
						attachments: atts, read_receipt: v.send_read_receipt, print_letterhead: letterhead ? c.is_print_letterhead_checked() : 0,
						letterhead: letterhead || null, print_language: v.print_language, raw_html: v.use_html,
					});
					sent.push(x);
				} catch (e) {
					failed.push(x);
					break; // the same problem (e.g. no outgoing e-mail account) would stop the others too
				}
			}
		} finally {
			frappe.dom.unfreeze();
		}
		const esc = frappe.utils.escape_html;
		const left = targets.filter((x) => !sent.includes(x));
		if (sent.length) {
			c.clear_cache();
			frappe.utils.play_sound("email");
		}
		c.frm && c.frm.reload_doc();
		frappe.msgprint({
			title: sent.length === targets.length ? __("E-mails sent") : __("E-mails sent: {0} of {1}", [sent.length, targets.length]),
			indicator: left.length ? "orange" : "green",
			message: (sent.length ? `<p>${esc(__("Sent, one e-mail each:"))}</p><ul>${sent.map((x) => `<li>${esc(x.supplier_name)} · ${esc(x.emails.join(", "))}</li>`).join("")}</ul>` : "")
				+ (left.length ? `<p>${esc(__("Not sent:"))}</p><ul>${left.map((x) => `<li>${esc(x.supplier_name)} · ${esc(x.emails.join(", "))}</li>`).join("")}</ul>` : ""),
		});
	}
	const send_email = C.prototype.send_email;
	C.prototype.send_email = function (btn, form_values, selected_attachments, print_html, print_format, letterhead) {
		if (!this.__bd_bulk) return send_email.apply(this, arguments);
		if (this.frm && !frappe.model.can_email(this.doc.doctype, this.frm)) {
			return frappe.msgprint(__("You are not allowed to send emails related to this document"));
		}
		this.dialog.hide();
		return bulk_send(this, form_values, selected_attachments, print_format, letterhead);
	};

	async function supplier_picker(c) {
		if (!c.$composer || c.$composer.find(".bd-sup-row").length) return;
		const rows = (c.doc.suppliers || []).filter((s) => s.supplier)
			.map((s) => ({ supplier: s.supplier, supplier_name: s.supplier_name, email_id: s.email_id }));
		if (!rows.length) return;
		const list = (await frappe.xcall("bigdaddy_hospitality.overrides.composer.rfq_supplier_emails", { suppliers: rows })) || [];
		const esc = frappe.utils.escape_html;
		const count = list.reduce((n, s) => n + s.emails.length, 0);
		const opts = list.map((s) => `<optgroup label="${esc(s.supplier_name)}">${s.emails.length
			? s.emails.map((e) => `<option value="${esc(e.email)}" data-s="${esc(s.supplier)}">${esc(e.email)}${e.label ? " · " + esc(e.label) : ""}</option>`).join("")
			: `<option disabled>${esc(__("no e-mail on this supplier"))}</option>`}</optgroup>`).join("");
		c.__bd_list = list;
		const with_mail = list.filter((s) => s.emails.length);
		const bulk = with_mail.length > 1 ? `<option value="__all__">${esc(__("All suppliers: one personalised e-mail each ({0})", [with_mail.length]))}</option>` : "";
		const $row = $(`<div class="bd-sup-row"><span class="bd-sup-l">${esc(__("Supplier"))}</span>
			<select class="bd-sup-sel"><option value="">${esc(__("Choose the supplier's e-mail..."))}</option>${bulk}${opts}</select>
			<span class="bd-sup-n">${esc(__("{0} addresses", [count]))}</span></div>`);
		c.$composer.find(".email-composer-recipients").prepend($row);
		$row.on("change", ".bd-sup-sel", async function () {
			const opt = this.selectedOptions[0];
			if (!opt || !opt.value) return set_bulk(c, null);
			if (opt.value === "__all__") {
				c.__bd_picking = true;
				c.__bd_supplier = null;
				// every address of every supplier, one chip each (an array replaces To; text would be added to it)
				const all = [...new Map(list.flatMap((s) => s.emails).map((e) => [e.email.toLowerCase(), e.email])).values()];
				await c.dialog.fields_dict.recipients.set_value(all);
				c.__bd_picking = false;
				set_bulk(c, bulk_targets(c));
				return rerender(c);
			}
			set_bulk(c, null);
			const sup = opt.dataset.s, s = list.find((x) => x.supplier === sup);
			c.__bd_picking = true;
			c.__bd_supplier = sup;
			c.__bd_supplier_emails = (s && s.emails.map((e) => e.email)) || [];
			await c.dialog.fields_dict.recipients.set_value([opt.value]); // replaces To
			c.__bd_picking = false;
			await rerender(c);
		});
		const only = list.flatMap((s) => s.emails);
		if (only.length === 1 && !(c.dialog.get_value("recipients") || []).length) $row.find(".bd-sup-sel").val(only[0].email).trigger("change");
	}
	// a restored draft brings its template name back, and then Frappe offers no template: fill once the values are in
	const set_values = C.prototype.set_values;
	C.prototype.set_values = async function () {
		const out = await set_values.apply(this, arguments);
		const t = this.frm && AUTO.includes(this.frm.doctype) && !this.is_a_reply
			&& (this.email_template || this.frm.meta.default_email_template);
		if (t) await fill(this, t);
		return out;
	};
	const banner = C.prototype.show_template_banner;
	C.prototype.show_template_banner = function (template_name) {
		if (this.frm && AUTO.includes(this.frm.doctype) && !this.is_a_reply) return fill(this, template_name);
		return banner.apply(this, arguments);
	};
})();

