"""Purchase Control Tower page (/desk/purchase-control-tower): everything the page shows, in one call, with the
signed-in user's own record access. Same definitions as the workbook and the BD Purchase Control Tower report."""

import frappe
from frappe import _
from frappe.utils import flt, get_first_day, get_last_day, getdate, nowdate

from bigdaddy_hospitality.procurement.visibility import own_dict

CLOSED = ("Closed", "Cancelled")
FIELDS = ["name", "po_no", "po_date", "company", "vendor_name", "buyer_manager", "department", "purchase_category", "currency",
	"po_amount", "approval_status", "delivery_status", "po_status", "expected_delivery_date", "delivery_overdue_days",
	"invoice_no", "invoice_value", "outstanding_amount", "advance_paid", "payment_due_date", "payment_overdue_days",
	"payment_ageing", "payment_terms", "pr_to_po_tat", "po_to_landing_tat", "next_followup_date", "purchase_order", "supplier",
	"actual_delivery_date", "invoice_date", "payment_pending_since"]
MSME_DAYS = 45  # MSMED Act s.15: pay MSME suppliers within 45 days


def _avg(vals):
	vals = [v for v in vals if v is not None]
	return round(sum(vals) / len(vals), 1) if vals else None


def _top(rows, key, n=10):
	g = {}
	for r in rows:
		k = r.get(key) or _("Not set")
		x = g.setdefault(k, {"label": k, "value": 0, "count": 0})
		x["value"] += flt(r.po_amount)
		x["count"] += 1
	out = sorted(g.values(), key=lambda x: -x["value"])
	if len(out) > n:
		rest = out[n - 1:]
		out = out[:n - 1] + [{"label": _("Others ({0})").format(len(rest)), "value": sum(x["value"] for x in rest),
			"count": sum(x["count"] for x in rest)}]
	return out


ALL = "All"
MONEY = ("po_amount", "invoice_value", "outstanding_amount", "advance_paid")


def inr_rates(rows) -> dict:
	"""Rate to INR per row: the order's own exchange rate (ERP PO), else the rate on the PO date, else 1."""
	from erpnext.setup.utils import get_exchange_rate

	pos = [r.purchase_order for r in rows if r.get("currency") not in (None, "", "INR") and r.get("purchase_order")]
	po_rate = dict(frappe.get_all("Purchase Order", filters={"name": ["in", pos or [""]]}, fields=["name", "conversion_rate"], as_list=True))
	out, cache = {}, {}
	for r in rows:
		cur = r.get("currency") or "INR"
		if cur == "INR":
			out[r.name] = 1.0
			continue
		rate = flt(po_rate.get(r.get("purchase_order")))
		if not rate:
			key = (cur, str(r.po_date))
			if key not in cache:
				try:
					cache[key] = flt(get_exchange_rate(cur, "INR", r.po_date)) or 0
				except Exception:
					cache[key] = 0
			rate = cache[key]
		out[r.name] = rate or 1.0
	return out


def to_inr(rows):
	"""All currencies in INR: amounts converted in place; returns the per-currency breakdown."""
	rates = inr_rates(rows)
	by = {}
	for r in rows:
		cur = r.get("currency") or "INR"
		x = by.setdefault(cur, {"currency": cur, "pos": 0, "amount": 0, "amount_inr": 0, "outstanding_inr": 0})
		x["pos"] += 1
		x["amount"] += flt(r.po_amount)
		rate = rates.get(r.name, 1.0)
		for k in MONEY:
			if r.get(k) is not None:
				r[k] = flt(r[k]) * rate
		x["amount_inr"] += flt(r.po_amount)
		x["outstanding_inr"] += flt(r.outstanding_amount)
	return sorted(by.values(), key=lambda x: (x["currency"] != "INR", -x["amount_inr"]))


