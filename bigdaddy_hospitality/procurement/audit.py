"""Deletion control, protected configuration and audit-log protection (active when the controls are on).

Deletion   procurement / stock transactions are never deleted once they left their first draft: they are
		   cancelled, amended or reversed instead (submitted documents already cannot be deleted in ERPNext).
		   The owner may delete their own untouched draft; the implementation team may delete drafts.
Config     only the implementation team (and Administrator, kept as the emergency account) may change
		   custom fields, form properties, workflows, print formats, naming, permissions and procurement
		   settings. Every such change is versioned (track changes) so it can be reviewed and rolled back.
Audit log  Version / Activity / Access logs cannot be changed or deleted by anyone but Administrator.
"""

import frappe
from frappe import _

from bigdaddy_hospitality.procurement import enabled

TRANSACTIONS = {"Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order", "Purchase Receipt",
	"Purchase Invoice", "Stock Entry", "BD Quotation Comparison", "BD Tender", "BD Procurement Task", "Budget",
	"Supplier", "Item", "BD Location", "Company"}
CONFIG = {"Custom Field", "Property Setter", "Workflow", "Workflow State", "Workflow Action Master", "Print Format",
	"Client Script", "Server Script", "Custom DocPerm", "DocPerm", "Role", "Role Profile", "Document Naming Rule",
	"BD Procurement Settings", "Letter Head", "Notification", "Email Template", "Number Card", "Dashboard Chart",
	"Workspace", "Report"}
LOGS = {"Version", "Activity Log", "Access Log"}
IMPLEMENTATION = {"BD Implementation Team"}


def _system_context() -> bool:
	f = frappe.flags
	return bool(f.in_install or f.in_migrate or f.in_patch or f.in_setup_wizard or f.in_fixtures
		or f.in_import and frappe.session.user == "Administrator" or f.bd_setup)


def _is_implementation(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & IMPLEMENTATION)


def on_trash(doc, method=None):
	if not enabled() or _system_context():
		return
	dt = doc.doctype
	if dt in LOGS and frappe.session.user != "Administrator":
		frappe.throw(_("Audit records cannot be deleted"), frappe.PermissionError)
	if dt in CONFIG and not _is_implementation():
		frappe.throw(_("{0} is protected configuration: changes go through the Shyphan implementation team").format(_(dt)),
			frappe.PermissionError)
	if dt in TRANSACTIONS:
		untouched = doc.docstatus == 0 and (doc.get("workflow_state") in (None, "", "Draft"))
		own = doc.owner == frappe.session.user
		if not untouched or not (own or _is_implementation()):
			frappe.throw(_("{0} {1} cannot be deleted: cancel or amend it instead (audit trail)").format(_(dt), doc.name),
				frappe.PermissionError)


def protect_config(doc, method=None):
	"""validate on configuration doctypes."""
	if not enabled() or _system_context():
		return
	if doc.doctype in CONFIG and not _is_implementation():
		if doc.doctype in ("Number Card", "Dashboard Chart", "Workspace", "Report") and doc.is_new() and not doc.get("is_standard"):
			return  # personal (non-standard, new) reports / charts / workspaces stay allowed
		if doc.doctype == "Workspace" and not doc.get("public"):
			return
		frappe.throw(_("{0} is protected configuration: request the change through Client IT, authorised by e-mail, "
			"for the Shyphan implementation team").format(_(doc.doctype)), frappe.PermissionError)


def protect_logs(doc, method=None):
	if enabled() and not doc.is_new() and frappe.session.user != "Administrator" and not _system_context():
		frappe.throw(_("Audit records cannot be changed"), frappe.PermissionError)
