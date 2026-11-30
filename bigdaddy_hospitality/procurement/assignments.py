"""Task assignments on procurement documents.

* The activity timeline shows a one-line summary of an assignment (the full note stays in the ToDo and the e-mail).
* Item-wise assignment: a ToDo can cover selected lines of a document (bd_item_rows / bd_items on ToDo).
* ``task_status``: data for the requisition's Status tab (tasks done / pending / overdue, item-wise
  progress and the documents raised from the requisition).
"""

import frappe
from frappe import _
from frappe.utils import cint, escape_html, flt, formatdate, getdate, nowdate, strip_html
from frappe.utils.user import get_user_fullname

DOC_LABEL = {
	"Request for Quotation": "Request for Quotation",
	"Supplier Quotation": "Supplier Quotation",
	"Purchase Order": "Purchase Order",
	"BD Quotation Comparison": "Quotation Comparison",
	"BD Tender": "Tender",
	"BD Rate Contract": "Rate Contract",
}


def _label(doctype, name):
	if doctype == "Material Request":
		kind = frappe.db.get_value("Material Request", name, "material_request_type")
		return {"Purchase": _("Purchase Requisition"), "Manufacture": _("Work Order Requisition")}.get(kind, _("Material Indent"))
	return _(DOC_LABEL.get(doctype, doctype))


# who sees the full task tracking (Status tab): the people who assign work
TRACK_ROLES = ("BD Purchase Head", "Purchase Manager", "System Manager")


def can_track(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & set(TRACK_ROLES))


def _require_track():
	if not can_track():
		frappe.throw(_("Only the Purchase Head or a purchase manager can track, update or transfer tasks."), frappe.PermissionError)


def _require_assigner():
	from bigdaddy_hospitality.overrides.assign import can_assign

	if not can_assign():
		frappe.throw(_("Only the Purchase Head can assign or transfer tasks."), frappe.PermissionError)


def _rows(value):
	return [r for r in (value or "").replace("\n", ",").split(",") if r.strip()]


# ---------------------------------------------------------------- timeline: one line, not the whole note
def _summary(todo):
	bits = [f"{escape_html(_label(todo.reference_type, todo.reference_name))} <b>{escape_html(todo.reference_name)}</b>"]
	if todo.get("bd_items"):
		bits.append(_("Items: {0}").format(escape_html(todo.bd_items)))
	if todo.priority:
		bits.append(_("Priority: {0}").format(_(todo.priority)))
	if todo.date:
		bits.append(_("Complete by {0}").format(formatdate(todo.date)))
	return " · ".join(bits)


def line_owners(doctype, name, exclude=None) -> dict:
	"""{item line: user} for the open item-wise tasks of a document."""
	out = {}
	for t in frappe.get_all("ToDo", filters={"reference_type": doctype, "reference_name": name, "status": "Open",
			"bd_item_rows": ["is", "set"], "name": ["!=", exclude or ""]}, fields=["allocated_to", "bd_item_rows"]):
		for r in _rows(t.bd_item_rows):
			out.setdefault(r, t.allocated_to)
	return out


@frappe.whitelist()
def taken_lines(doctype, name):
	_require_track()
	frappe.get_doc(doctype, name).check_permission("read")
	return {r: get_user_fullname(u) for r, u in line_owners(doctype, name).items()}


def todo_validate(doc, method=None):
	"""Replace the full note in the 'X assigned Y: …' timeline entry with a short summary."""
	a = getattr(doc, "_assignment", None)
	if not a or a.get("comment_type") != "Assigned" or not doc.reference_type:
		return
	if doc.reference_type != "Material Request" and doc.reference_type not in DOC_LABEL:
		return
	by, to = get_user_fullname(doc.assigned_by), get_user_fullname(doc.allocated_to)
	head = _("{0} self assigned this task").format(by) if doc.assigned_by == doc.allocated_to else _("{0} assigned {1}").format(by, to)
	a["text"] = f"{escape_html(head)}: {_summary(doc)}"


def _item_names(doctype, name, rows):
	if not rows:
		return []
	got = dict(frappe.get_all(f"{doctype} Item", filters={"parent": name, "name": ["in", rows]}, fields=["name", "item_name"],
		as_list=True)) if frappe.db.exists("DocType", f"{doctype} Item") else {}
	return [got.get(r) for r in rows if got.get(r)]


