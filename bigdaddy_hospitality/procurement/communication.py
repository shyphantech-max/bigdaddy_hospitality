"""Standard e-mail templates and (disabled) e-mail Notifications for procurement events.

In-app notifications are already sent by the procurement code (Notification Log). The e-mail Notifications below
are created DISABLED: enable them after an outgoing Email Account is configured and the client approves the
wording. Each attaches the document's approved print format where useful. Documents are attached as PDFs, never
shared through public links. WhatsApp is click-to-chat from the forms (predefined text, no document links);
the WhatsApp Business API is a separate enhancement.
"""

import frappe

# E-mail building blocks (inline styles: e-mail apps ignore style sheets). Same look as the RFQ supplier e-mail.
P = '<p style="margin:0 0 12px">'
CO = "{{ frappe.db.get_value('Company', doc.company, 'bd_legal_name') or doc.company }}"
SIG = P + "Regards,<br>" + CO + "</p>"  # the closing; New Email drops it when the sender's signature follows
LINK = (P + '<a href="{{ frappe.utils.get_url_to_form(doc.doctype, doc.name) }}" style="display:inline-block;background:#452f78;'
	'color:#ffffff;text-decoration:none;padding:9px 16px;border-radius:6px;font-weight:bold">Open {{ doc.name }}</a>'
	' <span style="color:#8a8499;font-size:12px">(login required)</span></p>')
PR = "{{ 'Purchase Requisition' if doc.material_request_type in ('Purchase', 'Manufacture') else 'Material Indent' }}"
TD = "padding:8px 10px;vertical-align:top;border-top:1px solid #ece9f2"


def strip(*parts):
	"""A light summary line under the opening paragraph: parts joined with a dot."""
	return ('<table role="presentation" cellpadding="0" cellspacing="0" style="border-collapse:collapse;margin:2px 0 14px"><tr>'
		'<td style="padding:8px 14px;background:#f4f1fa;border-radius:8px;font-size:13px;color:#3d3553">'
		+ " &nbsp;&middot;&nbsp; ".join(parts) + "</td></tr></table>\n")


def note(text, colour="#452f78"):
	"""A boxed remark (reason, instructions)."""
	return (f'<table role="presentation" cellpadding="0" cellspacing="0" style="border-collapse:collapse;width:100%;margin:0 0 14px">'
		f'<tr><td style="padding:10px 14px;border-left:3px solid {colour};background:#faf9fc;font-size:13px">{text}</td></tr></table>\n')


def items_table(rows="doc.items", qty="i.qty", extra_head="", extra_cells="", place="i.warehouse", limit=40):
	"""#, Item (name, code), Qty, Deliver to [+ extra columns]."""
	head = ('<tr style="background:#452f78;color:#ffffff"><th style="padding:9px 10px;text-align:left;width:26px">#</th>'
		'<th style="padding:9px 10px;text-align:left">Item</th><th style="padding:9px 10px;text-align:right;white-space:nowrap">Qty</th>'
		+ extra_head + ('<th style="padding:9px 10px;text-align:left">Deliver to</th>' if place else "") + "</tr>\n")
	q = "{{ (" + qty + "|int) if (" + qty + "|float) == (" + qty + "|int) else " + qty + " }}"
	body = ("{% for i in " + rows + "[:" + str(limit) + "] %}<tr style=\"background:{{ '#faf9fc' if loop.index is even else '#ffffff' }}\">"
		f'<td style="{TD};color:#8a8499">{{{{ loop.index }}}}</td>'
		f'<td style="{TD}"><b>{{{{ i.item_name }}}}</b>{{% if i.item_name != i.item_code %}}<br><span style="color:#8a8499;font-size:12px">{{{{ i.item_code }}}}</span>{{% endif %}}</td>'
		f'<td style="{TD};text-align:right;white-space:nowrap"><b>{q}</b> {{{{ i.uom }}}}</td>' + extra_cells
		+ (f'<td style="{TD}">{{{{ ({place} or "").rsplit(" - ", 1)[0] }}}}</td>' if place else "") + "</tr>{% endfor %}")
	more = ("{% if " + rows + "|length > " + str(limit) + " %}<tr><td colspan=\"6\" style=\"" + TD + ";color:#8a8499\">... and {{ "
		+ rows + "|length - " + str(limit) + " }} more (see the attached document)</td></tr>{% endif %}")
	return ('<table role="presentation" cellpadding="0" cellspacing="0" style="border-collapse:collapse;width:100%;font-size:13px;'
		'line-height:1.45;border:1px solid #e4e1ec;margin:0 0 14px">\n' + head + body + more + "</table>\n")


