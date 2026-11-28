"""E-mail composer (New Email on any document) for users without read access to Email Account.

Frappe's composer looks up the e-mail signature by listing Email Account, which only System Manager and Inbox User
may read; purchase staff and most other users got "Insufficient Permission for Email Account" when they opened it.
bd_composer.js sends that lookup here instead. It returns only what goes into the e-mail anyway (the signature and
the sending address), never the account settings.
"""

import frappe


@frappe.whitelist()
def composer_signature(sender_email: str | None = None) -> dict:
	filters = {"add_signature": 1}
	if sender_email:
		filters["email_id"] = sender_email
	else:
		filters["default_outgoing"] = 1
	row = frappe.db.get_value("Email Account", filters, ["signature", "email_id"], as_dict=True)
	return {"signature": row.signature, "email_id": row.email_id} if row else {}


@frappe.whitelist()
def get_email_template(template_name: str, doc: str | dict, sender: str | None = None,
		recipients: str | list | None = None) -> dict:
	"""'Use template' in the composer. Frappe renders a template with the form's fields only, so the BD templates,
	written like Notifications ({{ doc.name }}, doc.get_formatted(...)), failed with "'doc' is undefined". Same as
	Frappe's method, plus `doc`: the document itself, built from the form (unsaved edits included)."""
	import json

	email_template = frappe.get_doc("Email Template", template_name)
	email_template.check_permission("read")
	data = json.loads(doc) if isinstance(doc, str) else dict(doc or {})
	context = frappe._dict(data)
	if data.get("doctype") and frappe.db.exists("DocType", data["doctype"]):
		if data.get("name") and frappe.db.exists(data["doctype"], data["name"]):
			frappe.has_permission(data["doctype"], "read", data["name"], throw=True)
		context["doc"] = frappe.get_doc(data)
	if data.get("doctype") == "Request for Quotation":
		# the supplier e-mail template expects what ERPNext adds per supplier when it sends the RFQ itself
		sups = [s for s in (data.get("suppliers") or []) if s.get("supplier")]
		# several suppliers: the one whose e-mail is in To (bd_composer.js re-renders when the recipients change)
		to = recipients if isinstance(recipients, list) else [x for x in (recipients or "").replace(";", ",").split(",")]
		to = {x.strip().lower() for x in to if x and x.strip()}
		if len(sups) > 1 and to:
			hit = [s for s in sups if (s.get("email_id") or "").strip().lower() in to]
			sups = hit if len({s.get("supplier") for s in hit}) == 1 else sups
		one = (sups[0].get("supplier_name") or sups[0].get("supplier")) if len(sups) == 1 else None
		context.setdefault("supplier", sups[0].get("supplier") if len(sups) == 1 else "")
		context.setdefault("supplier_name", one or frappe._("Supplier"))  # several suppliers: edit before sending
		context.setdefault("user_fullname", frappe.utils.get_fullname())
		context.setdefault("portal_link", "")
		context.setdefault("update_password_link", "")
	return {**email_template.get_formatted_email(context, sender=sender), "use_html": email_template.use_html}


# which documents offer each BD template under "Use template" (Frappe lists a template on its Reference DocType;
# a template without one is offered on every document)
TEMPLATE_DOCTYPE = {
	"BD PR Submitted": "Material Request",
	"BD Approval Request": "Material Request",
	"BD Approval Confirmation": "Material Request",
	"BD Rejection": "Material Request",
	"BD Urgent Requisition": "Material Request",
	"BD Procurement Assignment": "BD Procurement Task",
	"BD RFQ Invitation": "Request for Quotation",
	"BD RFQ to Supplier": "Request for Quotation",
	"BD Quotation Reminder": "Request for Quotation",
	"BD Commercial Approval": "BD Quotation Comparison",
	"BD Purchase Order": "Purchase Order",
	"BD Tender Invitation": "BD Tender",
}


def scope_templates() -> dict:
	"""Set the Reference DocType of the BD templates (idempotent; runs after migrate and after template setup)."""
	if not frappe.get_meta("Email Template").has_field("reference_doctype"):
		return {}
	done = {}
	for name, dt in TEMPLATE_DOCTYPE.items():
		if frappe.db.exists("Email Template", name) and frappe.db.exists("DocType", dt):
			if frappe.db.get_value("Email Template", name, "reference_doctype") != dt:
				frappe.db.set_value("Email Template", name, "reference_doctype", dt, update_modified=False)
			done[name] = dt
	return done
