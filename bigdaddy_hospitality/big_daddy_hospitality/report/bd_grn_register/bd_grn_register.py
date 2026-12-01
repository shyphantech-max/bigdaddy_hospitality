"""GRN Register: goods received with PO / requisition traceability, supplier-wise."""

import frappe
from frappe import _


def execute(filters=None):
	f = frappe._dict(filters or {})
	cols = [
		{"label": _("GRN"), "fieldname": "grn", "fieldtype": "Link", "options": "Purchase Receipt", "width": 150},
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 95},
		{"label": _("Supplier"), "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 160},
		{"label": _("Purchase Order"), "fieldname": "purchase_order", "fieldtype": "Link", "options": "Purchase Order", "width": 150},
		{"label": _("Requisition"), "fieldname": "material_request", "fieldtype": "Link", "options": "Material Request", "width": 150},
		{"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 130},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 160},
		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 70},
		{"label": _("PO Qty"), "fieldname": "po_qty", "fieldtype": "Float", "width": 80},
		{"label": _("Received"), "fieldname": "received_qty", "fieldtype": "Float", "width": 85},
		{"label": _("Accepted"), "fieldname": "qty", "fieldtype": "Float", "width": 85},
		{"label": _("Rejected"), "fieldname": "rejected_qty", "fieldtype": "Float", "width": 85},
		{"label": _("Rate"), "fieldname": "rate", "fieldtype": "Currency", "width": 90},
		{"label": _("Amount"), "fieldname": "amount", "fieldtype": "Currency", "width": 110},
		{"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"label": _("Received By"), "fieldname": "received_by", "fieldtype": "Link", "options": "User", "width": 140},
		{"label": _("Supplier DN"), "fieldname": "supplier_delivery_note", "fieldtype": "Data", "width": 110},
		{"label": _("Purchase Invoice"), "fieldname": "purchase_invoice", "fieldtype": "Data", "width": 150},
	]
	cond = ["pr.docstatus = 1", "pr.is_return = 0"]
	for key, sql in (
		("company", "pr.company = %(company)s"),
		("from_date", "pr.posting_date >= %(from_date)s"),
		("to_date", "pr.posting_date <= %(to_date)s"),
		("supplier", "pr.supplier = %(supplier)s"),
		("item_code", "pri.item_code = %(item_code)s"),
		("warehouse", "pri.warehouse = %(warehouse)s"),
	):
		if f.get(key):
			cond.append(sql)
	if f.get("against") == "With Purchase Order":
		cond.append("ifnull(pri.purchase_order, '') != ''")
	elif f.get("against") == "Without Purchase Order":
		cond.append("ifnull(pri.purchase_order, '') = ''")

	# a purchase team member: only their own (procurement/visibility.py); the Purchase Head and above see all
	from bigdaddy_hospitality.procurement.visibility import own_sql

	if own := own_sql("Purchase Receipt", "pr"):
		cond.append(own)
	data = frappe.db.sql(
		f"""select pr.name as grn, pr.posting_date, pr.supplier, pri.purchase_order, pri.material_request,
			pri.item_code, pri.item_name, pri.uom, poi.qty as po_qty, pri.received_qty, pri.qty, pri.rejected_qty,
			pri.rate, pri.amount, pri.warehouse, pr.bd_received_by as received_by, pr.supplier_delivery_note,
			(select group_concat(distinct pii.parent separator ', ') from `tabPurchase Invoice Item` pii
				where pii.pr_detail = pri.name and pii.docstatus = 1) as purchase_invoice
		from `tabPurchase Receipt` pr join `tabPurchase Receipt Item` pri on pri.parent = pr.name
		left join `tabPurchase Order Item` poi on poi.name = pri.purchase_order_item
		where {" and ".join(cond)} order by pr.posting_date desc, pr.name, pri.idx""",
		f,
		as_dict=True,
	)
	return cols, data
