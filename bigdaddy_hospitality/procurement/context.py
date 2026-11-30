"""Company / location context: what a user may work in, the remembered selection, and document defaults.

Segregation is enforced on the server by Frappe User Permissions on "Company" and "BD Location" (applied to
every list, report, link search, get and save, including the REST API). The header selector only picks
among what those permissions already allow and remembers the choice as the user's defaults.
"""

import frappe
from frappe import _

from bigdaddy_hospitality.procurement import enabled

LOCATION_DOCTYPES = ("Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order",
	"Purchase Receipt", "Stock Entry", "BD Quotation Comparison", "BD Tender", "BD Procurement Task")


def _user_permitted(user: str, doctype: str) -> list[str] | None:
	"""Values the user is restricted to for `doctype`, or None when unrestricted."""
	from frappe.core.doctype.user_permission.user_permission import get_user_permissions

	perms = get_user_permissions(user).get(doctype)
	return [p.get("doc") for p in perms] if perms else None


def allowed_companies(user: str | None = None) -> list[str]:
	user = user or frappe.session.user
	restricted = _user_permitted(user, "Company")
	companies = frappe.get_all("Company", pluck="name", order_by="name")
	return [c for c in companies if restricted is None or c in restricted]


def allowed_locations(company: str | None = None, user: str | None = None) -> list[dict]:
	user = user or frappe.session.user
	restricted = _user_permitted(user, "BD Location")
	filters = {"is_active": 1, "company": ["in", allowed_companies(user) or [""]]}
	if company:
		filters["company"] = company
	rows = frappe.get_all("BD Location", filters, ["name", "location_name", "company", "gstin", "is_head_office"],
		order_by="company, is_head_office desc, location_name")
	return [r for r in rows if restricted is None or r.name in restricted]


@frappe.whitelist()
def get_context() -> dict:
	if not enabled():
		return {"enabled": 0}
	user = frappe.session.user
	companies = allowed_companies(user)
	locations = allowed_locations(user=user)
	own = lambda key: frappe.db.get_value("DefaultValue", {"parent": user, "defkey": key}, "defvalue")  # no global fallback
	company = own("company")
	location = own("bd_location")
	department = frappe.db.get_value("User", user, "bd_department")
	if company not in companies:
		dept_company = frappe.db.get_value("Department", department, "company") if department else None
		company = dept_company if dept_company in companies else (companies[0] if companies else None)
	loc_names = [l.name for l in locations if l.company == company]
	if location not in loc_names:
		location = loc_names[0] if loc_names else None
	codes = dict(frappe.get_all("Company", fields=["name", "bd_company_code"], as_list=True))
	return {"enabled": 1, "company": company, "location": location, "department": department, "companies": [
		{"name": c, "code": codes.get(c) or c, "locations": [l for l in locations if l.company == c]} for c in companies]}


@frappe.whitelist(methods=["POST"])
def set_context(company: str, location: str | None = None) -> dict:
	if company not in allowed_companies():
		frappe.throw(_("You are not permitted to work in {0}").format(company), frappe.PermissionError)
	if location:
		allowed = [l.name for l in allowed_locations(company)]
		if location not in allowed:
			frappe.throw(_("You are not permitted to work in location {0}").format(location), frappe.PermissionError)
	frappe.defaults.set_user_default("company", company)
	frappe.defaults.set_user_default("bd_location", location or "")
	frappe.clear_cache(user=frappe.session.user)
	return get_context()


