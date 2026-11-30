"""Purchase Control Tower dashboard: the PO and Payment dashboards of the Purchase Control Tower workbook, live
from BD Control Tower PO (client, 30 Nov 2026). Same definitions as the workbook's formulas."""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

VIEWS = ("PO Register", "Currency-wise", "Status Summary", "Buyer-wise", "Department-wise", "Category-wise", "Payment Advice", "Payment Ageing",
	"Follow-ups Due", "Overdue Deliveries")
CLOSED = ("Closed", "Cancelled")


def execute(filters=None):
	f = frappe._dict(filters or {})
	view = f.get("view") or "PO Register"
	cur = f.get("currency") or ""
	cond = {"currency": cur} if cur else {}  # no currency: every order, foreign ones in INR
	for k in ("company", "buyer_manager", "department", "purchase_category"):
		if f.get(k):
			cond[k] = f.get(k)
	if f.get("from_date"):
		cond["po_date"] = [">=", f.from_date]
	if f.get("to_date"):
		cond.setdefault("po_date", None)
		cond["po_date"] = ["between", [f.from_date, f.to_date]] if f.get("from_date") else ["<=", f.to_date]
	rows = frappe.get_list("BD Control Tower PO", filters=cond, fields=["*"], order_by="po_date desc, po_no desc", limit_page_length=0)
	from bigdaddy_hospitality.procurement.control_tower_dash import to_inr

	by_currency = None
	if not cur:
		for r in rows:
			r.original_currency, r.original_amount = r.currency, r.po_amount
		by_currency = to_inr(rows)
		for r in rows:
			r.currency = "INR"
		cur = "INR"
	today = getdate(nowdate())
	if view == "Currency-wise":
		from bigdaddy_hospitality.procurement.control_tower_dash import to_inr as _ti

		if by_currency is None:
			by_currency = [{"currency": cur, "pos": len(rows), "amount": sum(flt(r.po_amount) for r in rows), "amount_inr": None,
				"outstanding_inr": None}]
		cols = [_c("Currency", "currency_code", width=110), _c("POs", "pos", "Int", 80),
			_c("PO Amount (own currency)", "amount", "Float", 170, precision=2), _c("PO Amount in INR", "amount_inr", "Currency", 160, options="inr"),
			_c("Outstanding in INR", "outstanding_inr", "Currency", 160, options="inr"), _c("INR", "inr", hidden=1)]
		data = [dict(x, currency_code=x["currency"], inr="INR") for x in by_currency]
		chart = {"data": {"labels": [x["currency"] for x in by_currency], "datasets": [{"name": _("PO amount in INR"),
			"values": [flt(x.get("amount_inr") or x["amount"]) for x in by_currency]}]}, "type": "bar", "colors": ["#452f78"]}
		return cols, data, None, chart, _summary(rows, cur, today)
	summary = _summary(rows, cur, today)
	cols, data, chart = _view(view, rows, cur, today)
	if by_currency is not None and cols is REGISTER:
		# all currencies shown in INR: keep each order's own currency and amount beside it
		cols = [dict(c) for c in cols]
		at = next(i for i, c in enumerate(cols) if c["fieldname"] == "po_amount")
		cols[at]["label"] = _("PO Amount (INR)")
		cols[at + 1:at + 1] = [_c("Order Currency", "original_currency", width=80),
			_c("Amount (order currency)", "original_amount", "Float", 130, precision=2)]
	return cols, data, None, chart, summary


def _avg(vals):
	vals = [v for v in vals if v is not None]
	return round(sum(vals) / len(vals), 1) if vals else 0


KEY_CARDS = ("Total PO Amount", "Total POs", "Pending Approvals", "Pending Deliveries", "Overdue Deliveries", "Total Outstanding",
	"Advance Paid", "Overdue Payments")


def _summary(rows, cur, today):
	return [c for c in _all_cards(rows, cur, today) if c["label"].split(" (")[0] in [_(k) for k in KEY_CARDS]]