def notification_before_insert(doc, method=None):
	"""The assignment bell / e-mail: say what was assigned (only the selected items) instead of the document title,
	which lists every item of the requisition."""
	if doc.type != "Assignment" or not doc.document_type or not doc.for_user:
		return
	if doc.document_type != "Material Request" and doc.document_type not in DOC_LABEL:
		return
	if "assigned a new task" not in strip_html(doc.subject or ""):
		return
	t = frappe.get_all("ToDo", filters={"reference_type": doc.document_type, "reference_name": doc.document_name,
		"allocated_to": doc.for_user, "status": "Open"}, fields=["bd_item_rows", "date", "priority"], order_by="creation desc", limit=1)
	t = t[0] if t else frappe._dict()
	by = get_user_fullname(doc.from_user or frappe.session.user)
	parts = [_("{0} assigned you {1} {2}").format(f"<b>{escape_html(by)}</b>",
		escape_html(_label(doc.document_type, doc.document_name)), f"<b>{escape_html(doc.document_name)}</b>")]
	names = _item_names(doc.document_type, doc.document_name, _rows(t.bd_item_rows))
	if names:
		shown = ", ".join(names[:3]) + (_(" and {0} more").format(len(names) - 3) if len(names) > 3 else "")
		parts.append((_("1 item: {0}") if len(names) == 1 else _("{0} items: {1}").format(len(names), "{0}")).format(escape_html(shown)))
	if t.date:
		parts.append(_("complete by {0}").format(formatdate(t.date)))
	doc.subject = " – ".join(parts)
	if doc.email_content and "<table" in doc.email_content:  # mail clients: give the item table visible lines
		import re

		html = re.sub(r"<table[^>]*>", '<table style="border-collapse:collapse;margin:6px 0;min-width:60%">', doc.email_content)
		doc.email_content = re.sub(r"<td(\s[^>]*)?>", '<td style="border:1px solid #d1d8dd;padding:6px 10px;vertical-align:top">', html)


def shorten_old_comments():
	"""One-off: shorten assignment entries written before the summary existed."""
	n = 0
	for c in frappe.get_all("Comment", filters={"comment_type": "Assigned", "content": ["like", "%<p%"]},
			fields=["name", "reference_doctype", "reference_name", "content", "creation"]):
		todos = frappe.get_all("ToDo", filters={"reference_type": c.reference_doctype, "reference_name": c.reference_name},
			fields=["name", "creation"], order_by="creation")
		todo = min(todos, key=lambda t: abs((t.creation - c.creation).total_seconds()), default=None)
		if not todo or abs((todo.creation - c.creation).total_seconds()) > 10:
			continue
		head = strip_html(c.content.split(":", 1)[0])
		frappe.db.set_value("Comment", c.name, "content", f"{escape_html(head)}: {_summary(frappe.get_doc('ToDo', todo.name))}",
			update_modified=False)
		n += 1
	return n


