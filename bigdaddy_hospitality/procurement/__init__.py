"""Big Daddy procurement controls (multi-company, approvals, assignments, sourcing, numbering).

Everything in this package is OFF until "BD Procurement Settings" -> Enabled is ticked on a site, so the
app's hooks are safe on sites where the procurement setup has not been applied yet (the code folder is
shared by every site of the bench).
"""

import frappe

SETTINGS = "BD Procurement Settings"


def enabled() -> bool:
	"""Per-request cached: procurement controls switched on for this site."""
	cached = getattr(frappe.local, "bd_procurement_enabled", None)
	if cached is not None:
		return cached
	value = False
	try:
		if frappe.db.exists("DocType", SETTINGS):
			value = bool(frappe.db.get_single_value(SETTINGS, "enabled"))
	except Exception:
		value = False
	frappe.local.bd_procurement_enabled = value
	return value


def numbering_enabled() -> bool:
	"""Company-wise numbering: on with the full controls, or on its own (Settings > Company-wise Document Numbering)."""
	cached = getattr(frappe.local, "bd_numbering_enabled", None)
	if cached is not None:
		return cached
	value = enabled()
	if not value:
		try:
			if frappe.db.exists("DocType", SETTINGS) and frappe.get_meta(SETTINGS).has_field("company_numbering"):
				value = bool(frappe.db.get_single_value(SETTINGS, "company_numbering"))
		except Exception:
			value = False
	frappe.local.bd_numbering_enabled = value
	return value


def features_enabled() -> bool:
	"""Requisition & RFQ enhancements (client feedback 27 Nov 2026): on with the full controls, or on its own
	(Settings > Requisition & RFQ Enhancements)."""
	cached = getattr(frappe.local, "bd_features_enabled", None)
	if cached is not None:
		return cached
	value = enabled()
	if not value:
		try:
			if frappe.db.exists("DocType", SETTINGS) and frappe.get_meta(SETTINGS).has_field("sourcing_enhancements"):
				value = bool(frappe.db.get_single_value(SETTINGS, "sourcing_enhancements"))
		except Exception:
			value = False
	frappe.local.bd_features_enabled = value
	return value


def reset_cache():
	frappe.local.bd_procurement_enabled = None
	frappe.local.bd_numbering_enabled = None
	frappe.local.bd_features_enabled = None


def settings():
	return frappe.get_cached_doc(SETTINGS)


def is_purchase_requisition(doc) -> bool:
	return doc.doctype == "Material Request" and doc.material_request_type == "Purchase"


def is_material_indent(doc) -> bool:
	return doc.doctype == "Material Request" and doc.material_request_type in ("Material Transfer", "Material Issue")