def _all_cards(rows, cur, today):
	n = lambda pred: sum(1 for r in rows if pred(r))
	s = lambda field, pred=lambda r: True: sum(flt(r.get(field)) for r in rows if pred(r))
	return [
		{"label": _("Total PO Amount ({0})").format(cur), "value": s("po_amount"), "datatype": "Currency", "currency": cur, "indicator": "Blue"},
		{"label": _("Total POs"), "value": len(rows), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Pending Approvals"), "value": n(lambda r: r.approval_status == "Pending Approval"), "datatype": "Int", "indicator": "Orange"},
		{"label": _("Pending Deliveries"), "value": n(lambda r: r.delivery_status in ("Pending", "Partially Delivered")), "datatype": "Int",
			"indicator": "Orange"},
		{"label": _("Partially Delivered"), "value": n(lambda r: r.delivery_status == "Partially Delivered"), "datatype": "Int", "indicator": "Yellow"},
		{"label": _("Overdue Deliveries"), "value": n(lambda r: (r.delivery_overdue_days or 0) > 0), "datatype": "Int", "indicator": "Red"},
		{"label": _("Fully Delivered"), "value": n(lambda r: r.po_status == "Fully Delivered"), "datatype": "Int", "indicator": "Green"},
		{"label": _("Closed POs"), "value": n(lambda r: r.po_status == "Closed"), "datatype": "Int", "indicator": "Green"},
		{"label": _("Avg PR → PO TAT (days)"), "value": _avg([r.pr_to_po_tat for r in rows]), "datatype": "Float", "indicator": "Blue"},
		{"label": _("Avg PO → Landing TAT (days)"), "value": _avg([r.po_to_landing_tat for r in rows]), "datatype": "Float", "indicator": "Blue"},
		{"label": _("Follow-ups Due"), "value": n(lambda r: r.next_followup_date and getdate(r.next_followup_date) <= today
			and r.po_status not in CLOSED), "datatype": "Int", "indicator": "Orange"},
		{"label": _("Open PO Value ({0})").format(cur), "value": s("po_amount", lambda r: r.po_status not in CLOSED), "datatype": "Currency",
			"currency": cur, "indicator": "Blue"},
		{"label": _("Total Invoice Value ({0})").format(cur), "value": s("invoice_value"), "datatype": "Currency", "currency": cur, "indicator": "Blue"},
		{"label": _("Total Outstanding ({0})").format(cur), "value": s("outstanding_amount"), "datatype": "Currency", "currency": cur, "indicator": "Red"},
		{"label": _("Advance Paid ({0})").format(cur), "value": s("advance_paid"), "datatype": "Currency", "currency": cur, "indicator": "Green"},
		{"label": _("Overdue Payments"), "value": n(lambda r: (r.payment_overdue_days or 0) > 0), "datatype": "Int", "indicator": "Red"},
	]


def _c(label, fieldname, fieldtype="Data", width=120, **kw):
	return dict(label=_(label), fieldname=fieldname, fieldtype=fieldtype, width=width, **kw)


REGISTER = [
	_c("PO No.", "po_no", width=170), _c("ERP Purchase Order", "purchase_order", "Link", 160, options="Purchase Order"),
	_c("PO Date", "po_date", "Date", 95), _c("Vendor", "vendor_name", width=200), _c("Buyer", "buyer_manager", width=100),
	_c("Department", "department", width=140), _c("Category", "purchase_category", width=130),
	_c("PO Amount", "po_amount", "Currency", 120, options="currency"), _c("Approval", "approval_status", width=120),
	_c("Delivery", "delivery_status", width=120), _c("PO Status", "po_status", width=120),
	_c("Expected Delivery", "expected_delivery_date", "Date", 110), _c("Delivery Overdue", "delivery_overdue_days", "Int", 90),
	_c("Invoice Value", "invoice_value", "Currency", 110, options="currency"),
	_c("Outstanding", "outstanding_amount", "Currency", 110, options="currency"),
	_c("PR → PO TAT", "pr_to_po_tat", "Int", 90), _c("Next Follow-up", "next_followup_date", "Date", 105),
	_c("Company", "company", "Link", 150, options="Company"), _c("Control Tower", "name", "Link", 110, options="BD Control Tower PO"),
	_c("Currency", "currency", "Data", 60, hidden=1),
]


def _group(rows, key, label, cur):
	g = {}
	for r in rows:
		k = r.get(key) or _("(not set)")
		x = g.setdefault(k, {"group": k, "pos": 0, "amount": 0, "open": 0, "overdue": 0, "outstanding": 0, "currency": cur})
		x["pos"] += 1
		x["amount"] += flt(r.po_amount)
		x["open"] += r.po_status not in CLOSED
		x["overdue"] += (r.delivery_overdue_days or 0) > 0
		x["outstanding"] += flt(r.outstanding_amount)
	data = sorted(g.values(), key=lambda x: -x["amount"])
	cols = [_c(label, "group", width=220), _c("POs", "pos", "Int", 80), _c("PO Amount", "amount", "Currency", 140, options="currency"),
		_c("Open POs", "open", "Int", 90), _c("Delivery Overdue", "overdue", "Int", 110),
		_c("Outstanding", "outstanding", "Currency", 130, options="currency"), _c("Currency", "currency", hidden=1)]
	chart = {"data": {"labels": [d["group"] for d in data[:12]], "datasets": [{"name": _("PO Amount"), "values": [d["amount"] for d in data[:12]]}]},
		"type": "bar", "colors": ["#452f78"], "fieldtype": "Currency"}
	return cols, data, chart


def _view(view, rows, cur, today):
	if view == "Buyer-wise":
		return _group(rows, "buyer_manager", "Buyer Manager", cur)
	if view == "Department-wise":
		return _group(rows, "department", "Department", cur)
	if view == "Category-wise":
		return _group(rows, "purchase_category", "Purchase Category", cur)
	if view == "Status Summary":
		cols, data, chart = _group(rows, "po_status", "PO Status", cur)
		chart["type"] = "donut"
		chart["data"]["datasets"][0]["values"] = [d["pos"] for d in data[:12]]
		chart["data"]["datasets"][0]["name"] = _("POs")
		chart.pop("fieldtype", None)
		return cols, data, chart
	if view == "Payment Advice":
		data = [r for r in rows if flt(r.outstanding_amount) > 0]
		data.sort(key=lambda r: (str(r.payment_due_date or "9999"), r.vendor_name or ""))
		cols = [_c("Control Tower", "name", "Link", 110, options="BD Control Tower PO"), _c("Vendor", "vendor_name", width=220),
			_c("PO No.", "po_no", width=160), _c("Invoice No.", "invoice_no", width=130), _c("Invoice Date", "invoice_date", "Date", 100),
			_c("Due Date", "payment_due_date", "Date", 100), _c("Outstanding", "outstanding_amount", "Currency", 130, options="currency"),
			_c("Overdue Days", "payment_overdue_days", "Int", 90), _c("Payment Terms", "payment_terms", width=150),
			_c("Buyer", "buyer_manager", width=110), _c("Remarks", "payment_remarks", width=180), _c("Currency", "currency", hidden=1)]
		return cols, data, None
	if view == "Payment Ageing":
		buckets = ["0-30 Days", "31-60 Days", "61-90 Days", "90+ Days"]
		data = [{"bucket": b, "invoices": sum(1 for r in rows if r.payment_ageing == b),
			"outstanding": sum(flt(r.outstanding_amount) for r in rows if r.payment_ageing == b), "currency": cur} for b in buckets]
		not_due = [r for r in rows if flt(r.outstanding_amount) > 0 and not r.payment_ageing]
		data.insert(0, {"bucket": _("Not yet due"), "invoices": len(not_due), "outstanding": sum(flt(r.outstanding_amount) for r in not_due),
			"currency": cur})
		cols = [_c("Ageing", "bucket", width=160), _c("Invoices", "invoices", "Int", 90),
			_c("Outstanding", "outstanding", "Currency", 150, options="currency"), _c("Currency", "currency", hidden=1)]
		chart = {"data": {"labels": [d["bucket"] for d in data], "datasets": [{"name": _("Outstanding"), "values": [d["outstanding"] for d in data]}]},
			"type": "bar", "colors": ["#c0392b"], "fieldtype": "Currency"}
		return cols, data, chart
	if view == "Follow-ups Due":
		data = [r for r in rows if r.next_followup_date and getdate(r.next_followup_date) <= today and r.po_status not in CLOSED]
		return REGISTER, sorted(data, key=lambda r: str(r.next_followup_date)), None
	if view == "Overdue Deliveries":
		data = [r for r in rows if (r.delivery_overdue_days or 0) > 0]
		return REGISTER, sorted(data, key=lambda r: -(r.delivery_overdue_days or 0)), None
	return REGISTER, rows, None
	months = {}
	for r in rows:
		if r.po_date:
			k = getdate(r.po_date).strftime("%Y-%m")
			months[k] = months.get(k, 0) + flt(r.po_amount)
	keys = sorted(months)
	chart = {"data": {"labels": [getdate(k + "-01").strftime("%b %Y") for k in keys], "datasets": [{"name": _("PO Amount"),
		"values": [months[k] for k in keys]}]}, "type": "bar", "colors": ["#452f78"], "fieldtype": "Currency"} if keys else None
	return REGISTER, rows, chart
