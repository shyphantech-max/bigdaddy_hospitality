"""Zoho Inventory business locations -> ERPNext stock locations, departments and POS counters.

Every Zoho location becomes a warehouse so stock can be held or issued there. Departments get a
Department record (used by material indents). Guest-facing counters become an Outlet with its own
cost centre and POS Profile, copied from an existing outlet's profile so payments, tax template and
receipt format match. Create-only: existing records are never changed, except that the POS cashier
login is added to the outlet POS profiles.

	bench --site <site> execute bigdaddy_hospitality.setup.zoho_locations.setup_zoho_locations \
		--kwargs '{"company": "..."}'
"""

import frappe

from bigdaddy_hospitality.setup.install import _ensure

# Zoho location name, ERPNext name, kind, outlet type (POS only), department
#   kind: "pos" = guest billing counter, "store" = stock store, "dept" = department location
LOCATIONS = [
	("Head Office(OLD ) (HO)", "Head Office (Old)", "dept", None, "Head Office (Old)"),
	("Bar 2", "Bar 2", "pos", "Bar", "Food & Beverage"),
	("Bar1", "Bar 1", "pos", "Bar", "Food & Beverage"),
	("Entertenment Dept (ED)", "Entertainment Dept", "dept", None, "Entertainment"),
	("F & B Ship Store", "F&B Ship Store", "pos", "Restaurant", "Food & Beverage"),
	("Front Office (FO)", "Front Office", "dept", None, "Front Office"),
	("Gaming Dept (GD)", "Gaming Dept", "dept", None, "Gaming"),
	("GAMING TECHNICAL", "Gaming Technical", "dept", None, "Gaming Technical"),
	("Guest Kichen (GK)", "Guest Kitchen", "pos", "Kitchen", "Food & Beverage"),
	("Head Office(New ) (HON)", "Head Office (New)", "dept", None, "Head Office (New)"),
	("Housekeeping (HK)", "Housekeeping", "dept", None, "Housekeeping"),
	("IT Dept (IT)", "IT Dept", "dept", None, "IT"),
	("IT Slot Dept (ITS)", "IT Slot Dept", "dept", None, "IT Slot"),
	("Karmali Main Store", "Karmali Main Store", "store", None, "Stores"),
	("Marine Dept (MD)", "Marine Dept", "dept", None, "Marine"),
	("Marketing Dept (MD)", "Marketing Dept", "dept", None, "Marketing"),
	("Purchase Dept (PD)", "Purchase Dept", "dept", None, "Purchase"),
	("Restaurant 1", "Restaurant 1", "pos", "Restaurant", "Food & Beverage"),
	("Security Dept (SD)", "Security Dept", "dept", None, "Security"),
	("Staff Kichen (SK)", "Staff Kitchen", "dept", None, "Staff Kitchen"),
	("Strike (STK)", "Strike", "dept", None, "Strike"),
	("Surveillance Dept (SUD)", "Surveillance Dept", "dept", None, "Surveillance"),
	("Taleigao Main Store", "Taleigao Main Store", "store", None, "Stores"),
	("Transport Dept (TD)", "Transport Dept", "dept", None, "Transport"),
	("VIP Services (VIP)", "VIP Services", "pos", "Lounge", "VIP Services"),
]

NOTE = "Imported from Zoho Inventory location '{0}'."
TEMPLATE_OUTLET = "Aish-O-Rum Bar and Restaurant"  # its POS profile is copied for new counters
CASHIER = ("pos.cashier", "POS", "Cashier", "BD Outlet Captain")  # local-part, first, last, role profile
DEFAULT_COUNTER = "Bar 1"


def zoho_warehouse(zoho_name: str, company: str) -> str | None:
	"""Warehouse for a Zoho location name (for later stock imports)."""
	abbr = frappe.db.get_value("Company", company, "abbr")
	for zoho, name, *_ in LOCATIONS:
		if zoho.strip().lower() == (zoho_name or "").strip().lower():
			return f"{name} - {abbr}"
	return None


