"""Approval trail for workflow documents (requisitions, purchase orders).

* ``set_remark`` keeps the remark typed in the approval dialog for a few minutes; the workflow comment Frappe writes
  for the transition picks it up (stored in Comment.subject, so Frappe's own timeline is unchanged).
* Rejecting needs a reason (checked on the server).
* ``approval_status``: current state, who it is waiting with, and the full history with remarks.
* Approvers are notified when a document is sent to them; the requester when it is approved or rejected.
"""

import json

import frappe
from frappe import _
from frappe.utils import escape_html, get_datetime, now_datetime, pretty_date, strip_html
from frappe.utils.user import get_user_fullname

DOCS = ("Material Request", "Purchase Order")
REMARK_TTL = 600
REJECT_WORDS = ("reject",)


def _key(doctype, name, user=None):
	return f"bd_wf_remark:{doctype}:{name}:{user or frappe.session.user}"


def _workflow(doctype):
	from frappe.model.workflow import get_workflow_name

	name = get_workflow_name(doctype)
	return frappe.get_cached_doc("Workflow", name) if name else None


def _designation(user):
	if frappe.get_meta("User").has_field("bd_designation"):
		return frappe.db.get_value("User", user, "bd_designation") or ""
	return ""


@frappe.whitelist()
def set_remark(doctype, name, action, remarks=None, from_state=None):
	if doctype not in DOCS:
		frappe.throw(_("Not an approval document."))
	frappe.get_doc(doctype, name).check_permission("read")
	remarks = (remarks or "").strip()
	if any(w in (action or "").lower() for w in REJECT_WORDS) and not remarks:
		frappe.throw(_("Please give the reason for rejecting."))
	frappe.cache.set_value(_key(doctype, name), {"action": action, "remarks": remarks[:1000], "from_state": from_state},
		expires_in_sec=REMARK_TTL)
	return True


def _pending_remark(doctype, name):
	return frappe.cache.get_value(_key(doctype, name)) or {}


def validate_transition(doc, method=None):
	"""A rejection must carry a reason (given in the approval dialog)."""
	if doc.doctype not in DOCS or doc.is_new() or not doc.meta.has_field("workflow_state"):
		return
	before = frappe.db.get_value(doc.doctype, doc.name, "workflow_state")
	new = doc.get("workflow_state")
	if not new or new == before or "reject" not in new.lower():
		return
	if not (_pending_remark(doc.doctype, doc.name).get("remarks") or "").strip():
		frappe.throw(_("Please give the reason for rejecting {0}.").format(doc.name), title=_("Reason required"))


def comment_before_insert(doc, method=None):
	"""Frappe's workflow comment for the transition: attach the remark and the step it came from."""
	if doc.comment_type != "Workflow" or doc.reference_doctype not in DOCS:
		return
	r = _pending_remark(doc.reference_doctype, doc.reference_name)
	frappe.cache.delete_value(_key(doc.reference_doctype, doc.reference_name))
	doc.subject = json.dumps({"action": r.get("action"), "remarks": r.get("remarks") or "", "from_state": r.get("from_state")})


def comment_after_insert(doc, method=None):
	if doc.comment_type != "Workflow" or doc.reference_doctype not in DOCS:
		return
	try:
		_notify(doc)
	except Exception:
		frappe.log_error("BD approval notification")


def _label(doc):
	if doc.doctype == "Material Request":
		return {"Purchase": _("Purchase Requisition"), "Manufacture": _("Work Order Requisition")}.get(
			doc.material_request_type, _("Material Indent"))
	return _(doc.doctype)


def _notify(comment):
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	doc = frappe.get_doc(comment.reference_doctype, comment.reference_name)
	state = strip_html(comment.content or "")
	actor = frappe.session.user
	meta = json.loads(comment.subject or "{}") if (comment.subject or "").startswith("{") else {}
	remark = meta.get("remarks") or ""
	what = f"{escape_html(_label(doc))} <b>{escape_html(doc.name)}</b>"
	by = f"<b>{escape_html(get_user_fullname(actor))}</b>"
	if _waiting(doc):
		users = [u["user"] for u in approvers(doc) if u["user"] != actor]
		subject = _("{0} sent {1} for your approval").format(by, what)
	else:
		users = [u for u in {doc.owner, doc.get("bd_requested_by")} if u and u != actor and u != "Administrator"]
		subject = _("{0} {1}: {2}").format(what, escape_html(_(state).lower()), by)
	if remark:
		subject += f" – “{escape_html(remark[:140])}”"
	if users:
		enqueue_create_notification(users, {"type": "Alert", "document_type": doc.doctype, "document_name": doc.name,
			"subject": subject, "from_user": actor, "email_content": f"<p>{escape_html(remark)}</p>" if remark else None})


