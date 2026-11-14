"""Accountant approval gate for special (state VAT) item tax templates.

The VAT itself is calculated by ERPNext's standard item-wise tax engine (Item Tax Template on the item
group + Sales/Purchase Taxes and Charges Template). This only refuses to post an invoice that applies
a template the accountant has not approved yet, and stamps who approved it.
"""


import frappe
from frappe import _
from frappe.utils import flt


def item_tax_template_validate(doc, method=None):
	if doc.bd_accountant_approved and not doc.bd_approved_by:
		if not ({"Accounts Manager", "System Manager"} & set(frappe.get_roles())):
			frappe.throw(_("Only an Accounts Manager can approve a tax treatment"), frappe.PermissionError)
		doc.bd_approved_by = frappe.session.user
	if not doc.bd_accountant_approved:
		doc.bd_approved_by = None


def block_unapproved_vat(doc, method=None):
	"""before_submit on Sales/Purchase Invoice: refuse if an unapproved template actually adds tax."""
	templates = {d.item_tax_template for d in doc.items if d.item_tax_template}
	if not templates:
		return
	unapproved = [
		t for t in templates
		if frappe.db.get_value("Item Tax Template", t, "bd_accountant_approved") == 0
	]
	if not unapproved:
		return
	if not any(flt(t.tax_amount) for t in doc.get("taxes") or []):
		return
	frappe.throw(
		_("Tax template(s) {0} are not yet approved by the accountant. Ask an Accounts Manager to review and tick "
		  "'Tax treatment approved by accountant' before posting this invoice.").format(", ".join(unapproved)),
		title=_("VAT treatment pending approval"),
	)