PR_STRIP = strip(PR + " <b>{{ doc.name }}</b>", "Required by <b>{{ frappe.utils.formatdate(doc.schedule_date) }}</b>",
	"{{ doc.items|length }} item{{ '' if doc.items|length == 1 else 's' }}",
	"{% if doc.get('bd_estimated_value') %}Estimated <b>{{ doc.get_formatted('bd_estimated_value') }}</b>{% else %}{{ doc.get('bd_department') or doc.company }}{% endif %}")
WHO = "{{ frappe.get_fullname(doc.get('bd_requested_by') or doc.owner) }}{% if doc.get('bd_department') %} ({{ doc.bd_department }}){% endif %}"
URGENT = '<span style="display:inline-block;background:#fde8e8;color:#b42318;font-weight:bold;font-size:12px;padding:2px 8px;border-radius:999px">URGENT</span>'
SUPPLIER = "{{ supplier_name or doc.get('supplier_name') or 'Supplier' }}"

# name, subject, body, notification: (doctype, event, condition, recipients(roles / fields), attach print format)
TEMPLATES = [
	("BD PR Submitted", "Purchase Requisition {{ doc.name }} submitted for approval",
		P + "Hello,</p>" + P + WHO + " raised " + PR + " <b>{{ doc.name }}</b> and sent it for approval.</p>" + PR_STRIP
		+ items_table() + LINK + SIG,
		("Material Request", "Value Change", "doc.workflow_state == 'Pending Department Head'", [], "BD Requisition")),
	("BD Approval Request", "{{ doc.name }} awaits your approval ({{ doc.workflow_state }})",
		P + "Hello,</p>" + P + PR + " <b>{{ doc.name }}</b> from " + WHO + " awaits your approval"
		"{% if doc.workflow_state %} at <b>{{ doc.workflow_state }}</b>{% endif %}.</p>" + PR_STRIP + items_table()
		+ P + "Please approve, return or reject it in the system.</p>" + LINK + SIG,
		("Material Request", "Value Change", "(doc.workflow_state or '').startswith('Pending')", [], "BD Requisition")),
	("BD Approval Confirmation", "{{ doc.name }} approved",
		P + "Hello,</p>" + P + "Your " + PR + " <b>{{ doc.name }}</b> is <b style=\"color:#067647\">approved</b>. Purchase will now"
		" source the items below.</p>" + PR_STRIP + items_table() + LINK + SIG,
		("Material Request", "Submit", "doc.workflow_state in ('Approved', 'Sent to Store')", ["bd_requested_by"], "BD Requisition")),
	("BD Rejection", "{{ doc.name }}: {{ doc.workflow_state }}",
		P + "Hello,</p>" + P + PR + " <b>{{ doc.name }}</b> was <b style=\"color:#b42318\">{{ (doc.workflow_state or 'rejected')|lower }}</b>.</p>"
		"{% set l = doc.get('bd_approval_log')[-1] if doc.get('bd_approval_log') else None %}"
		"{% if l %}" + note("<b>{{ l.full_name }}</b>: {{ l.remarks }}", "#b42318") + "{% endif %}"
		+ PR_STRIP + P + "Please correct it and send it again, or contact Purchase.</p>" + LINK + SIG,
		("Material Request", "Value Change", "doc.workflow_state in ('Rejected', 'Returned for Correction')", ["bd_requested_by"], None)),
	("BD Urgent Requisition", "URGENT: {{ doc.name }} needs approval",
		P + URGENT + "</p>" + P + "Hello,</p>" + P + "Urgent " + PR + " <b>{{ doc.name }}</b> from " + WHO + " needs your approval.</p>"
		"{% if doc.get('bd_urgency_justification') %}" + note("<b>Reason:</b> {{ doc.bd_urgency_justification }}", "#b42318") + "{% endif %}"
		+ PR_STRIP + items_table() + LINK + SIG,
		("Material Request", "Value Change", "doc.bd_priority == 'Urgent' and (doc.workflow_state or '').startswith('Pending')", [], None)),
	("BD Procurement Assignment", "Procurement assigned: {{ doc.item_name }} ({{ doc.material_request }})",
		P + "Hello {{ frappe.get_fullname(doc.assigned_to) if doc.assigned_to else '' }},</p>" + P + "A purchase is assigned to you.</p>"
		+ strip("<b>{{ (doc.qty|int) if (doc.qty|float) == (doc.qty|int) else doc.qty }} {{ doc.uom }}</b> of <b>{{ doc.item_name }}</b>",
			"From <b>{{ doc.material_request }}</b>",
			"{% if doc.target_date %}Target <b>{{ frappe.utils.formatdate(doc.target_date) }}</b>{% else %}{{ doc.priority or '' }}{% endif %}")
		+ "{% if doc.get('instructions') %}" + note("<b>Instructions:</b> {{ doc.instructions }}") + "{% endif %}" + LINK + SIG,
		("BD Procurement Task", "New", "doc.assigned_to", ["assigned_to"], None)),
	("BD RFQ Invitation", "Request for Quotation {{ doc.name }}",
		P + "Dear " + SUPPLIER + ",</p>" + P + "Please quote for the items in the attached Request for Quotation <b>{{ doc.name }}</b>,"
		" with price, GST, delivery lead time, warranty and payment terms.</p>"
		+ strip("RFQ <b>{{ doc.name }}</b>", "Quote by <b>{{ frappe.utils.formatdate(doc.bd_submission_deadline) if doc.get('bd_submission_deadline') else 'the date stated' }}</b>",
			"{{ doc.items|length }} item{{ '' if doc.items|length == 1 else 's' }}") + SIG, None),
	("BD Quotation Reminder", "Reminder: quotation for {{ doc.name }}",
		P + "Dear " + SUPPLIER + ",</p>" + P + "This is a gentle reminder: we have not yet received your quotation for"
		" <b>{{ doc.name }}</b>. Please send it at the earliest.</p>"
		+ strip("RFQ <b>{{ doc.name }}</b>", "Due <b>{{ frappe.utils.formatdate(doc.bd_submission_deadline) if doc.get('bd_submission_deadline') else '' }}</b>")
		+ P + "If you have already sent it, please ignore this message.</p>" + SIG, None),
	("BD Commercial Approval", "Quotation Comparison {{ doc.name }}: {{ doc.workflow_state or doc.status }}",
		P + "Hello,</p>" + P + "Quotation Comparison <b>{{ doc.name }}</b> is <b>{{ doc.workflow_state or doc.status }}</b>.</p>"
		+ strip("For <b>{{ doc.request_for_quotation or doc.get('tender') or '' }}</b>",
			"Recommended <b>{{ doc.get_formatted('recommended_value') }}</b>")
		+ LINK + SIG,
		("BD Quotation Comparison", "Value Change", "(doc.workflow_state or '').startswith('Pending') or doc.workflow_state == 'Approved'",
			["prepared_by"], "BD Quotation Comparison")),
	("BD Purchase Order", "Purchase Order {{ doc.name }} from " + CO,
		P + "Dear " + SUPPLIER + ",</p>" + P + "Please find attached our Purchase Order <b>{{ doc.name }}</b>. Kindly acknowledge it"
		" and confirm the delivery date.</p>"
		+ strip("PO <b>{{ doc.name }}</b>", "Dated <b>{{ frappe.utils.formatdate(doc.transaction_date) }}</b>",
			"Value <b>{{ doc.get_formatted('grand_total') }}</b>", "Deliver by <b>{{ frappe.utils.formatdate(doc.schedule_date) }}</b>")
		+ items_table(extra_head='<th style="padding:9px 10px;text-align:right">Rate</th><th style="padding:9px 10px;text-align:right">Amount</th>',
			extra_cells=f'<td style="{TD};text-align:right;white-space:nowrap">{{{{ i.get_formatted("rate", doc) }}}}</td>'
				f'<td style="{TD};text-align:right;white-space:nowrap">{{{{ i.get_formatted("amount", doc) }}}}</td>', place=None)
		+ P + "Please mention the PO number on your invoice and delivery challan.</p>" + SIG, None),
	("BD Tender Invitation", "Tender {{ doc.name }}: {{ doc.tender_title }}",
		P + "Dear " + SUPPLIER + ",</p>" + P + CO + " invites you to bid for tender <b>{{ doc.tender_title }}</b>. The tender"
		" document is attached.</p>"
		+ strip("Tender <b>{{ doc.name }}</b>", "{{ doc.tender_category }}", "{{ doc.tender_period }}",
			"Bids close <b>{{ frappe.utils.formatdate(doc.closing_date) }}</b>")
		+ items_table(qty="i.estimated_qty", place=None, limit=25)
		+ "{% if doc.get('emd_amount') %}" + P + "EMD: <b>{{ doc.get_formatted('emd_amount') }}</b></p>{% endif %}" + SIG, None),
]
APPROVER_ROLES = {"Material Request": [], "BD Quotation Comparison": ["BD Finance Approver", "BD Operations Head"]}


