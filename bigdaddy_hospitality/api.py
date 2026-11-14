"""Operational endpoints for the entry desk and outlet captains.

All endpoints run as the logged-in user: DocType permissions and the role checks below apply.
"""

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
		frappe.throw(_("No Guest Pass found for {0}").format(frappe.bold(ref)), frappe.DoesNotExistError)
	return name


def pass_summary(name: str) -> dict:
	doc = frappe.get_doc("Guest Pass", name)
	doc.check_permission("read")
	return {
		"name": doc.name,
		"guest_name": doc.guest_name,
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
]


def _agg(doctype, filters, field=None):
	"""Sum of `field` (or a count) over the rows the current user may read."""
	if field:
		rows = frappe.get_list(doctype, filters=filters, fields=[{"SUM": field, "as": "v"}])
		return flt(rows[0].v) if rows else 0.0
	return float(len(frappe.get_list(doctype, filters=filters, pluck="name", limit=100000)))


# KPI catalogue: key -> label, icon, doctype, value field (None = count), date field, period, extra filters, route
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
	"awaiting_approval": ("Awaiting approval", "clipboard-list", "Material Request", None, None, None,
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
ALL_ATTENTION = ["approvals", "indents", "pos_to_receive", "draft_sales", "draft_pos", "open_shifts"]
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


ALL_PANELS = ["outlets", "notices", "items", "stock", "shifts"]
ALL_LINKS = ["Sales Invoices", "Point of Sale", "Customers", "Outlet Sales & Collection", "Night Audit", "Guest Passes",
	"Package Redemptions", "Package Plans", "Outlets", "Purchase Requisitions", "Purchase Orders", "Goods Receipts (GRN)",
	"Suppliers", "GRN Register", "Material Indents", "Issue Vouchers", "Items", "Stock Balance", "Indent Register",
	"Payment Entries", "Journal Entries", "Accounts Receivable", "Accounts Payable", "General Ledger", "Users",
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
	"""Extra filters that keep an outlet-scoped user to their own outlet(s) and their own requests."""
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
def home_summary() -> dict:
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

	kpis = []
	for key in profile["kpis"]:
		if len(kpis) == 6:
			break
		label, icon, doctype, field, date_field, period, extra, route = KPI_DEFS[key]
		if not frappe.has_permission(doctype, "read"):
			continue
		if "workflow_state" in extra and not frappe.get_meta(doctype).has_field("workflow_state"):
			continue
		base = {k: v for k, v in {"docstatus": 1, **extra, **_scope(doctype, profile)}.items() if v is not None}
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
			"compare": cmp_label, "currency": currency if field and doctype not in ("User",) else None, "route": route})

	trend = None
	for tkey in profile["trends"]:
		title, sub, doctype, date_field, field, extra, submitted = TRENDS[tkey]
		if not frappe.has_permission(doctype, "read"):
			continue
		start = add_days(t, -13)
		filters = {**extra, **_scope(doctype, profile), date_field: [">=", str(start)]}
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
		days = [add_days(start, i) for i in range(14)]
		trend = {"title": title, "sub": sub + (" · your outlet" if profile.get("outlet_scoped") else ""),
			"doctype": doctype, "date_field": date_field, "scope": _scope(doctype, profile),
			"labels": [getdate(d).strftime("%d %b") for d in days], "dates": [str(getdate(d)) for d in days],
			"values": [by_day.get(getdate(d), 0) for d in days], "currency": currency if field else None}
		break

	attention = []
	for key in profile["attention"]:
		label, doctype, filters, route = ATTENTION_KEYS[key]
		if not frappe.has_permission(doctype, "read"):
			continue
		if "workflow_state" in filters and not frappe.get_meta(doctype).has_field("workflow_state"):
			continue
		count = len(frappe.get_list(doctype, filters={**filters, **_scope(doctype, profile)}, pluck="name", limit=1000))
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
def home_tab(tab: str) -> dict:
	"""Live cards and chart data for one home-screen tab, evaluated with the user's own permissions.

	Department tabs reuse the department dashboard's Number Cards and Dashboard Charts in the same
	order and widths, so the home screen and the dashboards always agree."""
	import json

	from frappe.desk.doctype.dashboard_chart.dashboard_chart import get as chart_get
	from frappe.desk.doctype.number_card.number_card import get_result

	spec = next((t for t in HOME_TABS if t[0] == tab), None)
	if not spec:
		frappe.throw(_("Unknown tab"))
	_key, _label, ws_name, gate = spec
	if tab not in get_profile()["tabs"] or (gate and not frappe.has_permission(gate, "read")):
		raise frappe.PermissionError

	card_names, chart_cols = [], []
	if ws_name:
		ws = frappe.get_cached_doc("Workspace", ws_name)  # layout only; data below honours permissions
		by_card = {r.label: r.number_card_name for r in ws.number_cards}
		by_chart = {r.label: r.chart_name for r in ws.charts}
		for block in json.loads(ws.content or "[]"):
			data = block.get("data") or {}
			if block.get("type") == "number_card" and data.get("number_card_name") in by_card:
				card_names.append(by_card[data["number_card_name"]])
			elif block.get("type") == "chart" and data.get("chart_name") in by_chart:
				chart_cols.append((by_chart[data["chart_name"]], int(data.get("col") or 6)))
	else:
		chart_cols = list(get_profile()["charts"])

	cards = []
	for name in card_names:
		doc = frappe.get_cached_doc("Number Card", name)
		if not frappe.has_permission(doc.document_type, "read"):
			continue
		try:
			value = get_result(doc.as_dict(), doc.filters_json)
		except frappe.PermissionError:
			frappe.clear_last_message()
			continue
		cards.append({"name": doc.name, "label": doc.label.removeprefix("BD "), "value": value, "color": doc.color,
			"currency": doc.currency if doc.function in ("Sum", "Average") else None})

	charts = []
	for name, col in chart_cols:
		if not frappe.db.exists("Dashboard Chart", name):
			continue
		doc = frappe.get_doc("Dashboard Chart", name)
		if not frappe.has_permission("Dashboard Chart", doc=doc):
			continue
		try:
			# no_cache: Frappe caches chart data per chart, not per user, so always compute live here
			data = chart_get(chart=doc.as_dict(), no_cache=1)
		except frappe.PermissionError:
			frappe.clear_last_message()
			continue
		options = frappe.parse_json(doc.custom_options) if doc.custom_options else {}
		charts.append({"name": name, "title": name.removeprefix("BD "), "type": doc.type, "col": col, "color": doc.color,
			"colors": options.get("colors"), "currency": doc.currency, "timeseries": doc.timeseries,
			"time_interval": doc.time_interval, "data": data or {}})
	return {"cards": cards, "charts": charts}


