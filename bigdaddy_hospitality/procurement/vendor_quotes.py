"""Supplier Quotations come from the vendor (client, 2 Dec 2026).

* A quotation enters the system from the vendor's own filled RFQ Excel template: RFQ > Tools > Import Quotation (Excel)
  (procurement/excel.py; the purchase team's button is "Upload Vendor Quotation"). The vendor's file is attached to the quotation as proof ("Vendor's Quotation File").
* Manual entry is allowed too (client, 2 Dec 2026): from the RFQ, Create > Supplier Quotation makes drafts to fill in by
  hand, and figures can be changed. Every quotation is made against an RFQ. On a quotation that came from the vendor's
  file, figures changed by hand are written to its timeline. A revised file from the vendor updates that vendor's draft.
* The Administrator, System Manager and the implementation team keep full access (corrections, set-up), and ERPNext's
  supplier portal (a vendor's own website login) still works, should it be switched on later.
"""

import frappe
from frappe import _
from frappe.utils import flt

FULL_ACCESS_ROLES = {"System Manager", "BD Implementation Team"}
LOCKED_HEADER = ("supplier", "bd_payment_terms", "bd_credit_days", "valid_till", "currency", "conversion_rate")
LOCKED_ITEM = ("item_code", "qty", "uom", "rate", "price_list_rate", "discount_percentage", "discount_amount",
	"bd_transport_charges", "bd_installation_charges", "bd_other_charges", "lead_time_days", "bd_brand", "bd_model",
	"bd_capacity", "bd_specifications", "bd_warranty", "bd_technical_deviation", "bd_commercial_deviation",
	"request_for_quotation_item")
VENDOR_FILE = "bd_vendor_file"


def has_full_access(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & FULL_ACCESS_ROLES)


def _system() -> bool:
	f = frappe.flags
	return bool(f.in_install or f.in_migrate or f.in_patch or f.in_import or f.get("bd_vendor_import"))


def _portal_user() -> bool:
	return frappe.session.data.get("user_type") == "Website User" if getattr(frappe.session, "data", None) else False


def before_insert(doc, method=None):
	"""Supplier Quotation before_insert: a quotation is always made against an RFQ (from the RFQ: Create > Supplier
	Quotation for manual entry, or Upload Vendor Quotation for the vendor's file). Full access / the portal: no rule."""
	if _system() or has_full_access() or _portal_user() or doc.flags.get("bd_vendor_import"):
		return
	if not any(r.get("request_for_quotation") for r in doc.get("items") or []):
		frappe.throw(_("Make the supplier quotation from its Request for Quotation: open the RFQ and use Create > Supplier "
			"Quotation (to enter the vendor's rates) or Upload Vendor Quotation (the vendor's filled Excel)."),
			frappe.PermissionError, title=_("Quotation from the RFQ"))


def validate(doc, method=None):
	"""Supplier Quotation validate (client, 2 Dec 2026: manual entry allowed as well as the vendor's file). The rates can
	be entered and changed by hand; on a quotation that came from the vendor's file, every figure changed by hand is
	written to the timeline (who, what, from - to), so the vendor's own offer stays traceable."""
	if doc.is_new() or _system() or doc.flags.get("bd_vendor_import") or not doc.get(VENDOR_FILE):
		return
	before = doc.get_doc_before_save()
	if not before:
		return
	changes = []
	for f in LOCKED_HEADER:
		if doc.meta.has_field(f) and _differs(doc.get(f), before.get(f)):
			changes.append(f"{doc.meta.get_label(f)}: {before.get(f) or '-'} → {doc.get(f) or '-'}")
	old = {r.name: r for r in before.items}
	item_meta = frappe.get_meta("Supplier Quotation Item")
	for r in doc.items:
		o = old.get(r.name)
		if not o:
			changes.append(_("Row {0} added: {1}").format(r.idx, r.item_code))
			continue
		for f in LOCKED_ITEM:
			if item_meta.has_field(f) and _differs(r.get(f), o.get(f)):
				changes.append(f"{_('Row')} {r.idx} {item_meta.get_label(f)}: {o.get(f) or '-'} → {r.get(f) or '-'}")
	gone = set(old) - {r.name for r in doc.items}
	if gone:
		changes.append(_("{0} row(s) removed").format(len(gone)))
	if changes:
		doc.flags.bd_manual_changes = changes


def on_update(doc, method=None):
	changes = doc.flags.get("bd_manual_changes")
	if changes:
		doc.flags.bd_manual_changes = None
		doc.add_comment("Info", _("Changed by hand after the vendor's file ({0}): {1}").format(
			frappe.utils.get_fullname(), "; ".join(changes[:12])))


def _differs(a, b) -> bool:
	if isinstance(a, (int, float)) or isinstance(b, (int, float)):
		return abs(flt(a) - flt(b)) > 1e-6
	return (a or "") != (b or "")


def after_migrate():
	"""The "Vendor's Quotation File" field on Supplier Quotation (read-only; set by the Excel import)."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({"Supplier Quotation": [dict(fieldname=VENDOR_FILE, label="Vendor's Quotation File",
		fieldtype="Attach", read_only=1, no_copy=1, insert_after="supplier",
		description="The vendor's filled quotation template this quotation was imported from")]}, update=True)
