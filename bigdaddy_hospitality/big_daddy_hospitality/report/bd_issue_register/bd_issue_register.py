"""Issue Register: stock issued from a store to departments / receiving stores.

Source is ERPNext's own submitted Stock Entries (Material Transfer and Material Issue lines that leave
a store), so it always matches the stock ledger. Five layouts, as used by the Stores team:

  Issue Item Detail                         item lines, ordered by item name
  Issue Item Detail - Receiving Store Wise  item lines grouped under each receiving store
  Issue List - Date Wise                    one line per voucher, grouped by date
  Issue List - Receiving Store Wise         one line per voucher, grouped by receiving store
  Issue List - Issue Type Wise              one line per voucher, grouped by issue type (Daily, ...)

Item Value includes the tax from the item's tax template (tick off "Value incl. Tax" for cost only).
"""

from collections import OrderedDict

import frappe
from frappe import _
from frappe.utils import flt, formatdate

from bigdaddy_hospitality.overrides.line_tax import template_rates

VIEWS = (
	"Issue Item Detail",
	"Issue Item Detail - Receiving Store Wise",
	"Issue List - Date Wise",
	"Issue List - Receiving Store Wise",
	"Issue List - Issue Type Wise",
)
NA = "-N/A-"


def execute(filters=None):
	f = frappe._dict(filters or {})
	view = f.get("report_type") if f.get("report_type") in VIEWS else VIEWS[0]
	lines = _lines(f)
	if view.startswith("Issue Item Detail"):
		return _item_detail(lines, by_store=view.endswith("Receiving Store Wise"))
	return _voucher_list(lines, view)


# ---- data ----------------------------------------------------------------------------------------


def _lines(f):
	cond, args = ["se.docstatus = 1", "se.purpose in ('Material Transfer', 'Material Issue')",
		"ifnull(d.s_warehouse, '') != ''"], {}
	for key, sql in (
		("company", "se.company = %(company)s"),
		("from_date", "se.posting_date >= %(from_date)s"),
		("to_date", "se.posting_date <= %(to_date)s"),
		("issue_store", "d.s_warehouse = %(issue_store)s"),
		("receiving_store", "d.t_warehouse = %(receiving_store)s"),
		("department", "se.bd_department = %(department)s"),
		("item_code", "d.item_code = %(item_code)s"),
	):
		if f.get(key):
			cond.append(sql)
			args[key] = f.get(key)
	if f.get("category"):
		groups = _descendants("Item Group", f.category)
		cond.append("i.item_group in %(groups)s")
		args["groups"] = tuple(groups)
	if f.get("issue_type"):
		if f.issue_type == NA:
			cond.append("ifnull(se.bd_issue_type, '') = ''")
		else:
			cond.append("se.bd_issue_type = %(issue_type)s")
			args["issue_type"] = f.issue_type

	rows = frappe.db.sql(
		f"""
		select se.name as voucher, se.posting_date as date, se.posting_time as time, se.purpose,
			ifnull(se.bd_issue_type, '') as issue_type, se.bd_department as department,
			coalesce(se.bd_issued_by, se.owner) as user, se.remarks as remark,
			d.item_code, i.item_name, i.item_group as category, d.s_warehouse, d.t_warehouse,
			d.uom, d.stock_uom, d.qty, d.transfer_qty, d.basic_rate as rate, d.basic_amount as amount,
			d.idx
		from `tabStock Entry` se
		join `tabStock Entry Detail` d on d.parent = se.name and d.parenttype = 'Stock Entry'
		join `tabItem` i on i.name = d.item_code
		where {" and ".join(cond)}
		order by se.posting_date, se.posting_time, se.name, d.idx""",
		args,
		as_dict=True,
	)

	tax = template_rates({r.item_code for r in rows}, "buying") if f.get("value_with_tax", 1) else {}
	names, users = _warehouse_names(rows), _user_names(rows)
	for r in rows:
		r.tax_rate = flt(tax.get(r.item_code, {}).get("rate")) if tax else 0.0
		r.value = flt(flt(r.amount) * (1 + r.tax_rate / 100), 2)
		r.receiving = names.get(r.t_warehouse) or _strip(r.department) or NA
		r.issue_store = names.get(r.s_warehouse) or r.s_warehouse
		r.user_name = users.get(r.user) or r.user
		r.issue_type_label = r.issue_type or NA
	return rows


def _descendants(doctype, name):
	lft, rgt = frappe.db.get_value(doctype, name, ["lft", "rgt"]) or (0, 0)
	return frappe.get_all(doctype, {"lft": [">=", lft], "rgt": ["<=", rgt]}, pluck="name") or [name]


def _strip(name):
	"""'Housekeeping - BD' -> 'Housekeeping' (drop the company abbreviation)."""
	return name.rsplit(" - ", 1)[0] if name and " - " in name else name


def _warehouse_names(rows):
	whs = {w for r in rows for w in (r.s_warehouse, r.t_warehouse) if w}
	if not whs:
		return {}
	return {w.name: w.warehouse_name for w in frappe.get_all("Warehouse", {"name": ["in", list(whs)]},
		["name", "warehouse_name"])}


