"""Supplier approval.

Two ways in:
* the full Supplier form (people allowed to create suppliers): approved at once (Registered);
* quick add from an RFQ (purchase executives): Pending approval until the Purchase Head approves it. Such a supplier
  can be invited to quote, but no purchase order can be raised on it until it is approved.
"""

import frappe
from frappe import _
from frappe.utils import escape_html, now_datetime
from frappe.utils.user import get_user_fullname

PENDING, APPROVED, REJECTED = "Pending Approval", "Approved", "Rejected"


def _approvers():
	from bigdaddy_hospitality.procurement.assignments import TRACK_ROLES

	users = frappe.get_all("Has Role", filters={"role": ["in", list(TRACK_ROLES)], "parenttype": "User"}, pluck="parent", distinct=True)
	return [u for u in users if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")
		and frappe.db.get_value("User", u, "user_type") == "System User"]


def before_insert(doc, method=None):
	if not doc.meta.has_field("bd_approval_status"):
		return
	if frappe.flags.bd_quick_supplier:  # quick add: decided in quick_create_supplier
		return
	from bigdaddy_hospitality.procurement.assignments import can_track

	if not can_track():  # added by someone who is not an approver: waits like a quick add
		doc.bd_approval_status = PENDING
		doc.bd_added_from = doc.bd_added_from or _("Supplier form")
		frappe.flags.bd_notify_new_supplier = True
		return
	doc.bd_approval_status = APPROVED
	if doc.meta.has_field("bd_supplier_status") and doc.bd_supplier_status in (None, "", "Prospective"):
		doc.bd_supplier_status = "Registered"
	doc.bd_approved_by = frappe.session.user
	doc.bd_approved_on = now_datetime()


def after_insert(doc, method=None):
	if frappe.flags.pop("bd_notify_new_supplier", None):
		notify_new(doc, doc.get("bd_added_from"))


def validate(doc, method=None):
	"""Approval fields change only through approve_supplier (or the full form by an approver)."""
	if doc.is_new() or not doc.meta.has_field("bd_approval_status") or frappe.flags.bd_supplier_decision:
		return
	from bigdaddy_hospitality.procurement.assignments import can_track

	before = frappe.db.get_value("Supplier", doc.name, ["bd_approval_status", "bd_supplier_status"], as_dict=True) or {}
	changed = before.get("bd_approval_status") != doc.bd_approval_status or (
		before.get("bd_approval_status") != APPROVED and before.get("bd_supplier_status") != doc.get("bd_supplier_status"))
	if changed and not can_track():
		frappe.throw(_("Only the Purchase Head can approve or reject a supplier."), frappe.PermissionError)
	# an approver registering or blocking the supplier (form, or the full controls' register step) decides it
	status = doc.get("bd_supplier_status")
	if can_track() and status != before.get("bd_supplier_status") and status in ("Registered", "Blocked"):
		doc.bd_approval_status = APPROVED if status == "Registered" else REJECTED
		doc.bd_approved_by, doc.bd_approved_on = frappe.session.user, now_datetime()
	if doc.bd_approval_status == PENDING and status == "Registered":
		frappe.throw(_("{0} is waiting for approval: approve it to make it Registered.").format(doc.supplier_name))


def notify_new(doc, reference=None):
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	users = [u for u in _approvers() if u != frappe.session.user]
	if not users:
		return
	subject = _("{0} added supplier {1}{2}: please approve or reject it").format(
		f"<b>{escape_html(get_user_fullname(frappe.session.user))}</b>", f"<b>{escape_html(doc.supplier_name)}</b>",
		_(" (from {0})").format(escape_html(reference)) if reference else "")
	enqueue_create_notification(users, {"type": "Alert", "document_type": "Supplier", "document_name": doc.name,
		"subject": subject, "from_user": frappe.session.user})


@frappe.whitelist()
def approve_supplier(supplier, decision, remarks=None):
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	from bigdaddy_hospitality.procurement.assignments import can_track

	if not can_track():
		frappe.throw(_("Only the Purchase Head can approve or reject a supplier."), frappe.PermissionError)
	if decision not in ("Approve", "Reject"):
		frappe.throw(_("Unknown decision."))
	remarks = (remarks or "").strip()
	if decision == "Reject" and not remarks:
		frappe.throw(_("Please give the reason for rejecting the supplier."))
	doc = frappe.get_doc("Supplier", supplier)
	frappe.flags.bd_supplier_decision = True
	try:
		doc.bd_approval_status = APPROVED if decision == "Approve" else REJECTED
		if doc.meta.has_field("bd_supplier_status"):
			doc.bd_supplier_status = "Registered" if decision == "Approve" else "Blocked"
		doc.bd_approved_by = frappe.session.user
		doc.bd_approved_on = now_datetime()
		doc.bd_approval_remarks = remarks
		doc.save(ignore_permissions=True)
	finally:
		frappe.flags.bd_supplier_decision = False
	doc.add_comment("Info", _("Supplier {0} by {1}{2}").format(_("approved") if decision == "Approve" else _("rejected"),
		get_user_fullname(frappe.session.user), f": {remarks}" if remarks else ""))
	if doc.owner not in (frappe.session.user, "Administrator"):
		enqueue_create_notification([doc.owner], {"type": "Alert", "document_type": "Supplier", "document_name": doc.name,
			"from_user": frappe.session.user, "subject": _("Supplier {0} was {1} by {2}{3}").format(
				f"<b>{escape_html(doc.supplier_name)}</b>", _("approved") if decision == "Approve" else _("rejected"),
				escape_html(get_user_fullname(frappe.session.user)), f" – “{escape_html(remarks)}”" if remarks else "")})
	return doc.bd_approval_status


def pending_list(limit=20):
	if not frappe.get_meta("Supplier").has_field("bd_approval_status"):
		return []
	rows = frappe.get_all("Supplier", filters={"bd_approval_status": PENDING}, fields=["name", "supplier_name", "owner",
		"creation", "bd_added_from", "email_id", "mobile_no", "supplier_group"], order_by="creation asc", limit=limit)
	for r in rows:
		r.added_by = get_user_fullname(r.owner)
	return rows


def check_order_supplier(doc, method=None):
	"""No purchase order on a supplier that is waiting for approval or was rejected."""
	if not doc.get("supplier") or not frappe.get_meta("Supplier").has_field("bd_approval_status"):
		return
	status = frappe.db.get_value("Supplier", doc.supplier, "bd_approval_status")
	if status in (PENDING, REJECTED):
		frappe.throw(_("{0} is {1}: a purchase order can be raised only on an approved supplier. Ask the Purchase Head to approve it.")
			.format(doc.supplier_name or doc.supplier, _(status).lower()), title=_("Supplier not approved"))
