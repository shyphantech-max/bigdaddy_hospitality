"""Stock movements by department / location: material issues (consumption) and warehouse transfers.

Rows are submitted Stock Entry lines - the same records that post to the Stock Ledger.
"""

import frappe
from frappe import _


def execute(filters=None):
	f = frappe._dict(filters or {})
	cols = [
		{"label": _("Voucher"), "fieldname": "voucher", "fieldtype": "Link", "options": "Stock Entry", "width": 150},
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 95},
		{"label": _("Type"), "fieldname": "purpose", "fieldtype": "Data", "width": 120},
		{"label": _("Department"), "fieldname": "department", "fieldtype": "Link", "options": "Department", "width": 140},
		{"label": _("Against Indent"), "fieldname": "indent", "fieldtype": "Link", "options": "Material Request", "width": 140},
		{"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 130},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 160},
		{"label": _("UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 70},
		{"label": _("Indent Qty"), "fieldname": "requested_qty", "fieldtype": "Float", "width": 90},
		{"label": _("Qty Moved"), "fieldname": "qty", "fieldtype": "Float", "width": 90},
		{"label": _("From"), "fieldname": "s_warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"label": _("To"), "fieldname": "t_warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"label": _("Rate"), "fieldname": "rate", "fieldtype": "Currency", "width": 90},
		{"label": _("Value"), "fieldname": "amount", "fieldtype": "Currency", "width": 110},
		{"label": _("Issued By"), "fieldname": "issued_by", "fieldtype": "Link", "options": "User", "width": 140},
		{"label": _("Received By"), "fieldname": "received_by", "fieldtype": "Data", "width": 120},
	]
	cond = ["se.docstatus = 1", "se.purpose in ('Material Issue', 'Material Transfer')"]
	for key, sql in (
		("company", "se.company = %(company)s"),
		("from_date", "se.posting_date >= %(from_date)s"),
		("to_date", "se.posting_date <= %(to_date)s"),
		("purpose", "se.purpose = %(purpose)s"),
		("department", "se.bd_department = %(department)s"),
		("item_code", "sed.item_code = %(item_code)s"),
		("indent", "sed.material_request = %(indent)s"),
	):
		if f.get(key):
			cond.append(sql)
	if f.get("warehouse"):
		cond.append("(sed.s_warehouse = %(warehouse)s or sed.t_warehouse = %(warehouse)s)")

	data = frappe.db.sql(
		f"""select se.name as voucher, se.posting_date, se.purpose, se.bd_department as department,
			sed.material_request as indent, sed.item_code, sed.item_name, sed.stock_uom,
			mri.qty as requested_qty, sed.transfer_qty as qty, sed.s_warehouse, sed.t_warehouse,
			sed.valuation_rate as rate, sed.amount, se.bd_issued_by as issued_by, se.bd_received_by as received_by
		from `tabStock Entry` se join `tabStock Entry Detail` sed on sed.parent = se.name
		left join `tabMaterial Request Item` mri on mri.name = sed.material_request_item
		where {" and ".join(cond)} order by se.posting_date desc, se.name, sed.idx""",
		f,
		as_dict=True,
	)

	chart = None
	if data:
		by_dept = {}
		for r in data:
			if r.purpose == "Material Issue":
				by_dept[r.department or _("Not set")] = by_dept.get(r.department or _("Not set"), 0) + (r.amount or 0)
		if by_dept:
			chart = {"data": {"labels": list(by_dept), "datasets": [{"name": _("Consumption value"), "values": list(by_dept.values())}]},
				"type": "bar", "title": _("Department-wise consumption")}
	return cols, data, None, chart
