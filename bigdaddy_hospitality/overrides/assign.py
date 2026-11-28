"""Assign on procurement documents: Purchase Head and Purchase Manager only (client, 28 Nov).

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
ROLES = {"BD Purchase Head", "Purchase Manager"}


def can_assign(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & ROLES)


def _check(args: dict | None) -> None:
	doctype = (args or frappe.local.form_dict).get("doctype")
	if doctype in DOCTYPES and not can_assign():
		frappe.throw(_("Only the Purchase Head or Purchase Manager can assign a {0}").format(_(doctype)),
			frappe.PermissionError)


@frappe.whitelist()
def add(args: dict[str, Any] | None = None):
	_check(args)
	return assign_to.add(args)


@frappe.whitelist()
def add_multiple(args: dict[str, Any] | None = None):
	_check(args)
	return assign_to.add_multiple(args)