@frappe.whitelist()
def get_data(company=None, currency=ALL, from_date=None, to_date=None, buyer=None, department=None) -> dict:
	currency = currency or ALL
	f = {} if currency == ALL else {"currency": currency}
	if company:
		f["company"] = company
	if buyer:
		f["buyer_manager"] = buyer
	if department:
		f["department"] = department
	if from_date and to_date:
		f["po_date"] = ["between", [from_date, to_date]]
	elif from_date:
		f["po_date"] = [">=", from_date]
	elif to_date:
		f["po_date"] = ["<=", to_date]
	rows = frappe.get_list("BD Control Tower PO", filters=f, fields=FIELDS, order_by="po_date desc", limit_page_length=0)
	if currency == ALL:
		by_currency = to_inr(rows)  # every order, foreign ones in INR
	else:
		by_currency = [{"currency": currency, "pos": len(rows), "amount": sum(flt(r.po_amount) for r in rows), "amount_inr": None,
			"outstanding_inr": None}]
	today = getdate(nowdate())
	m0, m1 = get_first_day(today), get_last_day(today)
	n = lambda pred: sum(1 for r in rows if pred(r))
	s = lambda field, pred=lambda r: True: sum(flt(r.get(field)) for r in rows if pred(r))
	kpi = {
		"total_amount": s("po_amount"), "total_pos": len(rows),
		"open_value": s("po_amount", lambda r: r.po_status not in CLOSED),
		"pending_approvals": n(lambda r: r.approval_status == "Pending Approval"),
		"pending_deliveries": n(lambda r: r.delivery_status in ("Pending", "Partially Delivered")),
		"partially_delivered": n(lambda r: r.delivery_status == "Partially Delivered"),
		"overdue_deliveries": n(lambda r: (r.delivery_overdue_days or 0) > 0),
		"fully_delivered": n(lambda r: r.po_status == "Fully Delivered"), "closed": n(lambda r: r.po_status == "Closed"),
		"tat_pr_po": _avg([r.pr_to_po_tat for r in rows]), "tat_landing": _avg([r.po_to_landing_tat for r in rows]),
		"followups_due": n(lambda r: r.next_followup_date and getdate(r.next_followup_date) <= today and r.po_status not in CLOSED),
		"invoice_value": s("invoice_value"), "outstanding": s("outstanding_amount"), "advance_paid": s("advance_paid"),
		"overdue_payments": n(lambda r: (r.payment_overdue_days or 0) > 0),
		"due_this_month": s("outstanding_amount", lambda r: r.payment_due_date and m0 <= getdate(r.payment_due_date) <= m1),
	}
	# monthly PO value: the last 12 months that have orders
	months = {}
	for r in rows:
		if r.po_date:
			k = getdate(r.po_date).strftime("%Y-%m")
			months[k] = months.get(k, 0) + flt(r.po_amount)
	keys = sorted(months)[-12:]
	monthly = [{"label": getdate(k + "-01").strftime("%b %Y"), "value": months[k]} for k in keys]
	order = ["Draft", "Pending Approval", "Pending", "Released", "Advance Paid", "Partially Delivered", "Fully Delivered", "Closed",
		"Cancelled"]
	st = {}
	for r in rows:
		k = r.po_status or _("Not set")
		st[k] = st.get(k, 0) + 1
	status = [{"label": k, "value": st[k]} for k in order if k in st] + [{"label": k, "value": v} for k, v in st.items() if k not in order]
	ageing_keys = ["0-30 Days", "31-60 Days", "61-90 Days", "90+ Days"]
	not_due = [r for r in rows if flt(r.outstanding_amount) > 0 and not r.payment_ageing]
	ageing = [{"label": _("Not yet due"), "value": sum(flt(r.outstanding_amount) for r in not_due), "count": len(not_due)}] + [
		{"label": b, "value": sum(flt(r.outstanding_amount) for r in rows if r.payment_ageing == b),
			"count": sum(1 for r in rows if r.payment_ageing == b)} for b in ageing_keys]

	def brief(r):
		return {k: r.get(k) for k in ("name", "po_no", "vendor_name", "buyer_manager", "po_amount", "expected_delivery_date",
			"delivery_overdue_days", "next_followup_date", "po_status", "invoice_no", "outstanding_amount", "payment_due_date",
			"payment_overdue_days", "purchase_order")}

	overdue = sorted([r for r in rows if (r.delivery_overdue_days or 0) > 0], key=lambda r: -(r.delivery_overdue_days or 0))
	follow = sorted([r for r in rows if r.next_followup_date and getdate(r.next_followup_date) <= today and r.po_status not in CLOSED],
		key=lambda r: str(r.next_followup_date))
	advice = sorted([r for r in rows if flt(r.outstanding_amount) > 0], key=lambda r: (-(r.payment_overdue_days or 0), str(r.payment_due_date or "9999")))
	vendors = _vendors(rows, kpi["total_amount"])
	opts = filter_options()
	buyers, depts = opts["buyers"], opts["departments"]
	prs = frappe.get_list("BD Control Tower PR", fields=["line_status", "priority"], limit_page_length=0,
		filters={"company": company} if company else {})
	all_currencies = sorted({c for c in frappe.get_all("BD Control Tower PO", pluck="currency", distinct=True) if c})
	return {
		"currency": "INR" if currency == ALL else currency, "all_currencies": currency == ALL, "by_currency": by_currency,
		"currencies": all_currencies, "kpi": kpi, "monthly": monthly, "status": status, "buyers": _top(rows, "buyer_manager"),
		"categories": _top(rows, "purchase_category"), "ageing": ageing,
		"overdue": [brief(r) for r in overdue[:8]], "overdue_count": len(overdue),
		"followups": [brief(r) for r in follow[:8]], "followups_count": len(follow),
		"advice": [brief(r) for r in advice[:8]], "advice_count": len(advice),
		"pr": {"lines": len(prs), "pending": sum(1 for p in prs if p.line_status == "Pending"),
			"partial": sum(1 for p in prs if p.line_status == "Partially Received"),
			"received": sum(1 for p in prs if p.line_status == "Received"),
			"urgent_pending": sum(1 for p in prs if p.priority == "Urgent" and p.line_status != "Received")},
		"options": {"buyers": buyers, "departments": depts},
		"contracts": _contracts(),
		# deeper views
		"companies": [dict(x, label=_short(x["label"]) if x["label"] != _("Not set") else x["label"], full=x["label"]) for x in _top(rows, "company", 6)],
		"departments": _top(rows, "department", 8), "suppliers_top": _top(rows, "vendor_name", 8),
		"vendors": vendors[:12], "vendor_count": len({r.vendor_name or r.supplier for r in rows if r.vendor_name or r.supplier}),
		"top5_share": round(sum(x["value"] for x in vendors[:5]) * 100.0 / kpi["total_amount"], 1) if kpi["total_amount"] else None,
		"owed": [{"label": x["vendor"], "value": x["outstanding"], "supplier": x["supplier"]}
			for x in sorted(vendors, key=lambda x: -x["outstanding"]) if x["outstanding"] > 0][:8],
		"delivery": _delivery(rows), "cash": _cash_forecast(rows, today), "msme": _msme(rows, today), "mom": _mom(rows, today),
		"pipeline": _pipeline(company, from_date, to_date),
		"advances": _advances(rows), "billing": _billing(rows), "terms": _terms(rows),
		"buyers_perf": _buyers_perf(rows, today)[:12], "lead_times": _lead_times(rows)[:12],
		"overview": _overview(rows, today), "analytics": _analytics(rows, today),
		"suppliers_x": _suppliers_x(rows, today), "payments_x": _payments_x(rows, today),
		"advance_x": _advance_split(rows), "billing_by_company": _billing_by_company(rows), "actions": _actions(rows, company),
	}


