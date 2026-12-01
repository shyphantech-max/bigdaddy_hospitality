"""Purchase Requisitions by Purchase Category (Routine / Bulk / Capex / Project) against their timeline, with the
department / sub-department, the assignee and what was ordered (client, 30 Nov 2026)."""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate


def execute(filters=None):
	f = frappe._dict(filters or {})
	cols = [
		{"label": _("Requisition"), "fieldname": "name", "fieldtype": "Link", "options": "Material Request", "width": 160},
		{"label": _("Date"), "fieldname": "transaction_date", "fieldtype": "Date", "width": 95},
		{"label": _("Purchase Category"), "fieldname": "category", "fieldtype": "Data", "width": 135},
		{"label": _("Priority"), "fieldname": "bd_priority", "fieldtype": "Data", "width": 80},
		{"label": _("Department"), "fieldname": "bd_department", "fieldtype": "Link", "options": "Department", "width": 150},
		{"label": _("Sub-Department"), "fieldname": "sub_department", "fieldtype": "Data", "width": 140},
		{"label": _("Requested By"), "fieldname": "requested_by", "fieldtype": "Data", "width": 130},
		{"label": _("Timeline (working days)"), "fieldname": "timeline", "fieldtype": "Int", "width": 90},
		{"label": _("Required By"), "fieldname": "schedule_date", "fieldtype": "Date", "width": 100},
		{"label": _("Status"), "fieldname": "state", "fieldtype": "Data", "width": 120},
		{"label": _("Assigned To"), "fieldname": "assigned_to", "fieldtype": "Data", "width": 150},
		{"label": _("Estimated Value"), "fieldname": "estimated", "fieldtype": "Currency", "width": 120},
		{"label": _("Ordered Value"), "fieldname": "ordered", "fieldtype": "Currency", "width": 120},
		{"label": _("First PO Date"), "fieldname": "first_po", "fieldtype": "Date", "width": 100},
		{"label": _("Days to PO"), "fieldname": "days_to_po", "fieldtype": "Int", "width": 80},
		{"label": _("Timeline"), "fieldname": "track", "fieldtype": "Data", "width": 110},
		{"label": _("% Ordered"), "fieldname": "per_ordered", "fieldtype": "Percent", "width": 85},
		{"label": _("% Received"), "fieldname": "per_received", "fieldtype": "Percent", "width": 85},
	]
	meta = frappe.get_meta("Material Request")
	has_cat, has_sub = meta.has_field("bd_purchase_category"), meta.has_field("bd_sub_department")
	cond = ["mr.material_request_type in ('Purchase', 'Manufacture')", "mr.docstatus < 2"]
	for key, sql, ok in (
		("company", "mr.company = %(company)s", True),
		("from_date", "mr.transaction_date >= %(from_date)s", True),
		("to_date", "mr.transaction_date <= %(to_date)s", True),
		("department", "mr.bd_department = %(department)s", True),
		("sub_department", "mr.bd_sub_department = %(sub_department)s", has_sub),
		("category", "ifnull(mr.bd_purchase_category, 'Routine Purchase') = %(category)s", has_cat),
	):
		if f.get(key) and ok:
			cond.append(sql)
	extra = (", mr.bd_purchase_category" if has_cat else "") + (", mr.bd_sub_department" if has_sub else "")
	# the signed-in user's own record rules (department heads see their departments, executives their tasks...)
	from bigdaddy_hospitality.procurement.requisition import mr_conditions

	scope = mr_conditions()
	if scope:
		cond.append(scope.replace("`tabMaterial Request`", "mr"))
	# a purchase team member: only their own (procurement/visibility.py); the Purchase Head and above see all
	from bigdaddy_hospitality.procurement.visibility import own_sql

	if own := own_sql("Material Request", "mr"):
		cond.append(own)
	rows = frappe.db.sql(f"""select mr.name, mr.transaction_date, mr.schedule_date, mr.status, mr.workflow_state, mr.docstatus,
			mr.bd_priority, mr.bd_department, mr.bd_requested_by, mr.owner, mr.bd_estimated_value, mr.per_ordered,
			mr.per_received, mr.company{extra}
		from `tabMaterial Request` mr where {' and '.join(cond)} order by mr.transaction_date desc, mr.name desc""", f, as_dict=True)
	if not rows:
		return cols, []
	names = [r.name for r in rows]
	po = {}
	for mr, amount, first in frappe.db.sql("""select poi.material_request, sum(poi.base_net_amount), min(p.transaction_date)
			from `tabPurchase Order Item` poi join `tabPurchase Order` p on p.name = poi.parent
			where p.docstatus = 1 and poi.material_request in %(n)s group by poi.material_request""", {"n": names}):
		po[mr] = (flt(amount), first)
	tasks = {}
	for ref, user in frappe.db.sql("""select reference_name, allocated_to from `tabToDo` where reference_type = 'Material Request'
			and status = 'Open' and reference_name in %(n)s""", {"n": names}):
		tasks.setdefault(ref, []).append(user)
	from frappe.utils.user import get_user_fullname

	from bigdaddy_hospitality.procurement.categories import days_for

	subs = {}
	if has_sub:
		subs = dict(frappe.get_all("BD Sub Department", fields=["name", "sub_department_name"], as_list=True))
	today = getdate(nowdate())
	can_values = _can_see_values()
	out = []
	for r in rows:
		cat = (r.get("bd_purchase_category") or "Routine Purchase")
		ordered, first = po.get(r.name, (0, None))
		done = flt(r.per_ordered) >= 99.99
		late = (getdate(first) > getdate(r.schedule_date)) if first and r.schedule_date else False
		if r.status == "Stopped":
			track = _("Stopped")
		elif done or first:
			track = _("Late") if late else _("On time")
		elif r.schedule_date and getdate(r.schedule_date) < today and r.docstatus == 1:
			track = _("Overdue")
		else:
			track = _("Open")
		out.append({
			"name": r.name, "transaction_date": r.transaction_date, "category": _(cat), "bd_priority": r.bd_priority,
			"bd_department": r.bd_department, "sub_department": subs.get(r.get("bd_sub_department"), r.get("bd_sub_department") or ""),
			"requested_by": get_user_fullname(r.bd_requested_by or r.owner), "timeline": days_for(cat),
			"schedule_date": r.schedule_date, "state": r.workflow_state or r.status,
			"assigned_to": ", ".join(sorted({get_user_fullname(u) for u in tasks.get(r.name, [])})),
			"estimated": flt(r.bd_estimated_value) if can_values else None, "ordered": ordered if can_values else None,
			"first_po": first, "days_to_po": date_diff(first, r.transaction_date) if first else None, "track": track,
			"per_ordered": r.per_ordered, "per_received": r.per_received,
		})
	if f.get("track"):
		out = [r for r in out if r["track"] == _(f.track)]
	summary, chart = _summary(out, can_values)
	return cols, out, None, chart, summary


