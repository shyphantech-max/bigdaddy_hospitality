"""Purchase Head assigns approved requisition lines to purchasers / purchase teams (BD Procurement Task).

* the whole requisition to one purchaser, or chosen lines (checkboxes) to different purchasers / teams
* quantity guard: a line's quantity can be assigned once (no duplicate sourcing); cancelled tasks free it
* purchasers see only their own tasks (and unclaimed tasks of their team); the Purchase Head sees all
* reassignment keeps a reason in the task's timeline; every change is versioned (track changes)
"""

import frappe
from frappe import _
from frappe.utils import flt, get_fullname, getdate, now_datetime, nowdate

from bigdaddy_hospitality.notifications import notify
from bigdaddy_hospitality.procurement import enabled

HEAD_ROLES = {"BD Purchase Head", "System Manager", "BD Implementation Team"}
ACTIVE = ("Open", "RFQ Sent", "Quotations Received", "In Comparison", "Commercially Approved", "Ordered", "Completed")


def _require_head():
	if frappe.session.user != "Administrator" and not (set(frappe.get_roles()) & HEAD_ROLES):
		frappe.throw(_("Only the Purchase Head can assign or reassign procurement"), frappe.PermissionError)


def assigned_qty(mr_item: str, exclude_task: str | None = None) -> float:
	filters = {"material_request_item": mr_item, "status": ["in", ACTIVE]}
	if exclude_task:
		filters["name"] = ["!=", exclude_task]
	return flt(sum(frappe.get_all("BD Procurement Task", filters, pluck="qty")))


def _approved_requisition(name):
	mr = frappe.get_doc("Material Request", name)
	if mr.material_request_type != "Purchase" or mr.docstatus != 1 or mr.workflow_state != "Approved":
		frappe.throw(_("{0} is not an approved Purchase Requisition").format(name))
	if mr.status in ("Stopped", "Cancelled"):
		frappe.throw(_("{0} is {1}").format(name, mr.status))
	return mr


@frappe.whitelist()
def get_assignable_lines(material_request: str) -> list[dict]:
	_require_head()
	mr = _approved_requisition(material_request)
	teams = team_for_item_groups()
	out = []
	for row in mr.items:
		pending = flt(row.qty) - assigned_qty(row.name)
		group = frappe.get_cached_value("Item", row.item_code, "item_group")
		out.append({"name": row.name, "idx": row.idx, "item_code": row.item_code, "item_name": row.item_name,
			"item_group": group, "qty": flt(row.qty), "uom": row.uom, "unassigned_qty": max(pending, 0),
			"suggested_team": teams.get(group), "schedule_date": row.schedule_date})
	return out


def team_for_item_groups() -> dict:
	out = {}
	for r in frappe.get_all("BD Purchase Team Category", fields=["parent", "item_group"]):
		if frappe.get_cached_value("BD Purchase Team", r.parent, "is_active"):
			out.setdefault(r.item_group, r.parent)
	return out