@frappe.whitelist()
def filter_options() -> dict:
	"""Drop-down values for the Control Tower filters: buyers, departments and categories in the register."""
	rows = frappe.get_list("BD Control Tower PO", fields=["buyer_manager", "department", "purchase_category"], limit_page_length=0)
	pick = lambda k: sorted({r.get(k) for r in rows if r.get(k)}, key=str.lower)
	return {"buyers": pick("buyer_manager"), "departments": pick("department"), "categories": pick("purchase_category")}


def _contracts() -> dict:
	if not frappe.db.exists("DocType", "BD Vendor Contract") or not frappe.has_permission("BD Vendor Contract", "read"):
		return {}
	rows = frappe.get_list("BD Vendor Contract", fields=["status", "scope", "valid_till"], limit_page_length=0)
	# contracts = the dated ones (the Tracker sheet, scope Unit); the group / corporate list is a rate list without dates
	dated = [r for r in rows if r.scope == "Unit" or r.valid_till]
	group = [r for r in rows if r not in dated]
	c = lambda st: sum(1 for r in dated if r.status == st)
	return {"total": len(dated), "active": c("Active") + c("Expiring Soon"), "expiring": c("Expiring Soon"), "expired": c("Expired"),
		"group": len(group), "group_in_use": sum(1 for r in group if r.status == "Active")}


# ------------------------------------------------------------------------------------------- deeper views (1 Dec 2026)
def _short(company):
	try:
		from bigdaddy_hospitality.procurement.naming import short_form

		return short_form(company)
	except Exception:
		return company


def _delivery(rows) -> dict:
	"""On time = delivered on or before the expected date (POs that have both dates)."""
	done = [r for r in rows if r.actual_delivery_date and r.expected_delivery_date]
	late = [r for r in done if getdate(r.actual_delivery_date) > getdate(r.expected_delivery_date)]
	delay = [(getdate(r.actual_delivery_date) - getdate(r.expected_delivery_date)).days for r in late]
	return {"measured": len(done), "on_time": len(done) - len(late), "late": len(late),
		"on_time_pct": round((len(done) - len(late)) * 100.0 / len(done), 1) if done else None,
		"avg_delay": _avg(delay)}


def _vendors(rows, total) -> list:
	g = {}
	for r in rows:
		k = r.vendor_name or r.supplier or _("Not set")
		x = g.setdefault(k, {"vendor": k, "supplier": r.supplier, "pos": 0, "value": 0.0, "outstanding": 0.0, "overdue": 0,
			"open": 0, "landing": [], "done": 0, "on_time": 0})
		x["pos"] += 1
		x["value"] += flt(r.po_amount)
		x["outstanding"] += flt(r.outstanding_amount)
		x["overdue"] += 1 if (r.delivery_overdue_days or 0) > 0 else 0
		x["open"] += 1 if r.po_status not in CLOSED + ("Fully Delivered",) else 0
		if r.po_to_landing_tat:
			x["landing"].append(r.po_to_landing_tat)
		if r.actual_delivery_date and r.expected_delivery_date:
			x["done"] += 1
			x["on_time"] += 1 if getdate(r.actual_delivery_date) <= getdate(r.expected_delivery_date) else 0
	out = sorted(g.values(), key=lambda x: -x["value"])
	for x in out:
		x["share"] = round(x["value"] * 100.0 / total, 1) if total else 0
		x["avg_landing"] = _avg(x.pop("landing"))
		x["on_time_pct"] = round(x["on_time"] * 100.0 / x["done"], 0) if x["done"] else None
	return out


