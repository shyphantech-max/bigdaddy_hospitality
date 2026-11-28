"""Purchaser performance: tasks assigned, ordered, open, overdue and average days to order, per purchaser."""

import frappe
from frappe import _
from frappe.utils import date_diff, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	f = {"status": ["!=", "Cancelled"]}
	if filters.company:
		f["company"] = filters.company
	if filters.from_date and filters.to_date:
		f["assigned_on"] = ["between", [filters.from_date, filters.to_date]]
	stats = {}
	for t in frappe.get_list("BD Procurement Task", f, ["assigned_to", "purchase_team", "status", "is_overdue",
			"assigned_on", "completed_on"]):
		key = t.assigned_to or _("(team: {0})").format(t.purchase_team)
		s = stats.setdefault(key, dict(purchaser=key, assigned=0, ordered=0, open=0, overdue=0, _days=[]))
		s["assigned"] += 1
		if t.status in ("Ordered", "Completed"):
			s["ordered"] += 1
			if t.assigned_on and t.completed_on:
				s["_days"].append(date_diff(getdate(t.completed_on), getdate(t.assigned_on)))
		else:
			s["open"] += 1
			s["overdue"] += 1 if t.is_overdue else 0
	rows = []
	for s in stats.values():
		days = s.pop("_days")
		s["avg_days"] = round(sum(days) / len(days), 1) if days else None
		s["completion"] = round(s["ordered"] * 100 / s["assigned"], 1) if s["assigned"] else 0
		rows.append(s)
	rows.sort(key=lambda r: -r["assigned"])
	return columns(), rows


def columns():
	return [
		{"label": _("Purchaser"), "fieldname": "purchaser", "fieldtype": "Data", "width": 220},
		{"label": _("Assigned"), "fieldname": "assigned", "fieldtype": "Int", "width": 90},
		{"label": _("Ordered"), "fieldname": "ordered", "fieldtype": "Int", "width": 90},
		{"label": _("Open"), "fieldname": "open", "fieldtype": "Int", "width": 80},
		{"label": _("Overdue"), "fieldname": "overdue", "fieldtype": "Int", "width": 90},
		{"label": _("Avg Days to Order"), "fieldname": "avg_days", "fieldtype": "Float", "width": 130},
		{"label": _("Completion %"), "fieldname": "completion", "fieldtype": "Percent", "width": 110},
	]
