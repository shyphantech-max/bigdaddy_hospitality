"""Operational endpoints for the entry desk and outlet captains.

All endpoints run as the logged-in user: DocType permissions and the role checks below apply.
"""

import json

import frappe
from frappe import _
from frappe.utils import flt

ENTRY_ROLES = ("Entry Desk", "Big Daddy Manager", "System Manager")


def resolve_pass(pass_ref: str) -> str:
	ref = (pass_ref or "").strip()
	if not ref:
		frappe.throw(_("Scan or enter a pass code"))
	if frappe.db.exists("Guest Pass", ref):
		return ref
	name = frappe.db.get_value("Guest Pass", {"pass_code": ref.upper()})
	if not name:
		digits = "".join(c for c in ref if c.isdigit())
		if len(digits) >= 6:  # a guest's mobile number: their latest active pass
			name = frappe.db.get_value("Guest Pass", {"mobile_no": ["like", f"%{digits[-10:]}"], "docstatus": 1,
				"status": ["in", ["Issued", "Checked In"]]}, "name", order_by="visit_date desc, creation desc")
	if not name:
		frappe.throw(_("No Guest Pass found for {0}").format(frappe.bold(ref)), frappe.DoesNotExistError)
	return name


def pass_summary(name: str) -> dict:
	doc = frappe.get_doc("Guest Pass", name)
	doc.check_permission("read")
	return {
		"name": doc.name,
		"guest_name": doc.guest_name,
		"customer": doc.customer,
		"pass_code": doc.pass_code,
		"package_plan": doc.package_plan,
		"persons": doc.persons,
		"status": doc.status,
		"visit_date": str(doc.visit_date),
		"valid_till": str(doc.valid_till),
		"checked_in_at": str(doc.checked_in_at or ""),
		"entitlements": [
			{
				"benefit": e.benefit,
				"outlet": e.outlet,
				"unlimited": e.unlimited,
				"allowed": e.allowed_qty,
				"redeemed": e.redeemed_qty,
				"balance": None if e.unlimited else e.balance_qty,
			}
			for e in doc.entitlements
		],
	}


@frappe.whitelist()
def get_pass(pass_ref: str) -> dict:
	return pass_summary(resolve_pass(pass_ref))


@frappe.whitelist(methods=["POST"])
def check_in(pass_ref: str) -> dict:
	frappe.only_for(ENTRY_ROLES)
	doc = frappe.get_doc("Guest Pass", resolve_pass(pass_ref))
	doc.check_permission("read")
	doc.check_in()
	return pass_summary(doc.name)


@frappe.whitelist(methods=["POST"])
def redeem(pass_ref: str, benefit: str, outlet: str, qty: float = 1, remarks: str | None = None) -> dict:
	name = resolve_pass(pass_ref)
	r = frappe.get_doc(
		{
			"doctype": "Package Redemption",
			"guest_pass": name,
			"benefit": benefit,
			"outlet": outlet,
			"qty": flt(qty) or 1,
			"remarks": remarks,
		}
	)
	r.insert()  # permission-checked
	r.submit()
	return {"redemption": r.name, **pass_summary(name)}


@frappe.whitelist(methods=["POST"])
def make_sales_invoice(guest_pass: str) -> str:
	"""Create (or return) the draft Sales Invoice that pays for a draft Guest Pass."""
	gp = frappe.get_doc("Guest Pass", guest_pass)
	gp.check_permission("write")
	if gp.docstatus != 0:
		frappe.throw(_("Invoice can only be created for a draft pass"))
	if gp.sales_invoice and frappe.db.exists("Sales Invoice", {"name": gp.sales_invoice, "docstatus": ["<", 2]}):
		return gp.sales_invoice

	plan = frappe.get_doc("Package Plan", gp.package_plan)
	si = frappe.new_doc("Sales Invoice")
	si.company = gp.company
	si.customer = gp.customer
	si.append("items", {"item_code": plan.item, "qty": 1, "rate": plan.rate})
	si.remarks = _("Guest Pass {0} for {1} ({2})").format(gp.name, gp.guest_name, plan.name)
	si.set_missing_values()
	si.items[0].rate = plan.rate
	si.insert()
	gp.db_set("sales_invoice", si.name)
	return si.name


# label, Number Card, list route opened when the tile is clicked
HOME_FIGURES = [
	("Sales today", "BD Sales Today", "/desk/sales-invoice"),
	("Bills today", "BD Bills Today", "/desk/sales-invoice"),
	("Guest passes today", "BD Guest Passes Today", "/desk/guest-pass"),
	("Awaiting approval", "BD Requisitions Awaiting Approval", "/desk/material-request?workflow_state=Pending%20Approval"),
	("Open indents", "BD Open Indents", "/desk/material-request"),
	("Orders to receive", "BD POs To Receive", "/desk/purchase-order"),
	("Purchases this month", "BD Purchases This Month", "/desk/purchase-order"),
	("Stock value", "BD Stock Value", "/desk/query-report/Stock Balance"),
]


# label, doctype, filters, list route; shown when the user can read the doctype and the count is > 0
ATTENTION = [
	("Requisitions awaiting approval", "Material Request", {"workflow_state": "Pending Approval"},
		"/desk/material-request?workflow_state=Pending%20Approval"),
	("Indents waiting to be issued", "Material Request", {"docstatus": 1, "material_request_type": ["in",
		["Material Transfer", "Material Issue"]], "status": ["in", ["Pending", "Partially Ordered"]]},
		"/desk/material-request?docstatus=1"),
	("Purchase orders to receive", "Purchase Order", {"docstatus": 1, "status": ["in",
		["To Receive and Bill", "To Receive"]]}, "/desk/purchase-order?status=To%20Receive%20and%20Bill"),
	("Draft sales invoices", "Sales Invoice", {"docstatus": 0}, "/desk/sales-invoice?docstatus=0"),
	("Draft purchase orders", "Purchase Order", {"docstatus": 0}, "/desk/purchase-order?docstatus=0"),
	("Open POS shifts", "POS Opening Entry", {"docstatus": 1, "status": "Open"}, "/desk/pos-opening-entry?status=Open"),
	# purchase head ("__today__" is replaced by today's date; entries whose fields a site lacks are skipped)
	("Purchase orders awaiting approval", "Purchase Order", {"docstatus": 0, "workflow_state": "Pending Approval"},
		"/desk/purchase-order?workflow_state=Pending%20Approval"),
	("RFQ revoke requests to approve", "Request for Quotation", {"docstatus": 1, "bd_revoke_status": "Requested"},
		"/desk/request-for-quotation?docstatus=1&bd_revoke_status=Requested"),
	("RFQs past their deadline", "Request for Quotation", {"docstatus": 1, "bd_submission_deadline": ["<", "__today__"]},
		"/desk/request-for-quotation?docstatus=1"),
	("Quotation comparisons to finish / approve", "BD Quotation Comparison", {"docstatus": 0},
		"/desk/bd-quotation-comparison?docstatus=0"),
	("Tenders closed: bids to open", "BD Tender", {"docstatus": 0, "status": "Closed"}, "/desk/bd-tender?status=Closed"),
	("Rate contracts expiring within 30 days", "BD Rate Contract", {"docstatus": 1, "status": "Expiring Soon"},
		"/desk/bd-rate-contract?status=Expiring%20Soon"),
]


def _agg(doctype, filters, field=None):
	"""Sum of `field` (or a count) over the rows the current user may read."""
	if field:
		rows = frappe.get_list(doctype, filters=filters, fields=[{"SUM": field, "as": "v"}])
		return flt(rows[0].v) if rows else 0.0
	return float(len(frappe.get_list(doctype, filters=filters, pluck="name", limit=100000)))


# ---- home-screen period filter (Today / Last month / Last year / custom range) --------------------