# ---------------------------------------------------------------- assign (whole document or selected lines)
@frappe.whitelist()
def add(args=None):
	from frappe.desk.form import assign_to as A

	args = frappe.parse_json(args) if args else frappe._dict(frappe.local.form_dict)
	args = frappe._dict(args)
	rows = args.get("bd_items") or []
	if isinstance(rows, str):
		rows = frappe.parse_json(rows) if rows.startswith("[") else _rows(rows)
	whole = args.get("bd_scope") != "Selected items" or not rows
	if args.get("doctype") in TASK_DOCS:
		_require_assigner()  # only the Purchase Head assigns (client, 30 Nov 2026)
	if not whole:
		_require_track()
		if len(frappe.parse_json(args.get("assign_to")) or []) > 1:
			frappe.throw(_("Assign selected items to one person at a time: each item line can have only one owner."))
	if whole and args.doctype not in ("Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order"):
		return A._add(args, validate_assignees=True)

	doc = frappe.get_doc(args.doctype, args.name)
	doc.check_permission()
	lines = {r.name: r for r in doc.get("items") or []}
	rows = [] if whole else [r for r in rows if r in lines]
	if not whole and not rows:
		frappe.throw(_("Select at least one item line of this document."))
	if not whole:
		taken = line_owners(doc.doctype, doc.name)
		clash = [r for r in rows if r in taken]
		if clash:
			frappe.throw("<br>".join(_("Line {0} ({1}) is already assigned to {2}.").format(lines[r].idx, lines[r].item_name or lines[r].item_code,
				get_user_fullname(taken[r])) for r in clash) + "<br>" + _("Each line can have only one owner. Use Transfer to move it."),
				title=_("Line already assigned"))
	codes = ", ".join(dict.fromkeys(lines[r].item_code for r in rows))
	key = ",".join(sorted(rows))
	description = args.get("description") or ""
	if not (strip_html(description) or "<img" in description):
		description = (_("Assignment for {0} {1}: {2}").format(_(doc.doctype), doc.name, codes) if codes
			else _("Assignment for {0} {1}").format(_(doc.doctype), doc.name))

	duplicate = []
	for user in frappe.parse_json(args.get("assign_to")) or []:
		frappe.share.validate_user_access(user, _("Allocated To"))
		# a person can hold the whole-document task and item tasks side by side; only the same scope twice is refused
		if frappe.db.exists("ToDo", {"reference_type": doc.doctype, "reference_name": doc.name, "allocated_to": user,
				"status": "Open", "bd_item_rows": key or ["is", "not set"]}):
			duplicate.append(user)
			continue
		todo = frappe.get_doc({
			"doctype": "ToDo", "allocated_to": user, "reference_type": doc.doctype, "reference_name": doc.name,
			"description": description, "priority": args.get("priority") or "Medium", "status": "Open",
			"date": args.get("date") or nowdate(), "assigned_by": frappe.session.user,
			"bd_item_rows": key or None, "bd_items": codes or None,
		}).insert(ignore_permissions=True)
		if not frappe.has_permission(doc=doc, user=user):
			frappe.share.add_docshare(doc.doctype, doc.name, user)
		if frappe.get_cached_value("User", user, "follow_assigned_documents"):
			A._follow_document(doc.doctype, doc.name, user)
		A.notify_assignment(todo.assigned_by, todo.allocated_to, doc.doctype, doc.name, action="ASSIGN", description=description)
	if duplicate:
		frappe.msgprint(_("Already assigned (same scope) to: {0}").format(", ".join(get_user_fullname(u) for u in duplicate)), alert=True)
	return A.get({"doctype": doc.doctype, "name": doc.name})


# ---------------------------------------------------------------- locked while a task is open
SKIP_FIELDS = {"workflow_state", "status", "modified", "modified_by", "docstatus", "_assign", "_comments", "_liked_by",
	"_user_tags", "_seen", "amended_from"}


def _norm(df, v):
	if df.fieldtype in ("Float", "Currency", "Percent", "Int"):
		return round(flt(v), 6)
	if df.fieldtype == "Check":
		return cint(v)
	if df.fieldtype in ("Date", "Datetime"):
		return str(getdate(v)) if v else ""
	return (str(v) if v is not None else "").strip()


def _editable(meta):
	from frappe.model import no_value_fields, table_fields

	return [df for df in meta.fields if df.fieldname not in SKIP_FIELDS and not df.read_only
		and (df.fieldtype in table_fields or df.fieldtype not in no_value_fields)]


def _workflow_fields(doctype):
	from frappe.model.workflow import get_workflow_name

	wf = get_workflow_name(doctype)
	if not wf:
		return set()
	return set(frappe.get_all("Workflow Document State", filters={"parent": wf, "update_field": ["is", "set"]}, pluck="update_field"))


def _changes(doc, before):
	from frappe.model import table_fields

	changed = []
	skip = _workflow_fields(doc.doctype)
	for df in _editable(doc.meta):
		if df.fieldname in skip:
			continue
		if df.fieldtype in table_fields:
			cm = frappe.get_meta(df.options)
			cols = [c for c in _editable(cm) if c.fieldtype not in table_fields]
			rows = lambda d: [tuple(_norm(c, r.get(c.fieldname)) for c in cols) for r in d.get(df.fieldname) or []]
			if rows(doc) != rows(before):
				changed.append(df.label or df.fieldname)
		elif _norm(df, doc.get(df.fieldname)) != _norm(df, before.get(df.fieldname)):
			changed.append(df.label or df.fieldname)
	return changed


def open_task_users(doctype, name):
	return frappe.get_all("ToDo", filters={"reference_type": doctype, "reference_name": name, "status": "Open"},
		pluck="allocated_to", distinct=True)


