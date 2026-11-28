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
			recipients: c.dialog.get_value("recipients") || "" });
	}
	// the template's own closing ("Regards, <name>, <company>") when the sender's signature follows anyway
	const CLOSING = /<p>\s*Regards,\s*<br\s*\/?>[\s\S]*?<\/p>\s*$/i;
	const has_text = (html) => !!frappe.utils.html2text(html || "").trim();
	const body = (c, r) => (c.__bd_signed ? r.message.replace(CLOSING, "") : r.message);
	// what an earlier auto-fill left in a restored draft (Frappe brings back the last unsent text when reopened)
	const OURS = /to quote for the items below|against Request for Quotation/i;
	async function fill(c, name) {
		if (c.__bd_filled) return;
		c.__bd_filled = true;
		const r = await render(c, name);
		if (!r) return;
		const rest = (await c.get_signature(c.dialog.get_value("sender") || undefined)) || ""; // the sender's signature only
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
	}

	// HTML e-mail: show it as the supplier will see it; "Edit HTML" brings back the code editor
	frappe.dom.set_style(`
.bd-mail-pv{border:1px solid var(--border-color);border-radius:10px;overflow:hidden;background:#fff;margin-bottom:8px}
.bd-mail-pv-bar{display:flex;justify-content:space-between;align-items:center;padding:6px 12px;background:var(--subtle-fg,var(--control-bg));
 border-bottom:1px solid var(--border-color);font-size:var(--text-sm);color:var(--text-muted)}
.bd-mail-pv-bar a{cursor:pointer;color:var(--text-color);font-weight:500}
.bd-mail-pv iframe{display:block;width:100%;border:0;min-height:160px;max-height:520px;background:#fff}
.bd-pv-on > .form-group{display:none}
.frappe-control:not(.bd-pv-on) > .bd-mail-pv iframe{display:none}
.frappe-control:not(.bd-pv-on) > .bd-mail-pv{margin:0 0 8px;border-radius:8px}`, "bd-mail-preview");
	function draw(c) {
		const f = c.dialog.fields_dict.html_content, frame = f && f.$wrapper.find(".bd-mail-pv iframe")[0];
		if (!frame) return;
		frame.onload = () => {
			const h = frame.contentDocument && frame.contentDocument.body ? frame.contentDocument.body.scrollHeight : 300;
			frame.style.height = Math.min(Math.max(h + 24, 160), 520) + "px";
		};
		// no scripts run in the preview (sandbox); same origin only so its height can be read
		frame.srcdoc = `<!doctype html><html><head><meta charset="utf-8"><style>body{margin:14px 16px;font:14px/1.55 -apple-system,
			BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:#1f272e}table{max-width:100%}</style></head><body>${c.get_email_content()}</body></html>`;
	}
	function preview(c, on) {
		const f = c.dialog.fields_dict.html_content;
		if (!f) return;
		let $pv = f.$wrapper.children(".bd-mail-pv");
		if (!$pv.length) {
			$pv = $(`<div class="bd-mail-pv"><div class="bd-mail-pv-bar"><span>${__("Preview: as the supplier will see it")}</span>
				<a class="bd-mail-pv-edit"></a></div><iframe sandbox="allow-same-origin" title="${__("E-mail preview")}"></iframe></div>`);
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
			clearTimeout(c.__bd_tpl_t);
			c.__bd_tpl_t = setTimeout(async () => {
				const t = c.__bd_tpl, now = c.get_email_content();
				if (!t || !now.startsWith(t.message)) return; // edited by hand: leave it
				const r = await render(c, t.name);
				if (r) r.message = body(c, r);
				if (!r || r.message === t.message) return;
				const rest = now.slice(t.message.length);
				await c.set_email_content(r.message + rest);
				if (c.dialog.get_value("subject") === t.subject) c.dialog.fields_dict.subject.set_value(r.subject);
				c.__bd_tpl = { name: t.name, message: c.get_email_content().slice(0, c.get_email_content().length - rest.length), subject: r.subject };
				const f = c.dialog.fields_dict.html_content;
				if (f && f.$wrapper.hasClass("bd-pv-on")) draw(c);
			}, 300);
		};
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