def _range(from_date=None, to_date=None):
	"""(from, to) dates chosen on the home screen, or None for the screen's own default periods."""
	from frappe.utils import getdate

	if not from_date or not to_date:
		return None
	f, t = getdate(from_date), getdate(to_date)
	if f > t:
		f, t = t, f
	if (t - f).days > 3 * 366:
		frappe.throw(_("Please choose a period of at most 3 years"))
	return f, t


def _prev_range(f, t):
	"""The comparison period: the same number of whole months before, else the same number of days."""
	from frappe.utils import add_days, add_months, get_last_day

	if f.day == 1 and t == get_last_day(t):
		months = (t.year - f.year) * 12 + t.month - f.month + 1
		return add_months(f, -months), add_days(f, -1)
	days = (t - f).days + 1
	return add_days(f, -days), add_days(f, -1)


def _neutral(label: str) -> str:
	"""'Sales this month' -> 'Sales' when the user picked their own period."""
	import re

	return re.sub(r"\s+(today|this month|this year)$", "", label or "", flags=re.I).strip()


def _with_range(filters, rng):
	"""Replace a card / chart 'Timespan' condition by the chosen date range. Returns (filters, changed)."""
	if not rng:
		return filters, False
	out, changed = [], False
	for f in filters or []:
		if isinstance(f, (list, tuple)) and len(f) >= 3 and str(f[-2]).lower() == "timespan":
			out.append([*f[:-2], "between", [str(rng[0]), str(rng[1])]])
			changed = True
		else:
			out.append(f)
	return out, changed


def _interval(rng):
	days = (rng[1] - rng[0]).days + 1
	return "Daily" if days <= 62 else ("Weekly" if days <= 190 else "Monthly")


# KPI catalogue: key -> label, icon, doctype, value field (None = count), date field, period, extra filters, route

def _fields_ok(doctype: str, filters: dict) -> bool:
	"""A card / attention entry is skipped where the site does not have its fields (e.g. RFQ deadline)."""
	if not frappe.db.exists("DocType", doctype):
		return False
	meta = frappe.get_meta(doctype)
	return all(k in ("docstatus", "name") or meta.has_field(k) for k in filters)


def _today_token(filters: dict) -> dict:
	from frappe.utils import today

	today_ = today()
	out = {}
	for k, v in filters.items():
		if v == "__today__":
			v = today_
		elif isinstance(v, (list, tuple)):
			v = [today_ if x == "__today__" else x for x in v]
		out[k] = v
	return out

KPI_DEFS = {
	"sales_today": ("Sales today", "indian-rupee", "Sales Invoice", "base_grand_total", "posting_date", "day", {},
		"/desk/sales-invoice"),
	"bills_today": ("Bills today", "receipt-text", "Sales Invoice", None, "posting_date", "day", {}, "/desk/sales-invoice"),
	"sales_month": ("Sales this month", "chart-line", "Sales Invoice", "base_grand_total", "posting_date", "month", {},
		"/desk/sales-invoice"),
	"receivables": ("Receivables", "hand-coins", "Sales Invoice", "outstanding_amount", None, None,
		{"outstanding_amount": [">", 0]}, "/desk/query-report/Accounts Receivable"),
	"payables": ("Payables", "wallet", "Purchase Invoice", "outstanding_amount", None, None,
		{"outstanding_amount": [">", 0]}, "/desk/query-report/Accounts Payable"),
	"received_month": ("Received this month", "banknote", "Payment Entry", "base_received_amount", "posting_date",
		"month", {"payment_type": "Receive"}, "/desk/payment-entry?payment_type=Receive"),
	"paid_month": ("Paid this month", "credit-card", "Payment Entry", "base_paid_amount", "posting_date", "month",
		{"payment_type": "Pay"}, "/desk/payment-entry?payment_type=Pay"),
	"vat_month": ("Goa VAT this month", "landmark", "GL Entry", "credit", "posting_date", "month",
		{"is_cancelled": 0, "account": "__vat__"}, "/desk/query-report/General Ledger"),
	"purchases_month": ("Purchases this month", "shopping-cart", "Purchase Order", "base_grand_total",
		"transaction_date", "month", {}, "/desk/purchase-order"),
	"pos_to_receive": ("Orders to receive", "truck", "Purchase Order", None, None, None,
		{"status": ["in", ["To Receive and Bill", "To Receive"]]}, "/desk/purchase-order"),
	"awaiting_approval": ("Requisitions to approve", "clipboard-list", "Material Request", None, None, None,
		{"docstatus": 0, "workflow_state": "Pending Approval"}, "/desk/material-request?workflow_state=Pending%20Approval"),
	"grn_month": ("Goods received this month", "package-check", "Purchase Receipt", "base_grand_total", "posting_date",
		"month", {}, "/desk/purchase-receipt"),
	"open_indents": ("Open indents", "clipboard-check", "Material Request", None, None, None,
		{"material_request_type": ["in", ["Material Transfer", "Material Issue"]],
		"status": ["in", ["Pending", "Partially Ordered"]]}, "/desk/material-request"),
	"issues_month": ("Issue vouchers this month", "package", "Stock Entry", None, "posting_date", "month",
		{"purpose": ["in", ["Material Transfer", "Material Issue"]]}, "/desk/stock-entry"),
	"stock_value": ("Stock value", "warehouse", "Bin", "stock_value", None, None, {"actual_qty": [">", 0], "docstatus": None},
		"/desk/query-report/Stock Balance"),
	"passes_today": ("Guest passes today", "ticket", "Guest Pass", None, "visit_date", "day", {}, "/desk/guest-pass"),
	"checked_in_today": ("Checked in today", "ticket-check", "Guest Pass", None, "visit_date", "day",
		{"status": "Checked In"}, "/desk/guest-pass?status=Checked%20In"),
	"redemptions_today": ("Redemptions today", "circle-check", "Package Redemption", None, "redeemed_at", "day", {},
		"/desk/package-redemption"),
	"pass_revenue_month": ("Pass revenue this month", "indian-rupee", "Guest Pass", "amount", "visit_date", "month", {},
		"/desk/guest-pass"),
	"journals_month": ("Journal entries this month", "file-text", "Journal Entry", None, "posting_date", "month", {},
		"/desk/journal-entry"),
	# purchase head
	"po_awaiting_approval": ("Orders awaiting approval", "file-text", "Purchase Order", None, None, None,
		{"docstatus": 0, "workflow_state": "Pending Approval"}, "/desk/purchase-order?workflow_state=Pending%20Approval"),
	"rfqs_open": ("RFQs open for quotes", "clipboard-list", "Request for Quotation", None, None, None,
		{"bd_submission_deadline": [">=", "__today__"]}, "/desk/request-for-quotation?docstatus=1"),
	"rfqs_overdue": ("RFQs past deadline", "clock", "Request for Quotation", None, None, None,
		{"bd_submission_deadline": ["<", "__today__"]}, "/desk/request-for-quotation?docstatus=1"),
	"comparisons_pending": ("Comparisons to approve", "scale", "BD Quotation Comparison", None, None, None,
		{"docstatus": 0}, "/desk/bd-quotation-comparison?docstatus=0"),
	"purchase_bills_month": ("Purchase bills this month", "receipt", "Purchase Invoice", "base_grand_total",
		"posting_date", "month", {}, "/desk/purchase-invoice"),
	# IT / system health (creation is a datetime; docstatus does not apply)
	"active_users": ("Active staff users", "users", "User", None, None, None,
		{"enabled": 1, "user_type": "System User", "docstatus": None}, "/desk/user?enabled=1"),
	"logins_today": ("Logins today", "user-cog", "Activity Log", None, "creation", "day",
		{"operation": "Login", "status": "Success", "docstatus": None}, "/desk/activity-log?operation=Login"),
	"errors_today": ("Errors today", "shield-check", "Error Log", None, "creation", "day", {"docstatus": None},
		"/desk/error-log"),
	"failed_jobs_today": ("Failed jobs today", "clock", "Scheduled Job Log", None, "creation", "day",
		{"status": "Failed", "docstatus": None}, "/desk/scheduled-job-log?status=Failed"),
	"email_errors": ("Emails not sent", "bell", "Email Queue", None, None, None,
		{"status": ["in", ["Error", "Not Sent"]], "docstatus": None}, "/desk/email-queue?status=Error"),
}

