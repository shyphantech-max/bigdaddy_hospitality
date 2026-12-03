"""Purchase executives (not the Purchase Head) see only Buying. Client request 27 Nov 2026.

	bench --site <site> execute bigdaddy_hospitality.procurement.purchase_view.setup_purchase_executive_view

* Module Profile "BD Purchase Executive": every desk module hidden except Buying (+ the app's own module, which
  holds their dashboard cards, and Frappe's Desk / Core basics). Module blocking only changes what the desk SHOWS;
  record access still comes from roles, so requisitions, orders, receipts and suppliers keep working.
* They land on the Buying workspace.
* Home screen profile "purchase_executive": purchasing figures, links and actions only (no stores tab, stock value,
  indents or item / stock-balance links).
The Purchase Head gets the same "procurement only" desk (setup_purchase_head_view, 1 Dec 2026). Re-runnable.
"""

import frappe

from bigdaddy_hospitality.procurement.setup import PURCHASE_HEAD, PURCHASE_USERS

MODULE_PROFILE = "BD Purchase Executive"
ROLE = "BD Purchase Executive"
KEEP_MODULES = {"Buying", "Big Daddy Hospitality", "Desk", "Core"}
LANDING = "Buying"
STORE_ITEMS = {("KPI", "open_indents"), ("KPI", "stock_value"), ("Operations Panel", "stock"), ("Tab", "stores"),
	("Module", "Stores & Inventory"), ("Module Link", "Material Indents"), ("Module Link", "Items"),
	("Module Link", "Stock Balance"), ("Module Link", "Indent Register")}


# Purchase Head home: approvals, RFQ deadlines and comparisons first; everything of the purchasing home besides.
HEAD_KPIS = ["purchases_month", "awaiting_approval", "po_awaiting_approval", "rfqs_overdue", "comparisons_pending",
	"pos_to_receive"]
HEAD_EXTRA = [("Attention", "po_approvals"), ("Attention", "rfqs_overdue"), ("Attention", "comparisons"),
	("Module Link", "Requests for Quotation"), ("Module Link", "Supplier Quotations"), ("Module Link", "Quotation Comparisons"),
	("Module Link", "Accounts Payable"), ("Attention", "tenders_to_open"), ("Attention", "contracts_expiring"),
	("Module Link", "E-Tenders"), ("Module Link", "Rate Contracts"), ("Operations Panel", "tasks")]


def head_items(base) -> list[dict]:
	rows = [{"item_type": "KPI", "item": k} for k in HEAD_KPIS]
	rows += [{"item_type": i.item_type, "item": i.item, "width": i.width} for i in base.items if i.item_type != "KPI"]
	have = {(r["item_type"], r["item"]) for r in rows}
	rows += [{"item_type": t, "item": n} for t, n in HEAD_EXTRA if (t, n) not in have]
	return rows


def executives() -> list[str]:
	return [u for u, *_r in PURCHASE_USERS if u != PURCHASE_HEAD and frappe.db.exists("User", u)]