def _cash_forecast(rows, today) -> list:
	"""Outstanding by when it falls due: what the treasury has to plan for."""
	b = [[_("Overdue"), 0.0, 0, "crit"], [_("Next 7 days"), 0.0, 0, "warn"], [_("8-30 days"), 0.0, 0, "warn"],
		[_("31-60 days"), 0.0, 0, ""], [_("61-90 days"), 0.0, 0, ""], [_("Later"), 0.0, 0, "calm"], [_("No due date"), 0.0, 0, "calm"]]
	for r in rows:
		amt = flt(r.outstanding_amount)
		if amt <= 0:
			continue
		if not r.payment_due_date:
			i = 6
		else:
			d = (getdate(r.payment_due_date) - today).days
			i = 0 if d < 0 else 1 if d <= 7 else 2 if d <= 30 else 3 if d <= 60 else 4 if d <= 90 else 5
		b[i][1] += amt
		b[i][2] += 1
	return [{"label": l, "value": v, "count": c, "tone": t} for l, v, c, t in b]


def _msme(rows, today) -> dict:
	"""Dues to MSME-registered suppliers (Supplier.bd_msme_no), and those past the 45-day limit."""
	if not frappe.get_meta("Supplier").has_field("bd_msme_no"):
		return {}
	msme = set(frappe.get_all("Supplier", filters={"bd_msme_no": ["is", "set"]}, pluck="name"))
	mine = [r for r in rows if r.supplier in msme]
	due = [r for r in mine if flt(r.outstanding_amount) > 0]
	def age(r):
		start = r.invoice_date or r.payment_pending_since or r.po_date
		return (today - getdate(start)).days if start else 0
	late = sorted([r for r in due if age(r) > MSME_DAYS], key=lambda r: -age(r))
	return {"suppliers": len(msme), "with_orders": len({r.supplier for r in mine}), "outstanding": sum(flt(r.outstanding_amount) for r in due),
		"bills": len(due), "late": len(late), "late_amount": sum(flt(r.outstanding_amount) for r in late), "limit": MSME_DAYS,
		"rows": [{"name": r.name, "po_no": r.po_no, "vendor_name": r.vendor_name, "outstanding_amount": r.outstanding_amount,
			"purchase_order": r.purchase_order, "days": age(r)} for r in late[:6]]}


def _mom(rows, today) -> dict:
	m0 = get_first_day(today)
	p0 = get_first_day(frappe.utils.add_months(m0, -1))
	# month to date against the same days of last month (a fair comparison early in the month)
	p_cut = min(frappe.utils.add_months(today, -1), get_last_day(p0))
	this = [r for r in rows if r.po_date and m0 <= getdate(r.po_date) <= today]
	last_mtd = [r for r in rows if r.po_date and p0 <= getdate(r.po_date) <= p_cut]
	last = [r for r in rows if r.po_date and p0 <= getdate(r.po_date) < m0]
	tv, lv = sum(flt(r.po_amount) for r in this), sum(flt(r.po_amount) for r in last_mtd)
	return {"this_value": tv, "this_pos": len(this), "last_mtd_value": lv, "last_mtd_pos": len(last_mtd),
		"last_value": sum(flt(r.po_amount) for r in last), "last_pos": len(last), "last_label": p0.strftime("%b %Y"),
		"day": today.day, "change_pct": round((tv - lv) * 100.0 / lv, 1) if lv else None}


PIPELINE = (  # doctype, label, date field, extra filters
	("Material Request", "Requisitions", "transaction_date", {"material_request_type": "Purchase"}),
	("Request for Quotation", "RFQs", "transaction_date", {}),
	("Supplier Quotation", "Quotations", "transaction_date", {}),
	("Purchase Order", "Purchase orders", "transaction_date", {}),
	("Purchase Receipt", "Goods received", "posting_date", {}),
	("Purchase Invoice", "Bills", "posting_date", {}),
	("Payment Entry", "Payments", "posting_date", {"party_type": "Supplier", "payment_type": "Pay"}),
)