# role profiles: what each kind of user sees on the home screen. Anything not listed for a profile is
# not shown (or served) to it, even when the user's roles would let them open it elsewhere.
ALL_MODULES = ["Sales & POS", "Front Office", "Purchasing", "Stores & Inventory", "Finance", "Administration"]
ALL_CREATE = ["guest_pass", "sales_invoice", "purchase_requisition", "material_indent", "issue_voucher",
	"goods_receipt", "payment_entry", "customer"]
ALL_ATTENTION = ["approvals", "indents", "pos_to_receive", "draft_sales", "draft_pos", "open_shifts", "po_approvals",
	"rfqs_overdue", "comparisons", "tenders_to_open", "contracts_expiring"]
ALL_RECENT = ["Sales Invoice", "Purchase Order", "Material Request", "Stock Entry", "Purchase Receipt", "Guest Pass",
	"Payment Entry"]

DEFAULT_PROFILES = {
	"management": dict(priority=1, roles=['Analytics', 'Big Daddy Manager'], match_all=True, default=False,
		links=None,
		title="Management",
		kpis=["sales_today", "bills_today", "passes_today", "sales_month", "purchases_month", "receivables"],
		trends=["sales"], panels=["outlets", "notices", "items", "stock", "shifts"],
		charts=[("BD Sales by Outlet", 4), ("BD Collections by Payment Mode", 4), ("BD Stock Value by Location", 4),
			("BD Monthly Sales", 6), ("BD Monthly Purchases", 6)],
		tabs=["overview", "sales", "finance", "purchasing", "stores", "front"], modules=ALL_MODULES, create=ALL_CREATE,
		attention=ALL_ATTENTION, recent=ALL_RECENT),
	"finance": dict(priority=2, roles=['Accounts Manager', 'Accounts User'], match_all=False, default=False,
		links=['Sales Invoices', 'Customers', 'Outlet Sales & Collection', 'Night Audit', 'Payment Entries', 'Journal Entries', 'Accounts Receivable', 'Accounts Payable', 'General Ledger'],
		title="Finance",
		kpis=["sales_month", "receivables", "payables", "received_month", "paid_month", "vat_month"],
		trends=["sales"], panels=["outlets", "notices"],
		charts=[("BD Receivables by Customer", 6), ("BD Payables by Supplier", 6), ("BD Payments Received by Mode", 4),
			("BD Collections by Payment Mode", 4), ("BD Monthly Sales", 4)],
		tabs=["overview", "finance", "sales"], modules=["Finance", "Sales & POS"],
		create=["payment_entry", "sales_invoice", "customer"], attention=["draft_sales", "open_shifts"],
		recent=["Sales Invoice", "Payment Entry", "Purchase Receipt"]),
	"audit": dict(priority=3, roles=['Auditor'], match_all=False, default=False,
		links=['Payment Entries', 'Journal Entries', 'Accounts Receivable', 'Accounts Payable', 'General Ledger'],
		title="Audit",
		kpis=["payables", "purchase_bills_month", "vat_month", "journals_month", "receivables", "sales_month"],
		trends=["journals"], panels=["notices"], charts=[("BD Payables by Supplier", 12)],
		tabs=["overview", "finance"], modules=["Finance"], create=[], attention=[], recent=["Payment Entry"]),
	"purchasing": dict(priority=4, roles=['Purchase Manager', 'Purchase User'], match_all=False, default=False,
		links=['Purchase Requisitions', 'Purchase Orders', 'Goods Receipts (GRN)', 'Suppliers', 'GRN Register', 'Material Indents', 'Items', 'Stock Balance', 'Indent Register'],
		title="Purchasing",
		kpis=["purchases_month", "pos_to_receive", "awaiting_approval", "grn_month", "open_indents", "stock_value"],
		trends=["purchases"], panels=["stock", "notices"],
		charts=[("BD Purchase by Supplier", 6), ("BD Purchase Orders by Status", 6), ("BD Monthly Purchases", 6),
			("BD Monthly Goods Received", 6)],
		tabs=["overview", "purchasing", "stores"], modules=["Purchasing", "Stores & Inventory"],
		create=["purchase_requisition", "goods_receipt"], attention=["approvals", "pos_to_receive", "draft_pos"],
		recent=["Purchase Order", "Material Request", "Purchase Receipt"]),
	"stores": dict(priority=6, roles=['Stock Manager', 'Stock User'], match_all=False, default=False,
		links=['Material Indents', 'Issue Vouchers', 'Items', 'Stock Balance', 'Indent Register', 'Purchase Requisitions', 'Purchase Orders', 'Goods Receipts (GRN)', 'GRN Register'],
		title="Stores",
		kpis=["stock_value", "open_indents", "issues_month", "grn_month", "pos_to_receive", "awaiting_approval"],
		trends=["stock"], panels=["stock", "notices"],
		charts=[("BD Stock Value by Location", 6), ("BD Stock Issued to Locations", 6), ("BD Indents by Department", 6),
			("BD Indents by Status", 6)],
		tabs=["overview", "stores", "purchasing"], modules=["Stores & Inventory", "Purchasing"],
		create=["material_indent", "issue_voucher", "goods_receipt", "purchase_requisition"],
		attention=["indents", "pos_to_receive"], recent=["Stock Entry", "Material Request", "Purchase Receipt"]),
	"front": dict(priority=7, roles=['Entry Desk', 'BD Cashier', 'Sales Manager', 'Sales User'], match_all=False, default=True,
		links=['Sales Invoices', 'Point of Sale', 'Customers', 'Guest Passes', 'Package Redemptions', 'Package Plans', 'Outlets'],
		title="Front Office",
		kpis=["passes_today", "checked_in_today", "redemptions_today", "pass_revenue_month", "sales_today", "bills_today"],
		trends=["passes"], panels=["notices", "shifts"],
		charts=[("BD Guest Passes by Package", 4), ("BD Guest Passes by Channel", 4), ("BD Redemptions by Outlet", 4),
			("BD Monthly Guest Passes", 12)],
		tabs=["overview", "front"], modules=["Front Office", "Sales & POS"],
		create=["guest_pass", "sales_invoice", "customer"], attention=["draft_sales", "open_shifts"],
		recent=["Guest Pass", "Sales Invoice"]),
	# captains and the F&B manager: only their own outlet(s), never company-wide sales, stock or purchasing
	"outlet": dict(priority=5, roles=['Outlet Captain'], match_all=False, default=False,
		links=['Sales Invoices', 'Point of Sale', 'Guest Passes', 'Package Redemptions', 'Material Indents'],
		title="Outlet", outlet_scoped=True,
		kpis=["sales_today", "bills_today", "sales_month", "redemptions_today", "open_indents", "awaiting_approval",
			"issues_month"],
		trends=["sales", "stock"], panels=["outlets", "notices"], charts=[],
		tabs=["overview"], modules=["Sales & POS", "Front Office", "Stores & Inventory"],
		create=["material_indent", "purchase_requisition", "sales_invoice"], attention=["open_shifts"],
		recent=["Sales Invoice", "Material Request"]),
	"it": dict(priority=8, roles=['System Manager'], match_all=False, default=False,
		links=['Users', 'Role Profiles', 'Employees', 'System Settings'],
		title="IT & System",
		kpis=["active_users", "logins_today", "errors_today", "failed_jobs_today", "email_errors"],
		trends=["logins"], panels=["notices"], charts=[], tabs=["overview"], modules=["Administration"],
		create=[], attention=[], recent=[]),
}

