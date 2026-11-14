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