def lock_while_assigned(doc, method=None):
	"""Requisition with an open task: purchase executives cannot change it (lines, quantities, header). Workflow
	actions still work, and the Purchase Head / managers can edit."""
	if doc.is_new() or frappe.flags.in_install or frappe.flags.in_migrate or can_track():
		return
	users = open_task_users(doc.doctype, doc.name)
	if not users:
		return
	before = frappe.get_doc(doc.doctype, doc.name)
	changed = _changes(doc, before)
	if changed:
		frappe.throw(_("{0} is assigned to {1} and is locked while the task is open. Purchase executives cannot change it ({2}). Ask the Purchase Head.")
			.format(doc.name, ", ".join(get_user_fullname(u) for u in users), ", ".join(_(c) for c in changed[:6])),
			frappe.PermissionError, title=_("Locked while assigned"))


def my_lines(doc, user=None):
	"""Item lines an executive may see on a requisition assigned to them line by line, or None for all lines.
	Only while a task is open (the document is then locked, so the hidden lines can never be saved away)."""
	user = user or frappe.session.user
	if doc.is_new() or can_track(user) or user in (doc.owner, doc.get("bd_requested_by")):
		return None
	mine = frappe.get_all("ToDo", filters={"reference_type": doc.doctype, "reference_name": doc.name, "status": "Open",
		"allocated_to": user}, pluck="bd_item_rows")
	if not mine or any(not m for m in mine):  # no task, or a whole-document task: everything
		return None
	return {r for m in mine for r in _rows(m)}


def mr_onload(doc, method=None):
	keep = my_lines(doc)
	if keep is None:
		return
	total = len(doc.get("items") or [])
	doc.items = [r for r in doc.items if r.name in keep]
	keys = {r.get("bd_spec_key") for r in doc.items}
	if doc.meta.has_field("bd_specifications"):
		doc.bd_specifications = [s for s in doc.get("bd_specifications") or [] if s.get("spec_key") in keys]
	doc.set_onload("bd_my_lines", {"shown": len(doc.items), "total": total})


# ---------------------------------------------------------------- status tab
def _state(t, today):
	if t.status == "Closed":
		return "Done"
	if t.status == "Cancelled":
		return "Cancelled"
	return "Overdue" if t.date and getdate(t.date) < today else "Pending"


def _linked(name):
	def parents(child, parent, field="material_request", extra=None):
		q = f"""select distinct p.name, p.docstatus, p.status from `tab{child}` c join `tab{parent}` p on p.name = c.parent
			where c.{field} = %s and p.docstatus < 2 order by p.creation"""
		return frappe.db.sql(q, name, as_dict=True)

	rfq = parents("Request for Quotation Item", "Request for Quotation")
	sq = parents("Supplier Quotation Item", "Supplier Quotation")
	po = parents("Purchase Order Item", "Purchase Order")
	pr = parents("Purchase Receipt Item", "Purchase Receipt")
	qc = []
	if rfq and frappe.db.exists("DocType", "BD Quotation Comparison"):
		qc = frappe.get_all("BD Quotation Comparison", filters={"request_for_quotation": ["in", [r.name for r in rfq]], "docstatus": ["<", 2]},
			fields=["name", "docstatus", "status"], order_by="creation")
	return [
		{"key": "rfq", "label": _("RFQ"), "doctype": "Request for Quotation", "docs": rfq},
		{"key": "sq", "label": _("Quotations"), "doctype": "Supplier Quotation", "docs": sq},
		{"key": "qc", "label": _("Comparison"), "doctype": "BD Quotation Comparison", "docs": qc},
		{"key": "po", "label": _("Purchase Order"), "doctype": "Purchase Order", "docs": po},
		{"key": "pr", "label": _("Goods Received"), "doctype": "Purchase Receipt", "docs": pr},
	]