def _pipeline(company, from_date, to_date) -> list:
	"""Requisition to payment: how many documents sit at each step (the ERP's own documents, with the user's access)."""
	out = []
	for dt, label, datef, extra in PIPELINE:
		if not frappe.db.exists("DocType", dt) or not frappe.has_permission(dt, "read"):
			continue
		f = dict(extra, docstatus=["<", 2], **own_dict(dt))  # a purchase team member: their own documents
		if company:
			f["company"] = company
		if from_date and to_date:
			f[datef] = ["between", [from_date, to_date]]
		docs = frappe.get_list(dt, filters=f, fields=["docstatus"], limit_page_length=0)
		out.append({"doctype": dt, "label": _(label), "count": len(docs), "drafts": sum(1 for x in docs if x.docstatus == 0),
			"filters": {k: v for k, v in f.items() if k != "docstatus"}})
	return out


def _pos_avg(vals):
	return _avg([v for v in vals if v is not None and v > 0])  # a 0 or negative lead time is a data-entry gap, not a result


def _advances(rows) -> dict:
	"""Money paid before goods / bills: how much, where it is, and how much is still exposed."""
	adv = [r for r in rows if flt(r.advance_paid) > 0]
	undelivered = [r for r in adv if r.delivery_status != "Delivered" and r.po_status not in CLOSED + ("Fully Delivered",)]
	unbilled = [r for r in adv if not flt(r.invoice_value)]
	total_po = sum(flt(r.po_amount) for r in rows)
	adv_terms = [r for r in rows if "advance" in (r.payment_terms or "").lower()]

	def brief(r):
		return {"name": r.name, "po_no": r.po_no, "vendor_name": r.vendor_name, "advance_paid": r.advance_paid, "po_amount": r.po_amount,
			"delivery_status": r.delivery_status, "delivery_overdue_days": r.delivery_overdue_days, "purchase_order": r.purchase_order,
			"expected_delivery_date": r.expected_delivery_date}

	risk = sorted(undelivered, key=lambda r: (-(r.delivery_overdue_days or 0), -flt(r.advance_paid)))
	g = {}
	for r in adv:
		k = r.vendor_name or _("Not set")
		x = g.setdefault(k, {"label": k, "value": 0.0, "count": 0})
		x["value"] += flt(r.advance_paid)
		x["count"] += 1
	return {"total": sum(flt(r.advance_paid) for r in adv), "pos": len(adv),
		"pct_of_po": round(sum(flt(r.advance_paid) for r in adv) * 100.0 / total_po, 1) if total_po else None,
		"exposed": sum(flt(r.advance_paid) for r in undelivered), "exposed_pos": len(undelivered),
		"exposed_overdue": sum(flt(r.advance_paid) for r in undelivered if (r.delivery_overdue_days or 0) > 0),
		"exposed_overdue_pos": sum(1 for r in undelivered if (r.delivery_overdue_days or 0) > 0),
		"unbilled": sum(flt(r.advance_paid) for r in unbilled), "unbilled_pos": len(unbilled),
		"terms_pos": len(adv_terms), "terms_value": sum(flt(r.po_amount) for r in adv_terms),
		"by_supplier": sorted(g.values(), key=lambda x: -x["value"])[:8], "risk": [brief(r) for r in risk[:8]],
		# paid more in advance than the order is worth: a typing error in the register, or money to recover
		"over_po": [brief(r) for r in sorted([r for r in adv if flt(r.po_amount) and flt(r.advance_paid) > flt(r.po_amount) + 1],
			key=lambda r: -(flt(r.advance_paid) - flt(r.po_amount)))]}


def _billing(rows) -> dict:
	delivered = [r for r in rows if r.delivery_status == "Delivered" or r.po_status in ("Fully Delivered", "Closed")]
	not_billed = [r for r in delivered if not flt(r.invoice_value)]
	billed = [r for r in delivered if flt(r.invoice_value)]
	dv = sum(flt(r.po_amount) for r in delivered)
	return {"delivered_pos": len(delivered), "delivered_value": dv, "not_billed_pos": len(not_billed),
		"not_billed_value": sum(flt(r.po_amount) for r in not_billed), "billed_pos": len(billed),
		"billed_pct": round(sum(flt(r.po_amount) for r in billed) * 100.0 / dv, 1) if dv else None,
		"rows": [{"name": r.name, "po_no": r.po_no, "vendor_name": r.vendor_name, "po_amount": r.po_amount, "purchase_order": r.purchase_order}
			for r in sorted(not_billed, key=lambda r: -flt(r.po_amount))[:8]]}


def _terms(rows) -> list:
	g = {}
	for r in rows:
		k = (r.payment_terms or "").strip() or _("Not set")
		x = g.setdefault(k, {"label": k, "value": 0.0, "count": 0})
		x["value"] += flt(r.po_amount)
		x["count"] += 1
	out = sorted(g.values(), key=lambda x: -x["value"])
	if len(out) > 8:
		rest = out[7:]
		out = out[:7] + [{"label": _("Others ({0})").format(len(rest)), "value": sum(x["value"] for x in rest), "count": sum(x["count"] for x in rest)}]
	return out