@frappe.whitelist(methods=["POST"])
def assign(material_request: str, lines: str | list, assigned_to: str | None = None, purchase_team: str | None = None,
		target_date: str | None = None, priority: str | None = None, instructions: str | None = None) -> list[str]:
	"""lines: [{"name": mr_item, "qty"?: float, "assigned_to"?, "purchase_team"?, "target_date"?, "priority"?,
	"instructions"?}] - per-line values override the common ones."""
	_require_head()
	mr = _approved_requisition(material_request)
	lines = frappe.parse_json(lines) if isinstance(lines, str) else lines
	by_name = {r.name: r for r in mr.items}
	created = []
	for line in lines or []:
		row = by_name.get(line.get("name"))
		if not row:
			frappe.throw(_("Line {0} is not on {1}").format(line.get("name"), mr.name))
		free = flt(row.qty) - assigned_qty(row.name)
		qty = flt(line.get("qty") or free)
		if qty <= 0 or qty > free + 1e-9:
			frappe.throw(_("Row {0} ({1}): only {2} {3} is left to assign").format(row.idx, row.item_code, max(free, 0), row.uom))
		user = line.get("assigned_to") or assigned_to
		team = line.get("purchase_team") or purchase_team
		if not (user or team):
			frappe.throw(_("Row {0}: choose a purchaser or a purchase team").format(row.idx))
		if user:
			_check_purchaser(user, mr.company)
		date = line.get("target_date") or target_date
		if date and getdate(date) < getdate(nowdate()):
			frappe.throw(_("Target date cannot be in the past"))
		task = frappe.get_doc({"doctype": "BD Procurement Task", "material_request": mr.name,
			"material_request_item": row.name, "company": mr.company, "bd_location": mr.get("bd_location"),
			"department": mr.get("bd_department"), "item_code": row.item_code, "item_name": row.item_name,
			"item_group": frappe.get_cached_value("Item", row.item_code, "item_group"), "description": row.description,
			"uom": row.uom, "qty": qty, "schedule_date": row.schedule_date, "warehouse": row.warehouse,
			"purchase_team": team, "assigned_to": user, "assigned_by": frappe.session.user, "assigned_on": now_datetime(),
			"target_date": date, "priority": line.get("priority") or priority or mr.get("bd_priority") or "Regular",
			"instructions": line.get("instructions") or instructions, "status": "Open"})
		task.flags.ignore_permissions = True
		task.insert()
		created.append(task.name)
		recipients = [user] if user else team_members(team)
		notify(recipients, _("Procurement assigned: {0} x {1} ({2})").format(qty, row.item_name or row.item_code, mr.name), task)
	refresh_assignment_status(mr.name)
	return created


def team_members(team: str | None) -> list[str]:
	return frappe.get_all("BD Purchase Team Member", {"parent": team}, pluck="user") if team else []


def _check_purchaser(user, company):
	roles = set(frappe.get_roles(user))
	if not roles & {"BD Purchase Executive", "BD Purchase Head"}:
		frappe.throw(_("{0} is not a purchaser").format(get_fullname(user)))
	from bigdaddy_hospitality.procurement.context import allowed_companies

	if company not in allowed_companies(user):
		frappe.throw(_("{0} has no access to {1}").format(get_fullname(user), company))


@frappe.whitelist(methods=["POST"])
def reassign(task: str, assigned_to: str | None = None, purchase_team: str | None = None, reason: str | None = None,
		target_date: str | None = None):
	_require_head()
	if not (reason or "").strip():
		frappe.throw(_("Enter the reason for reassignment"))
	doc = frappe.get_doc("BD Procurement Task", task)
	if doc.status in ("Ordered", "Completed", "Cancelled"):
		frappe.throw(_("A {0} task cannot be reassigned").format(doc.status))
	if assigned_to:
		_check_purchaser(assigned_to, doc.company)
	old = doc.assigned_to or doc.purchase_team
	doc.assigned_to = assigned_to
	doc.purchase_team = purchase_team or doc.purchase_team
	if target_date:
		doc.target_date = target_date
	doc.assigned_by, doc.assigned_on = frappe.session.user, now_datetime()
	doc.flags.ignore_permissions = True
	doc.save()
	doc.add_comment("Info", _("Reassigned from {0} to {1}: {2}").format(old, assigned_to or purchase_team, reason))
	notify([assigned_to] if assigned_to else team_members(doc.purchase_team),
		_("Procurement reassigned to you: {0} ({1})").format(doc.item_name, doc.material_request), doc)
	return doc.name


@frappe.whitelist(methods=["POST"])
def cancel_task(task: str, reason: str):
	_require_head()
	if not (reason or "").strip():
		frappe.throw(_("Enter the reason"))
	doc = frappe.get_doc("BD Procurement Task", task)
	if doc.status in ("Ordered", "Completed"):
		frappe.throw(_("An ordered task cannot be cancelled; cancel the Purchase Order first"))
	doc.status = "Cancelled"
	doc.flags.ignore_permissions = True
	doc.save()
	doc.add_comment("Info", _("Cancelled: {0}").format(reason))
	refresh_assignment_status(doc.material_request)


