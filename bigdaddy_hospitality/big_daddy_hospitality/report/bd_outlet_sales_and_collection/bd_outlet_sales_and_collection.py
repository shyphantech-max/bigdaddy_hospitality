"""Outlet-wise sales, cashier-wise collection and payment-mode breakdown.

Sales  = submitted Sales Invoices (returns net off automatically: their totals are negative).
Collected = POS invoice payment lines (less change given back in cash) + Payment Entries received.
"""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt

GROUPS = {
	"Outlet": ("outlet",),
	"Cashier": ("cashier",),
	"Mode of Payment": ("mode",),
	"Outlet and Mode of Payment": ("outlet", "mode"),
	"Outlet and Cashier": ("outlet", "cashier"),
}
DIRECT = "Direct receipts (Payment Entry)"


def execute(filters=None):
	f = frappe._dict(filters or {})
	keys = GROUPS.get(f.get("group_by") or "Outlet", ("outlet",))
	params = {"company": f.get("company"), "from_date": f.get("from_date"), "to_date": f.get("to_date")}
	si_cond = "si.docstatus = 1 and si.company = %(company)s and si.posting_date between %(from_date)s and %(to_date)s"
	if f.get("outlet"):
		si_cond += " and si.bd_outlet = %(outlet)s"
		params["outlet"] = f.outlet
	if f.get("cashier"):
		si_cond += " and si.owner = %(cashier)s"
		params["cashier"] = f.cashier

	agg = defaultdict(lambda: defaultdict(float))

	def key(outlet, cashier, mode):
		vals = {"outlet": outlet or _("Not set"), "cashier": cashier, "mode": mode}
		return tuple(vals[k] for k in keys)

	if "mode" not in keys:
		for r in frappe.db.sql(f"""select si.bd_outlet as outlet, si.owner as cashier, count(*) as n,
				sum(si.base_net_total) as net, sum(si.base_total_taxes_and_charges) as tax,
				sum(coalesce(nullif(si.base_rounded_total, 0), si.base_grand_total)) as gross
			from `tabSales Invoice` si where {si_cond} group by si.bd_outlet, si.owner""", params, as_dict=True):
			a = agg[key(r.outlet, r.cashier, None)]
			a["invoices"] += r.n
			a["net_sales"] += flt(r.net)
			a["tax"] += flt(r.tax)
			a["gross_sales"] += flt(r.gross)

	for r in frappe.db.sql(f"""select si.bd_outlet as outlet, si.owner as cashier, sip.mode_of_payment as mode,
			sum(sip.base_amount) as amt
		from `tabSales Invoice` si join `tabSales Invoice Payment` sip on sip.parent = si.name
		where {si_cond} and si.is_pos = 1 group by si.bd_outlet, si.owner, sip.mode_of_payment""", params, as_dict=True):
		agg[key(r.outlet, r.cashier, r.mode)]["collected"] += flt(r.amt)

	cash_modes = set(frappe.get_all("Mode of Payment", {"type": "Cash"}, pluck="name")) or {"Cash"}
	cash_mode = "Cash" if "Cash" in cash_modes else sorted(cash_modes)[0]
	for r in frappe.db.sql(f"""select si.bd_outlet as outlet, si.owner as cashier, sum(si.base_change_amount) as chg
		from `tabSales Invoice` si where {si_cond} and si.is_pos = 1 and si.base_change_amount != 0
		group by si.bd_outlet, si.owner""", params, as_dict=True):
		agg[key(r.outlet, r.cashier, cash_mode)]["collected"] -= flt(r.chg)

	if not f.get("outlet"):
		pe_cond = ("pe.docstatus = 1 and pe.payment_type = 'Receive' and pe.company = %(company)s "
			"and pe.posting_date between %(from_date)s and %(to_date)s")
		if f.get("cashier"):
			pe_cond += " and pe.owner = %(cashier)s"
		for r in frappe.db.sql(f"""select pe.owner as cashier, pe.mode_of_payment as mode, sum(pe.base_received_amount) as amt
			from `tabPayment Entry` pe where {pe_cond} group by pe.owner, pe.mode_of_payment""", params, as_dict=True):
			agg[key(DIRECT, r.cashier, r.mode)]["collected"] += flt(r.amt)

	labels = {"outlet": (_("Outlet"), "Data", 220), "cashier": (_("Cashier"), "Link", 200), "mode": (_("Mode of Payment"), "Link", 150)}
	cols = []
	for k in keys:
		label, ftype, width = labels[k]
		c = {"label": label, "fieldname": k, "fieldtype": ftype, "width": width}
		if k == "cashier":
			c["options"] = "User"
		if k == "mode":
			c["options"] = "Mode of Payment"
		cols.append(c)
	if "mode" not in keys:
		cols += [
			{"label": _("Invoices"), "fieldname": "invoices", "fieldtype": "Int", "width": 85},
			{"label": _("Net Sales"), "fieldname": "net_sales", "fieldtype": "Currency", "width": 120},
			{"label": _("Tax (VAT)"), "fieldname": "tax", "fieldtype": "Currency", "width": 110},
			{"label": _("Gross Sales"), "fieldname": "gross_sales", "fieldtype": "Currency", "width": 120},
		]
	cols.append({"label": _("Collected"), "fieldname": "collected", "fieldtype": "Currency", "width": 120})

	data = []
	for k, v in sorted(agg.items(), key=lambda kv: [str(x) for x in kv[0]]):
		row = dict(zip(keys, k))
		row.update(v)
		data.append(row)

	chart = None
	if data:
		first = keys[0]
		totals = defaultdict(float)
		for r in data:
			totals[str(r[first])] += flt(r.get("collected"))
		chart = {"type": "bar", "title": _("Collection by {0}").format(labels[first][0]),
			"data": {"labels": list(totals), "datasets": [{"name": _("Collected"), "values": list(totals.values())}]}}
	return cols, data, None, chart