def setup_communication() -> dict:
	made = {"templates": [], "notifications": []}
	for name, subject, body, notif in TEMPLATES:
		values = {"subject": subject, "response": body, "use_html": 1, "response_html": body}
		if frappe.db.exists("Email Template", name):
			frappe.get_doc("Email Template", name).update(values).save(ignore_permissions=True)
		else:
			frappe.get_doc({"doctype": "Email Template", "name": name, **values}).insert(ignore_permissions=True)
		made["templates"].append(name)
		if not notif:
			continue
		doctype, event, condition, fields, print_format = notif
		nname = f"{name} (e-mail)"
		recipients = [{"receiver_by_document_field": f} for f in fields]
		recipients += [{"receiver_by_role": r} for r in APPROVER_ROLES.get(doctype, [])]
		values = {"subject": subject, "document_type": doctype, "event": event, "channel": "Email",
			"condition": condition, "message": body, "message_type": "HTML", "attach_print": 1 if print_format else 0,
			"print_format": print_format, "recipients": recipients or [{"receiver_by_document_field": "owner"}],
			"module": "Big Daddy Hospitality", "is_standard": 0}
		if event == "Value Change":
			values["value_changed"] = "workflow_state"
		if frappe.db.exists("Notification", nname):
			doc = frappe.get_doc("Notification", nname)
			enabled = doc.enabled  # keep the client's on/off choice
			doc.set("recipients", [])
			doc.update(values)
			doc.enabled = enabled
			doc.save(ignore_permissions=True)
		else:
			frappe.get_doc({"doctype": "Notification", "name": nname, "enabled": 0, **values}).insert(ignore_permissions=True)
		made["notifications"].append(nname)
	if frappe.db.exists("Email Template", "BD RFQ Invitation"):
		from frappe.custom.doctype.property_setter.property_setter import make_property_setter

		make_property_setter("Request for Quotation", "email_template", "default", "BD RFQ Invitation", "Text",
			validate_fields_for_doctype=False)
	frappe.db.commit()
	return made
