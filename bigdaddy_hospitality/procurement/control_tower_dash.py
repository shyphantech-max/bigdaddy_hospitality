"""Purchase Control Tower page (/desk/purchase-control-tower): everything the page shows, in one call, with the
signed-in user's own record access. Same definitions as the workbook and the BD Purchase Control Tower report."""

import frappe
from frappe import _
from frappe.utils import flt, get_first_day, get_last_day, getdate, nowdate

CLOSED = ("Closed", "Cancelled")
FIELDS = ["name", "po_no", "po_date", "company", "vendor_name", "buyer_manager", "department", "purchase_category", "currency",
	"po_amount", "approval_status", "delivery_status", "po_status", "expected_delivery_date", "delivery_overdue_days",
	"invoice_no", "invoice_value", "outstanding_amount", "advance_paid", "payment_due_date", "payment_overdue_days",
	"payment_ageing", "payment_terms", "pr_to_po_tat", "po_to_landing_tat", "next_followup_date", "purchase_order"]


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
	rows = frappe.get_list("BD Vendor Contract", fields=["status"], limit_page_length=0)
	c = lambda st: sum(1 for r in rows if r.status == st)
	return {"active": c("Active") + c("Expiring Soon"), "expiring": c("Expiring Soon"), "expired": c("Expired"), "total": len(rows)}
