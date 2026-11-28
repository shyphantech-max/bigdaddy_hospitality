"""Five-level, value-based approvals on Frappe Workflow, with the guards Frappe does not provide.

Levels (BD Procurement Settings > Approval Levels, configurable):  L1 Department Head, L2 Finance Head,
L3 Operations Head, L4 Corporate Management, L5 Ownership. Thresholds (configurable) decide how many levels a
value needs (default: up to 5 lakh -> L1-L3, up to 10 lakh -> L1-L4, above -> L1-L5).

Frappe Workflow checks the role of every transition (also on direct API saves). This module adds, on the
server and therefore for the UI, REST API and imports alike:
	* no self-approval (owner or requester), also on direct saves (Frappe checks that only for the button)
	* L1 only by the head of the requesting department
	* purchase roles cannot authorise departmental requirements
	* reasons mandatory for Reject and Return for Correction
	* an approval trail (user, date-time, remarks) on the document
	* material changes while pending send the requisition back to L1
	* notification of the next approvers; escalation of urgent requisitions
"""

import hashlib
import json

import frappe
from frappe import _
from frappe.utils import add_to_date, flt, get_fullname, now_datetime

from bigdaddy_hospitality.notifications import notify, users_with_roles
from bigdaddy_hospitality.procurement import enabled, settings

APPROVE, REJECT, RETURN, SEND, RESUBMIT = "Approve", "Reject", "Return for Correction", "Send for Approval", "Resubmit"
REASON_REQUIRED = (REJECT, RETURN)
PURCHASE_ROLES = ("BD Purchase Executive", "BD Purchase Head", "Purchase User", "Purchase Manager")
DEFAULT_LEVELS = [
	(1, "Department Head", "BD Department Head", "Pending Department Head"),
	(2, "Finance Head", "BD Finance Approver", "Pending Finance Approval"),
	(3, "Operations Head", "BD Operations Head", "Pending Operations Approval"),
	(4, "Corporate Management", "BD Corporate Management", "Pending Corporate Approval"),
	(5, "Ownership / Directors", "BD Ownership", "Pending Ownership Approval"),
]
DEFAULT_THRESHOLDS = [(500000, 3, "Up to INR 5,00,000"), (1000000, 4, "Above 5 lakh up to 10 lakh"),
	(0, 5, "Above INR 10,00,000")]


# ---- configuration ---------------------------------------------------------------------------------


def levels() -> list[dict]:
	rows = sorted(settings().approval_levels or [], key=lambda r: r.level)
	if not rows:
		return [dict(level=l, level_label=lab, role=r, workflow_state=s) for l, lab, r, s in DEFAULT_LEVELS]
	return [dict(level=r.level, level_label=r.level_label, role=r.role,
		workflow_state=r.workflow_state or DEFAULT_LEVELS[r.level - 1][3]) for r in rows]


def level_for_state(state: str | None) -> dict | None:
	return next((l for l in levels() if l["workflow_state"] == state), None)


def required_levels_for(value: float) -> int:
	rows = sorted(settings().thresholds or [], key=lambda r: (flt(r.up_to_amount) == 0, flt(r.up_to_amount)))
	table = [(flt(r.up_to_amount), int(r.required_levels)) for r in rows] or [(a, l) for a, l, _d in DEFAULT_THRESHOLDS]
	for up_to, req in table:
		if up_to == 0 or flt(value) <= up_to:
			return max(1, min(req, len(levels())))
	return len(levels())


def basis_includes(kind: str) -> bool:
	basis = settings().approval_basis or "Both"
	return basis == "Both" or (kind == "estimated" and basis.startswith("Estimated")) or (
		kind == "final" and basis.startswith("Final"))


# ---- per-document helpers -----------------------------------------------------------------------------


def _workflow(doctype):
	from frappe.model.workflow import get_workflow_name

	name = get_workflow_name(doctype)
	return frappe.get_cached_doc("Workflow", name) if name else None


def transition_between(doctype, from_state, to_state):
	wf = _workflow(doctype)
	if not wf:
		return None
	matches = [t for t in wf.transitions if t.state == from_state and t.next_state == to_state]
	return matches[0] if matches else None