# 14-day trend: title, subtitle, doctype, date field, value field (None = count), extra filters, submitted only?
TRENDS = {
	"sales": ("Sales trend", "Submitted invoices, last 14 days", "Sales Invoice", "posting_date", "base_grand_total", {}, True),
	"purchases": ("Purchase trend", "Submitted purchase orders, last 14 days", "Purchase Order", "transaction_date",
		"base_grand_total", {}, True),
	"stock": ("Stock movements", "Submitted stock entries per day, last 14 days", "Stock Entry", "posting_date", None, {}, True),
	"passes": ("Guest pass revenue", "Guest passes by visit date, last 14 days", "Guest Pass", "visit_date", "amount", {}, True),
	"journals": ("Journal entries", "Submitted journal entries per day, last 14 days", "Journal Entry", "posting_date",
		None, {}, True),
	"logins": ("Staff logins", "Successful logins per day, last 14 days", "Activity Log", "creation", None,
		{"operation": "Login", "status": "Success"}, False),
}


ALL_PANELS = ["outlets", "notices", "items", "stock", "shifts", "tasks"]
ALL_LINKS = ["Sales Invoices", "Point of Sale", "Customers", "Outlet Sales & Collection", "Night Audit", "Guest Passes",
	"Package Redemptions", "Package Plans", "Outlets", "Purchase Requisitions", "Purchase Orders", "Goods Receipts (GRN)",
	"Suppliers", "GRN Register", "Material Indents", "Issue Vouchers", "Items", "Stock Balance", "Indent Register",
	"Payment Entries", "Journal Entries", "Accounts Receivable", "Accounts Payable", "General Ledger", "Users",
	"Requests for Quotation", "Supplier Quotations", "Quotation Comparisons", "E-Tenders", "Rate Contracts",
	"Role Profiles", "Employees", "System Settings"]
# BD Home Profile Item "Show" type -> profile key
ITEM_KEYS = {"KPI": "kpis", "Trend": "trends", "Operations Panel": "panels", "Tab": "tabs", "Module": "modules",
	"Module Link": "links", "Create Action": "create", "Attention": "attention", "Recent Activity": "recent"}


def home_item_options() -> dict:
	"""Valid keys for each kind of BD Home Profile item (the building blocks this app provides)."""
	return {"KPI": list(KPI_DEFS), "Trend": list(TRENDS), "Operations Panel": ALL_PANELS,
		"Tab": [t[0] for t in HOME_TABS], "Module": ALL_MODULES, "Module Link": ALL_LINKS, "Create Action": ALL_CREATE,
		"Attention": ALL_ATTENTION, "Recent Activity": ALL_RECENT}


def _profiles() -> list[dict]:
	"""Enabled BD Home Profiles, lowest priority first. Falls back to the built-in defaults when none exist."""
	cached = frappe.cache.get_value("bd_home_profiles")
	if cached is not None:
		return cached
	out = []
	if frappe.db.table_exists("BD Home Profile"):
		for name in frappe.get_all("BD Home Profile", filters={"enabled": 1}, order_by="priority asc, name asc", pluck="name"):
			doc = frappe.get_doc("BD Home Profile", name)
			p = {"key": doc.name, "title": doc.title, "priority": doc.priority, "roles": [r.role for r in doc.roles],
				"match_all": doc.match_all_roles, "default": doc.default_profile, "outlet_scoped": doc.outlet_scoped,
				"charts": [], "links": None, **{v: [] for v in ITEM_KEYS.values() if v != "links"}}
			for row in doc.items:
				if row.item_type == "Insight Chart":
					p["charts"].append((row.item, int(row.width or 6)))
				elif row.item_type == "Module Link":
					p["links"] = (p["links"] or []) + [row.item]
				elif row.item_type in ITEM_KEYS:
					p[ITEM_KEYS[row.item_type]].append(row.item)
			out.append(p)
	if not out:
		out = [{"key": k, **v} for k, v in sorted(DEFAULT_PROFILES.items(), key=lambda kv: kv[1]["priority"])]
	frappe.cache.set_value("bd_home_profiles", out, expires_in_sec=3600)
	return out


def get_profile(user: str | None = None) -> dict:
	"""The first profile (by priority) whose roles match the user; else the default profile."""
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	profiles = _profiles()
	for p in profiles:
		wanted = set(p["roles"])
		if wanted and ((wanted <= roles) if p["match_all"] else (wanted & roles)):
			return p
	return next((p for p in profiles if p.get("default")), profiles[-1])


def home_profile(user: str | None = None) -> str:
	return get_profile(user)["key"]


def user_outlets(user: str | None = None) -> list[str]:
	"""Outlets whose POS profile lists this user (the billing locations they work at)."""
	user = user or frappe.session.user
	profiles = frappe.get_all("POS Profile User", filters={"user": user, "parenttype": "POS Profile"}, pluck="parent")
	return [o for o in frappe.get_all("POS Profile", filters={"name": ["in", profiles or [""]]}, pluck="bd_outlet") if o]


def _scope(doctype: str, profile: dict) -> dict:
	"""Extra filters that keep an outlet-scoped user to their own outlet(s) and their own requests, and a
	purchase team member to their own procurement documents (procurement/visibility.py)."""
	from bigdaddy_hospitality.procurement.visibility import own_dict

	return {**_outlet_scope(doctype, profile), **own_dict(doctype)}


def _outlet_scope(doctype: str, profile: dict) -> dict:
	if not profile.get("outlet_scoped"):
		return {}
	outlets = user_outlets() or [""]
	if doctype == "Sales Invoice":
		return {"bd_outlet": ["in", outlets]}
	if doctype == "Package Redemption":
		return {"outlet": ["in", outlets]}
	if doctype in ("Material Request", "Stock Entry"):
		return {"owner": frappe.session.user}
	return {}


def _is_datetime(doctype: str, field: str) -> bool:
	if field in ("creation", "modified"):
		return True
	df = frappe.get_meta(doctype).get_field(field)
	return bool(df and df.fieldtype == "Datetime")


# doctype, title field shown, status field
RECENT_SOURCES = [
	("Sales Invoice", "customer_name", "status"),
	("Purchase Order", "supplier_name", "status"),
	("Material Request", "material_request_type", "status"),
	("Stock Entry", "stock_entry_type", "docstatus"),
	("Purchase Receipt", "supplier_name", "status"),
	("Guest Pass", "guest_name", "status"),
	("Payment Entry", "party_name", "status"),
]

ATTENTION_KEYS = dict(zip(ALL_ATTENTION, ATTENTION))


