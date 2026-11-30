"""Revoke a submitted RFQ so it can be edited again (client request, 30 Nov 2026).

* A purchase executive asks for it: "Request Revoke" with a reason. The Purchase Head is notified.
* The Purchase Head approves (or rejects) the request, or revokes an RFQ on their own.
* Revoking cancels the RFQ and opens an amended draft (same number + "-1") with all its data, ready to edit
  and submit again. The requester is told where the editable copy is.
* Only the Purchase Head (TRACK_ROLES) may cancel an RFQ, so nobody skips the approval with the Cancel button.
"""

import frappe
from frappe import _
from frappe.utils import escape_html, get_url_to_form, now_datetime
from frappe.utils.user import get_user_fullname

from bigdaddy_hospitality.procurement.assignments import can_track

DT = "Request for Quotation"
REQUESTED, APPROVED, REJECTED = "Requested", "Approved", "Rejected"

FIELDS = [
	dict(fieldname="bd_revoke_section", label="Revoke", fieldtype="Section Break", collapsible=1, hidden=1),
	dict(fieldname="bd_revoke_status", label="Revoke Status", fieldtype="Select",
		options=f"\n{REQUESTED}\n{APPROVED}\n{REJECTED}", read_only=1, allow_on_submit=1, no_copy=1),
	dict(fieldname="bd_revoke_reason", label="Revoke Reason", fieldtype="Small Text", read_only=1, allow_on_submit=1, no_copy=1),
	dict(fieldname="bd_revoke_requested_by", label="Revoke Requested By", fieldtype="Link", options="User", read_only=1,
		allow_on_submit=1, no_copy=1),
	dict(fieldname="bd_revoke_requested_on", label="Revoke Requested On", fieldtype="Datetime", read_only=1,
		allow_on_submit=1, no_copy=1),
	dict(fieldname="bd_revoke_decided_by", label="Revoke Decided By", fieldtype="Link", options="User", read_only=1,
		allow_on_submit=1, no_copy=1),
	dict(fieldname="bd_revoke_note", label="Revoke Decision Note", fieldtype="Small Text", read_only=1, allow_on_submit=1,
		no_copy=1),
	dict(fieldname="bd_revoked_to", label="Editable Copy", fieldtype="Link", options=DT, read_only=1, allow_on_submit=1,
		no_copy=1),
]


def setup_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	if not frappe.db.exists("DocType", DT):
		return
	after = frappe.get_meta(DT).fields[-1].fieldname
	defs = []
	for f in FIELDS:
		f = dict(f, insert_after=after)
		after = f["fieldname"]
		defs.append(f)
	create_custom_fields({DT: defs}, update=True)
	frappe.clear_cache(doctype=DT)


def after_migrate():
	setup_fields()


def _who(user):
	return f"<b>{escape_html(get_user_fullname(user))}</b>"


def _notify(users, rfq, subject):
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	users = [u for u in set(users or []) if u and u != frappe.session.user]
	if users:
		enqueue_create_notification(users, {"type": "Alert", "document_type": DT, "document_name": rfq,
			"subject": subject, "from_user": frappe.session.user})


def _heads():
	from bigdaddy_hospitality.procurement.suppliers import _approvers

	users = _approvers()
	return [u for u in users if "BD Purchase Head" in frappe.get_roles(u)] or users


def _submitted_rfq(name):
	doc = frappe.get_doc(DT, name)
	if doc.docstatus != 1:
		frappe.throw(_("{0} is not submitted, so there is nothing to revoke.").format(name))
	return doc


def _quotes_against(name):
	return frappe.get_all("Supplier Quotation Item", filters={"request_for_quotation": name, "docstatus": 1},
		pluck="parent", distinct=True)