def _can_see_values():
	try:
		from bigdaddy_hospitality.procurement.enhancements import can_see_values

		return can_see_values()
	except Exception:
		return True


def _summary(rows, values):
	by_cat = {}
	for r in rows:
		c = by_cat.setdefault(r["category"], {"n": 0, "value": 0})
		c["n"] += 1
		c["value"] += flt(r["ordered"] or r["estimated"] or 0)
	summary = [
		{"value": len(rows), "label": _("Requisitions"), "datatype": "Int", "indicator": "Blue"},
		{"value": sum(1 for r in rows if r["track"] == _("Overdue")), "label": _("Overdue (no PO yet)"), "datatype": "Int",
			"indicator": "Red"},
		{"value": sum(1 for r in rows if r["track"] == _("Late")), "label": _("Ordered late"), "datatype": "Int", "indicator": "Orange"},
		{"value": sum(1 for r in rows if r["track"] == _("On time")), "label": _("Ordered on time"), "datatype": "Int",
			"indicator": "Green"},
	]
	if values:
		summary.append({"value": sum(flt(r["ordered"]) for r in rows), "label": _("Ordered value"), "datatype": "Currency",
			"indicator": "Blue"})
	chart = None
	if by_cat:
		labels = list(by_cat)
		chart = {"data": {"labels": labels, "datasets": [{"name": _("Requisitions"), "values": [by_cat[k]["n"] for k in labels]}]},
			"type": "bar", "colors": ["#452f78"]}
	return summary, chart
