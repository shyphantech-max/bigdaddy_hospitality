"""Procurement aging: open requisition lines from approval to order, bucketed by days waiting.

Rows are the purchaser's own tasks (record permissions apply) plus, for the Purchase Head, approved
requisition lines not yet assigned.
"""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate

BUCKETS = ((7, "0-7 days"), (15, "8-15 days"), (30, "16-30 days"), (10**6, "Over 30 days"))


def bucket(days):
	return next(label for limit, label in BUCKETS if days <= limit)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	today = getdate(nowdate())
	rows = []
	task_filters = {"status": ["not in", ["Ordered", "Completed", "Cancelled"]]}
	if filters.company:
		task_filters["company"] = filters.company
	for t in frappe.get_list("BD Procurement Task", task_filters, ["name", "material_request", "company", "item_code",
			"item_name", "qty", "uom", "status", "priority", "assigned_to", "purchase_team", "target_date", "assigned_on"]):
		approved_on = frappe.db.get_value("Material Request", t.material_request, "modified")
		days = date_diff(today, getdate(approved_on or t.assigned_on or today))
		rows.append(dict(t, task=t.name, stage=t.status, days=days, aging=bucket(days),
			overdue=1 if t.target_date and getdate(t.target_date) < today else 0))
	if "BD Purchase Head" in frappe.get_roles() or frappe.session.user == "Administrator":
		from bigdaddy_hospitality.procurement.assignment import assigned_qty

		mr_filters = {"material_request_type": "Purchase", "docstatus": 1, "status": ["in", ["Pending", "Partially Ordered"]],
			"bd_assignment_status": ["in", ["Unassigned", "Partially Assigned"]]}
		if filters.company:
			mr_filters["company"] = filters.company
		for mr in frappe.get_list("Material Request", mr_filters, ["name", "company", "modified"]):
			for i in frappe.get_all("Material Request Item", {"parent": mr.name}, ["name", "item_code", "item_name", "qty", "uom"]):
				left = flt(i.qty) - assigned_qty(i.name)
				if left <= 0:
					continue
				days = date_diff(today, getdate(mr.modified))
				rows.append(dict(task=None, material_request=mr.name, company=mr.company, item_code=i.item_code,
					item_name=i.item_name, qty=left, uom=i.uom, stage=_("Unassigned"), days=days, aging=bucket(days)))
	rows.sort(key=lambda r: -r["days"])
	return columns(), rows, None, chart(rows)


def columns():
	return [
		{"label": _("Requisition"), "fieldname": "material_request", "fieldtype": "Link", "options": "Material Request", "width": 170},
		{"label": _("Task"), "fieldname": "task", "fieldtype": "Link", "options": "BD Procurement Task", "width": 170},
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 140},
		{"label": _("Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
		{"label": _("Item"), "fieldname": "item_name", "fieldtype": "Data", "width": 160},
		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 70},
		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 70},
		{"label": _("Stage"), "fieldname": "stage", "fieldtype": "Data", "width": 150},
		{"label": _("Priority"), "fieldname": "priority", "fieldtype": "Data", "width": 80},
		{"label": _("Purchaser"), "fieldname": "assigned_to", "fieldtype": "Link", "options": "User", "width": 160},
		{"label": _("Days Waiting"), "fieldname": "days", "fieldtype": "Int", "width": 100},
		{"label": _("Aging"), "fieldname": "aging", "fieldtype": "Data", "width": 110},
		{"label": _("Overdue"), "fieldname": "overdue", "fieldtype": "Check", "width": 80},
	]


def chart(rows):
	labels = [label for _l, label in BUCKETS]
	return {"data": {"labels": labels, "datasets": [{"name": _("Lines"),
		"values": [sum(1 for r in rows if r["aging"] == l) for l in labels]}]}, "type": "bar", "colors": ["#452f78"]}