@frappe.whitelist()
def home_summary(from_date: str | None = None, to_date: str | None = None) -> dict:
	"""Everything the home screen shows, chosen by the user's role profile and evaluated now with the
	signed-in user's permissions (and, for outlet staff, only their own outlet). Nothing is stored or
	hard-coded."""
	from frappe.utils import add_days, add_months, get_first_day, getdate, today

	profile = get_profile()
	profile_key = profile["key"]
	t = getdate(today())
	periods = {
		"day": ((t, t), (add_days(t, -1), add_days(t, -1)), "vs yesterday"),
		"month": ((get_first_day(t), t), (get_first_day(add_months(t, -1)), add_months(t, -1)), "vs last month"),
	}
	currency = frappe.db.get_default("currency") or "INR"
	company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
	vat_account = frappe.db.get_value("Account", {"company": company, "account_name": "Goa State VAT"})

	period_rng = _range(from_date, to_date)
	if period_rng:  # every dated card uses the chosen period, compared with the period before it
		periods = {p: (period_rng, _prev_range(*period_rng), "vs previous period") for p in ("day", "month")}
	kpis, seen = [], set()
	for key in profile["kpis"]:
		if len(kpis) == 6:
			break
		label, icon, doctype, field, date_field, period, extra, route = KPI_DEFS[key]
		if period_rng and date_field:
			label = _neutral(label)
			same = (doctype, field, date_field, repr(sorted(extra.items(), key=str)))
			if same in seen:  # e.g. "Sales today" and "Sales this month" become one card
				continue
			seen.add(same)
		if not frappe.has_permission(doctype, "read"):
			continue
		if "workflow_state" in extra and not frappe.get_meta(doctype).has_field("workflow_state"):
			continue
		if not _fields_ok(doctype, extra):
			continue
		base = _today_token({k: v for k, v in {"docstatus": 1, **extra, **_scope(doctype, profile)}.items() if v is not None})
		if base.get("account") == "__vat__":
			if not vat_account:
				continue
			base["account"] = vat_account
			base.pop("docstatus", None)
		rng = (lambda r: [str(r[0]), f"{r[1]} 23:59:59"]) if date_field and _is_datetime(doctype, date_field) else (lambda r: list(r))
		if date_field:
			(cur, prev, cmp_label) = periods[period]
			value = _agg(doctype, {**base, date_field: ["between", rng(cur)]}, field)
			previous = _agg(doctype, {**base, date_field: ["between", rng(prev)]}, field)
		else:
			value, previous, cmp_label = _agg(doctype, base, field), None, None
		kpis.append({"key": key, "label": label, "icon": icon, "value": value, "previous": previous,
			"compare": cmp_label, "currency": currency if field and doctype not in ("User",) else None, "route": route,
			"doctype": doctype, "date_field": date_field if (period_rng and date_field) else None,
			"filters": {k: v for k, v in base.items() if k != "account" or v != "__vat__"} if (period_rng and date_field) else None})

	trend = None
	for tkey in profile["trends"]:
		title, sub, doctype, date_field, field, extra, submitted = TRENDS[tkey]
		if not frappe.has_permission(doctype, "read"):
			continue
		start, end = (period_rng[0], period_rng[1]) if period_rng else (add_days(t, -13), t)
		filters = {**extra, **_scope(doctype, profile), date_field: ["between", [str(start), f"{end} 23:59:59"]
			if _is_datetime(doctype, date_field) else [str(start), str(end)]]}
		if submitted:
			filters["docstatus"] = 1
		group = f"date({date_field})" if _is_datetime(doctype, date_field) else date_field
		agg = {"SUM": field, "as": "total"} if field else {"COUNT": "name", "as": "total"}
		if _is_datetime(doctype, date_field):
			names = frappe.get_list(doctype, filters=filters, fields=["name", date_field], limit=100000)
			by_day = {}
			for r in names:
				d = getdate(r.get(date_field))
				by_day[d] = by_day.get(d, 0) + 1
		else:
			rows = frappe.get_list(doctype, filters=filters, fields=[date_field, agg], group_by=group)
			by_day = {getdate(r.get(date_field)): flt(r.total) for r in rows}
		n_days = (getdate(end) - getdate(start)).days + 1
		if n_days <= 62:  # one bar per day
			days = [getdate(add_days(start, i)) for i in range(n_days)]
			buckets = [(d, d, d.strftime("%d %b")) for d in days]
		else:  # one bar per month
			buckets, m = [], get_first_day(start)
			while m <= getdate(end):
				lo, hi = max(m, getdate(start)), min(add_days(add_months(m, 1), -1), getdate(end))
				buckets.append((lo, hi, m.strftime("%b %y")))
				m = add_months(m, 1)
		values = [sum(v for d, v in by_day.items() if lo <= d <= hi) for lo, hi, _l in buckets]
		if period_rng:
			sub = _("Bills in the chosen period") if doctype == "Sales Invoice" else sub
		trend = {"title": title, "sub": sub + (" · your outlet" if profile.get("outlet_scoped") else ""),
			"doctype": doctype, "date_field": date_field, "scope": _scope(doctype, profile),
			"labels": [label for _lo, _hi, label in buckets], "dates": [str(lo) for lo, _hi, _l in buckets],
			"ranges": [[str(lo), str(hi)] for lo, hi, _l in buckets],
			"values": values, "currency": currency if field else None}
		break

	attention = []
	for key in profile["attention"]:
		label, doctype, filters, route = ATTENTION_KEYS[key]
		if not frappe.has_permission(doctype, "read"):
			continue
		if "workflow_state" in filters and not frappe.get_meta(doctype).has_field("workflow_state"):
			continue
		if not _fields_ok(doctype, filters):
			continue
		count = len(frappe.get_list(doctype, filters=_today_token({**filters, **_scope(doctype, profile)}), pluck="name",
			limit=1000))
		if count:
			attention.append({"label": label, "count": count, "route": route})
	tasks = frappe.db.count("ToDo", {"allocated_to": frappe.session.user, "status": "Open"})
	if tasks:
		attention.append({"label": "My open tasks", "count": tasks, "route": "/desk/todo?status=Open"})

	recent = []
	for doctype, title_field, status_field in RECENT_SOURCES:
		if doctype not in profile["recent"] or not frappe.has_permission(doctype, "read"):
			continue
		meta = frappe.get_meta(doctype)
		fields = ["name", "modified", "docstatus"]
		fields += [f for f in (title_field, status_field) if f != "docstatus" and meta.has_field(f)]
		for r in frappe.get_list(doctype, filters=_scope(doctype, profile), fields=fields, order_by="modified desc", limit=4):
			status = r.get(status_field) if status_field != "docstatus" else None
			status = status or {0: "Draft", 1: "Submitted", 2: "Cancelled"}.get(r.docstatus)
			recent.append({"doctype": doctype, "name": r.name, "title": r.get(title_field) or "",
				"status": status, "modified": str(r.modified)})
	recent.sort(key=lambda x: x["modified"], reverse=True)

	return {"profile": profile_key, "profile_title": profile["title"], "panels": profile["panels"],
		"modules": profile["modules"], "links": profile.get("links"), "create": profile["create"],
		"show_recent": bool(profile["recent"]),
		"show_attention": bool(profile["attention"]) or bool(tasks), "kpis": kpis, "trend": trend,
		"attention": attention, "recent": recent[:8]}


# home-screen tabs: key, label, dashboard workspace whose cards/charts the tab shows, doctype gate
HOME_TABS = [
	("overview", "Overview", None, None),
	("sales", "Sales & Outlets", "Sales Dashboard", "Sales Invoice"),
	("finance", "Finance", "Finance Dashboard", "Payment Entry"),
	("purchasing", "Purchasing", "Purchase Dashboard", "Purchase Order"),
	("stores", "Stores & Indents", "Stores Dashboard", "Material Request"),
	("front", "Front Office", "Front Office Dashboard", "Guest Pass"),
]
# extra charts on the Overview tab: chart, width in a 12-column grid
OVERVIEW_TAB_CHARTS = [("BD Sales by Outlet", 4), ("BD Collections by Payment Mode", 4),
	("BD Stock Value by Location", 4), ("BD Monthly Sales", 6), ("BD Monthly Purchases", 6)]


@frappe.whitelist()
def home_tabs() -> list[dict]:
	"""Tabs the signed-in user may open (a tab needs read access to its department's main doctype)."""
	allowed = get_profile()["tabs"]
	return [{"key": k, "label": label} for k, label, ws, gate in HOME_TABS if k in allowed
		and (not gate or (frappe.db.exists("Workspace", ws) and frappe.has_permission(gate, "read")))]


@frappe.whitelist()
def home_tab(tab: str, from_date: str | None = None, to_date: str | None = None) -> dict:
	"""Live cards and chart data for one home-screen tab, evaluated with the user's own permissions.

	Department tabs reuse the department dashboard's Number Cards and Dashboard Charts in the same
	order and widths, so the home screen and the dashboards always agree."""
	spec = next((t for t in HOME_TABS if t[0] == tab), None)
	if not spec:
		frappe.throw(_("Unknown tab"))
	_key, _label, ws_name, gate = spec
	if tab not in get_profile()["tabs"] or (gate and not frappe.has_permission(gate, "read")):
		raise frappe.PermissionError
	if ws_name:
		card_names, chart_cols = _workspace_layout(ws_name)
	else:
		card_names, chart_cols = [], list(get_profile()["charts"])
	return _widgets(card_names, chart_cols, _range(from_date, to_date))