def setup_purchase_executive_view() -> dict:
	from frappe.utils.modules import get_blockable_module_names

	from bigdaddy_hospitality.procurement.roles import ensure_roles

	ensure_roles()
	# 1. module profile: only Buying visible
	mp = frappe.get_doc("Module Profile", MODULE_PROFILE) if frappe.db.exists("Module Profile", MODULE_PROFILE) \
		else frappe.new_doc("Module Profile")
	mp.module_profile_name = MODULE_PROFILE
	mp.set("block_modules", [{"module": m} for m in get_blockable_module_names() if m not in KEEP_MODULES])
	mp.save(ignore_permissions=True)
	# 2. role marking executives (the home screen profile below matches it); the head never gets it
	rp = frappe.get_doc("Role Profile", "BD Purchase Executive")
	if ROLE not in {r.role for r in rp.roles}:
		rp.append("roles", {"role": ROLE})
		rp.save(ignore_permissions=True)
	# 3. home screen profile: the purchasing profile minus everything about stores
	base = frappe.get_doc("BD Home Profile", "purchasing")
	items = [{"item_type": i.item_type, "item": i.item, "width": i.width} for i in base.items
		if (i.item_type, i.item) not in STORE_ITEMS]
	if ("Operations Panel", "tasks") not in {(i["item_type"], i["item"]) for i in items}:
		items.append({"item_type": "Operations Panel", "item": "tasks"})  # task board (my tasks)
	hp = frappe.get_doc("BD Home Profile", "purchase_executive") if frappe.db.exists("BD Home Profile", "purchase_executive") \
		else frappe.new_doc("BD Home Profile")
	hp.update({"profile_name": "purchase_executive", "title": "Purchase Executive", "enabled": 1, "priority": 4,  # = "purchasing"; wins that tie by name, loses to management / finance / audit
		"match_all_roles": 0, "default_profile": 0, "outlet_scoped": 0})
	hp.set("roles", [{"role": ROLE}])
	hp.set("items", items)
	hp.save(ignore_permissions=True)
	# 3b. the Purchase Head holds the executive role too (to work tasks): give heads the full purchasing home first
	hh = frappe.get_doc("BD Home Profile", "purchase_head") if frappe.db.exists("BD Home Profile", "purchase_head") \
		else frappe.new_doc("BD Home Profile")
	hh.update({"profile_name": "purchase_head", "title": "Purchase Head", "enabled": 1, "priority": 3,  # after audit by name
		"match_all_roles": 0, "default_profile": 0, "outlet_scoped": 0})
	hh.set("roles", [{"role": "BD Purchase Head"}])
	hh.set("items", head_items(base))
	hh.save(ignore_permissions=True)
	# 4. the executives: module profile, landing page, role
	done = []
	for email in executives():
		user = frappe.get_doc("User", email)
		user.module_profile = MODULE_PROFILE
		if frappe.db.exists("Workspace", LANDING):
			user.default_workspace = LANDING
		if ROLE not in [r.role for r in user.roles]:
			user.append("roles", {"role": ROLE})
		user.flags.ignore_permissions = True
		user.save()
		done.append(email)
	frappe.clear_cache()
	frappe.db.commit()
	return {"module_profile": MODULE_PROFILE, "visible_modules": sorted(KEEP_MODULES), "home_profile": hp.name,
		"home_items": len(items), "users": done}


# What a purchase executive may open in the desk; everything else sends them back to Buying (UI guard only:
# record access is still decided by roles on the server).
ALLOWED_DOCTYPES = ["Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order",
	"Purchase Receipt", "Purchase Invoice", "Supplier", "Supplier Group", "Item", "Item Price", "Price List", "Item Group",
	"UOM", "Brand", "Address", "Contact", "BD Procurement Task", "BD Quotation Comparison", "BD Tender",
	"BD Purchase Team", "BD Rate Contract", "Notification Log", "ToDo", "File",
	"BD Control Tower PO", "BD Control Tower PR", "BD Vendor Contract"]  # Purchase Control Tower (30 Nov 2026)
HEAD_ROLES = {"BD Purchase Head", "Purchase Manager", "System Manager", "Administrator"}

# ---- Purchase Head: procurement only too (client, 1 Dec 2026) --------------------------------------------------
# The Purchase Head (e.g. Abhishek Joshi) lands straight on the Procurement home and sees only procurement; the
# other modules are for other roles. Administrator and the top authority (TOP_ROLES) keep the whole desk.
HEAD_ROLE = "BD Purchase Head"
HEAD_MODULE_PROFILE = "BD Purchase Head"
TOP_ROLES = {"Administrator", "System Manager", "BD Implementation Team", "BD Corporate Management", "BD Ownership",
	"BD Operations Head", "Accounts Manager"}
HEAD_WORKSPACES = [LANDING, "Purchase Dashboard"]
HEAD_DOCTYPES = ALLOWED_DOCTYPES + ["Blanket Order", "Pricing Rule", "Purchase Taxes and Charges Template",
	"Terms and Conditions", "Supplier Scorecard", "Supplier Scorecard Criteria", "Supplier Scorecard Standing",
	"Supplier Scorecard Variable", "Supplier Scorecard Period", "Buying Settings", "Payment Entry", "Payment Terms Template",
	"Payment Term", "Landed Cost Voucher", "BD Purchase Team"]


