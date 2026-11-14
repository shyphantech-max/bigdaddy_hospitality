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


# key, label, icon, doctype, value field (None = count), date field, period, route
HOME_KPIS = [
	("sales_today", "Sales today", "indian-rupee", "Sales Invoice", "base_grand_total", "posting_date", "day",
		"/desk/sales-invoice"),
	("bills_today", "Bills today", "receipt-text", "Sales Invoice", None, "posting_date", "day", "/desk/sales-invoice"),
	("passes_today", "Guest passes today", "ticket", "Guest Pass", None, "visit_date", "day", "/desk/guest-pass"),
	("sales_month", "Sales this month", "chart-line", "Sales Invoice", "base_grand_total", "posting_date", "month",
		"/desk/sales-invoice"),
	("purchases_month", "Purchases this month", "shopping-cart", "Purchase Order", "base_grand_total",
		"transaction_date", "month", "/desk/purchase-order"),
	("receivables", "Receivables", "hand-coins", "Sales Invoice", "outstanding_amount", None, None,
		"/desk/query-report/Accounts Receivable"),
]

# doctype, title field shown, status field, route segment
RECENT_SOURCES = [
	("Sales Invoice", "customer_name", "status"),
	("Purchase Order", "supplier_name", "status"),
	("Material Request", "material_request_type", "status"),
	("Stock Entry", "stock_entry_type", "docstatus"),
	("Purchase Receipt", "supplier_name", "status"),
	("Guest Pass", "guest_name", "status"),
	("Payment Entry", "party_name", "status"),
]