def _workspace_layout(ws_name):
	"""Number Cards and (chart, width) pairs of a dashboard workspace, in page order."""
	ws = frappe.get_cached_doc("Workspace", ws_name)  # layout only; data honours permissions
	by_card = {r.label: r.number_card_name for r in ws.number_cards}
	by_chart = {r.label: r.chart_name for r in ws.charts}
	card_names, chart_cols = [], []
	for block in json.loads(ws.content or "[]"):
		data = block.get("data") or {}
		if block.get("type") == "number_card" and data.get("number_card_name") in by_card:
			card_names.append(by_card[data["number_card_name"]])
		elif block.get("type") == "chart" and data.get("chart_name") in by_chart:
			chart_cols.append((by_chart[data["chart_name"]], int(data.get("col") or 6)))
	return card_names, chart_cols


def _own(doctype, filters):
	"""filters plus a purchase team member's own-document condition (procurement/visibility.py)."""
	from bigdaddy_hospitality.procurement.visibility import add_own

	return add_own(doctype, filters) if doctype else filters


def _widgets(card_names, chart_cols, rng):
	"""Values of the given Number Cards and data of the given Dashboard Charts, for the chosen
	period (or each one's own period when rng is None), with the signed-in user's permissions."""
	from frappe.desk.doctype.number_card.number_card import get_result

	cards, seen = [], set()
	for name in card_names:
		doc = frappe.get_cached_doc("Number Card", name)
		if not frappe.has_permission(doc.document_type, "read"):
			continue
		filters, dated = _with_range(frappe.parse_json(doc.filters_json or "[]"), rng)
		filters = _own(doc.document_type, filters)
		if dated:  # "Sales Today / This Month / This Year" are one card for a chosen period
			same = (doc.document_type, doc.function, doc.aggregate_function_based_on, json.dumps(filters, default=str))
			if same in seen:
				continue
			seen.add(same)
		try:
			value = get_result(doc.as_dict(), json.dumps(filters))
		except frappe.PermissionError:
			frappe.clear_last_message()
			continue
		label = doc.label.removeprefix("BD ")
		cards.append({"name": doc.name, "label": _neutral(label) if dated else label, "value": value, "color": doc.color,
			"currency": doc.currency if doc.function in ("Sum", "Average") else None, "dated": dated})

	charts = []
	for name, col in chart_cols:
		if not frappe.db.exists("Dashboard Chart", name):
			continue
		doc = frappe.get_doc("Dashboard Chart", name)
		if not frappe.has_permission("Dashboard Chart", doc=doc):
			continue
		try:
			data, interval, dated = _chart_data(doc, rng)
		except frappe.PermissionError:
			frappe.clear_last_message()
			continue
		options = frappe.parse_json(doc.custom_options) if doc.custom_options else {}
		charts.append({"name": name, "title": name.removeprefix("BD "), "type": doc.type, "col": col, "color": doc.color,
			"colors": options.get("colors"), "currency": doc.currency, "timeseries": doc.timeseries,
			"time_interval": interval, "data": data or {}, "dated": dated})
	return {"cards": cards, "charts": charts}


@frappe.whitelist()
def dashboard_widgets(workspace: str, from_date: str | None = None, to_date: str | None = None) -> dict:
	"""The Big Daddy dashboard pages (Management, Sales, Finance, Purchase, Stores, Front Office)
	for a chosen period: the same cards and charts as the page, re-filtered to that period."""
	from bigdaddy_hospitality.setup.dashboard import DASHBOARDS

	if workspace not in {d[0] for d in DASHBOARDS} or not frappe.db.exists("Workspace", workspace):
		frappe.throw(_("Unknown dashboard"))
	allowed = {r.role for r in frappe.get_cached_doc("Workspace", workspace).roles}
	if allowed and not (allowed & set(frappe.get_roles())):
		raise frappe.PermissionError
	card_names, chart_cols = _workspace_layout(workspace)
	return _widgets(card_names, chart_cols, _range(from_date, to_date))


def _chart_data(doc, rng):
	"""Chart data for the chosen period: time-series charts get the date range, others have their
	Timespan condition replaced. Returns (data, time interval, follows the period?)."""
	from frappe.desk.doctype.dashboard_chart.dashboard_chart import get as chart_get

	own = doc.chart_type != "Report" and _own(doc.document_type, []) or None
	if not rng and not own:
		return chart_get(chart=doc.as_dict(), no_cache=1), doc.time_interval, False
	# Frappe's @cache_source wrapper drops filters and dates when no_cache is set, so call the
	# undecorated function directly (live, per user, nothing cached)
	import inspect

	raw = inspect.unwrap(chart_get)  # past the whitelist type-check and @cache_source wrappers
	filters, dated = _with_range(frappe.parse_json(doc.filters_json or "[]"), rng)
	filters = _own(doc.document_type, filters) if doc.chart_type != "Report" else filters
	if not rng:
		return raw(chart=doc.as_dict(), filters=json.dumps(filters, default=str)), doc.time_interval, False
	if doc.timeseries:
		interval = _interval(rng)
		return raw(chart=doc.as_dict(), filters=json.dumps(filters), from_date=str(rng[0]),
			to_date=str(rng[1]), timespan="Select Date Range", time_interval=interval), interval, True
	return raw(chart=doc.as_dict(), filters=json.dumps(filters)), doc.time_interval, dated


@frappe.whitelist()
def finance_snapshot() -> dict:
	"""Cash & bank balance and this financial year's income, expenses and profit, straight from the
	General Ledger (submitted, not cancelled). Needs read access to GL Entry."""
	from frappe.utils import getdate, today

	if not frappe.has_permission("GL Entry", "read"):
		raise frappe.PermissionError
	company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
	currency = frappe.get_cached_value("Company", company, "default_currency") if company else None
	t = getdate(today())
	fy_name, fy_start = None, getdate(f"{t.year}-04-01") if t.month >= 4 else getdate(f"{t.year - 1}-04-01")
	try:
		from erpnext.accounts.utils import get_fiscal_year

		fy = get_fiscal_year(t, company=company, as_dict=True)
		fy_name, fy_start = fy.name, getdate(fy.year_start_date)
	except Exception:
		frappe.clear_last_message()
	rows = frappe.db.sql(
		"""select acc.root_type, sum(gle.debit) as debit, sum(gle.credit) as credit
		from `tabGL Entry` gle join `tabAccount` acc on acc.name = gle.account
		where gle.company = %s and gle.is_cancelled = 0 and gle.posting_date between %s and %s
			and acc.root_type in ('Income', 'Expense')
		group by acc.root_type""", (company, fy_start, t), as_dict=True)
	by_type = {r.root_type: r for r in rows}
	income = flt((by_type.get("Income") or {}).get("credit")) - flt((by_type.get("Income") or {}).get("debit"))
	expense = flt((by_type.get("Expense") or {}).get("debit")) - flt((by_type.get("Expense") or {}).get("credit"))
	cash_bank = flt(frappe.db.sql(
		"""select sum(gle.debit) - sum(gle.credit)
		from `tabGL Entry` gle join `tabAccount` acc on acc.name = gle.account
		where gle.company = %s and gle.is_cancelled = 0 and gle.posting_date <= %s
			and acc.account_type in ('Cash', 'Bank')""", (company, t))[0][0])
	return {"company": company, "currency": currency, "fiscal_year": fy_name, "from_date": str(fy_start),
		"to_date": str(t), "cash_bank": cash_bank, "income": income, "expense": expense, "profit": income - expense}


