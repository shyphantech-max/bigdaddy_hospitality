"""Standard e-mail templates and (disabled) e-mail Notifications for procurement events.

In-app notifications are already sent by the procurement code (Notification Log). The e-mail Notifications below
are created DISABLED: enable them after an outgoing Email Account is configured and the client approves the
wording. Each attaches the document's approved print format where useful. Documents are attached as PDFs, never
shared through public links. WhatsApp is click-to-chat from the forms (predefined text, no document links);
the WhatsApp Business API is a separate enhancement.
"""

import frappe

SIG = "<p>Regards,<br>{{ frappe.db.get_value('Company', doc.company, 'bd_legal_name') or doc.company }}</p>"
LINK = '<p><a href="{{ frappe.utils.get_url_to_form(doc.doctype, doc.name) }}">Open {{ doc.name }}</a> (login required)</p>'

# name, subject, body, notification: (doctype, event, condition, recipients(roles / fields), attach print format)
TEMPLATES = [
	("BD PR Submitted", "Purchase Requisition {{ doc.name }} submitted for approval",
		"<p>{{ frappe.get_fullname(doc.bd_requested_by or doc.owner) }} ({{ doc.bd_department }}) raised Purchase Requisition "
		"<b>{{ doc.name }}</b>, estimated value {{ doc.get_formatted('bd_estimated_value') }}.</p>" + LINK,
		("Material Request", "Value Change", "doc.workflow_state == 'Pending Department Head'", [], "BD Requisition")),
	("BD Approval Request", "{{ doc.name }} awaits your approval ({{ doc.workflow_state }})",
		"<p>{{ doc.name }} from {{ doc.bd_department }} awaits your approval at <b>{{ doc.workflow_state }}</b>.</p>" + LINK,
		("Material Request", "Value Change", "(doc.workflow_state or '').startswith('Pending')", [], "BD Requisition")),
	("BD Approval Confirmation", "{{ doc.name }} approved",
		"<p>Your {{ 'Purchase Requisition' if doc.material_request_type == 'Purchase' else 'Material Indent' }} <b>{{ doc.name }}</b> "
		"is approved.</p>" + LINK,
		("Material Request", "Submit", "doc.workflow_state in ('Approved', 'Sent to Store')", ["bd_requested_by"], "BD Requisition")),
	("BD Rejection", "{{ doc.name }}: {{ doc.workflow_state }}",
		"<p>{{ doc.name }} was <b>{{ doc.workflow_state }}</b>.</p>{% set l = doc.bd_approval_log[-1] if doc.bd_approval_log else None %}"
		"{% if l %}<p>By {{ l.full_name }}: {{ l.remarks }}</p>{% endif %}" + LINK,
		("Material Request", "Value Change", "doc.workflow_state in ('Rejected', 'Returned for Correction')", ["bd_requested_by"], None)),
	("BD Urgent Requisition", "URGENT: {{ doc.name }} needs approval",
		"<p><b>Urgent</b> requisition {{ doc.name }} from {{ doc.bd_department }}: {{ doc.bd_urgency_justification }}</p>" + LINK,
		("Material Request", "Value Change", "doc.bd_priority == 'Urgent' and (doc.workflow_state or '').startswith('Pending')", [], None)),
	("BD Procurement Assignment", "Procurement assigned: {{ doc.item_name }} ({{ doc.material_request }})",
		"<p>{{ doc.qty }} {{ doc.uom }} of <b>{{ doc.item_name }}</b> from {{ doc.material_request }} is assigned to you"
		"{% if doc.target_date %}, target {{ frappe.utils.formatdate(doc.target_date) }}{% endif %}.</p>"
		"{% if doc.instructions %}<p>{{ doc.instructions }}</p>{% endif %}" + LINK,
		("BD Procurement Task", "New", "doc.assigned_to", ["assigned_to"], None)),
	("BD RFQ Invitation", "Request for Quotation {{ doc.name }}",
		"<p>Dear Supplier,</p><p>Please quote for the items in the attached Request for Quotation <b>{{ doc.name }}</b> by "
		"{{ frappe.utils.formatdate(doc.bd_submission_deadline) if doc.bd_submission_deadline else 'the date stated' }}, "
		"with price, GST, delivery lead time, warranty and payment terms.</p>" + SIG, None),
	("BD Quotation Reminder", "Reminder: quotation for {{ doc.name }}",
		"<p>Dear Supplier,</p><p>We have not yet received your quotation for <b>{{ doc.name }}</b>, due "
		"{{ frappe.utils.formatdate(doc.bd_submission_deadline) if doc.bd_submission_deadline else '' }}.</p>" + SIG, None),
	("BD Commercial Approval", "Quotation Comparison {{ doc.name }}: {{ doc.workflow_state }}",
		"<p>Quotation Comparison <b>{{ doc.name }}</b> ({{ doc.request_for_quotation or doc.tender }}), recommended value "
		"{{ doc.get_formatted('recommended_value') }}: {{ doc.workflow_state }}.</p>" + LINK,
		("BD Quotation Comparison", "Value Change", "(doc.workflow_state or '').startswith('Pending') or doc.workflow_state == 'Approved'",
			["prepared_by"], "BD Quotation Comparison")),
	("BD Purchase Order", "Purchase Order {{ doc.name }} from {{ frappe.db.get_value('Company', doc.company, 'bd_legal_name') or doc.company }}",
		"<p>Dear {{ doc.supplier_name }},</p><p>Please find attached Purchase Order <b>{{ doc.name }}</b> dated "
		"{{ frappe.utils.formatdate(doc.transaction_date) }} for {{ doc.get_formatted('grand_total') }}. Kindly acknowledge and confirm "
		"delivery by {{ frappe.utils.formatdate(doc.schedule_date) }}.</p>" + SIG, None),
	("BD Tender Invitation", "Tender {{ doc.name }}: {{ doc.tender_title }}",
		"<p>Dear Supplier,</p><p>You are invited to quote for tender <b>{{ doc.tender_title }}</b> ({{ doc.tender_category }}, "
		"{{ doc.tender_period }}). Submissions close on {{ frappe.utils.formatdate(doc.closing_date) }}. Details are attached.</p>" + SIG,
		None),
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