def _user_names(rows):
	ids = {r.user for r in rows if r.user}
	if not ids:
		return {}
	return {u.name: (u.first_name or u.full_name or u.name) for u in frappe.get_all("User",
		{"name": ["in", list(ids)]}, ["name", "first_name", "full_name"])}


# ---- layouts -------------------------------------------------------------------------------------


def _col(fieldname, label, fieldtype="Data", width=110, options=None):
	c = {"fieldname": fieldname, "label": _(label), "fieldtype": fieldtype, "width": width}
	if options:
		c["options"] = options
	return c


def _group(label):
	return {"_group": 1, "_label": label}


def _total(label, **values):
	return {"_total": 1, "_label": label, **values}


def _item_detail(lines, by_store):
	columns = [
		_col("item_name", "Item Name", width=250),
		_col("item_code", "Item Code", "Link", 100, "Item"),
		_col("category", "Category", "Link", 140, "Item Group"),
		_col("voucher", "Voucher No.", "Link", 160, "Stock Entry"),
		_col("date", "Date", "Date", 95),
		_col("rate", "Rate", "Currency", 100),
		_col("qty", "Qty.", "Float", 80),
		_col("uom", "Unit", "Data", 70),
		_col("store_qty", "Store Unit Qty.", "Float", 110),
		_col("tax_rate", "Tax %", "Percent", 70),
		_col("value", "Item Value", "Currency", 120),
	]
	if not by_store:
		columns.append(_col("receiving", "Receiving Store", width=170))

	def item_rows(rows):
		out, last = [], None
		for r in sorted(rows, key=lambda x: ((x.item_name or "").lower(), x.item_code, x.date, x.voucher)):
			first = r.item_code != last
			last = r.item_code
			out.append({
				"item_name": r.item_name if first else "",
				"item_code": r.item_code if first else None,
				"category": r.category if first else None,
				"voucher": r.voucher, "date": r.date, "rate": r.rate, "qty": r.qty, "uom": r.uom,
				"store_qty": r.transfer_qty, "tax_rate": r.tax_rate, "value": r.value,
				"receiving": r.receiving,
			})
		return out

	data = []
	if by_store:
		groups = OrderedDict()
		for r in sorted(lines, key=lambda x: (x.receiving or "").lower()):
			groups.setdefault(r.receiving, []).append(r)
		for store, rows in groups.items():
			data.append(_group(store))
			data += item_rows(rows)
			data.append(_total(_("Group Total :"), store_qty=sum(flt(r.transfer_qty) for r in rows),
				value=sum(r.value for r in rows)))
	else:
		data += item_rows(lines)
	if lines:
		data.append(_total(_("Grand Total :"), store_qty=sum(flt(r.transfer_qty) for r in lines),
			value=sum(r.value for r in lines), _grand=1))
	return columns, data


def _voucher_list(lines, view):
	vouchers = OrderedDict()
	for r in lines:
		v = vouchers.get(r.voucher)
		if not v:
			v = vouchers[r.voucher] = frappe._dict(voucher=r.voucher, date=r.date, issue_type=r.issue_type_label,
				stores=[], amount=0.0, user=r.user_name, remark=r.remark or "")
		if r.receiving not in v.stores:
			v.stores.append(r.receiving)
		v.amount += r.value
	for v in vouchers.values():
		v.receiving = ", ".join(v.pop("stores"))

	date_c = _col("date", "Date", "Date", 95)
	voucher_c = _col("voucher", "Voucher No.", "Link", 160, "Stock Entry")
	type_c = _col("issue_type", "Issue Type", width=100)
	store_c = _col("receiving", "Receiving Store", width=180)
	tail = [_col("amount", "Amount", "Currency", 130), _col("user", "User", width=110),
		_col("remark", "Remark", "Small Text", 340)]

	if view == "Issue List - Date Wise":
		columns, key = [voucher_c, type_c, store_c] + tail, lambda v: formatdate(v.date)
	elif view == "Issue List - Receiving Store Wise":
		columns, key = [date_c, voucher_c, type_c] + tail, lambda v: v.receiving
	else:  # Issue Type Wise
		columns, key = [date_c, voucher_c, store_c] + tail, lambda v: v.issue_type

	columns[0] = {**columns[0], "width": 210}  # group names and totals print in the first column

	groups = OrderedDict()
	ordered = list(vouchers.values())
	if view == "Issue List - Receiving Store Wise":
		ordered.sort(key=lambda v: (v.receiving.lower(), v.date, v.voucher))
	elif view == "Issue List - Issue Type Wise":
		ordered.sort(key=lambda v: (v.issue_type == NA, v.issue_type, v.date, v.voucher))
	for v in ordered:
		groups.setdefault(key(v), []).append(v)

	data = []
	for label, rows in groups.items():
		data.append(_group(label))
		data += [dict(v) for v in rows]
		data.append(_total(_("Group Total :"), amount=sum(v.amount for v in rows)))
	if vouchers:
		data.append(_total(_("Grand Total :"), amount=sum(v.amount for v in vouchers.values()), _grand=1))
	return columns, data