def refresh_assignment_status(mr_name: str):
	mr = frappe.get_doc("Material Request", mr_name)
	total = sum(flt(r.qty) for r in mr.items)  # task qty is in the line's UOM
	done = sum(min(assigned_qty(r.name), flt(r.qty)) for r in mr.items)
	status = "Unassigned" if done <= 0 else ("Assigned" if done >= total - 1e-9 else "Partially Assigned")
	frappe.db.set_value("Material Request", mr_name, "bd_assignment_status", status, update_modified=False)
	return status


def set_task_status(tasks, status, **links):
	order = ["Open", "RFQ Sent", "Quotations Received", "In Comparison", "Commercially Approved", "Ordered", "Completed"]
	for name in {t for t in tasks if t}:
		cur = frappe.db.get_value("BD Procurement Task", name, "status")
		if cur == "Cancelled":
			continue
		values = {k: v for k, v in links.items() if v}
		if status in order and (cur not in order or order.index(status) >= order.index(cur)):
			values["status"] = status
			if status in ("Ordered", "Completed"):
				values["completed_on"] = now_datetime()
		if values:
			frappe.db.set_value("BD Procurement Task", name, values)


def mark_overdue():
	"""Daily."""
	if not enabled():
		return
	frappe.db.sql("""update `tabBD Procurement Task` set is_overdue = (target_date is not null and target_date < %s
		and status not in ('Ordered', 'Completed', 'Cancelled'))""", nowdate())


# ---- task controller hooks + visibility -----------------------------------------------------------------


def task_validate(doc, method=None):
	if doc.is_new():
		return
	before = doc.get_doc_before_save()
	locked = ("material_request", "material_request_item", "item_code", "qty", "company")
	if before and any(before.get(f) != doc.get(f) for f in locked):
		frappe.throw(_("The requisition line and quantity of a task cannot be changed"))
	if before and (before.assigned_to != doc.assigned_to or before.purchase_team != doc.purchase_team) and not (
			set(frappe.get_roles()) & HEAD_ROLES or frappe.session.user == "Administrator"):
		frappe.throw(_("Only the Purchase Head can reassign a task"), frappe.PermissionError)
	doc.is_overdue = bool(doc.target_date and getdate(doc.target_date) < getdate(nowdate())
		and doc.status not in ("Ordered", "Completed", "Cancelled"))


def task_conditions(user=None) -> str:
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	from bigdaddy_hospitality.procurement.visibility import FULL_VIEW_ROLES

	if user == "Administrator" or roles & HEAD_ROLES or roles & FULL_VIEW_ROLES:
		return ""  # the Purchase Head and the authority above them see every task (2 Dec 2026)
	esc = frappe.db.escape(user)
	teams = frappe.get_all("BD Purchase Team Member", {"user": user}, pluck="parent")
	team_cond = f" or (ifnull(`tabBD Procurement Task`.assigned_to, '') = '' and `tabBD Procurement Task`.purchase_team in ({', '.join(frappe.db.escape(t) for t in teams)}))" if teams else ""
	return f"(`tabBD Procurement Task`.assigned_to = {esc}{team_cond})"


def task_has_permission(doc, ptype=None, user=None) -> bool:
	"""Frappe treats ANY falsy return as a denial: return True whenever this module does not restrict."""
	cond = task_conditions(user)
	if not cond or not doc.name or doc.is_new() or not frappe.db.exists("BD Procurement Task", doc.name):
		return True
	return bool(frappe.db.sql(f"select 1 from `tabBD Procurement Task` where name = %s and {cond}", doc.name))


@frappe.whitelist(methods=["POST"])
def claim(task: str):
	"""A team member takes an unclaimed team task."""
	doc = frappe.get_doc("BD Procurement Task", task)
	if doc.assigned_to:
		frappe.throw(_("Already assigned to {0}").format(doc.assigned_to_name or doc.assigned_to))
	if frappe.session.user not in team_members(doc.purchase_team):
		frappe.throw(_("You are not in team {0}").format(doc.purchase_team), frappe.PermissionError)
	frappe.db.set_value("BD Procurement Task", task, {"assigned_to": frappe.session.user,
		"assigned_to_name": get_fullname()})
	doc.add_comment("Info", _("Claimed by {0}").format(get_fullname()))
	return task
