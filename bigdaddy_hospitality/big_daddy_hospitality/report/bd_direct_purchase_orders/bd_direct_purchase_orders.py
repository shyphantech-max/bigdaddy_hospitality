"""Purchase Orders raised straight from a requisition, bypassing the RFQ / quotation comparison (client, 30 Nov 2026)."""

import frappe
from frappe import _


def execute(filters=None):
	f = frappe._dict(filters or {})
	cols = [
		{"label": _("Purchase Order"), "fieldname": "name", "fieldtype": "Link", "options": "Purchase Order", "width": 160},
		{"label": _("Date"), "fieldname": "transaction_date", "fieldtype": "Date", "width": 95},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 120},
		{"label": _("Supplier"), "fieldname": "supplier_name", "fieldtype": "Data", "width": 180},
		{"label": _("Requisition(s)"), "fieldname": "requisitions", "fieldtype": "Data", "width": 170},
		{"label": _("Department"), "fieldname": "department", "fieldtype": "Data", "width": 140},
		{"label": _("Purchase Category"), "fieldname": "category", "fieldtype": "Data", "width": 130},
		{"label": _("Grand Total"), "fieldname": "grand_total", "fieldtype": "Currency", "options": "currency", "width": 120},
		{"label": _("Reason for Bypassing Comparison"), "fieldname": "bd_bypass_reason", "fieldtype": "Data", "width": 260},
		{"label": _("Bypassed By"), "fieldname": "bypassed_by", "fieldtype": "Data", "width": 140},
		{"label": _("Bypassed On"), "fieldname": "bd_bypass_on", "fieldtype": "Datetime", "width": 150},
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 150},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]
	if not frappe.get_meta("Purchase Order").has_field("bd_comparison_bypassed"):
		return cols, []
	cond = ["po.bd_comparison_bypassed = 1", "po.docstatus < 2"]
	for key, sql in (
		("company", "po.company = %(company)s"),
		("from_date", "po.transaction_date >= %(from_date)s"),
		("to_date", "po.transaction_date <= %(to_date)s"),
		("supplier", "po.supplier = %(supplier)s"),
	):
		if f.get(key):
			cond.append(sql)
	if f.get("state") == "Submitted":
		cond.append("po.docstatus = 1")
	elif f.get("state") == "Draft":
		cond.append("po.docstatus = 0")
	rows = frappe.db.sql(f"""select po.name, po.transaction_date, po.status, po.supplier_name, po.grand_total, po.currency,
			po.bd_bypass_reason, po.bd_bypass_by, po.bd_bypass_on, po.company
		from `tabPurchase Order` po where {' and '.join(cond)} order by po.transaction_date desc, po.name desc""", f, as_dict=True)
	if not rows:
		return cols, []
	names = [r.name for r in rows]
	mr_of = {}
	for parent, mr in frappe.db.sql("""select distinct parent, material_request from `tabPurchase Order Item`
			where parent in %(n)s and ifnull(material_request, '') != ''""", {"n": names}):
		mr_of.setdefault(parent, []).append(mr)
	mrs = {m for v in mr_of.values() for m in v}
	has_cat = frappe.get_meta("Material Request").has_field("bd_purchase_category")
	info = {r.name: r for r in frappe.get_all("Material Request", filters={"name": ["in", list(mrs) or [""]]},
		fields=["name", "bd_department"] + (["bd_purchase_category"] if has_cat else []))}
	from frappe.utils.user import get_user_fullname

	for r in rows:
		ms = mr_of.get(r.name, [])
		r.requisitions = ", ".join(ms)
		r.department = ", ".join(sorted({info[m].bd_department for m in ms if m in info and info[m].bd_department}))
		r.category = ", ".join(sorted({info[m].get("bd_purchase_category") for m in ms if m in info and info[m].get("bd_purchase_category")}))
		r.bypassed_by = get_user_fullname(r.bd_bypass_by) if r.bd_bypass_by else ""
	chart = None
	by_month = {}
	for r in rows:
		k = r.transaction_date.strftime("%b %Y") if r.transaction_date else "-"
		by_month[k] = by_month.get(k, 0) + 1
	if by_month:
		keys = list(reversed(list(by_month)))
		chart = {"data": {"labels": keys, "datasets": [{"name": _("Direct orders"), "values": [by_month[k] for k in keys]}]},
			"type": "bar", "colors": ["#452f78"]}
	total = sum(r.grand_total or 0 for r in rows)
	summary = [
		{"value": len(rows), "label": _("Orders that bypassed comparison"), "datatype": "Int", "indicator": "Orange"},
		{"value": total, "label": _("Their value"), "datatype": "Currency", "indicator": "Blue"},
		{"value": sum(1 for r in rows if not (r.bd_bypass_reason or "").strip()), "label": _("Without a reason yet"),
			"datatype": "Int", "indicator": "Red"},
	]
	return cols, rows, None, chart, summary
