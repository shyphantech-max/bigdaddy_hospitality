"""Narrow, auditable permissions for Big Daddy roles that ERPNext does not ship.

BD Cashier: front-desk staff who bill entry packages and take payment. They must NOT get
"Accounts User", which also exposes the General Ledger, journals and the chart of accounts.
"""

import frappe
from frappe.permissions import add_permission, update_permission_property

CASHIER = "BD Cashier"

# doctype -> rights at permlevel 0 (no cancel/delete: reversals go to Accounts)
CASHIER_RIGHTS = {
	"Sales Invoice": ("read", "write", "create", "submit", "print", "email"),
	"Payment Entry": ("read", "write", "create", "submit", "print"),
	"Mode of Payment": ("read",),
	# POS billing at outlets: open/close the cashier shift
	"POS Opening Entry": ("read", "write", "create", "submit", "print"),
	"POS Closing Entry": ("read", "write", "create", "submit", "print"),
	"POS Profile": ("read",),
}


def ensure_cashier_permissions():
	if not frappe.db.exists("Role", CASHIER):
		frappe.get_doc({"doctype": "Role", "role_name": CASHIER, "desk_access": 1,
			"description": "Bills entry packages and records payments; no ledger access"}).insert(ignore_permissions=True)

	for doctype, rights in CASHIER_RIGHTS.items():
		if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": CASHIER, "permlevel": 0}):
			add_permission(doctype, CASHIER, 0)
		for ptype in ("read", "write", "create", "submit", "cancel", "delete", "amend", "print", "email", "report", "export", "share"):
			update_permission_property(doctype, CASHIER, 0, ptype, 1 if ptype in rights else 0, validate=False)
	frappe.clear_cache()


# Print where a role can already read: without it Frappe hides Print on the form and Print / PDF on
# every report built on that doctype. Only the "print" right is added; nothing else changes.
PRINT_GRANTS = {
	"POS Invoice": ("Sales User", "Sales Manager"),
	"Purchase Order": ("Stock User",),
	"Purchase Receipt": ("Accounts User",),
	"Sales Order": ("Stock User",),
	"Supplier": ("Accounts User", "Stock User"),
	"GL Entry": ("Auditor",),
	"Stock Ledger Entry": ("Accounts Manager",),
	"Bin": ("Sales Manager", "Stock Manager", "Purchase Manager"),
}


def grant_print_rights() -> list:
	"""Approved by the client on 15 Nov 2026 ("print / PDF missing in the menu")."""
	from frappe.permissions import setup_custom_perms

	done = []
	for doctype, roles in PRINT_GRANTS.items():
		setup_custom_perms(doctype)  # copy the standard rules first so nothing else is lost
		for role in roles:
			name = frappe.db.get_value("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0, "if_owner": 0,
				"read": 1}, "name")
			if name and not frappe.db.get_value("Custom DocPerm", name, "print"):
				frappe.db.set_value("Custom DocPerm", name, "print", 1)
				done.append(f"{doctype}: {role}")
		frappe.clear_cache(doctype=doctype)
	return done


# Company addresses (one per GST location) are filled into purchase / receipt / sales documents automatically and
# rendered for display; ERPNext checks Address read for that. Read-only, nothing else. Approved 27 Nov 2026.
ADDRESS_READ_ROLES = ("Stock User", "Stock Manager", "Purchase Manager", "Sales Manager", "BD Cashier", "Outlet Captain",
	"Entry Desk")


def grant_address_read() -> list:
	from frappe.permissions import setup_custom_perms

	setup_custom_perms("Address")
	done = []
	for role in ADDRESS_READ_ROLES:
		if not frappe.db.exists("Role", role):
			continue
		name = frappe.db.get_value("Custom DocPerm", {"parent": "Address", "role": role, "permlevel": 0, "if_owner": 0}, "name")
		if not name:
			add_permission("Address", role, 0)
			name = frappe.db.get_value("Custom DocPerm", {"parent": "Address", "role": role, "permlevel": 0, "if_owner": 0}, "name")
		for ptype in ("read", "select"):
			if not frappe.db.get_value("Custom DocPerm", name, ptype):
				frappe.db.set_value("Custom DocPerm", name, ptype, 1)
		done.append(role)
	frappe.clear_cache(doctype="Address")
	return done


# Requesting Department on Purchase Requisitions / Material Indents links to Department, which ERPNext only lets HR
# roles read. Buying and stores staff need to pick it (read-only; they cannot create or change departments).
DEPARTMENT_READ_ROLES = ("Purchase User", "Purchase Manager", "Stock User", "Stock Manager")


def grant_department_read() -> list:
	from frappe.permissions import setup_custom_perms

	setup_custom_perms("Department")
	done = []
	for role in DEPARTMENT_READ_ROLES:
		if not frappe.db.exists("Role", role):
			continue
		name = frappe.db.get_value("Custom DocPerm", {"parent": "Department", "role": role, "permlevel": 0, "if_owner": 0}, "name")
		if not name:
			add_permission("Department", role, 0)
			name = frappe.db.get_value("Custom DocPerm", {"parent": "Department", "role": role, "permlevel": 0, "if_owner": 0}, "name")
		for ptype in ("read", "select"):
			if not frappe.db.get_value("Custom DocPerm", name, ptype):
				frappe.db.set_value("Custom DocPerm", name, ptype, 1)
		done.append(role)
	frappe.clear_cache(doctype="Department")
	return done
