"""Departments, role profiles and starter staff logins for Big Daddy.

Logins are role mailboxes on the client's domain (e.g. frontoffice.head@bigdaddy.in), not named
people: Big Daddy should rename/re-assign them to real staff. Passwords are generated only when a
user is first created and are returned to the caller - they are never stored in code and an
existing user's password is never overwritten.

	bench --site <site> execute bigdaddy_hospitality.setup.staff.setup_staff \
		--kwargs '{"company": "...", "domain": "bigdaddy.in"}'
"""

import secrets
import string

import frappe

# department -> parent "All Departments"
DEPARTMENTS = [
	"Management", "IT", "Accounts", "Purchase", "Stores", "Front Office",
	"Food & Beverage", "Sales", "Marketing", "Audit",
]

ROLE_PROFILES = {
	"BD General Manager": ["Big Daddy Manager", "BD Department Requester", "Accounts Manager", "Sales Manager", "Purchase Manager",
		"Stock Manager", "Report Manager", "Analytics"],
	"BD IT Administrator": ["System Manager", "Big Daddy Manager", "Report Manager"],
	"BD Finance Head": ["Accounts Manager", "Accounts User", "Report Manager", "Analytics"],
	"BD Accounts Executive": ["Accounts User"],
	"BD Purchase Head": ["Purchase Manager", "Purchase Master Manager", "Purchase User", "Item Manager", "Stock User"],
	"BD Purchase Executive": ["Purchase User", "Stock User"],
	"BD Stores Head": ["Stock Manager", "Stock User", "Item Manager"],
	"BD Store Keeper": ["Stock User"],
	"BD Front Office Head": ["Entry Desk", "Sales User", "BD Cashier", "Report Manager", "BD Department Requester"],
	"BD Entry Desk Executive": ["Entry Desk", "Sales User", "BD Cashier"],
	"BD F&B Manager": ["Big Daddy Manager", "Outlet Captain", "Stock User", "Sales User", "BD Department Requester"],
	"BD Outlet Captain": ["Outlet Captain", "Sales User", "BD Cashier", "BD Department Requester"],
	"BD Sales & Bookings": ["Sales Manager", "Sales User", "Entry Desk", "BD Cashier"],
	"BD Auditor": ["Auditor", "Report Manager"],
}

HOSPITALITY_APP = "bigdaddy_hospitality"

# local-part, full name, department, role profile, lands in Big Daddy app?
STAFF = [
	("gm", "General Manager", "Management", "BD General Manager", True),
	("it.admin", "IT Administrator", "IT", "BD IT Administrator", False),
	("finance.head", "Finance Head", "Accounts", "BD Finance Head", False),
	("accounts", "Accounts Executive", "Accounts", "BD Accounts Executive", False),
	("purchase.head", "Purchase Head", "Purchase", "BD Purchase Head", False),
	("purchase", "Purchase Executive", "Purchase", "BD Purchase Executive", False),
	("stores.head", "Stores Head", "Stores", "BD Stores Head", False),
	("stores", "Store Keeper", "Stores", "BD Store Keeper", False),
	("frontoffice.head", "Front Office Head", "Front Office", "BD Front Office Head", True),
	("entrydesk1", "Entry Desk Executive 1", "Front Office", "BD Entry Desk Executive", True),
	("entrydesk2", "Entry Desk Executive 2", "Front Office", "BD Entry Desk Executive", True),
	("fnb.manager", "F&B Manager", "Food & Beverage", "BD F&B Manager", True),
	("aishorum.captain", "Aish-O-Rum Captain", "Food & Beverage", "BD Outlet Captain", True),
	("hightide.captain", "High Tide Captain", "Food & Beverage", "BD Outlet Captain", True),
	("hazoor.captain", "Hazoor Lounge Captain", "Food & Beverage", "BD Outlet Captain", True),
	("daddysclub.captain", "Daddy's Club Captain", "Food & Beverage", "BD Outlet Captain", True),
	("sales.head", "Sales & Bookings Head", "Sales", "BD Sales & Bookings", True),
	("bookings", "Bookings Executive", "Sales", "BD Sales & Bookings", True),
	("auditor", "Internal Auditor", "Audit", "BD Auditor", False),
]


def _password(length=14):
	alphabet = string.ascii_letters + string.digits
	core = "".join(secrets.choice(alphabet) for _ in range(length - 2))
	return f"Bd{core}@"  # guarantees upper, lower, digit-ish and symbol for password policies


def setup_staff(company: str, domain: str = "bigdaddy.in") -> list[dict]:
	from bigdaddy_hospitality.setup.operations import ensure_requester_role
	from bigdaddy_hospitality.setup.permissions import ensure_cashier_permissions

	ensure_cashier_permissions()
	ensure_requester_role()
	abbr = frappe.db.get_value("Company", company, "abbr")
	if not abbr:
		frappe.throw(f"Company {company} not found")

	for dept in DEPARTMENTS:
		if not frappe.db.exists("Department", f"{dept} - {abbr}"):
			frappe.get_doc({"doctype": "Department", "department_name": dept, "company": company,
				"parent_department": "All Departments"}).insert(ignore_permissions=True)

	for profile, roles in ROLE_PROFILES.items():
		rp = frappe.get_doc("Role Profile", profile) if frappe.db.exists("Role Profile", profile) else frappe.new_doc("Role Profile")
		rp.role_profile = profile
		rp.set("roles", [{"role": r} for r in roles])
		rp.save(ignore_permissions=True)

	created = []
	for local, full_name, dept, profile, hospitality in STAFF:
		email = f"{local}@{domain}"
		if frappe.db.exists("User", email):
			# re-save so the user's roles match the (possibly updated) role profile right now,
			# instead of waiting for Role Profile's queued update_all_users job
			frappe.clear_document_cache("Role Profile", profile)
			frappe.get_doc("User", email).save(ignore_permissions=True)
			created.append({"email": email, "name": full_name, "department": dept, "profile": profile, "password": None})
			continue
		first, _, last = full_name.partition(" ")
		pwd = _password()
		user = frappe.get_doc({
			"doctype": "User", "email": email, "first_name": first, "last_name": last,
			"send_welcome_email": 0, "user_type": "System User",
			"role_profiles": [{"role_profile": profile}],
			"default_app": HOSPITALITY_APP if hospitality else "erpnext",
			"new_password": pwd,
			"bio": f"Department: {dept} - {company}",
		})
		user.flags.no_welcome_mail = True
		user.insert(ignore_permissions=True)
		frappe.defaults.set_user_default("company", company, email)
		created.append({"email": email, "name": full_name, "department": dept, "profile": profile, "password": pwd})

	frappe.db.commit()
	return created
