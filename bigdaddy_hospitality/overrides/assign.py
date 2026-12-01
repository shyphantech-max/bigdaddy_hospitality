"""Assign on procurement documents: the Purchase Head only (client, 28 Nov; Purchase Manager dropped 30 Nov).

Covers the form sidebar "Assign" and the list view "Assign To", "Clear Assignment" and "Apply Assignment Rule"
actions (1 Dec 2026: the last two were still open to purchase executives), which call the endpoints below.
bd_assign.js hides the sidebar button for everyone else (same doctypes and roles). Assignments made by
code (assignment rules, BD flows) call Frappe's Python functions directly and are not affected.
"""

from typing import Any

import frappe
from frappe import _
from frappe.desk.form import assign_to

DOCTYPES = {
	"Material Request",
	"Request for Quotation",
	"Supplier Quotation",
	"BD Quotation Comparison",
	"Purchase Order",
	"Purchase Receipt",
	"Purchase Invoice",
	"BD Tender",
	"BD Rate Contract",
	"BD Procurement Task",
}
# the Purchase Head and the authority above them (client, 30 Nov 2026; top authority added 1 Dec 2026)
ROLES = {"BD Purchase Head", "BD Corporate Management", "BD Ownership", "System Manager"}


def can_assign(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & ROLES)


def _check(args: dict | None) -> None:
	doctype = (args or frappe.local.form_dict).get("doctype")
	if doctype in DOCTYPES and not can_assign():
		frappe.throw(_("Only the Purchase Head can assign a {0}").format(_(doctype)),
			frappe.PermissionError)


@frappe.whitelist()
def add(args: dict[str, Any] | None = None):
	_check(args)
	return assign_to.add(args)


@frappe.whitelist()
def add_multiple(args: dict[str, Any] | None = None):
	_check(args)
	return assign_to.add_multiple(args)


@frappe.whitelist()
def remove_multiple(doctype: str, names: str):
	"""List view "Clear Assignment"."""
	_check({"doctype": doctype})
	return assign_to.remove_multiple(doctype, names)


@frappe.whitelist()
def bulk_apply(doctype: str, docnames: str | list[str]):
	"""List view "Apply Assignment Rule"."""
	from frappe.automation.doctype.assignment_rule import assignment_rule

	_check({"doctype": doctype})
	return assignment_rule.bulk_apply(doctype, docnames)