@frappe.whitelist()
def home_operations(period: str = "today", from_date: str | None = None, to_date: str | None = None) -> dict:
	"""Operations panels for the home Overview, all evaluated with the signed-in user's permissions.

	outlets   : every active outlet with bills, sales and average bill for today / this month
	top_items : best-selling items this month (qty and amount)
	low_stock : stock at or below the item's reorder level in that warehouse, or out of stock
	shifts    : open POS shifts (who, which counter, since when)
	notices   : latest public Notes (management notice board)"""
	from frappe.utils import get_first_day, getdate, strip_html, today

	t = getdate(today())
	start = t if period == "today" else get_first_day(t)
	month_start = get_first_day(t)
	rng = _range(from_date, to_date)
	if rng:  # the home screen's period filter
		start, t, month_start, period = rng[0], rng[1], rng[0], "range"
	profile = get_profile()
	panels = set(profile["panels"])
	scoped = profile.get("outlet_scoped")
	mine = user_outlets() if scoped else None
	out = {"period": period if period in ("today", "range") else "month", "from_date": str(start), "to_date": str(t),
		"outlets": None, "top_items": None,
		"low_stock": None, "shifts": None, "notices": None, "can_post_notice": frappe.has_permission("Note", "create"),
		"scoped": bool(scoped)}

	if panels & {"outlets", "items"} and frappe.has_permission("Sales Invoice", "read"):
		rows = frappe.get_list("Sales Invoice",
			filters={"docstatus": 1, "posting_date": ["between", [start, t]],
				"bd_outlet": ["in", mine or [""]] if scoped else ["is", "set"]},
			fields=["bd_outlet", {"COUNT": "name", "as": "bills"}, {"SUM": "base_grand_total", "as": "sales"}],
			group_by="bd_outlet")
		by_outlet = {r.bd_outlet: r for r in rows}
		names = mine if scoped else frappe.get_all("Outlet", filters={"is_active": 1}, pluck="name", order_by="name asc")
		outlets = []
		for name in sorted(set(names) | set(by_outlet)):
			r = by_outlet.get(name)
			bills, sales = (int(r.bills), flt(r.sales)) if r else (0, 0.0)
			outlets.append({"outlet": name, "bills": bills, "sales": sales, "avg": sales / bills if bills else 0.0})
		outlets.sort(key=lambda x: (-x["sales"], x["outlet"]))
		if "outlets" in panels:
			out["outlets"] = outlets

		item_filters = [["Sales Invoice", "docstatus", "=", 1], ["Sales Invoice", "posting_date", "between", [month_start, t]]]
		if scoped:
			item_filters.append(["Sales Invoice", "bd_outlet", "in", mine or [""]])
		out["top_items"] = None if "items" not in panels else [
			{"item": r.item_name or r.item_code, "code": r.item_code, "qty": flt(r.qty), "amount": flt(r.amount)}
			for r in frappe.get_list("Sales Invoice Item", parent_doctype="Sales Invoice",
				filters=item_filters,
				fields=["item_code", "item_name", {"SUM": "qty", "as": "qty"}, {"SUM": "base_net_amount", "as": "amount"}],
				group_by="item_code", order_by="amount desc", limit=6)
		]

	if "stock" in panels and frappe.has_permission("Bin", "read") and frappe.has_permission("Item", "read"):
		reorder = frappe.db.sql("""
			select b.item_code, i.item_name, b.warehouse, b.actual_qty, r.warehouse_reorder_level as level
			from `tabBin` b
			join `tabItem` i on i.name = b.item_code and i.disabled = 0 and i.is_stock_item = 1
			left join `tabItem Reorder` r on r.parent = b.item_code and r.parenttype = 'Item' and r.warehouse = b.warehouse
			where (r.warehouse_reorder_level > 0 and b.actual_qty <= r.warehouse_reorder_level) or b.actual_qty <= 0
			order by (b.actual_qty <= 0) desc, b.actual_qty asc limit 8""", as_dict=True)
		permitted = set(frappe.get_list("Bin", filters={"item_code": ["in", [r.item_code for r in reorder] or [""]]},
			pluck="name", limit=100)) if reorder else set()
		bins = {(b.item_code, b.warehouse) for b in frappe.get_list("Bin", fields=["item_code", "warehouse"],
			filters={"name": ["in", list(permitted) or [""]]})}
		out["low_stock"] = [{"item": r.item_name or r.item_code, "code": r.item_code, "warehouse": r.warehouse,
			"qty": flt(r.actual_qty), "level": flt(r.level) if r.level else None}
			for r in reorder if (r.item_code, r.warehouse) in bins]

	if "shifts" in panels and frappe.has_permission("POS Opening Entry", "read"):
		out["shifts"] = [{"user": frappe.utils.get_fullname(r.user), "counter": r.pos_profile, "since": str(r.period_start_date),
			"name": r.name} for r in frappe.get_list("POS Opening Entry",
				filters={"docstatus": 1, "status": "Open"}, fields=["name", "user", "pos_profile", "period_start_date"],
				order_by="period_start_date desc", limit=8)]

	if "notices" in panels and frappe.has_permission("Note", "read"):
		notes = frappe.get_list("Note", filters={"public": 1}, fields=["name", "title", "content", "modified", "owner"],
			order_by="modified desc", limit=4)
		out["notices"] = [{"name": n.name, "title": n.title, "text": (strip_html(n.content or "") or "")[:180],
			"by": frappe.utils.get_fullname(n.owner), "modified": str(n.modified)} for n in notes]
	return out


def _route_options(filters, doctype):
	"""Number-card / chart filters -> list route_options ({field: [[op, value], ...]}) for `doctype`."""
	opts = {}
	for f in filters or []:
		if len(f) == 4:
			dt, field, op, value = f
			if dt and dt != doctype:
				continue  # a child-table condition cannot be expressed on the parent list
		else:
			field, op, value = f
		opts.setdefault(field, []).append([op, value])
	return opts


@frappe.whitelist()
def card_drill(card_name: str, from_date: str | None = None, to_date: str | None = None) -> dict:
	"""Where a click on a Number Card should go: its doctype list with the card's filters (and the
	home screen's chosen period, if any)."""
	doc = frappe.get_doc("Number Card", card_name)
	if not frappe.has_permission(doc.document_type, "read"):
		raise frappe.PermissionError
	filters, _dated = _with_range(frappe.parse_json(doc.filters_json), _range(from_date, to_date))
	filters = _own(doc.document_type, filters)
	return {"doctype": doc.document_type, "route_options": _route_options(filters, doc.document_type)}


@frappe.whitelist()
def chart_drill(chart_name: str, index: int | None = None, from_date: str | None = None, to_date: str | None = None) -> dict:
	"""Where a click on a Dashboard Chart should go.

	Without `index`: the list behind the chart with the chart's filters. With `index` (the bar,
	point or slice clicked): the same list narrowed to that group or that period."""
	from frappe.desk.doctype.dashboard_chart.dashboard_chart import get as chart_get
	from frappe.utils import add_days, get_first_day, get_quarter_start, get_year_start, getdate

	doc = frappe.get_doc("Dashboard Chart", chart_name)
	if not frappe.has_permission("Dashboard Chart", doc=doc):
		raise frappe.PermissionError
	doctype = doc.parent_document_type or doc.document_type
	rng = _range(from_date, to_date)
	filters, _dated = _with_range(frappe.parse_json(doc.filters_json or "[]"), rng)
	filters = _own(doc.document_type, filters) if doc.chart_type != "Report" else filters
	opts = _route_options(filters, doctype)
	if rng and doc.timeseries and doc.based_on:
		opts[doc.based_on] = [["between", [str(rng[0]), str(rng[1])]]]
	interval = doc.time_interval

	if index is not None and doc.chart_type in ("Group By", "Sum", "Count", "Average"):
		data, interval, _dated = _chart_data(doc, rng)
		data = data or {}
		labels = data.get("labels") or []
		i = int(index)
		if 0 <= i < len(labels):
			label = labels[i]
			if doc.chart_type == "Group By" and doc.group_by_based_on:
				field = doc.group_by_based_on
				df = frappe.get_meta(doc.document_type).get_field(field)
				value = label
				if df and df.fieldtype == "Link":
					target = frappe.get_meta(df.options)
					if target.title_field and not frappe.db.exists(df.options, label):
						value = frappe.db.get_value(df.options, {target.title_field: label}, "name") or label
				# a group field on a child table (e.g. item on Sales Invoice Item) is filtered on the parent
				# list as [child doctype, field] - the list view accepts that form in route_options
				key = f"{doc.document_type}.{field}" if doc.parent_document_type else field
				opts[key] = [["=", value]]
			elif doc.timeseries and doc.based_on:
				from frappe.utils import get_last_day, get_quarter_ending, get_year_ending

				d = getdate(label, parse_day_first=True)  # chart labels are day-first (01-10-2026)
				start, end = {"Daily": (d, d), "Weekly": (add_days(d, -6), d),
					"Monthly": (get_first_day(d), get_last_day(d)),
					"Quarterly": (get_quarter_start(d), get_quarter_ending(d)),
					"Yearly": (get_year_start(d), get_year_ending(d))}.get(interval, (d, d))
				opts[doc.based_on] = [["between", [str(start), str(end)]]]
	return {"doctype": doctype, "route_options": opts}


