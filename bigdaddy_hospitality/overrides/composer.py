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


# documents whose suppliers sit in a "suppliers" table (one e-mail per supplier, personalised)
SUPPLIER_TABLES = ("Request for Quotation", "BD Tender")


@frappe.whitelist()
def get_email_template(template_name: str, doc: str | dict, sender: str | None = None,
		recipients: str | list | None = None, supplier: str | None = None) -> dict:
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
	if data.get("doctype") in SUPPLIER_TABLES:
		# supplier e-mails greet one supplier (ERPNext adds these per supplier when it sends the RFQ itself)
		sups = [dict(s, email_id=s.get("email_id") or s.get("email")) for s in (data.get("suppliers") or []) if s.get("supplier")]
		for s in sups:
			s["supplier_name"] = s.get("supplier_name") or frappe.db.get_value("Supplier", s["supplier"], "supplier_name")
		# several suppliers: the one whose e-mail is in To (bd_composer.js re-renders when the recipients change)
		to = recipients if isinstance(recipients, list) else [x for x in (recipients or "").replace(";", ",").split(",")]
		to = {x.strip().lower() for x in to if x and x.strip()}
		if supplier and any(s.get("supplier") == supplier for s in sups):  # picked in the composer's Supplier list
			sups = [s for s in sups if s.get("supplier") == supplier][:1]
		elif len(sups) > 1 and to:
			hit = [s for s in sups if to & {e["email"].lower() for e in _supplier_emails(s.get("supplier"), s.get("email_id"))}]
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


def _supplier_emails(supplier: str, row_email: str | None = None) -> list[dict]:
	"""Every e-mail address of a supplier: the one on the RFQ row, the supplier's own, then each contact's."""
	out, seen = [], set()

	def add(email, label):
		e = (email or "").strip()
		if "@" in e and e.lower() not in seen:
			seen.add(e.lower())
			out.append({"email": e, "label": label})

	add(row_email, frappe._("on this RFQ"))
	add(frappe.db.get_value("Supplier", supplier, "email_id"), frappe._("supplier"))
	contacts = [c for c, in frappe.db.sql("""select c.name from `tabContact` c
		join `tabDynamic Link` l on l.parent = c.name and l.parenttype = 'Contact'
		where l.link_doctype = 'Supplier' and l.link_name = %s order by c.is_primary_contact desc, c.creation""", supplier)]
	for c in contacts:
		d = frappe.db.get_value("Contact", c, ["full_name", "email_id"], as_dict=True) or frappe._dict()
		who = d.full_name or c
		add(d.email_id, who)
		for e in frappe.get_all("Contact Email", {"parent": c, "parenttype": "Contact"}, ["email_id"], order_by="is_primary desc, idx asc"):
			add(e.email_id, who)
	return out


@frappe.whitelist()
def rfq_supplier_emails(suppliers: str | list) -> list[dict]:
	"""New Email on an RFQ: the suppliers on it with all their e-mail addresses (for the Supplier picker)."""
	rows = frappe.parse_json(suppliers) if isinstance(suppliers, str) else (suppliers or [])
	out = []
	for r in rows[:50]:
		sup = r.get("supplier")
		if not sup or not frappe.has_permission("Supplier", "read", doc=sup):
			continue
		out.append({"supplier": sup, "supplier_name": r.get("supplier_name") or frappe.db.get_value("Supplier", sup, "supplier_name") or sup,
			"emails": _supplier_emails(sup, r.get("email_id"))})
	return out


@frappe.whitelist()
def default_signature(company: str | None = None) -> str:
	"""A signature for people who have not set one (User > Email Signature): name, designation and department, the
	company with its office address, e-mail and phone. Built in e-mail-safe HTML (a table, inline styles)."""
	from frappe.utils import escape_html as esc

	u = frappe.db.get_value("User", frappe.session.user, ["full_name", "email", "mobile_no", "phone"], as_dict=True)
	if not u or frappe.session.user in ("Guest", "Administrator"):
		return ""
	meta = frappe.get_meta("User")
	role = frappe.db.get_value("User", frappe.session.user, "bd_designation") if meta.has_field("bd_designation") else None
	dept = frappe.db.get_value("User", frappe.session.user, "bd_department") if meta.has_field("bd_department") else None
	dept = (dept or "").rsplit(" - ", 1)[0]
	company = company if company and frappe.db.exists("Company", company) else frappe.defaults.get_user_default("company")
	legal = frappe.db.get_value("Company", company, "bd_legal_name") if company and frappe.get_meta("Company").has_field(
		"bd_legal_name") else None
	address = ""
	if company:
		from erpnext.setup.doctype.company.company import get_default_company_address

		name = get_default_company_address(company, "is_primary_address")
		if name:
			a = frappe.db.get_value("Address", name, ["address_line1", "address_line2", "city", "state", "pincode"], as_dict=True)
			address = ", ".join(x for x in (a.address_line1, a.address_line2, a.city) if x) + (
				f", {a.state}" if a.state else "") + (f" - {a.pincode}" if a.pincode else "")
	phone = u.mobile_no or u.phone
	line = " · ".join(x for x in (role, dept and f"{dept} Department") if x)
	contact = f'<a href="mailto:{esc(u.email)}" style="color:#452f78;text-decoration:none">{esc(u.email)}</a>' + (
		f' &nbsp;·&nbsp; {esc(phone)}' if phone else "")
	return f"""<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin-top:18px;font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:1.55;color:#1f272e">
<tr><td style="padding:0 0 10px">Regards,</td></tr>
<tr><td style="border-left:3px solid #c9a227;padding:2px 0 2px 14px">
<div style="font-size:15px;font-weight:bold;color:#a8841a">{esc(u.full_name or u.email)}</div>
{f'<div style="color:#5f6b7a">{esc(line)}</div>' if line else ""}
<div style="margin-top:8px;font-weight:bold">{esc(legal or company or "")}</div>
{f'<div style="color:#5f6b7a">{esc(address)}</div>' if address else ""}
<div style="margin-top:6px">{contact}</div>
</td></tr></table>"""

