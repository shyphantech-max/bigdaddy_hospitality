"""Who may process an assigned requisition (client, 30 Nov 2026).

* An assigned Purchase Requisition is processed only by its assignee(s): another purchase executive cannot raise
  an RFQ, Supplier Quotation, Quotation Comparison or Purchase Order from it, nor change one raised by a
  colleague. The Purchase Head / Purchase Manager (TRACK_ROLES) can always act, and can transfer the task.
* Stop / Re-open on an approved requisition: the Purchase Head's decision, with a reason recorded on the
  timeline. "Stop" puts purchasing on hold (no RFQ / PO can be raised); "Re-open" lets it continue.
"""

import frappe
from frappe import _
from frappe.utils.user import get_user_fullname

from bigdaddy_hospitality.procurement.assignments import can_track, open_task_users

EXEC_ROLES = {"BD Purchase Executive", "Purchase User"}
DOWNSTREAM = ("Request for Quotation", "Supplier Quotation", "Purchase Order", "BD Quotation Comparison")


def _is_executive(user) -> bool:
	if user in ("Administrator", "Guest") or can_track(user):
		return False
	return bool(set(frappe.get_roles(user)) & EXEC_ROLES)


def _names(users):
	return ", ".join(get_user_fullname(u) for u in users)


def source_requisitions(doc) -> set:
	mrs = {r.get("material_request") for r in doc.get("items") or [] if r.get("material_request")}
	if doc.doctype == "Request for Quotation" and doc.get("bd_material_request"):
		mrs.add(doc.bd_material_request)
	if doc.doctype == "BD Quotation Comparison" and doc.get("request_for_quotation"):
		rfq = frappe.db.get_value("Request for Quotation", doc.request_for_quotation, "bd_material_request") \
			if frappe.get_meta("Request for Quotation").has_field("bd_material_request") else None
		if rfq:
			mrs.add(rfq)
	return {m for m in mrs if m}


def may_process_requisition(name, user=None) -> tuple[bool, list]:
	"""(allowed, assignees). Allowed when nobody holds an open task on it, or the user is one of the holders."""
	user = user or frappe.session.user
	users = open_task_users("Material Request", name)
	if not users or not _is_executive(user) or user in users:
		return True, users
	return False, users


def guard(doc, method=None):
	"""validate / before_cancel of RFQ, Supplier Quotation, Comparison and Purchase Order."""
	if frappe.flags.in_install or frappe.flags.in_migrate or frappe.flags.in_patch or doc.flags.get("bd_system"):
		return
	user = frappe.session.user
	if not _is_executive(user):
		return
	for mr in sorted(source_requisitions(doc)):
		ok, users = may_process_requisition(mr, user)
		if not ok:
			frappe.throw(_("Requisition {0} is assigned to {1}. Only the assignee (or the Purchase Head) can process it: "
				"ask the Purchase Head to transfer the task to you.").format(frappe.bold(mr), frappe.bold(_names(users))),
				frappe.PermissionError, title=_("Assigned to someone else"))
	if doc.is_new():
		return
	owner = frappe.db.get_value(doc.doctype, doc.name, "owner")
	holders = open_task_users(doc.doctype, doc.name)
	if user == owner or user in holders:
		return
	if holders or _is_executive(owner):
		frappe.throw(_("{0} {1} is {2}'s work. Only they (or the Purchase Head) can change it.").format(
			_(doc.doctype), frappe.bold(doc.name), frappe.bold(_names(holders or [owner]))),
			frappe.PermissionError, title=_("Someone else's document"))


@frappe.whitelist()
def processing_rights(name: str) -> dict:
	"""For the requisition form: may the signed-in user raise documents from it?"""
	frappe.get_doc("Material Request", name).check_permission("read")
	ok, users = may_process_requisition(name)
	return {"allowed": ok, "assignees": users, "names": _names(users), "head": can_track()}


# ---- Stop / Re-open --------------------------------------------------------------------------------


@frappe.whitelist()
def update_status(name, status, reason=None):
	"""Replaces ERPNext's Material Request update_status (Stop / Re-open): Purchase Head only on requisitions,
	reason required to stop, both recorded on the timeline."""
	from erpnext.stock.doctype.material_request.material_request import update_status as erpnext_update_status

	doc = frappe.get_doc("Material Request", name)
	is_req = doc.material_request_type in ("Purchase", "Manufacture")
	if is_req and not can_track():
		frappe.throw(_("Only the Purchase Head can stop or re-open a requisition."), frappe.PermissionError)
	reason = (reason or "").strip()
	if is_req and status == "Stopped" and not reason:
		frappe.throw(_("Give the reason for stopping this requisition."))
	erpnext_update_status(name, status)
	if status == "Stopped":
		doc.add_comment("Info", _("Purchasing stopped (on hold){0}").format(f": {frappe.utils.escape_html(reason)}" if reason else ""))
	else:
		doc.add_comment("Info", _("Re-opened: purchasing can continue{0}").format(
			f" ({frappe.utils.escape_html(reason)})" if reason else ""))
	return frappe.db.get_value("Material Request", name, "status")


# ---- who hears about it ----------------------------------------------------------------------------


def purchase_heads():
	from bigdaddy_hospitality.notifications import users_with_roles

	return users_with_roles("BD Purchase Head") or users_with_roles("Purchase Manager")


def people_on(doctype, name, doc=None):
	"""The people a procurement document belongs to: its owner / requester and the holders of its open tasks."""
	doc = doc or frappe.get_doc(doctype, name)
	users = {doc.owner, doc.get("bd_requested_by")} | set(open_task_users(doctype, name))
	return [u for u in users if u and u not in ("Administrator", "Guest")]
