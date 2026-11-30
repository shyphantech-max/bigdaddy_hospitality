"""Assign on procurement documents: the Purchase Head only (client, 28 Nov; Purchase Manager dropped 30 Nov).

Covers the form sidebar "Assign" and the list view "Assign To" action, which call these two endpoints.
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
ROLES = {"BD Purchase Head"}  # only the Purchase Head assigns (client, 30 Nov 2026)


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