@frappe.whitelist()
def task_status(doctype, name):
	_require_track()
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	today = getdate(nowdate())
	todos = frappe.get_all("ToDo", filters={"reference_type": doctype, "reference_name": name},
		fields=["name", "allocated_to", "assigned_by", "status", "priority", "date", "description", "creation",
			"modified", "bd_item_rows", "bd_items"], order_by="creation desc")
	users = {u for t in todos for u in (t.allocated_to, t.assigned_by) if u}
	names = {u: get_user_fullname(u) for u in users}
	can_edit = frappe.has_permission(doctype, "write", doc=doc)
	me = frappe.session.user
	track = True
	tasks = []
	for t in todos:
		state = _state(t, today)
		tasks.append({
			"name": t.name, "user": t.allocated_to, "user_name": names.get(t.allocated_to), "by": names.get(t.assigned_by),
			"state": state, "priority": t.priority, "date": t.date, "assigned_on": t.creation, "updated_on": t.modified,
			"rows": _rows(t.bd_item_rows), "items": t.bd_items, "note": strip_html(t.description or "")[:180], "description": t.description,
			"assigned_by": t.assigned_by, "can_open": me in (t.allocated_to, t.assigned_by) or "System Manager" in frappe.get_roles(),
			"can_update": bool(can_edit or me in (t.allocated_to, t.assigned_by)),
		})
	live = [t for t in tasks if t["state"] != "Cancelled"]
	summary = {k: sum(1 for t in live if t["state"] == k) for k in ("Done", "Pending", "Overdue")}
	summary["total"] = len(live)

	people = {}
	for t in live:
		p = people.setdefault(t["user"], {"user": t["user"], "name": t["user_name"], "Done": 0, "Pending": 0, "Overdue": 0})
		p[t["state"]] += 1

	items = []
	for r in doc.get("items") or []:
		mine = [t for t in live if r.name in t["rows"]]
		whole = [t for t in live if not t["rows"]]
		states = [t["state"] for t in mine]
		state = ("Overdue" if "Overdue" in states else "Pending" if "Pending" in states else "Done") if mine else "Unassigned"
		qty = flt(r.get("stock_qty") or r.qty)
		items.append({
			"row": r.name, "idx": r.idx, "item_code": r.item_code, "item_name": r.item_name, "qty": r.qty, "uom": r.uom,
			"schedule_date": r.get("schedule_date"), "ordered": flt(r.get("ordered_qty")), "received": flt(r.get("received_qty")),
			"stock_qty": qty, "state": state, "covered_by_whole": bool(whole),
			"assignees": [{"name": t["user_name"], "state": t["state"], "date": t["date"]} for t in mine],
		})
	return {
		"summary": summary, "tasks": tasks, "people": sorted(people.values(), key=lambda p: (-p["Overdue"], -p["Pending"], p["name"] or "")),
		"items": items, "linked": _linked(name) if doctype == "Material Request" else [], "track": track,
		"workflow_state": doc.get("workflow_state"), "status": doc.get("status"), "can_assign": bool(can_edit or frappe.has_permission(doctype, "read", doc=doc)),
		"per_ordered": flt(doc.get("per_ordered")), "per_received": flt(doc.get("per_received")),
	}


@frappe.whitelist()
def set_task_status(todo, status):
	if status not in ("Closed", "Open"):
		frappe.throw(_("Unknown task status."))
	t = frappe.get_doc("ToDo", todo)
	_check_can_update(t)
	if status == "Open":
		_require_assigner()  # re-opening a task is the Purchase Head's decision
	t.status = status
	t.save(ignore_permissions=True)
	return t.status


def _check_can_update(t):
	_require_track()
	me = frappe.session.user
	if me in (t.allocated_to, t.assigned_by) or (t.reference_type and frappe.has_permission(t.reference_type, "write", doc=t.reference_name)):
		return
	frappe.throw(_("Only the assignee, the person who assigned it, or an editor of {0} can change this task.").format(t.reference_name),
		frappe.PermissionError)


