"""Night Audit: one business day's close-out from existing transactions (no separate audit module).

Sections: outlet takings, payment modes, guest packages, and exceptions that need attention before
the day is closed (open POS shifts, unsubmitted invoices, cancellations, cash variance, pending indents).
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from bigdaddy_hospitality.big_daddy_hospitality.report.bd_outlet_sales_and_collection.bd_outlet_sales_and_collection import (
	execute as outlet_report,
)


def execute(filters=None):
	f = frappe._dict(filters or {})
	day = getdate(f.get("date"))
	company = f.get("company")
	cols = [
		{"label": _("Section"), "fieldname": "section", "fieldtype": "Data", "width": 170},
		{"label": _("Particular"), "fieldname": "particular", "fieldtype": "Data", "width": 300},
		{"label": _("Count"), "fieldname": "count", "fieldtype": "Int", "width": 80},
		{"label": _("Amount"), "fieldname": "amount", "fieldtype": "Currency", "width": 140},
		{"label": _("Status"), "fieldname": "flag", "fieldtype": "Data", "width": 110},
	]
	data = []
	add = lambda section, particular, count=None, amount=None, flag="": data.append(
		{"section": section, "particular": particular, "count": count, "amount": amount, "flag": flag})

	base = {"company": company, "from_date": day, "to_date": day}
	_c, outlets = outlet_report({**base, "group_by": "Outlet"})[:2]
	tot = {"invoices": 0, "net": 0.0, "tax": 0.0, "gross": 0.0, "collected": 0.0}
	for r in outlets:
		add(_("Outlet takings"), r["outlet"], r.get("invoices"), r.get("gross_sales"))
		tot["invoices"] += r.get("invoices") or 0
		tot["net"] += flt(r.get("net_sales"))
		tot["tax"] += flt(r.get("tax"))
		tot["gross"] += flt(r.get("gross_sales"))
		tot["collected"] += flt(r.get("collected"))
	add(_("Day totals"), _("Net sales"), tot["invoices"], tot["net"])
	add(_("Day totals"), _("Tax (VAT)"), None, tot["tax"])
	add(_("Day totals"), _("Gross sales"), None, tot["gross"])

	_c, modes = outlet_report({**base, "group_by": "Mode of Payment"})[:2]
	for r in modes:
		add(_("Payment modes"), r["mode"], None, r.get("collected"))
	add(_("Payment modes"), _("Total collected"), None, sum(flt(r.get("collected")) for r in modes))

	params = {"company": company, "day": day}
	gp = frappe.db.sql("""select count(*), sum(amount) from `tabGuest Pass`
		where docstatus = 1 and company = %(company)s and visit_date = %(day)s""", params)[0]
	add(_("Guest packages"), _("Passes issued for the day"), gp[0], flt(gp[1]))
	add(_("Guest packages"), _("Guests checked in"), frappe.db.count("Guest Pass", {"company": company,
		"docstatus": 1, "checked_in_at": ["between", [f"{day} 00:00:00", f"{day} 23:59:59"]]}))
	add(_("Guest packages"), _("Redemptions"), frappe.db.count("Package Redemption", {"docstatus": 1,
		"redeemed_at": ["between", [f"{day} 00:00:00", f"{day} 23:59:59"]]}))

	open_shifts = frappe.get_all("POS Opening Entry", {"company": company, "docstatus": 1, "status": "Open",
		"posting_date": ["<=", day]}, pluck="name")
	add(_("Exceptions"), _("POS shifts still open"), len(open_shifts), None, "Check" if open_shifts else "OK")
	drafts = frappe.db.sql("""select count(*), sum(grand_total) from `tabSales Invoice`
		where docstatus = 0 and company = %(company)s and posting_date = %(day)s""", params)[0]
	add(_("Exceptions"), _("Draft (unsubmitted) invoices"), drafts[0], flt(drafts[1]), "Check" if drafts[0] else "OK")
	cancelled = frappe.db.sql("""select count(*), sum(grand_total) from `tabSales Invoice`
		where docstatus = 2 and company = %(company)s and posting_date = %(day)s""", params)[0]
	add(_("Exceptions"), _("Cancelled invoices"), cancelled[0], flt(cancelled[1]), "Review" if cancelled[0] else "OK")
	returns = frappe.db.sql("""select count(*), sum(grand_total) from `tabSales Invoice`
		where docstatus = 1 and is_return = 1 and company = %(company)s and posting_date = %(day)s""", params)[0]
	add(_("Exceptions"), _("Returns / credit notes"), returns[0], flt(returns[1]), "Review" if returns[0] else "OK")
	variance = frappe.db.sql("""select count(distinct pce.name), sum(pcd.difference) from `tabPOS Closing Entry` pce
		join `tabPOS Closing Entry Detail` pcd on pcd.parent = pce.name
		where pce.docstatus = 1 and pce.company = %(company)s and date(pce.period_end_date) = %(day)s""", params)[0]
	add(_("Exceptions"), _("Cash variance at shift close"), variance[0], flt(variance[1]),
		"Check" if flt(variance[1]) else "OK")
	pending_indents = frappe.db.count("Material Request", {"company": company, "docstatus": 1,
		"bd_requisition_type": "Material Indent", "status": ["not in", ["Stopped", "Issued", "Transferred"]],
		"per_ordered": ["<", 100]})
	add(_("Exceptions"), _("Indents pending issue"), pending_indents, None, "Check" if pending_indents else "OK")
	add(_("Exceptions"), _("Outstanding KOTs"), None, None, _("N/A: no KOT in ERPNext"))

	summary = [
		{"label": _("Gross sales"), "value": tot["gross"], "datatype": "Currency", "indicator": "Blue"},
		{"label": _("Collected"), "value": tot["collected"], "datatype": "Currency", "indicator": "Green"},
		{"label": _("VAT"), "value": tot["tax"], "datatype": "Currency", "indicator": "Purple"},
		{"label": _("Open shifts"), "value": len(open_shifts), "datatype": "Int",
			"indicator": "Red" if open_shifts else "Green"},
	]
	return cols, data, None, None, summary