def _buyers_perf(rows, today) -> list:
	g = {}
	for r in rows:
		k = r.buyer_manager or _("Not set")
		x = g.setdefault(k, {"buyer": k, "pos": 0, "value": 0.0, "open": 0, "overdue": 0, "followups": 0, "tat": [], "landing": []})
		x["pos"] += 1
		x["value"] += flt(r.po_amount)
		x["open"] += 1 if r.po_status not in CLOSED + ("Fully Delivered",) else 0
		x["overdue"] += 1 if (r.delivery_overdue_days or 0) > 0 else 0
		x["followups"] += 1 if r.next_followup_date and getdate(r.next_followup_date) <= today and r.po_status not in CLOSED else 0
		x["tat"].append(r.pr_to_po_tat)
		x["landing"].append(r.po_to_landing_tat)
	out = sorted(g.values(), key=lambda x: -x["value"])
	for x in out:
		x["tat"], x["landing"] = _pos_avg(x["tat"]), _pos_avg(x["landing"])
	return out


def _lead_times(rows) -> list:
	g = {}
	for r in rows:
		k = r.purchase_category or _("Not set")
		x = g.setdefault(k, {"category": k, "pos": 0, "value": 0.0, "tat": [], "landing": []})
		x["pos"] += 1
		x["value"] += flt(r.po_amount)
		x["tat"].append(r.pr_to_po_tat)
		x["landing"].append(r.po_to_landing_tat)
	out = sorted(g.values(), key=lambda x: -x["pos"])
	for x in out:
		x["tat"], x["landing"] = _pos_avg(x["tat"]), _pos_avg(x["landing"])
		x["total"] = round((x["tat"] or 0) + (x["landing"] or 0), 1) if (x["tat"] or x["landing"]) else None
	return out


def _overview(rows, today) -> dict:
	"""Overview tab: delivery mix and where the billed money stands (paid / not yet due / overdue)."""
	order = ["Delivered", "Partially Delivered", "Pending"]
	mix = {}
	for r in rows:
		k = r.delivery_status if r.delivery_status in order else _("Not set")
		mix[k] = mix.get(k, 0) + 1
	# the billed money only, split three ways (each bill's outstanding capped at its own value, so the parts add up)
	billed = [r for r in rows if flt(r.invoice_value) > 0]
	inv = paid = not_due = overdue = 0.0
	for r in billed:
		v = flt(r.invoice_value)
		o = min(max(flt(r.outstanding_amount), 0.0), v)
		inv += v
		paid += v - o
		if r.payment_due_date and getdate(r.payment_due_date) < today:
			overdue += o
		else:
			not_due += o
	return {"delivery_mix": [{"label": _(k) if k in order else k, "key": k, "value": mix[k]} for k in order + [_("Not set")] if mix.get(k)],
		"bills": {"invoiced": inv, "paid": paid, "not_due": not_due, "overdue": overdue,
			"paid_pct": round(paid * 100.0 / inv, 1) if inv else None}}


# ------------------------------------------------------------------------------------------- analytics tab (1 Dec 2026)
SIZE_BANDS = ((5000, "Under ₹5k"), (25000, "₹5k-25k"), (100000, "₹25k-1L"), (500000, "₹1L-5L"), (2500000, "₹5L-25L"), (None, "₹25L+"))
TAT_BANDS = ((3, "1-3 days"), (7, "4-7 days"), (15, "8-15 days"), (30, "16-30 days"), (60, "31-60 days"), (None, "60+ days"))