@frappe.whitelist()
def transfer_task(todo, to_user, reason=None):
	"""Hand an open task to someone else: the old task is cancelled and a new one (same note, items, due date and
	priority) is created for the new person, with the transfer noted."""
	from frappe.desk.form import assign_to as A

	t = frappe.get_doc("ToDo", todo)
	_require_assigner()
	_check_can_update(t)
	if t.status != "Open":
		frappe.throw(_("Only an open task can be transferred."))
	if to_user == t.allocated_to:
		frappe.throw(_("The task is already with {0}.").format(get_user_fullname(to_user)))
	frappe.share.validate_user_access(to_user, _("Allocated To"))
	me = frappe.session.user
	line = _("Transferred from {0} by {1}").format(get_user_fullname(t.allocated_to), get_user_fullname(me))
	if reason:
		line += f" – {reason}"
	import re

	first = (get_user_fullname(to_user) or to_user.split("@")[0]).split(" ")[0]
	body = re.sub(r"Dear [^<]*?,", f"Dear {escape_html(first)},", t.description or "", count=1)  # greet the new person
	new = frappe.get_doc({
		"doctype": "ToDo", "allocated_to": to_user, "reference_type": t.reference_type, "reference_name": t.reference_name,
		"description": f"<p><b>{escape_html(line)}</b></p>{body}", "priority": t.priority, "status": "Open",
		"date": t.date, "assigned_by": me, "bd_item_rows": t.get("bd_item_rows"), "bd_items": t.get("bd_items"),
	}).insert(ignore_permissions=True)
	t.status = "Cancelled"
	t.save(ignore_permissions=True)
	doc = frappe.get_doc(t.reference_type, t.reference_name)
	if not frappe.has_permission(doc=doc, user=to_user):
		frappe.share.add_docshare(doc.doctype, doc.name, to_user)
	A.notify_assignment(me, to_user, doc.doctype, doc.name, action="ASSIGN", description=new.description)
	doc.add_comment("Info", _("Task transferred from {0} to {1}{2}").format(get_user_fullname(t.allocated_to),
		get_user_fullname(to_user), f": {reason}" if reason else ""))
	return new.name


# ---------------------------------------------------------------- home screen: task board
PROC_DOCS = ["Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order", "BD Quotation Comparison",
	"BD Tender", "BD Rate Contract", "Purchase Receipt"]


def _due(t, today):
	from frappe.utils import add_days

	if not t.date:
		return "No date"
	d = getdate(t.date)
	if d < today:
		return "Overdue"
	if d == today:
		return "Today"
	return "This week" if d <= add_days(today, 7) else "Later"


def _task_row(t, today, names):
	return {"name": t.name, "doctype": t.reference_type, "docname": t.reference_name,
		"label": _label(t.reference_type, t.reference_name) if t.reference_type and t.reference_name else _("Task"),
		"items": t.bd_items, "priority": t.priority, "date": t.date, "due": _due(t, today),
		"by": names.get(t.assigned_by) or t.assigned_by, "user": t.allocated_to, "user_name": names.get(t.allocated_to),
		"note": strip_html(t.description or "")[:140]}


def _on_time(closed):
	timed = [t for t in closed if t.date]
	if not timed:
		return None
	return round(100 * sum(1 for t in timed if getdate(t.modified) <= getdate(t.date)) / len(timed))


