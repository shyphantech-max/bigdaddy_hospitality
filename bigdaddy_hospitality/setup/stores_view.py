"""Stores users see only Stores (the Stock module), starting on its dashboard home. Client request 3 Dec 2026,
"similar to procurement" (see procurement/purchase_view.py).

	bench --site <site> execute bigdaddy_hospitality.setup.stores_view.setup_stores_view

* Who: enabled users on the role profiles "BD Store Keeper" and "BD Stores Head" without any top-authority role
  (Administrator, System Manager, Corporate, Ownership, Operations Head, Accounts Manager keep the whole desk).
  Purchase users are untouched: they hold Stock User too, so the role profile, not the role, marks a stores user.
* Module Profile "BD Stores": every desk module hidden except Stock (+ the app's own module, which holds the
  Stores Dashboard, and Frappe's Desk / Core basics). Module blocking only changes what the desk SHOWS; record
  access still comes from roles.
* They land on the Stock workspace, shown as "Stores": live figures and charts first, then the Stores links.
* frappe.boot.bd_landing (context.boot_session -> purchase_view.landing_for -> landing_for here) makes the desk
  send them back to Stores from any other page and hides the app switcher; they cannot save a personal dock.
Re-runnable.
"""

import frappe

MODULE_PROFILE = "BD Stores"
ROLE_PROFILES = ("BD Store Keeper", "BD Stores Head")
KEEP_MODULES = {"Stock", "Big Daddy Hospitality", "Desk", "Core"}
LANDING = "Stock"  # the workspace; its sidebar header reads "Stores" (setup.inventory_links.SIDEBAR_TITLES)
WORKSPACES = [LANDING, "Stores Dashboard"]
DASHBOARDS = ["Stock"]  # the sidebar's "Dashboard" link (dashboard-view/Stock)

# What a stores user may open in the desk; everything else sends them back to Stores (UI guard only: record
# access is still decided by roles on the server). = the Stores sidebar and workspace, plus what their forms open.
DOCTYPES = ["Material Request", "Stock Entry", "Stock Reconciliation", "Purchase Receipt", "Delivery Note", "Item",
	"Warehouse", "Warehouse Type", "Pick List", "Landed Cost Voucher", "Quality Inspection", "Packing Slip", "Serial No",
	"Batch", "Serial and Batch Bundle", "Item Group", "Item Attribute", "Item Alternative", "Item Price", "Brand", "UOM",
	"UOM Conversion Factor", "Inventory Dimension", "Stock Settings", "Stock Entry Type", "Putaway Rule",
	"Stock Reservation Entry", "Stock Ledger Entry", "Bin", "Quick Stock Balance", "Repost Item Valuation",
	"Address", "Contact", "Notification Log", "ToDo", "File"]


def stores_users() -> list[str]:
	from bigdaddy_hospitality.procurement.purchase_view import TOP_ROLES

	users = frappe.get_all("User", filters={"enabled": 1, "role_profile_name": ["in", ROLE_PROFILES],
		"name": ["!=", "Administrator"]}, pluck="name")
	return [u for u in users if not set(frappe.get_roles(u)) & TOP_ROLES]


def is_stores_user(user: str, roles: set) -> bool:
	from bigdaddy_hospitality.procurement.purchase_view import TOP_ROLES

	if user in ("Administrator", "Guest") or roles & TOP_ROLES:
		return False
	return frappe.db.get_value("User", user, "role_profile_name") in ROLE_PROFILES


def landing_for(user: str, roles: set) -> dict | None:
	"""Called from purchase_view.landing_for for users who are not purchase users."""
	if not is_stores_user(user, roles):
		return None
	return {"route": "/desk/" + frappe.scrub(LANDING).replace("_", "-"), "workspace": LANDING, "workspaces": WORKSPACES,
		"doctypes": DOCTYPES, "dashboards": DASHBOARDS, "stores": 1}


def setup_stores_view() -> dict:
	from frappe.utils.modules import get_blockable_module_names

	from bigdaddy_hospitality.procurement.purchase_view import remove_personal_docks
	from bigdaddy_hospitality.setup.inventory_links import rename_sidebar_titles

	# 1. module profile: only Stores (Stock) visible
	mp = frappe.get_doc("Module Profile", MODULE_PROFILE) if frappe.db.exists("Module Profile", MODULE_PROFILE) \
		else frappe.new_doc("Module Profile")
	mp.module_profile_name = MODULE_PROFILE
	mp.set("block_modules", [{"module": m} for m in get_blockable_module_names() if m not in KEEP_MODULES])
	mp.save(ignore_permissions=True)
	# 2. the stores users: module profile and landing page
	done = []
	for email in stores_users():
		user = frappe.get_doc("User", email)
		user.module_profile = MODULE_PROFILE
		if frappe.db.exists("Workspace", LANDING):
			user.default_workspace = LANDING
		user.flags.ignore_permissions = True
		user.save()
		done.append(email)
	# 3. sidebar header "Stores"; no personal rail arrangements for them
	rename_sidebar_titles()
	docks = remove_personal_docks()
	frappe.clear_cache()
	frappe.db.commit()
	return {"module_profile": MODULE_PROFILE, "visible_modules": sorted(KEEP_MODULES), "users": done,
		"docks_removed": docks}
