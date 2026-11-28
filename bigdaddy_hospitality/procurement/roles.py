"""Procurement roles (needed before the procurement DocTypes, whose permissions reference them)."""

import frappe

ROLES = {
	"BD Department Head": "L1 approver: approves requisitions and indents of the departments they head",
	"BD Finance Approver": "L2 approver: budget and financial authorisation",
	"BD Operations Head": "L3 approver: operational authorisation",
	"BD Corporate Management": "L4 approver: corporate approvals above the configured threshold",
	"BD Ownership": "L5 approver: ownership / director approvals for high-value procurement",
	"BD Purchase Executive": "Executes assigned procurement: RFQs, quotations, comparisons, purchase orders",
	"BD Purchase Head": "Assigns approved requisitions, monitors procurement, approves suppliers",
	"BD Store Head": "Inventory, material indents, material issues, item master",
	"BD Implementation Team": "Shyphan implementation team: protected configuration (workflows, fields, print formats)",
}


def ensure_roles():
	for role, desc in ROLES.items():
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1, "description": desc}).insert(
				ignore_permissions=True)