def purchase_heads() -> list[str]:
	"""Enabled users holding the Purchase Head role but none of the top-authority roles."""
	users = frappe.db.sql_list("""select distinct hr.parent from `tabHas Role` hr join `tabUser` u on u.name = hr.parent
		where hr.parenttype = 'User' and hr.role = %s and u.enabled = 1 and u.name != 'Administrator'""", HEAD_ROLE)
	return [u for u in users if not set(frappe.get_roles(u)) & TOP_ROLES]


def setup_purchase_head_view() -> dict:
	"""Module profile "BD Purchase Head" (only Buying + the app's own module) on every Purchase Head, landing on the
	Procurement home. Re-runnable:

		bench --site <site> execute bigdaddy_hospitality.procurement.purchase_view.setup_purchase_head_view
	"""
	from frappe.utils.modules import get_blockable_module_names

	mp = frappe.get_doc("Module Profile", HEAD_MODULE_PROFILE) if frappe.db.exists("Module Profile", HEAD_MODULE_PROFILE) \
		else frappe.new_doc("Module Profile")
	mp.module_profile_name = HEAD_MODULE_PROFILE
	mp.set("block_modules", [{"module": m} for m in get_blockable_module_names() if m not in KEEP_MODULES])
	mp.save(ignore_permissions=True)
	done = []
	for email in purchase_heads():
		user = frappe.get_doc("User", email)
		user.module_profile = HEAD_MODULE_PROFILE
		if frappe.db.exists("Workspace", LANDING):
			user.default_workspace = LANDING
		user.flags.ignore_permissions = True
		user.save()
		done.append(email)
	frappe.clear_cache()
	frappe.db.commit()
	return {"module_profile": HEAD_MODULE_PROFILE, "visible_modules": sorted(KEEP_MODULES), "users": done}


def landing_for(user: str | None = None) -> dict | None:
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or roles & TOP_ROLES:
		return None  # the whole desk
	route = "/desk/" + frappe.scrub(LANDING).replace("_", "-")
	if HEAD_ROLE in roles:
		return {"route": route, "workspace": LANDING, "workspaces": HEAD_WORKSPACES, "doctypes": HEAD_DOCTYPES,
			"dashboards": ["Buying"], "head": 1}
	if ROLE not in roles or roles & HEAD_ROLES:
		from bigdaddy_hospitality.setup.stores_view import landing_for as stores_landing

		return stores_landing(user, roles)  # stores users: Stores only (3 Dec 2026)
	return {"route": route, "workspace": LANDING, "doctypes": ALLOWED_DOCTYPES}


def dock_guard(doc, method=None):
	"""Dock validate: the Purchase Head and the purchase executives keep the shared procurement rail; they cannot save
	a personal rail arrangement (one brought back every module onto the Purchase Head's rail, 1 Dec 2026)."""
	if frappe.flags.in_install or frappe.flags.in_migrate or frappe.flags.in_patch:
		return
	user = doc.get("user")
	if user and landing_for(user):
		frappe.throw(frappe._("The procurement menu is fixed for purchase users."), frappe.PermissionError)


def remove_personal_docks() -> list[str]:
	"""Delete the personal rail arrangements of procurement-only users (see dock_guard). Re-runnable:

		bench --site <site> execute bigdaddy_hospitality.procurement.purchase_view.remove_personal_docks
	"""
	users = sorted({u for u in frappe.get_all("Dock", filters={"user": ["is", "set"]}, pluck="user") if u and landing_for(u)})
	if not users:
		return []  # never touch the site's or the apps' own rails (user empty)
	names = [d.name for d in frappe.get_all("Dock", filters={"user": ["in", users]}, fields=["name", "user"])
		if d.user in users]
	for n in names:
		frappe.delete_doc("Dock", n, ignore_permissions=True, force=True)
	frappe.clear_cache()
	frappe.db.commit()
	return names