def _analytics(rows, today) -> dict:
	amts = sorted((flt(r.po_amount) for r in rows if flt(r.po_amount) > 0), reverse=True)
	total = sum(amts)
	n = len(amts)
	median = (amts[n // 2] if n % 2 else (amts[n // 2 - 1] + amts[n // 2]) / 2) if n else 0
	top_n = max(1, -(-n * 20 // 100)) if n else 0
	big = max(rows, key=lambda r: flt(r.po_amount)) if rows else None
	lead = [flt(r.pr_to_po_tat) + flt(r.po_to_landing_tat) for r in rows if (r.pr_to_po_tat or 0) > 0 and (r.po_to_landing_tat or 0) > 0]
	stats = {"avg": total / n if n else 0, "median": median, "count": n,
		"max": flt(big.po_amount) if big else 0, "max_po": big.po_no if big else None, "max_vendor": big.vendor_name if big else None,
		"max_ref": (big.purchase_order or big.name) if big else None, "max_is_po": bool(big and big.purchase_order),
		"top20_share": round(sum(amts[:top_n]) * 100.0 / total, 1) if total else None, "top20_n": top_n,
		"lead_avg": _avg(lead)}
	# last 12 weeks (Monday starts), PO value and count
	from frappe.utils import add_days

	w0 = add_days(today, -today.weekday())
	starts = [add_days(w0, -7 * i) for i in range(11, -1, -1)]
	weekly = [{"start": str(d), "label": d.strftime("%d %b"), "value": 0.0, "count": 0} for d in starts]
	for r in rows:
		if not r.po_date:
			continue
		d = getdate(r.po_date)
		i = (d - starts[0]).days // 7
		if 0 <= i < 12:
			weekly[i]["value"] += flt(r.po_amount)
			weekly[i]["count"] += 1
	# order size bands
	sizes = [{"label": _(l), "count": 0, "value": 0.0} for _t, l in SIZE_BANDS]
	for r in rows:
		v = flt(r.po_amount)
		if v <= 0:
			continue
		i = next(i for i, (top, _l) in enumerate(SIZE_BANDS) if top is None or v < top)
		sizes[i]["count"] += 1
		sizes[i]["value"] += v
	for x in sizes:
		x["share"] = round(x["value"] * 100.0 / total, 1) if total else 0
	# PR -> PO lead-time bands
	tats = [{"label": _(l), "count": 0} for _t, l in TAT_BANDS]
	for r in rows:
		v = r.pr_to_po_tat
		if v is None or v <= 0:
			continue
		i = next(i for i, (top, _l) in enumerate(TAT_BANDS) if top is None or v <= top)
		tats[i]["count"] += 1
	# supplier ABC: A = first 80% of spend, B = next 15%, C = the rest
	vend = {}
	for r in rows:
		k = r.vendor_name or r.supplier or _("Not set")
		vend[k] = vend.get(k, 0.0) + flt(r.po_amount)
	ranked = sorted(vend.items(), key=lambda x: -x[1])
	abc = {c: {"cls": c, "suppliers": 0, "value": 0.0, "names": []} for c in "ABC"}
	run = 0.0
	for name, v in ranked:
		share_before = run * 100.0 / total if total else 100
		c = "A" if share_before < 80 else "B" if share_before < 95 else "C"
		abc[c]["suppliers"] += 1
		abc[c]["value"] += v
		if len(abc[c]["names"]) < 5:
			abc[c]["names"].append(name)
		run += v
	for x in abc.values():
		x["share"] = round(x["value"] * 100.0 / total, 1) if total else 0
	# category x company heat map (PO value)
	cats = [x["label"] for x in _top(rows, "purchase_category", 9) if not x["label"].startswith(_("Others"))][:8]
	comps = [x["label"] for x in _top(rows, "company", 6)]
	cell = {}
	for r in rows:
		ck = r.purchase_category or _("Not set")
		if ck in cats:
			key = (ck, r.company or _("Not set"))
			cell[key] = cell.get(key, 0.0) + flt(r.po_amount)
	heat = {"rows": cats, "cols": [_short(c) for c in comps], "cols_full": comps,
		"values": [[cell.get((c, co), 0.0) for co in comps] for c in cats], "max": max(cell.values()) if cell else 0}
	return {"stats": stats, "weekly": weekly, "sizes": sizes, "tats": tats, "abc": [abc[c] for c in "ABC"], "heat": heat}


def _suppliers_x(rows, today) -> dict:
	"""Suppliers tab: repeat vs one-off suppliers, spend under contract, and how every order is doing on delivery."""
	by = {}
	for r in rows:
		k = r.supplier or r.vendor_name
		if not k:
			continue
		x = by.setdefault(k, {"pos": 0, "value": 0.0})
		x["pos"] += 1
		x["value"] += flt(r.po_amount)
	total = sum(x["value"] for x in by.values())
	one = [k for k, x in by.items() if x["pos"] == 1]
	rep = [k for k, x in by.items() if x["pos"] > 1]
	contract = set()
	if frappe.get_meta("Supplier").has_field("bd_under_contract"):
		contract = set(frappe.get_all("Supplier", filters={"bd_under_contract": 1, "name": ["in", list(by) or [""]]}, pluck="name"))
	cv = sum(by[k]["value"] for k in contract if k in by)
	mix = {"on_time": 0, "late": 0, "overdue": 0, "on_track": 0, "no_date": 0}
	for r in rows:
		if r.actual_delivery_date and r.expected_delivery_date:
			mix["on_time" if getdate(r.actual_delivery_date) <= getdate(r.expected_delivery_date) else "late"] += 1
		elif r.delivery_status == "Delivered" or r.po_status in ("Fully Delivered", "Closed"):
			mix["on_time"] += 0  # delivered without dates: not measurable
			mix["no_date"] += 1
		elif (r.delivery_overdue_days or 0) > 0:
			mix["overdue"] += 1
		elif r.expected_delivery_date:
			mix["on_track"] += 1
		else:
			mix["no_date"] += 1
	return {"one_off": len(one), "repeat": len(rep), "repeat_value_share": round(sum(by[k]["value"] for k in rep) * 100.0 / total, 1) if total else None,
		"contract_suppliers": len(contract), "contract_share": round(cv * 100.0 / total, 1) if total else None, "contract_value": cv,
		"delivery_mix": mix}


def _payments_x(rows, today) -> dict:
	"""Payments tab: what falls due week by week, who is overdue, outstanding per company, age of unpaid bills."""
	from frappe.utils import add_days

	w0 = add_days(today, -today.weekday())
	weeks = [{"label": _("Overdue"), "value": 0.0, "count": 0, "tone": "crit"}] + [
		{"label": add_days(w0, 7 * i).strftime("%d %b"), "value": 0.0, "count": 0, "tone": "warn" if i == 0 else ""} for i in range(8)]
	od, comp, ages = {}, {}, []
	for r in rows:
		o = flt(r.outstanding_amount)
		if o <= 0:
			continue
		comp[r.company or _("Not set")] = comp.get(r.company or _("Not set"), 0.0) + o
		start = r.invoice_date or r.payment_pending_since
		if start:
			ages.append(((today - getdate(start)).days, r))
		if not r.payment_due_date:
			continue
		due = getdate(r.payment_due_date)
		if due < today:
			weeks[0]["value"] += o
			weeks[0]["count"] += 1
			k = r.vendor_name or _("Not set")
			od[k] = od.get(k, 0.0) + o
		else:
			i = (due - w0).days // 7
			if 0 <= i < 8:
				weeks[i + 1]["value"] += o
				weeks[i + 1]["count"] += 1
	oldest = max(ages, key=lambda x: x[0]) if ages else None
	return {"weeks": weeks, "overdue_by_supplier": [{"label": k, "value": v} for k, v in sorted(od.items(), key=lambda x: -x[1])[:8]],
		"by_company": [{"label": _short(k), "full": k, "value": v} for k, v in sorted(comp.items(), key=lambda x: -x[1])],
		"avg_age": _avg([a for a, _r in ages]), "oldest_days": oldest[0] if oldest else None,
		"oldest_vendor": oldest[1].vendor_name if oldest else None, "oldest_po": oldest[1].po_no if oldest else None}


def _advance_split(rows) -> dict:
	"""Every rupee of advance, by where it stands: adjusted against a bill, goods in but bill pending, goods not yet in."""
	split = {"adjusted": 0.0, "awaiting_bill": 0.0, "awaiting_goods": 0.0}
	comp = {}
	for r in rows:
		a = flt(r.advance_paid)
		if a <= 0:
			continue
		delivered = r.delivery_status == "Delivered" or r.po_status in ("Fully Delivered", "Closed")
		k = "adjusted" if flt(r.invoice_value) else "awaiting_bill" if delivered else "awaiting_goods"
		split[k] += a
		comp[r.company or _("Not set")] = comp.get(r.company or _("Not set"), 0.0) + a
	return {"split": split, "by_company": [{"label": _short(k), "value": v} for k, v in sorted(comp.items(), key=lambda x: -x[1])]}


def _billing_by_company(rows) -> list:
	g = {}
	for r in rows:
		if not (r.delivery_status == "Delivered" or r.po_status in ("Fully Delivered", "Closed")):
			continue
		x = g.setdefault(r.company or _("Not set"), {"label": _short(r.company), "delivered": 0.0, "billed": 0.0, "pos": 0, "unbilled_pos": 0})
		x["delivered"] += flt(r.po_amount)
		x["pos"] += 1
		if flt(r.invoice_value):
			x["billed"] += flt(r.po_amount)
		else:
			x["unbilled_pos"] += 1
	out = sorted(g.values(), key=lambda x: -x["delivered"])
	for x in out:
		x["pct"] = round(x["billed"] * 100.0 / x["delivered"], 1) if x["delivered"] else 0
	return out


def _actions(rows, company) -> dict:
	"""Action items: orders waiting for approval, and urgent requisition lines not yet received."""
	appr = sorted([r for r in rows if r.approval_status == "Pending Approval"], key=lambda r: str(r.po_date or ""))
	f = {"priority": "Urgent", "line_status": ["!=", "Received"]}
	if company:
		f["company"] = company
	urgent = frappe.get_list("BD Control Tower PR", filters=f, fields=["name", "pr_no", "pr_date", "item_name", "pending_qty", "uom", "department",
		"material_request"], order_by="pr_date asc", limit_page_length=8)
	from frappe.utils import date_diff, nowdate
	return {"approvals": [{"name": r.name, "po_no": r.po_no, "vendor_name": r.vendor_name, "po_amount": r.po_amount, "purchase_order": r.purchase_order,
			"buyer_manager": r.buyer_manager, "days": date_diff(nowdate(), r.po_date) if r.po_date else None} for r in appr[:8]],
		"approvals_count": len(appr), "approvals_value": sum(flt(r.po_amount) for r in appr),
		"urgent": [dict(u, days=date_diff(nowdate(), u.pr_date) if u.pr_date else None) for u in urgent]}