def before_cancel(doc, method=None):
	"""Cancelling an RFQ is the Purchase Head's decision; everyone else asks through Request Revoke."""
	if doc.flags.get("bd_revoke") or can_track():
		return
	frappe.throw(_("Only the Purchase Head can cancel an RFQ. Use <b>Request Revoke</b> to ask for it to be opened for editing."),
		frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def request_revoke(rfq: str, reason: str):
	doc = _submitted_rfq(rfq)
	if not frappe.has_permission(DT, "write", doc=doc):
		frappe.throw(_("You cannot change this RFQ."), frappe.PermissionError)
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Please give a reason for revoking the RFQ."))
	if doc.get("bd_revoke_status") == REQUESTED:
		frappe.throw(_("A revoke request is already waiting for the Purchase Head."))
	doc.db_set({"bd_revoke_status": REQUESTED, "bd_revoke_reason": reason, "bd_revoke_requested_by": frappe.session.user,
		"bd_revoke_requested_on": now_datetime(), "bd_revoke_decided_by": None, "bd_revoke_note": None})
	doc.add_comment("Comment", _("Asked to revoke this RFQ for editing. Reason: {0}").format(escape_html(reason)))
	_notify(_heads(), rfq, _("{0} asked to revoke RFQ {1} for editing: please approve or reject").format(
		_who(frappe.session.user), f"<b>{escape_html(rfq)}</b>"))
	return REQUESTED


@frappe.whitelist(methods=["POST"])
def revoke(rfq: str, reason: str | None = None):
	"""Purchase Head: cancel the RFQ and open an amended draft to edit. Approves a waiting request too."""
	if not can_track():
		frappe.throw(_("Only the Purchase Head can revoke an RFQ."), frappe.PermissionError)
	doc = _submitted_rfq(rfq)
	quotes = _quotes_against(rfq)
	if quotes:
		frappe.throw(_("Supplier quotations {0} are already submitted against this RFQ. Cancel them first, then revoke the RFQ.")
			.format(", ".join(frappe.bold(q) for q in quotes)))
	requested = doc.get("bd_revoke_status") == REQUESTED
	requester = doc.get("bd_revoke_requested_by")
	note = (reason or "").strip() or None
	if not requested:
		doc.db_set({"bd_revoke_reason": note, "bd_revoke_requested_by": frappe.session.user,
			"bd_revoke_requested_on": now_datetime()})
	doc.reload()
	doc.flags.bd_revoke = True
	doc.cancel()

	new = frappe.copy_doc(doc)
	new.amended_from = doc.name
	for f in FIELDS:  # the copy starts clean: no revoke history of its own
		if f["fieldtype"] != "Section Break":
			new.set(f["fieldname"], None)
	new.docstatus = 0
	new.status = "Draft"
	new.flags.bd_revoke = True
	# the copy is a draft to be corrected: its checks (deadline, lines...) run when it is saved or submitted again
	new.flags.ignore_validate = True
	new.flags.ignore_mandatory = True
	new.insert()

	doc.db_set({"bd_revoke_status": APPROVED, "bd_revoke_decided_by": frappe.session.user, "bd_revoke_note": note,
		"bd_revoked_to": new.name})
	doc.add_comment("Comment", _("Revoked by {0}. Editable copy: {1}{2}").format(get_user_fullname(frappe.session.user),
		new.name, f" ({escape_html(note)})" if note else ""))
	if requested and requester:
		_notify([requester], new.name, _("{0} approved revoking RFQ {1}: edit {2} and submit it again").format(
			_who(frappe.session.user), f"<b>{escape_html(rfq)}</b>", f"<b>{escape_html(new.name)}</b>"))
	return {"name": new.name, "url": get_url_to_form(DT, new.name)}


@frappe.whitelist(methods=["POST"])
def reject_revoke(rfq: str, note: str | None = None):
	if not can_track():
		frappe.throw(_("Only the Purchase Head can reject a revoke request."), frappe.PermissionError)
	doc = _submitted_rfq(rfq)
	if doc.get("bd_revoke_status") != REQUESTED:
		frappe.throw(_("There is no revoke request waiting on {0}.").format(rfq))
	note = (note or "").strip() or None
	doc.db_set({"bd_revoke_status": REJECTED, "bd_revoke_decided_by": frappe.session.user, "bd_revoke_note": note})
	doc.add_comment("Comment", _("Revoke request rejected{0}").format(f": {escape_html(note)}" if note else ""))
	_notify([doc.bd_revoke_requested_by], rfq, _("{0} rejected revoking RFQ {1}{2}").format(_who(frappe.session.user),
		f"<b>{escape_html(rfq)}</b>", f": {escape_html(note)}" if note else ""))
	return REJECTED