@frappe.whitelist()
def pos_counter_info(pos_profile: str) -> dict:
	"""POS shift bar + category chips: this cashier's open shift at this counter and the counter's item groups."""
	if not frappe.has_permission("POS Profile", "read", pos_profile):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	user = frappe.session.user
	profile = frappe.db.get_value("POS Profile", pos_profile, ["bd_outlet", "currency", "company"], as_dict=True) or {}
	opening = frappe.db.get_value("POS Opening Entry", {"pos_profile": pos_profile, "user": user, "docstatus": 1,
		"status": "Open"}, ["name", "period_start_date"], as_dict=True, order_by="period_start_date desc")
	out = {"outlet": profile.get("bd_outlet"), "currency": profile.get("currency") or "INR",
		"cashier": frappe.utils.get_fullname(user), "shift_start": None, "bills": 0, "takings": 0, "by_mode": [], "groups": []}
	if opening:
		out["shift_start"] = str(opening.period_start_date)
		bills = frappe.get_list("Sales Invoice", filters={"pos_profile": pos_profile, "owner": user, "docstatus": 1,
			"is_pos": 1, "posting_date": [">=", frappe.utils.getdate(opening.period_start_date)],
			"pos_closing_entry": ["is", "not set"]}, fields=["name", "grand_total", "rounded_total"], limit_page_length=0)
		out["bills"] = len(bills)
		out["takings"] = sum(flt(b.rounded_total or b.grand_total) for b in bills)
		if bills:
			out["by_mode"] = frappe.get_all("Sales Invoice Payment", filters={"parent": ["in", [b.name for b in bills]],
				"amount": ["!=", 0]}, fields=["mode_of_payment as mode", {"SUM": "amount", "as": "amount"}],
				group_by="mode_of_payment", order_by="amount desc")
	out["held"] = len(frappe.get_list("Sales Invoice", filters={"pos_profile": pos_profile, "docstatus": 0, "is_pos": 1},
		pluck="name", limit_page_length=200))
	allowed = frappe.get_all("POS Item Group", filters={"parent": pos_profile}, pluck="item_group")
	filters = {"disabled": 0, "is_sales_item": 1, "has_variants": 0}
	if allowed:
		filters["item_group"] = ["in", allowed]
	rows = frappe.get_all("Item", filters=filters, fields=["item_group", {"COUNT": "name", "as": "n"}],
		group_by="item_group", order_by="n desc")
	# bar counters: drinks and snacks first, then everything else by size
	order = ("beer", "breezer", "liquor", "whisk", "gin", "liqu", "cognac", "alcohol", "juice", "energy", "water",
		"drink", "chat", "chips", "snack", "nut", "bakery", "package")
	rank = lambda g: next((i for i, k in enumerate(order) if k in g.lower()), len(order))  # noqa: E731
	out["groups"] = [r.item_group for r in sorted(rows, key=lambda r: (rank(r.item_group), -r.n))][:14]
	return out


def _shift_bills(pos_profile: str, user: str):
	opening = frappe.db.get_value("POS Opening Entry", {"pos_profile": pos_profile, "user": user, "docstatus": 1,
		"status": "Open"}, ["name", "period_start_date"], as_dict=True, order_by="period_start_date desc")
	if not opening:
		return None, []
	bills = frappe.get_list("Sales Invoice", filters={"pos_profile": pos_profile, "owner": user, "docstatus": 1, "is_pos": 1,
		"posting_date": [">=", frappe.utils.getdate(opening.period_start_date)], "pos_closing_entry": ["is", "not set"]},
		fields=["name", "grand_total", "rounded_total", "net_total", "total_taxes_and_charges", "total_qty", "is_return",
			"discount_amount"], limit_page_length=0)
	return opening, bills


@frappe.whitelist()
def pos_shift_report(pos_profile: str) -> dict:
	"""X-report for the cashier's open shift at this counter (nothing is closed or posted)."""
	if not frappe.has_permission("POS Profile", "read", pos_profile):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	user = frappe.session.user
	opening, bills = _shift_bills(pos_profile, user)
	out = {"counter": pos_profile, "outlet": frappe.db.get_value("POS Profile", pos_profile, "bd_outlet"),
		"cashier": frappe.utils.get_fullname(user), "currency": frappe.db.get_value("POS Profile", pos_profile, "currency") or "INR",
		"shift_start": str(opening.period_start_date) if opening else None, "opening_cash": 0, "bills": 0, "returns": 0,
		"takings": 0, "net": 0, "tax": 0, "discount": 0, "qty": 0, "average": 0, "by_mode": [], "by_group": [], "top_items": []}
	if not opening:
		return out
	out["opening_cash"] = flt(frappe.db.get_value("POS Opening Entry Detail", {"parent": opening.name,
		"mode_of_payment": "Cash"}, "opening_amount"))
	sales = [b for b in bills if not b.is_return]
	out["bills"], out["returns"] = len(sales), len(bills) - len(sales)
	out["takings"] = sum(flt(b.rounded_total or b.grand_total) for b in bills)
	out["net"] = sum(flt(b.net_total) for b in bills)
	out["tax"] = sum(flt(b.total_taxes_and_charges) for b in bills)
	out["discount"] = sum(flt(b.discount_amount) for b in bills)
	out["qty"] = sum(flt(b.total_qty) for b in bills)
	out["average"] = round(out["takings"] / len(sales), 2) if sales else 0
	names = [b.name for b in bills]
	if names:
		out["by_mode"] = frappe.get_all("Sales Invoice Payment", filters={"parent": ["in", names], "amount": ["!=", 0]},
			fields=["mode_of_payment as mode", {"SUM": "amount", "as": "amount"}], group_by="mode_of_payment", order_by="amount desc")
		items = frappe.get_all("Sales Invoice Item", filters={"parent": ["in", names]},
			fields=["item_code", "item_name", "item_group", "qty", "amount"])
		groups, tops = {}, {}
		for i in items:
			g = groups.setdefault(i.item_group or _("Other"), {"group": i.item_group or _("Other"), "qty": 0, "amount": 0})
			g["qty"] += flt(i.qty); g["amount"] += flt(i.amount)
			t = tops.setdefault(i.item_code, {"item": i.item_name, "qty": 0, "amount": 0})
			t["qty"] += flt(i.qty); t["amount"] += flt(i.amount)
		out["by_group"] = sorted(groups.values(), key=lambda g: -g["amount"])[:8]
		out["top_items"] = sorted(tops.values(), key=lambda t: (-t["qty"], -t["amount"]))[:8]
	cash = next((flt(m.amount) for m in out["by_mode"] if m.mode == "Cash"), 0)
	out["expected_cash"] = out["opening_cash"] + cash
	return out