@frappe.whitelist()
def home_operations(period: str = "today") -> dict:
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
	profile = get_profile()
	panels = set(profile["panels"])
	scoped = profile.get("outlet_scoped")
	mine = user_outlets() if scoped else None
	out = {"period": "today" if period == "today" else "month", "outlets": None, "top_items": None,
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

		item_filters = [["Sales Invoice", "docstatus", "=", 1], ["Sales Invoice", "posting_date", ">=", month_start]]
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
def card_drill(card_name: str) -> dict:
	"""Where a click on a Number Card should go: its doctype list with the card's filters."""
	doc = frappe.get_doc("Number Card", card_name)
	if not frappe.has_permission(doc.document_type, "read"):
		raise frappe.PermissionError
	return {"doctype": doc.document_type, "route_options": _route_options(frappe.parse_json(doc.filters_json), doc.document_type)}


@frappe.whitelist()
def chart_drill(chart_name: str, index: int | None = None) -> dict:
	"""Where a click on a Dashboard Chart should go.

	Without `index`: the list behind the chart with the chart's filters. With `index` (the bar,
	point or slice clicked): the same list narrowed to that group or that period."""
	from frappe.desk.doctype.dashboard_chart.dashboard_chart import get as chart_get
	from frappe.utils import add_days, get_first_day, get_quarter_start, get_year_start, getdate

	doc = frappe.get_doc("Dashboard Chart", chart_name)
	if not frappe.has_permission("Dashboard Chart", doc=doc):
		raise frappe.PermissionError
	doctype = doc.parent_document_type or doc.document_type
	opts = _route_options(frappe.parse_json(doc.filters_json or "[]"), doctype)

	if index is not None and doc.chart_type in ("Group By", "Sum", "Count", "Average"):
		data = chart_get(chart=doc.as_dict(), no_cache=1) or {}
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
				end = getdate(label)
				start = {"Daily": end, "Weekly": add_days(end, -6), "Monthly": get_first_day(end),
					"Quarterly": get_quarter_start(end), "Yearly": get_year_start(end)}.get(doc.time_interval, end)
				opts[doc.based_on] = [["between", [str(start), str(end)]]]
	return {"doctype": doctype, "route_options": opts}