def boot_session(bootinfo):
	try:
		bootinfo.bd_procurement = get_context() if frappe.session.user != "Guest" else {"enabled": 0}
		if bootinfo.bd_procurement.get("enabled"):
			roles = set(frappe.get_roles())
			bootinfo.bd_procurement["can_create_item"] = bool(frappe.has_permission("Item", "create"))
			bootinfo.bd_procurement["is_implementation"] = bool(roles & {"BD Implementation Team", "Administrator"})
			bootinfo.bd_procurement["is_purchase_head"] = "BD Purchase Head" in roles
	except Exception:
		frappe.log_error("BD procurement boot")
		bootinfo.bd_procurement = {"enabled": 0}
	try:  # requisition & RFQ enhancements (own switch)
		from bigdaddy_hospitality.procurement import features_enabled
		from bigdaddy_hospitality.procurement.enhancements import can_see_values, min_days

		on = frappe.session.user != "Guest" and features_enabled()
		from bigdaddy_hospitality.procurement.enhancements import can_quick_create_item
		from bigdaddy_hospitality.procurement.assignments import can_track

		bootinfo.bd_features = {"enabled": 1, "min_days": min_days(), "see_values": can_see_values(),
			"quick_item": can_quick_create_item(), "track_tasks": can_track(),
			"item_group": frappe.db.get_single_value("Stock Settings", "item_group") or ""} if on else {"enabled": 0}
		if on:  # Purchase Category timelines (client, 30 Nov 2026)
			from bigdaddy_hospitality.procurement.categories import all_days

			bootinfo.bd_features["category_days"] = all_days()
	except Exception:
		frappe.log_error("BD features boot")
		bootinfo.bd_features = {"enabled": 0}
	try:  # purchase executives: Buying only (independent of the procurement switch)
		from bigdaddy_hospitality.procurement.purchase_view import landing_for

		bootinfo.bd_landing = landing_for() if frappe.session.user != "Guest" else None
	except Exception:
		frappe.log_error("BD landing boot")
		bootinfo.bd_landing = None


# ---- document defaults ---------------------------------------------------------------------------


def location_details(location: str) -> dict:
	return frappe.get_cached_value("BD Location", location, ["company", "gstin", "billing_address",
		"delivery_address", "default_warehouse", "cost_center", "location_name"], as_dict=True) or {}


def apply_location(doc, method=None):
	"""validate (all location documents): default location, company match, GSTIN and addresses."""
	if not enabled() or not doc.meta.has_field("bd_location"):
		return
	if not doc.get("bd_location") and doc.get("company"):
		default = frappe.defaults.get_user_default("bd_location")
		if default and frappe.db.get_value("BD Location", default, "company") == doc.company:
			doc.bd_location = default
		else:
			ho = frappe.get_all("BD Location", {"company": doc.company, "is_active": 1},
				order_by="is_head_office desc, creation asc", pluck="name", limit=1)
			doc.bd_location = ho[0] if ho else None
	if not doc.get("bd_location"):
		return
	loc = location_details(doc.bd_location)
	if loc.get("company") != doc.get("company"):
		frappe.throw(_("Location {0} belongs to {1}, not {2}").format(doc.bd_location, loc.get("company"),
			doc.get("company")))
	if doc.meta.has_field("bd_gstin"):
		doc.bd_gstin = loc.get("gstin")
	if doc.doctype in ("Purchase Order", "Purchase Receipt", "Supplier Quotation"):
		if doc.meta.has_field("billing_address") and loc.get("billing_address"):
			doc.billing_address = loc.billing_address
		if doc.meta.has_field("shipping_address") and (loc.get("delivery_address") or loc.get("billing_address")):
			doc.shipping_address = loc.get("delivery_address") or loc.billing_address
		if doc.meta.has_field("set_warehouse") and not doc.get("set_warehouse") and loc.get("default_warehouse"):
			doc.set_warehouse = loc.default_warehouse
	if doc.doctype == "Material Request" and not doc.get("set_warehouse") and loc.get("default_warehouse"):
		doc.set_warehouse = loc.default_warehouse
	_set_address_display(doc)


def _set_address_display(doc):
	from frappe.contacts.doctype.address.address import get_address_display

	for field, display in (("billing_address", "billing_address_display"), ("shipping_address", "shipping_address_display")):
		if doc.meta.has_field(field) and doc.meta.has_field(display) and doc.get(field):
			doc.set(display, get_address_display(doc.get(field)))


@frappe.whitelist()
def get_location_details(location: str) -> dict:
	if not frappe.has_permission("BD Location", "read", location):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return location_details(location)
