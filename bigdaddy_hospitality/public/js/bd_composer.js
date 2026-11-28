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
	async function fill(c, name) {
		const r = await render(c, name);
		if (!r) return;
		const blank = !c.dialog.get_value("use_html") && c.dialog.fields_dict.content.quill?.getLength() <= 1;
		const rest = blank ? "" : c.get_email_content(); // the signature
		if (r.use_html) {
			c.dialog.set_df_property("use_html", "hidden", 0);
			await c.dialog.set_value("use_html", 1);
		}
		await c.set_email_content(r.message + rest);
		c.dialog.fields_dict.subject.set_value(r.subject);
		c.dialog.fields_dict.email_template.set_input(name);
		c.__bd_tpl = { name, message: c.get_email_content().slice(0, c.get_email_content().length - rest.length), subject: r.subject };
		follow_recipients(c);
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
				if (!r || r.message === t.message) return;
				const rest = now.slice(t.message.length);
				await c.set_email_content(r.message + rest);
				if (c.dialog.get_value("subject") === t.subject) c.dialog.fields_dict.subject.set_value(r.subject);
				c.__bd_tpl = { name: t.name, message: c.get_email_content().slice(0, c.get_email_content().length - rest.length), subject: r.subject };
			}, 300);
		};
	}
	const banner = C.prototype.show_template_banner;
	C.prototype.show_template_banner = function (template_name) {
		if (this.frm && AUTO.includes(this.frm.doctype) && !this.is_a_reply) return fill(this, template_name);
		return banner.apply(this, arguments);
	};
})();

