"""Indent Register: requested vs issued vs pending per indent line, straight from transactional tables.

Issued qty = ERPNext's own Material Request Item.ordered_qty (sum of submitted Stock Entry lines).
"""

import frappe
from frappe import _
from frappe.utils import flt

STATUS_SQL = """
	case
		when mr.docstatus = 2 then 'Cancelled'
		when mr.status = 'Stopped' then 'Stopped'
		when mri.ordered_qty >= mri.stock_qty then 'Fully Issued'
		when mri.ordered_qty > 0 then 'Partially Issued'
		else 'Pending'
	end"""


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return columns(), data(filters)


def columns():
	return [
		{"label": _("Indent"), "fieldname": "indent", "fieldtype": "Link", "options": "Material Request", "width": 150},
		{"label": _("Date"), "fieldname": "transaction_date", "fieldtype": "Date", "width": 95},
		{"label": _("Department"), "fieldname": "department", "fieldtype": "Link", "options": "Department", "width": 150},
		{"label": _("Requested By"), "fieldname": "requested_by", "fieldtype": "Link", "options": "User", "width": 150},
		{"label": _("From (Store)"), "fieldname": "from_warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"label": _("To"), "fieldname": "to_warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 130},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 170},
		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 70},
		{"label": _("Requested Qty"), "fieldname": "requested_qty", "fieldtype": "Float", "width": 105},
		{"label": _("Issued Qty"), "fieldname": "issued_qty", "fieldtype": "Float", "width": 95},
		{"label": _("Pending Qty"), "fieldname": "pending_qty", "fieldtype": "Float", "width": 95},
		{"label": _("Rate"), "fieldname": "rate", "fieldtype": "Currency", "width": 95},
		{"label": _("Line Total"), "fieldname": "amount", "fieldtype": "Currency", "width": 110},
		{"label": _("Indent Status"), "fieldname": "indent_status", "fieldtype": "Data", "width": 120},
		{"label": _("Issue Vouchers"), "fieldname": "issue_vouchers", "fieldtype": "Data", "width": 200},
	]


def data(f):
	cond = ["mr.material_request_type in ('Material Transfer', 'Material Issue')", "mr.docstatus < 2"]
	if not f.get("include_drafts"):
		cond.append("mr.docstatus = 1")
	for key, sql in (
		("company", "mr.company = %(company)s"),
		("from_date", "mr.transaction_date >= %(from_date)s"),
		("to_date", "mr.transaction_date <= %(to_date)s"),
		("department", "mr.bd_department = %(department)s"),
		("item_code", "mri.item_code = %(item_code)s"),
		("indent", "mr.name = %(indent)s"),
		("min_qty", "mri.qty >= %(min_qty)s"),
		("max_qty", "mri.qty <= %(max_qty)s"),
	):
		if f.get(key) not in (None, ""):
			cond.append(sql)
	if f.get("warehouse"):
		cond.append("(coalesce(mri.from_warehouse, mr.set_from_warehouse) = %(warehouse)s or mri.warehouse = %(warehouse)s)")

	# a purchase team member: only their own (procurement/visibility.py); the Purchase Head and above see all
	from bigdaddy_hospitality.procurement.visibility import own_sql

	if own := own_sql("Material Request", "mr"):
		cond.append(own)
	rows = frappe.db.sql(
		f"""
		select mr.name as indent, mr.transaction_date, mr.bd_department as department,
			mr.bd_requested_by as requested_by, mr.material_request_type,
			case when mr.material_request_type = 'Material Transfer'
				then coalesce(mri.from_warehouse, mr.set_from_warehouse) else mri.warehouse end as from_warehouse,
			case when mr.material_request_type = 'Material Transfer' then mri.warehouse else null end as to_warehouse,
			mri.name as mri_name, mri.item_code, mri.item_name, mri.uom, mri.qty as requested_qty,
			mri.conversion_factor, mri.stock_qty, mri.ordered_qty, mri.rate,
			{STATUS_SQL} as indent_status
		from `tabMaterial Request` mr
		join `tabMaterial Request Item` mri on mri.parent = mr.name
		where {" and ".join(cond)}
		order by mr.transaction_date desc, mr.name, mri.idx
		""",
		f,
		as_dict=True,
	)

	vouchers = {}
	if rows:
		for r in frappe.db.sql(
			"""select sed.material_request_item, group_concat(distinct se.name order by se.name separator ', ') as v
			from `tabStock Entry Detail` sed join `tabStock Entry` se on se.name = sed.parent
			where se.docstatus = 1 and sed.material_request_item in %(rows)s group by sed.material_request_item""",
			{"rows": [r.mri_name for r in rows]},
			as_dict=True,
		):
			vouchers[r.material_request_item] = r.v

	status_filter = f.get("status")
	out = []
	for r in rows:
		cf = flt(r.conversion_factor) or 1
		r.issued_qty = flt(r.ordered_qty) / cf
		r.pending_qty = max(flt(r.requested_qty) - r.issued_qty, 0)
		r.amount = flt(r.requested_qty) * flt(r.rate)
		r.issue_vouchers = vouchers.get(r.mri_name, "")
		if status_filter == "Open (Pending + Partial)" and r.indent_status not in ("Pending", "Partially Issued"):
			continue
		if status_filter and status_filter != "Open (Pending + Partial)" and r.indent_status != status_filter:
			continue
		out.append(r)
	return out