def setup_zoho_locations(company: str, domain: str = "bigdaddy.in") -> dict:
	abbr = frappe.db.get_value("Company", company, "abbr")
	if not abbr:
		frappe.throw(f"Company {company} not found")
	wh_root = frappe.db.get_value("Warehouse", {"company": company, "is_group": 1, "parent_warehouse": ["is", "not set"]})
	cc_root = frappe.db.get_value("Cost Center", {"company": company, "is_group": 1, "parent_cost_center": ["is", "not set"]})
	made = {"warehouses": [], "departments": [], "outlets": [], "pos_profiles": [], "cashier": None, "password": None}

	for zoho, name, kind, otype, dept in LOCATIONS:
		wh = f"{name} - {abbr}"
		if not frappe.db.exists("Warehouse", wh):
			_ensure("Warehouse", wh, warehouse_name=name, company=company, parent_warehouse=wh_root)
			made["warehouses"].append(wh)
		dept_name = f"{dept} - {abbr}"
		if not frappe.db.exists("Department", dept_name):
			frappe.get_doc({"doctype": "Department", "department_name": dept, "company": company,
				"parent_department": "All Departments"}).insert(ignore_permissions=True)
			made["departments"].append(dept_name)
		if kind != "pos":
			continue
		cc = f"{name} - {abbr}"
		_ensure("Cost Center", cc, cost_center_name=name, company=company, parent_cost_center=cc_root)
		if not frappe.db.exists("Outlet", name):
			_ensure("Outlet", name, outlet_name=name, outlet_type=otype, company=company, is_active=1,
				warehouse=wh, cost_center=cc, description=NOTE.format(zoho))
			made["outlets"].append(name)
		profile = _ensure_pos_profile(name, wh, cc, company)
		if profile:
			made["pos_profiles"].append(profile)

	made["cashier"], made["password"] = _ensure_cashier(company, domain)
	frappe.db.commit()
	return made


def _ensure_pos_profile(outlet: str, warehouse: str, cost_center: str, company: str) -> str | None:
	name = f"POS - {outlet}"
	if frappe.db.exists("POS Profile", name):
		if not frappe.db.get_value("Outlet", outlet, "pos_profile"):
			frappe.db.set_value("Outlet", outlet, "pos_profile", name)
		return None
	template = frappe.db.get_value("Outlet", TEMPLATE_OUTLET, "pos_profile")
	if not template or not frappe.db.exists("POS Profile", template):
		frappe.throw(f"Template POS profile for {TEMPLATE_OUTLET} not found")
	doc = frappe.copy_doc(frappe.get_doc("POS Profile", template))
	doc.set("applicable_for_users", [])
	doc.update({"__newname": name, "company": company, "bd_outlet": outlet, "warehouse": warehouse,
		"cost_center": cost_center, "write_off_cost_center": cost_center, "disabled": 0})
	doc.insert(ignore_permissions=True)
	frappe.db.set_value("Outlet", outlet, "pos_profile", doc.name)
	return doc.name


def _ensure_cashier(company: str, domain: str):
	"""One cashier login that can bill at every outlet counter (default counter: Bar 1)."""
	from bigdaddy_hospitality.setup.staff import HOSPITALITY_APP, ROLE_PROFILES, _password

	local, first, last, profile = CASHIER
	if not frappe.db.exists("Role Profile", profile):
		from bigdaddy_hospitality.setup.operations import ensure_requester_role
		from bigdaddy_hospitality.setup.permissions import ensure_cashier_permissions

		ensure_cashier_permissions()
		ensure_requester_role()
		rp = frappe.new_doc("Role Profile")
		rp.role_profile = profile
		rp.set("roles", [{"role": r} for r in ROLE_PROFILES[profile]])
		rp.insert(ignore_permissions=True)
	email = f"{local}@{domain}"
	pwd = None
	if not frappe.db.exists("User", email):
		pwd = _password()
		user = frappe.get_doc({
			"doctype": "User", "email": email, "first_name": first, "last_name": last,
			"send_welcome_email": 0, "user_type": "System User",
			"role_profiles": [{"role_profile": profile}], "default_app": HOSPITALITY_APP,
			"new_password": pwd, "bio": f"Department: Food & Beverage - {company}",
		})
		user.flags.no_welcome_mail = True
		user.insert(ignore_permissions=True)
		frappe.defaults.set_user_default("company", company, email)

	default_profile = f"POS - {DEFAULT_COUNTER}"
	outlet_profiles = frappe.get_all("Outlet", {"company": company, "is_active": 1, "pos_profile": ["is", "set"]}, pluck="pos_profile")
	for name in sorted(outlet_profiles, key=lambda p: p != default_profile):
		doc = frappe.get_doc("POS Profile", name)
		if any(u.user == email for u in doc.applicable_for_users):
			continue
		has_default = frappe.db.exists("POS Profile User", {"user": email, "default": 1})
		doc.append("applicable_for_users", {"user": email, "default": 0 if has_default else 1})
		doc.save(ignore_permissions=True)
	return email, pwd