@frappe.whitelist()
def home_summary() -> dict:
	"""Everything the home screen shows, evaluated now with the signed-in user's permissions.

	kpis: today / this month with the previous day / month for comparison; trend: submitted sales
	per day for 14 days; attention: open items needing action plus the user's open tasks; recent:
	latest documents the user may read. Nothing is stored or hard-coded."""
	from frappe.utils import add_days, add_months, get_first_day, get_last_day, getdate, today

	t = getdate(today())
	periods = {
		"day": ((t, t), (add_days(t, -1), add_days(t, -1)), "vs yesterday"),
		"month": ((get_first_day(t), t), (get_first_day(add_months(t, -1)), add_months(t, -1)), "vs last month"),
	}
	currency = frappe.db.get_default("currency") or "INR"

	kpis = []
	for key, label, icon, doctype, field, date_field, period, route in HOME_KPIS:
		if not frappe.has_permission(doctype, "read"):
			continue
		base = {"docstatus": 1}
		if key == "receivables":
			base["outstanding_amount"] = [">", 0]
		if date_field:
			(cur, prev, cmp_label) = periods[period]
			value = _agg(doctype, {**base, date_field: ["between", list(cur)]}, field)
			previous = _agg(doctype, {**base, date_field: ["between", list(prev)]}, field)
		else:
			value, previous, cmp_label = _agg(doctype, base, field), None, None
		kpis.append({"key": key, "label": label, "icon": icon, "value": value, "previous": previous,
			"compare": cmp_label, "currency": currency if field else None, "route": route})

	trend = None
	if frappe.has_permission("Sales Invoice", "read"):
		start = add_days(t, -13)
		rows = frappe.get_list("Sales Invoice", filters={"docstatus": 1, "posting_date": [">=", start]},
			fields=["posting_date", {"SUM": "base_grand_total", "as": "total"}], group_by="posting_date")
		by_day = {getdate(r.posting_date): flt(r.total) for r in rows}
		days = [add_days(start, i) for i in range(14)]
		trend = {"labels": [getdate(d).strftime("%d %b") for d in days], "dates": [str(getdate(d)) for d in days],
			"values": [by_day.get(getdate(d), 0) for d in days], "currency": currency}

	attention = []
	for label, doctype, filters, route in ATTENTION:
		if not frappe.has_permission(doctype, "read"):
			continue
		if "workflow_state" in filters and not frappe.get_meta(doctype).has_field("workflow_state"):
			continue
		count = len(frappe.get_list(doctype, filters=filters, pluck="name", limit=1000))
		if count:
			attention.append({"label": label, "count": count, "route": route})
	tasks = frappe.db.count("ToDo", {"allocated_to": frappe.session.user, "status": "Open"})
	if tasks:
		attention.append({"label": "My open tasks", "count": tasks, "route": "/desk/todo?status=Open"})

	recent = []
	for doctype, title_field, status_field in RECENT_SOURCES:
		if not frappe.has_permission(doctype, "read"):
			continue
		meta = frappe.get_meta(doctype)
		fields = ["name", "modified", "docstatus"]
		fields += [f for f in (title_field, status_field) if f != "docstatus" and meta.has_field(f)]
		for r in frappe.get_list(doctype, fields=fields, order_by="modified desc", limit=4):
			status = r.get(status_field) if status_field != "docstatus" else None
			status = status or {0: "Draft", 1: "Submitted", 2: "Cancelled"}.get(r.docstatus)
			recent.append({"doctype": doctype, "name": r.name, "title": r.get(title_field) or "",
				"status": status, "modified": str(r.modified)})
	recent.sort(key=lambda x: x["modified"], reverse=True)

	return {"kpis": kpis, "trend": trend, "attention": attention, "recent": recent[:8]}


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
	return [{"key": k, "label": label} for k, label, ws, gate in HOME_TABS
		if not gate or (frappe.db.exists("Workspace", ws) and frappe.has_permission(gate, "read"))]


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
	if gate and not frappe.has_permission(gate, "read"):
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
		chart_cols = list(OVERVIEW_TAB_CHARTS)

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
	out = {"period": "today" if period == "today" else "month", "outlets": None, "top_items": None,
		"low_stock": None, "shifts": None, "notices": None, "can_post_notice": frappe.has_permission("Note", "create")}

	if frappe.has_permission("Sales Invoice", "read"):
		rows = frappe.get_list("Sales Invoice",
			filters={"docstatus": 1, "posting_date": ["between", [start, t]], "bd_outlet": ["is", "set"]},
			fields=["bd_outlet", {"COUNT": "name", "as": "bills"}, {"SUM": "base_grand_total", "as": "sales"}],
			group_by="bd_outlet")
		by_outlet = {r.bd_outlet: r for r in rows}
		names = frappe.get_all("Outlet", filters={"is_active": 1}, pluck="name", order_by="name asc")
		outlets = []
		for name in sorted(set(names) | set(by_outlet)):
			r = by_outlet.get(name)
			bills, sales = (int(r.bills), flt(r.sales)) if r else (0, 0.0)
			outlets.append({"outlet": name, "bills": bills, "sales": sales, "avg": sales / bills if bills else 0.0})
		outlets.sort(key=lambda x: (-x["sales"], x["outlet"]))
		out["outlets"] = outlets

		out["top_items"] = [
			{"item": r.item_name or r.item_code, "code": r.item_code, "qty": flt(r.qty), "amount": flt(r.amount)}
			for r in frappe.get_list("Sales Invoice Item", parent_doctype="Sales Invoice",
				filters=[["Sales Invoice", "docstatus", "=", 1], ["Sales Invoice", "posting_date", ">=", month_start]],
				fields=["item_code", "item_name", {"SUM": "qty", "as": "qty"}, {"SUM": "base_net_amount", "as": "amount"}],
				group_by="item_code", order_by="amount desc", limit=6)
		]

	if frappe.has_permission("Bin", "read") and frappe.has_permission("Item", "read"):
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

	if frappe.has_permission("POS Opening Entry", "read"):
		out["shifts"] = [{"user": frappe.utils.get_fullname(r.user), "counter": r.pos_profile, "since": str(r.period_start_date),
			"name": r.name} for r in frappe.get_list("POS Opening Entry",
				filters={"docstatus": 1, "status": "Open"}, fields=["name", "user", "pos_profile", "period_start_date"],
				order_by="period_start_date desc", limit=8)]

	if frappe.has_permission("Note", "read"):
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