def department_head(department: str | None) -> list[str]:
	"""Head(s) of a department; walks up the department tree until one is set."""
	heads, seen = [], set()
	while department and department not in seen:
		seen.add(department)
		head, parent = frappe.db.get_value("Department", department, ["bd_department_head", "parent_department"]) or (None, None)
		if head:
			heads.append(head)
			break
		department = parent
	return heads


def items_fingerprint(doc) -> str:
	rows = [(r.item_code, flt(r.qty), r.uom, flt(r.rate)) for r in doc.get("items", [])]
	return hashlib.sha1(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()


def _remarks_key(doctype, name, user=None):
	return f"bd_action_remarks|{user or frappe.session.user}|{doctype}|{name}"


@frappe.whitelist(methods=["POST"])
def set_action_remarks(doctype: str, name: str, remarks: str | None = None):
	"""Called by the form just before a workflow action (Frappe reloads the document from the DB for the action)."""
	frappe.has_permission(doctype, "read", name, throw=True)
	frappe.cache.set_value(_remarks_key(doctype, name), (remarks or "").strip(), expires_in_sec=600)


def _pop_remarks(doc) -> str:
	key = _remarks_key(doc.doctype, doc.name)
	remarks = frappe.cache.get_value(key) or (doc.get("bd_action_remarks") or "").strip()
	frappe.cache.delete_value(key)
	if doc.meta.has_field("bd_action_remarks"):
		doc.bd_action_remarks = None
	return remarks or ""


def _is_requester(doc, user) -> bool:
	return user in {doc.get("owner"), doc.get("bd_requested_by"), doc.get("prepared_by")} - {None}


def guard_transition(doc, chain: str = "requisition"):
	"""validate: enforce approval rules when the workflow state changes. chain: requisition | commercial."""
	before = doc.get_doc_before_save()
	old = before.get("workflow_state") if before else None
	new = doc.get("workflow_state")
	if not before or not old or old == new:
		return None
	t = transition_between(doc.doctype, old, new)
	action = t.action if t else None
	user = frappe.session.user
	privileged = user == "Administrator"
	roles = set(frappe.get_roles(user))
	level = level_for_state(old)

	if action == APPROVE and not privileged:
		if chain == "requisition" and _is_requester(doc, user):
			frappe.throw(_("You cannot approve a requisition you raised or requested"), frappe.PermissionError)
		if settings().block_purchase_roles_from_approving and chain == "requisition" and roles & set(PURCHASE_ROLES):
			frappe.throw(_("Purchase team members cannot authorise departmental requirements"), frappe.PermissionError)
		if level and level["role"] not in roles:
			frappe.throw(_("Level {0} ({1}) approval needs the role {2}").format(level["level"], level["level_label"],
				level["role"]), frappe.PermissionError)
		if level and level["level"] == 1 and chain == "requisition":
			heads = department_head(doc.get("bd_department"))
			if not heads:
				frappe.throw(_("No head is set for department {0}: ask the implementation team to set one").format(
					doc.get("bd_department")))
			if user not in heads:
				frappe.throw(_("Only the head of {0} can give the department approval").format(doc.get("bd_department")),
					frappe.PermissionError)
		if chain == "requisition" and level and level["level"] == 2:
			from bigdaddy_hospitality.procurement.budget import check_budget_at_finance

			check_budget_at_finance(doc)

	remarks = _pop_remarks(doc)
	if action in REASON_REQUIRED and not remarks:
		frappe.throw(_("Enter the reason for '{0}'").format(_(action)))
	doc.append("bd_approval_log", {
		"level": level["level"] if level else 0, "action": action or _("State change"), "from_state": old,
		"to_state": new, "user": user, "full_name": get_fullname(user), "at": now_datetime(), "remarks": remarks})
	doc.flags.bd_transition = {"action": action, "from": old, "to": new}
	return doc.flags.bd_transition


def retrigger_on_material_change(doc, first_pending_state: str):
	"""A requisition edited while awaiting approval (quantities, items, rates) restarts at L1."""
	before = doc.get_doc_before_save()
	if not before or doc.docstatus != 0 or doc.get("workflow_state") != before.get("workflow_state"):
		return
	if not level_for_state(doc.get("workflow_state")) or doc.get("workflow_state") == first_pending_state:
		return
	if items_fingerprint(doc) != items_fingerprint(before):
		doc.workflow_state = first_pending_state
		doc.append("bd_approval_log", {"level": 0, "action": _("Re-approval required"), "from_state": before.workflow_state,
			"to_state": first_pending_state, "user": frappe.session.user, "full_name": get_fullname(frappe.session.user),
			"at": now_datetime(), "remarks": _("Items, quantities or rates changed after approval had started")})
		doc.flags.bd_transition = {"action": "Re-approval required", "from": before.workflow_state,
			"to": first_pending_state}


# ---- notifications ----------------------------------------------------------------------------------


def approvers_for_state(doc, state) -> list[str]:
	level = level_for_state(state)
	if not level:
		return []
	if level["level"] == 1 and doc.doctype == "Material Request":
		return department_head(doc.get("bd_department"))
	users = users_with_roles(level["role"])
	return [u for u in users if not _is_requester(doc, u)]


def notify_after_transition(doc, label: str):
	tr = doc.flags.get("bd_transition")
	if not tr:
		return
	doc.flags.bd_transition = None
	urgent = doc.get("bd_priority") == "Urgent"
	prefix = _("URGENT") + " - " if urgent else ""
	nxt = approvers_for_state(doc, tr["to"])
	if nxt:
		notify(nxt, prefix + _("{0} {1} awaits your approval ({2})").format(label, doc.name, tr["to"]), doc)
	requester = [doc.get("bd_requested_by") or doc.get("owner")]
	if tr["action"] in (REJECT, RETURN):
		notify(requester, _("{0} {1}: {2} by {3}").format(label, doc.name, _(tr["action"]), get_fullname()), doc)
	elif tr["to"] in ("Approved", "Sent to Store"):
		notify(requester, _("{0} {1} approved").format(label, doc.name), doc)


def escalate_urgent():
	"""Hourly: urgent requisitions waiting longer than the configured hours -> remind approvers + Operations Head."""
	if not enabled():
		return
	hours = int(settings().urgent_escalation_hours or 0)
	if hours <= 0:
		return
	cutoff = add_to_date(now_datetime(), hours=-hours)
	states = [l["workflow_state"] for l in levels()]
	for mr in frappe.get_all("Material Request", {"docstatus": 0, "bd_priority": "Urgent", "workflow_state": ["in", states],
			"modified": ["<", cutoff]}, ["name"]):
		doc = frappe.get_doc("Material Request", mr.name)
		key = f"bd_escalated|{doc.name}|{doc.workflow_state}"
		if frappe.cache.get_value(key):
			continue
		users = approvers_for_state(doc, doc.workflow_state) + users_with_roles("BD Operations Head")
		notify(users, _("ESCALATION - urgent requisition {0} has waited over {1} hours at {2}").format(
			doc.name, hours, doc.workflow_state), doc)
		frappe.cache.set_value(key, 1, expires_in_sec=hours * 3600)


@frappe.whitelist()
def approval_status(doctype: str, name: str) -> dict:
	"""For the form / mobile approval screen: levels required, done and pending."""
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	req = int(doc.get("bd_required_levels") or doc.get("required_levels") or 0)
	start = 2 if doctype in ("BD Quotation Comparison", "BD Tender") else 1
	chain = [l for l in levels() if start <= l["level"] <= req]
	done = {}
	for r in doc.get("bd_approval_log", []):  # only the current round counts
		if r.action in (SEND, RESUBMIT, RETURN, REJECT, "Re-approval required"):
			done = {}
		elif r.action == APPROVE:
			done[r.level] = r
	return {"required_levels": req, "state": doc.get("workflow_state"), "levels": [
		dict(l, done=bool(done.get(l["level"])), by=done[l["level"]].full_name if done.get(l["level"]) else None,
			at=done[l["level"]].at if done.get(l["level"]) else None) for l in chain]}