def _forward(wf, state):
	"""Transitions out of a state that need someone other than the sender (approve / reject)."""
	return [t for t in wf.transitions if t.state == state and t.next_state != state and t.allowed != "All"
		and "cancel" not in (t.action or "").lower()]


def _waiting(doc):
	wf = _workflow(doc.doctype)
	return bool(wf and doc.get("workflow_state") and _forward(wf, doc.workflow_state) and doc.docstatus == 0)


def approvers(doc):
	"""People who can act on the document now (role holders who can open it; not the creator when self-approval is off)."""
	wf = _workflow(doc.doctype)
	if not wf or not doc.get("workflow_state"):
		return []
	from frappe.model.workflow import is_transition_condition_satisfied

	out = {}
	for t in _forward(wf, doc.workflow_state):
		if t.condition and not is_transition_condition_satisfied(t, doc):
			continue
		users = frappe.get_all("Has Role", filters={"role": t.allowed, "parenttype": "User"}, pluck="parent", distinct=True)
		for u in users:
			if u in out or u in ("Administrator", "Guest"):
				continue
			if not frappe.db.get_value("User", u, "enabled") or frappe.db.get_value("User", u, "user_type") != "System User":
				continue
			if not t.allow_self_approval and u == doc.owner:
				continue
			if not frappe.has_permission(doc.doctype, "read", doc=doc, user=u):
				continue
			out[u] = {"user": u, "name": get_user_fullname(u), "designation": _designation(u), "actions": []}
		for u in out.values():
			if t.action not in u["actions"] and (t.allow_self_approval or u["user"] != doc.owner):
				u["actions"].append(t.action)
	# an approver is someone who can move it forward, not only reject it
	keep = [u for u in out.values() if any("reject" not in a.lower() for a in u["actions"])]
	return sorted(keep, key=lambda x: x["name"] or "")


@frappe.whitelist()
def approval_status(doctype, name):
	if doctype not in DOCS:
		return None
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	wf = _workflow(doctype)
	if not wf:
		return None
	rows = frappe.get_all("Comment", filters={"reference_doctype": doctype, "reference_name": name, "comment_type": "Workflow"},
		fields=["content", "subject", "owner", "creation"], order_by="creation asc")
	style = {s.state: (frappe.get_cached_value("Workflow State", s.state, "style") or "") for s in wf.states}
	history = [{"state": _("Created"), "by": get_user_fullname(doc.owner), "user": doc.owner, "designation": _designation(doc.owner),
		"at": str(doc.creation), "remarks": "", "kind": "created"}]
	prev = wf.states[0].state if wf.states else None
	for c in rows:
		meta = json.loads(c.subject) if (c.subject or "").startswith("{") else {}
		state = strip_html(c.content or "")
		history.append({"state": state, "action": meta.get("action"), "from_state": meta.get("from_state") or prev,
			"by": get_user_fullname(c.owner), "user": c.owner, "designation": _designation(c.owner), "at": str(c.creation),
			"ago": pretty_date(c.creation), "remarks": meta.get("remarks") or "", "style": style.get(state, ""),
			"kind": "reject" if "reject" in state.lower() else "approve" if state.lower() in ("approved", "submitted") else "step"})
		prev = state
	waiting = _waiting(doc)
	sent = next((h for h in reversed(history) if h.get("state") == doc.workflow_state), None)
	me = frappe.session.user
	who = approvers(doc) if waiting else []
	roles = set(frappe.get_roles(me))
	self_blocked = waiting and me == doc.owner and me not in [u["user"] for u in who] and any(
		not t.allow_self_approval and t.allowed in roles for t in _forward(wf, doc.workflow_state))
	since = get_datetime(sent["at"]) if sent and waiting else None
	return {"state": doc.workflow_state, "style": style.get(doc.workflow_state, ""), "waiting": waiting,
		"approvers": who, "sent_by": sent and sent["by"], "sent_at": sent and sent["at"],
		"waiting_days": round((now_datetime() - since).total_seconds() / 86400, 1) if since else None,
		"self_blocked": bool(self_blocked), "history": history,
		"can_act": me in [u["user"] for u in who]}
