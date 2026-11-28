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