@frappe.whitelist()
def home_tasks():
	"""Task board on the home screen: my tasks for everyone with the 'tasks' panel; the team view for the Purchase Head."""
	from frappe.utils import add_days, get_first_day

	from bigdaddy_hospitality.api import get_profile

	if "tasks" not in (get_profile().get("panels") or []):
		return None
	me, today = frappe.session.user, getdate(nowdate())
	month = get_first_day(today)
	F = ["name", "allocated_to", "assigned_by", "status", "priority", "date", "description", "reference_type",
		"reference_name", "bd_items", "modified", "creation"]
	mine_open = frappe.get_all("ToDo", filters={"allocated_to": me, "status": "Open"}, fields=F, order_by="date asc", limit=60)
	mine_done = frappe.get_all("ToDo", filters={"allocated_to": me, "status": "Closed", "modified": [">=", month]}, fields=F)
	users = {u for t in mine_open for u in (t.assigned_by, t.allocated_to) if u}
	out = {"track": can_track(), "today": str(today)}

	team = None
	if out["track"]:
		since = add_days(today, -90)
		rows = frappe.get_all("ToDo", filters={"reference_type": ["in", PROC_DOCS], "status": ["!=", "Cancelled"],
			"modified": [">=", since]}, fields=F, order_by="date asc", limit=2000)
		rows += [t for t in frappe.get_all("ToDo", filters={"reference_type": ["in", PROC_DOCS], "status": "Open",
			"modified": ["<", since]}, fields=F, limit=500)]
		users |= {u for t in rows for u in (t.assigned_by, t.allocated_to) if u}
		team = rows
	names = {u: get_user_fullname(u) for u in users}

	mine = [_task_row(t, today, names) for t in mine_open]
	order = {"Overdue": 0, "Today": 1, "This week": 2, "Later": 3, "No date": 4}
	mine.sort(key=lambda r: (order[r["due"]], str(r["date"] or "9999")))
	out["mine"] = mine
	out["my_stats"] = {"open": len(mine), "overdue": sum(r["due"] == "Overdue" for r in mine),
		"today": sum(r["due"] == "Today" for r in mine), "week": sum(r["due"] in ("Today", "This week") for r in mine),
		"done_month": len(mine_done), "on_time": _on_time(mine_done),
		"high": sum(1 for r in mine if r["priority"] == "High")}

	if team is not None:
		from bigdaddy_hospitality.procurement.purchase_view import executives

		d30 = add_days(today, -30)
		people = {}
		for u in set(executives()) | {t.allocated_to for t in team}:
			if u:
				people[u] = {"user": u, "name": names.get(u) or get_user_fullname(u), "open": 0, "overdue": 0, "week": 0,
					"done30": 0, "high": 0, "_closed": [], "_days": []}
		for t in team:
			p = people.get(t.allocated_to)
			if not p:
				continue
			if t.status == "Open":
				p["open"] += 1
				due = _due(t, today)
				p["overdue"] += due == "Overdue"
				p["week"] += due in ("Today", "This week")
				p["high"] += t.priority == "High"
			elif t.status == "Closed" and getdate(t.modified) >= d30:
				p["done30"] += 1
				p["_closed"].append(t)
				p["_days"].append((getdate(t.modified) - getdate(t.creation)).days)
		for p in people.values():
			p["on_time"] = _on_time(p.pop("_closed"))
			days = p.pop("_days")
			p["avg_days"] = round(sum(days) / len(days), 1) if days else None
		open_team = [t for t in team if t.status == "Open"]
		overdue = sorted([_task_row(t, today, names) for t in open_team if _due(t, today) == "Overdue"], key=lambda r: str(r["date"]))
		closed30 = [t for t in team if t.status == "Closed" and getdate(t.modified) >= d30]
		weeks = []
		for w in range(5, -1, -1):
			a, b = add_days(today, -7 * w - 6), add_days(today, -7 * w)
			weeks.append({"label": formatdate(a, "dd MMM"),
				"assigned": sum(1 for t in team if a <= getdate(t.creation) <= b),
				"done": sum(1 for t in team if t.status == "Closed" and a <= getdate(t.modified) <= b)})
		# approved requisitions nobody is working on yet
		assigned_docs = {t.reference_name for t in open_team if t.reference_type == "Material Request"}
		pr_filters = {"docstatus": 1, "material_request_type": ["in", ["Purchase", "Manufacture"]],
			"status": ["in", ["Pending", "Partially Ordered"]]}
		approved = frappe.get_list("Material Request", filters=pr_filters, fields=["name", "title", "schedule_date", "company", "bd_priority"],
			order_by="schedule_date asc", limit=300)
		# migrated history (the Control Tower workbook): only requisitions whose register lines are all received stay out of
		# the queue; those with lines still pending need a buyer like any other (client, 1 Dec 2026)
		migrated = set()
		if frappe.db.exists("DocType", "BD Control Tower PR"):
			hist = {"import_batch": ["not in", ["", "ERP"]], "material_request": ["is", "set"]}
			migrated = set(frappe.get_all("BD Control Tower PR", filters=hist, pluck="material_request", distinct=True)) - set(
				frappe.get_all("BD Control Tower PR", filters=dict(hist, line_status=["!=", "Received"]), pluck="material_request", distinct=True))
		unassigned = [r for r in approved if r.name not in assigned_docs and r.name not in migrated]
		by_doc = {}
		for t in open_team:
			by_doc[t.reference_type] = by_doc.get(t.reference_type, 0) + 1
		out["team"] = {
			"stats": {"open": len(open_team), "overdue": len(overdue), "week": sum(1 for t in open_team if _due(t, today) in ("Today", "This week")),
				"done30": len(closed30), "on_time": _on_time(closed30), "unassigned": len(unassigned),
				"by_me": sum(1 for t in open_team if t.assigned_by == me)},
			"people": sorted(people.values(), key=lambda p: (-p["overdue"], -p["open"], p["name"] or "")),
			"overdue": overdue[:12], "weeks": weeks, "unassigned_names": [r.name for r in unassigned], "doctypes": PROC_DOCS,
			"suppliers_pending": [{"name": r.name, "supplier_name": r.supplier_name, "added_by": r.added_by, "from": r.bd_added_from,
				"creation": str(r.creation), "email": r.email_id, "mobile": r.mobile_no} for r in __import__(
				"bigdaddy_hospitality.procurement.suppliers", fromlist=["pending_list"]).pending_list()],
			"open_tasks": sorted([_task_row(t, today, names) for t in open_team],
				key=lambda r: ({"Overdue": 0, "Today": 1, "This week": 2, "Later": 3, "No date": 4}[r["due"]], str(r["date"] or "9999")))[:60],
			"unassigned": [{"name": r.name, "title": r.title, "date": r.schedule_date, "company": r.company,
				"urgent": r.bd_priority == "Urgent"} for r in unassigned[:8]],
			"by_doc": [{"doctype": k, "label": _(DOC_LABEL.get(k, k)) if k != "Material Request" else _("Requisitions"), "count": v}
				for k, v in sorted(by_doc.items(), key=lambda kv: -kv[1])],
		}
	return out


@frappe.whitelist()
def complete_my_task(todo):
	"""The assignee closes their own task from the home screen."""
	t = frappe.get_doc("ToDo", todo)
	if t.allocated_to != frappe.session.user:
		frappe.throw(_("You can only complete your own tasks."), frappe.PermissionError)
	t.status = "Closed"
	t.save(ignore_permissions=True)
	return t.status



# ---------------------------------------------------------------- the task itself (client, 30 Nov 2026)
# A task on a procurement document is set by the Purchase Head. The person it is assigned to can only mark it
# complete: not change its note, due date, priority or people, not re-open, cancel / remove or delete it.
TASK_DOCS = {"Material Request", "Request for Quotation", "Supplier Quotation", "BD Quotation Comparison", "Purchase Order",
	"Purchase Receipt", "Purchase Invoice", "BD Tender", "BD Rate Contract", "BD Procurement Task"}
TODO_LOCKED = ("description", "date", "priority", "allocated_to", "assigned_by", "reference_type", "reference_name",
	"role", "bd_item_rows", "bd_items", "color")


def _task_rules_apply(doc):
	if frappe.flags.in_install or frappe.flags.in_migrate or frappe.flags.in_patch or doc.flags.get("bd_system"):
		return False
	if doc.reference_type not in TASK_DOCS:
		return False
	from bigdaddy_hospitality.overrides.assign import can_assign

	return not can_assign()


def todo_guard(doc, method=None):
	"""ToDo validate: only the Purchase Head creates or edits procurement tasks; the assignee may only complete theirs."""
	if not _task_rules_apply(doc):
		return
	user = frappe.session.user
	if doc.is_new():
		frappe.throw(_("Only the Purchase Head can assign tasks on a {0}.").format(_(doc.reference_type)),
			frappe.PermissionError, title=_("Not allowed"))
	before = doc.get_doc_before_save() or frappe.get_doc("ToDo", doc.name)
	if user != before.allocated_to:
		frappe.throw(_("This task belongs to {0}. Only they can mark it complete; only the Purchase Head can change it.").format(
			get_user_fullname(before.allocated_to)), frappe.PermissionError, title=_("Someone else's task"))
	changed = [f for f in TODO_LOCKED if doc.meta.has_field(f) and (doc.get(f) or "") != (before.get(f) or "")]
	if changed:
		frappe.throw(_("You can only mark your task complete. Ask the Purchase Head to change its details."),
			frappe.PermissionError, title=_("Task set by the Purchase Head"))
	if doc.status != before.status and not (before.status == "Open" and doc.status == "Closed"):
		frappe.throw(_("You can only mark your task complete. Only the Purchase Head can re-open, cancel or remove it."),
			frappe.PermissionError, title=_("Task set by the Purchase Head"))


def todo_on_trash(doc, method=None):
	"""Deleting a procurement task from the desk: the Purchase Head only (a document's own deletion still removes them)."""
	cmd = (frappe.local.form_dict or {}).get("cmd") if getattr(frappe.local, "form_dict", None) else None
	if cmd in ("frappe.client.delete", "frappe.desk.reportview.delete_items", "frappe.client.delete_doc") and _task_rules_apply(doc):
		frappe.throw(_("Only the Purchase Head can delete a task."), frappe.PermissionError)


def hide_todo_color():
	"""after_migrate: the task form has no Color field (client, 1 Dec 2026)."""
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	make_property_setter("ToDo", "color", "hidden", 1, "Check", validate_fields_for_doctype=False)
