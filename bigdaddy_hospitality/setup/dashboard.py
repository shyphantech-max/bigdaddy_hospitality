"""Management dashboard for Administrator / GM.

Everything here is an ordinary database record (Number Card, Dashboard Chart, Workspace) that
queries live transactions every time it is viewed. Nothing is hard-coded, so migrated or newly
entered data appears as soon as it is saved. Records are created only when missing, so edits made
in the UI (Customize on the workspace, or editing a card) survive later migrations. Pass
force=True to rebuild them from this definition.

The page is laid out in department sections; each section has its own KPI tiles and charts.
"""

import json

import frappe

MODULE = "Big Daddy Hospitality"
WORKSPACE = "Management Dashboard"
# who sees the workspace: GM and Finance Head hold Analytics; IT/Administrator hold System Manager
WORKSPACE_ROLES = ["System Manager", "Analytics"]
# each department head opens their own dashboard too (client, 30 Nov: the Purchase Head could not open it);
# the cards and charts still show only what the user's own permissions allow
DASHBOARD_ROLES = {
	"Purchase Dashboard": ["BD Purchase Head", "Purchase Manager"],
	"Stores Dashboard": ["BD Store Head", "Stock Manager"],
	"Finance Dashboard": ["Accounts Manager", "BD Finance Approver"],
	"Sales Dashboard": ["Sales Manager"],
}

# brand palette for pie / donut charts (Frappe's default is a single blue family)
BRAND_COLORS = json.dumps({"colors": ["#452f78", "#d3ad3c", "#a24eea", "#2e86c1", "#1e8449", "#e67e22",
	"#c0392b", "#7f8c8d", "#16a085", "#8e44ad"]})

# child-table charts fail the plain doctype read check, so they are opened to these roles
SALES_ROLES = ["Accounts Manager", "Accounts User", "Sales Manager", "Analytics"]
BUY_ROLES = ["Purchase Manager", "Purchase User", "Accounts Manager", "Analytics"]
STOCK_ROLES = ["Stock Manager", "Stock User", "Analytics"]

SUBMITTED = ["docstatus", "=", 1]
INDENT_TYPES = ["material_request_type", "in", ["Material Transfer", "Material Issue"]]

PURPLE, GOLD, VIOLET, BLUE, GREEN, ORANGE, RED, MAROON = (
	"#452f78", "#b8901f", "#8e44ad", "#2e86c1", "#1e8449", "#e67e22", "#c0392b", "#7b241c")


def _f(doctype, *conds):
	return json.dumps([[doctype, *c] for c in conds])


def _this(field, span="this month"):
	return [field, "Timespan", span]


def _card(label, doctype, fn, field, filters, color):
	return dict(label=label, doctype=doctype, fn=fn, field=field, filters=filters, color=color)


def _chart(name, col, roles=None, **kw):
	return dict(name=name, col=col, roles=roles, kw=kw)


def _sections(vat_account):
	si, pe, po = "Sales Invoice", "Payment Entry", "Purchase Order"
	sales_cards = [
		_card("BD Sales Today", si, "Sum", "grand_total", _f(si, SUBMITTED, _this("posting_date", "today")), PURPLE),
		_card("BD Sales This Month", si, "Sum", "grand_total", _f(si, SUBMITTED, _this("posting_date")), PURPLE),
		_card("BD Sales This Year", si, "Sum", "grand_total", _f(si, SUBMITTED, _this("posting_date", "this year")),
			PURPLE),
		_card("BD Bills Today", si, "Count", None, _f(si, SUBMITTED, _this("posting_date", "today")), VIOLET),
		_card("BD Average Bill This Month", si, "Average", "grand_total", _f(si, SUBMITTED, _this("posting_date")),
			VIOLET),
		_card("BD Open POS Shifts", "POS Opening Entry", "Count", None,
			_f("POS Opening Entry", SUBMITTED, ["status", "=", "Open"]), ORANGE),
		_card("BD Cancelled Bills This Month", si, "Count", None, _f(si, ["docstatus", "=", 2], _this("posting_date")),
			RED),
	]
	if vat_account:
		sales_cards.append(_card("BD Goa VAT This Month", "GL Entry", "Sum", "credit",
			_f("GL Entry", ["account", "=", vat_account], ["is_cancelled", "=", 0], _this("posting_date")), MAROON))

	month = _f(si, SUBMITTED, _this("posting_date"))
	sales_charts = [
		_chart("BD Daily Sales", 12, chart_type="Sum", document_type=si, based_on="posting_date",
			value_based_on="grand_total", timeseries=1, timespan="Last Month", time_interval="Daily", type="Line",
			color=PURPLE, filters_json=_f(si, SUBMITTED)),
		_chart("BD Sales by Outlet", 6, chart_type="Group By", document_type=si, group_by_based_on="bd_outlet",
			group_by_type="Sum", aggregate_function_based_on="grand_total", number_of_groups=10, type="Bar",
			color=PURPLE, filters_json=_f(si, SUBMITTED, ["bd_outlet", "is", "set"], _this("posting_date"))),
		_chart("BD Collections by Payment Mode", 6, SALES_ROLES, chart_type="Group By",
			document_type="Sales Invoice Payment", parent_document_type=si, group_by_based_on="mode_of_payment",
			group_by_type="Sum", aggregate_function_based_on="amount", number_of_groups=8, type="Donut",
			filters_json=month),
		_chart("BD Top Selling Items", 6, SALES_ROLES, chart_type="Group By", document_type="Sales Invoice Item",
			parent_document_type=si, group_by_based_on="item_code", group_by_type="Sum",
			aggregate_function_based_on="base_net_amount", number_of_groups=10, type="Bar", color=GOLD,
			filters_json=month),
		_chart("BD Sales by Item Group", 6, SALES_ROLES, chart_type="Group By", document_type="Sales Invoice Item",
			parent_document_type=si, group_by_based_on="item_group", group_by_type="Sum",
			aggregate_function_based_on="base_net_amount", number_of_groups=8, type="Donut", filters_json=month),
		_chart("BD Top Customers", 6, chart_type="Group By", document_type=si, group_by_based_on="customer",
			group_by_type="Sum", aggregate_function_based_on="grand_total", number_of_groups=10, type="Bar",
			color=VIOLET, filters_json=_f(si, SUBMITTED, _this("posting_date", "this year"))),
		_chart("BD Sales by Counter", 6, chart_type="Group By", document_type=si, group_by_based_on="pos_profile",
			group_by_type="Sum", aggregate_function_based_on="grand_total", number_of_groups=10, type="Pie",
			filters_json=_f(si, SUBMITTED, ["pos_profile", "is", "set"], _this("posting_date"))),
		_chart("BD Monthly Sales", 12, chart_type="Sum", document_type=si, based_on="posting_date",
			value_based_on="grand_total", timeseries=1, timespan="Last Year", time_interval="Monthly", type="Bar",
			color=PURPLE, filters_json=_f(si, SUBMITTED)),
	]

	finance_cards = [
		_card("BD Receivables", si, "Sum", "outstanding_amount", _f(si, SUBMITTED, ["outstanding_amount", ">", 0]),
			ORANGE),
		_card("BD Payables", "Purchase Invoice", "Sum", "outstanding_amount",
			_f("Purchase Invoice", SUBMITTED, ["outstanding_amount", ">", 0]), RED),
		_card("BD Payments Received This Month", pe, "Sum", "base_received_amount",
			_f(pe, SUBMITTED, ["payment_type", "=", "Receive"], _this("posting_date")), GREEN),
		_card("BD Payments Made This Month", pe, "Sum", "base_paid_amount",
			_f(pe, SUBMITTED, ["payment_type", "=", "Pay"], _this("posting_date")), BLUE),
	]
	finance_charts = [
		_chart("BD Receivables by Customer", 6, chart_type="Group By", document_type=si,
			group_by_based_on="customer", group_by_type="Sum", aggregate_function_based_on="outstanding_amount",
			number_of_groups=10, type="Bar", color=ORANGE, filters_json=_f(si, SUBMITTED, ["outstanding_amount", ">", 0])),
		_chart("BD Payables by Supplier", 6, chart_type="Group By", document_type="Purchase Invoice",
			group_by_based_on="supplier", group_by_type="Sum", aggregate_function_based_on="outstanding_amount",
			number_of_groups=10, type="Bar", color=RED,
			filters_json=_f("Purchase Invoice", SUBMITTED, ["outstanding_amount", ">", 0])),
		_chart("BD Payments Received by Mode", 6, chart_type="Group By", document_type=pe,
			group_by_based_on="mode_of_payment", group_by_type="Sum", aggregate_function_based_on="base_received_amount",
			number_of_groups=8, type="Donut",
			filters_json=_f(pe, SUBMITTED, ["payment_type", "=", "Receive"], ["mode_of_payment", "is", "set"],
				_this("posting_date"))),
		_chart("BD Payments Made by Mode", 6, chart_type="Group By", document_type=pe,
			group_by_based_on="mode_of_payment", group_by_type="Sum", aggregate_function_based_on="base_paid_amount",
			number_of_groups=8, type="Donut",
			filters_json=_f(pe, SUBMITTED, ["payment_type", "=", "Pay"], ["mode_of_payment", "is", "set"],
				_this("posting_date"))),
	]

	buying_cards = [
		_card("BD Purchases This Month", po, "Sum", "grand_total", _f(po, SUBMITTED, _this("transaction_date")), BLUE),
		_card("BD POs To Receive", po, "Count", None,
			_f(po, SUBMITTED, ["status", "in", ["To Receive and Bill", "To Receive"]]), BLUE),
		_card("BD Requisitions Awaiting Approval", "Material Request", "Count", None,
			_f("Material Request", ["workflow_state", "=", "Pending Approval"]), GOLD),
		_card("BD Goods Received This Month", "Purchase Receipt", "Sum", "grand_total",
			_f("Purchase Receipt", SUBMITTED, _this("posting_date")), GREEN),
	]
	buying_charts = [
		_chart("BD Monthly Purchases", 12, chart_type="Sum", document_type=po, based_on="transaction_date",
			value_based_on="grand_total", timeseries=1, timespan="Last Year", time_interval="Monthly", type="Bar",
			color=BLUE, filters_json=_f(po, SUBMITTED)),
		_chart("BD Purchase by Supplier", 6, chart_type="Group By", document_type=po, group_by_based_on="supplier",
			group_by_type="Sum", aggregate_function_based_on="grand_total", number_of_groups=8, type="Bar",
			color=BLUE, filters_json=_f(po, SUBMITTED, _this("transaction_date", "this year"))),
		_chart("BD Purchase Orders by Status", 6, chart_type="Group By", document_type=po,
			group_by_based_on="status", group_by_type="Count", type="Donut", filters_json=_f(po, SUBMITTED)),
		_chart("BD Purchase by Item Group", 6, BUY_ROLES, chart_type="Group By", document_type="Purchase Order Item",
			parent_document_type=po, group_by_based_on="item_group", group_by_type="Sum",
			aggregate_function_based_on="base_amount", number_of_groups=8, type="Pie",
			filters_json=_f(po, SUBMITTED, _this("transaction_date", "this year"))),
		_chart("BD Monthly Goods Received", 6, chart_type="Sum", document_type="Purchase Receipt",
			based_on="posting_date", value_based_on="grand_total", timeseries=1, timespan="Last Year",
			time_interval="Monthly", type="Bar", color=GREEN, filters_json=_f("Purchase Receipt", SUBMITTED)),
	]

	se = "Stock Entry"
	stores_cards = [
		_card("BD Stock Value", "Bin", "Sum", "stock_value", _f("Bin", ["actual_qty", ">", 0]), GREEN),
		_card("BD Open Indents", "Material Request", "Count", None,
			_f("Material Request", SUBMITTED, INDENT_TYPES, ["status", "in", ["Pending", "Partially Ordered"]]), GOLD),
		_card("BD Issue Vouchers This Month", se, "Count", None,
			_f(se, SUBMITTED, ["purpose", "in", ["Material Transfer", "Material Issue"]], _this("posting_date")), BLUE),
		_card("BD Stock Items", "Item", "Count", None, _f("Item", ["is_stock_item", "=", 1], ["disabled", "=", 0]),
			VIOLET),
	]
	stores_charts = [
		_chart("BD Stock Value by Location", 12, chart_type="Group By", document_type="Bin",
			group_by_based_on="warehouse", group_by_type="Sum", aggregate_function_based_on="stock_value",
			number_of_groups=12, type="Bar", color=GREEN, filters_json=_f("Bin", ["actual_qty", ">", 0])),
		_chart("BD Stock Issued to Locations", 6, STOCK_ROLES, chart_type="Group By",
			document_type="Stock Entry Detail", parent_document_type=se, group_by_based_on="t_warehouse",
			group_by_type="Sum", aggregate_function_based_on="amount", number_of_groups=10, type="Bar", color=BLUE,
			filters_json=_f(se, SUBMITTED, ["purpose", "=", "Material Transfer"], _this("posting_date"))),
		_chart("BD Indents by Department", 6, chart_type="Group By", document_type="Material Request",
			group_by_based_on="bd_department", group_by_type="Count", number_of_groups=10, type="Bar", color=GOLD,
			filters_json=_f("Material Request", INDENT_TYPES, SUBMITTED)),
		_chart("BD Indents by Status", 6, chart_type="Group By", document_type="Material Request",
			group_by_based_on="status", group_by_type="Count", type="Pie",
			filters_json=_f("Material Request", INDENT_TYPES, ["docstatus", "<", 2])),
		_chart("BD Requests by Type", 6, chart_type="Group By", document_type="Material Request",
			group_by_based_on="material_request_type", group_by_type="Count", type="Donut",
			filters_json=_f("Material Request", ["docstatus", "<", 2])),
		_chart("BD Daily Stock Movements", 12, chart_type="Count", document_type=se, based_on="posting_date",
			timeseries=1, timespan="Last Month", time_interval="Daily", type="Bar", color=BLUE,
			filters_json=_f(se, SUBMITTED)),
	]

	gp, pr = "Guest Pass", "Package Redemption"
	front_cards = [
		_card("BD Guest Passes Today", gp, "Count", None, _f(gp, SUBMITTED, _this("visit_date", "today")), VIOLET),
		_card("BD Checked In Today", gp, "Count", None,
			_f(gp, SUBMITTED, ["status", "=", "Checked In"], _this("visit_date", "today")), GREEN),
		_card("BD Redemptions Today", pr, "Count", None, _f(pr, SUBMITTED, _this("redeemed_at", "today")), GOLD),
		_card("BD Guest Pass Revenue This Month", gp, "Sum", "amount", _f(gp, SUBMITTED, _this("visit_date")), VIOLET),
		_card("BD Guest Passes This Month", gp, "Count", None, _f(gp, SUBMITTED, _this("visit_date")), VIOLET),
		_card("BD Customers", "Customer", "Count", None, _f("Customer", ["disabled", "=", 0]), BLUE),
		_card("BD Daddys Club Members", "Customer", "Count", None,
			_f("Customer", ["disabled", "=", 0], ["bd_club_membership_no", "is", "set"]), GOLD),
		_card("BD Expired Passes This Month", gp, "Count", None,
			_f(gp, ["status", "=", "Expired"], _this("visit_date")), RED),
	]
	front_charts = [
		_chart("BD Daily Guest Pass Revenue", 12, chart_type="Sum", document_type=gp, based_on="visit_date",
			value_based_on="amount", timeseries=1, timespan="Last Month", time_interval="Daily", type="Line",
			color=VIOLET, filters_json=_f(gp, SUBMITTED)),
		_chart("BD Guest Passes by Package", 6, chart_type="Group By", document_type=gp,
			group_by_based_on="package_plan", group_by_type="Count", number_of_groups=10, type="Donut",
			filters_json=_f(gp, SUBMITTED, _this("visit_date"))),
		_chart("BD Guest Passes by Channel", 6, chart_type="Group By", document_type=gp,
			group_by_based_on="booking_channel", group_by_type="Count", type="Pie",
			filters_json=_f(gp, SUBMITTED, _this("visit_date"))),
		_chart("BD Guest Pass Status", 6, chart_type="Group By", document_type=gp, group_by_based_on="status",
			group_by_type="Count", type="Donut", filters_json=_f(gp, ["docstatus", "<", 2], _this("visit_date"))),
		_chart("BD Redemptions by Outlet", 6, chart_type="Group By", document_type=pr, group_by_based_on="outlet",
			group_by_type="Count", number_of_groups=10, type="Bar", color=GOLD,
			filters_json=_f(pr, SUBMITTED, _this("redeemed_at"))),
		_chart("BD Monthly Guest Passes", 12, chart_type="Count", document_type=gp, based_on="visit_date",
			timeseries=1, timespan="Last Year", time_interval="Monthly", type="Bar", color=VIOLET,
			filters_json=_f(gp, SUBMITTED)),
	]

	return [
		("Sales & Outlets", sales_cards, sales_charts),
		("Finance", finance_cards, finance_charts),
		("Purchasing", buying_cards, buying_charts),
		("Stores & Indents", stores_cards, stores_charts),
		("Front Office & Guest Passes", front_cards, front_charts),
	]


def _upsert(doctype, name, values, force):
	if frappe.db.exists(doctype, name):
		if not force:
			return name
		doc = frappe.get_doc(doctype, name)
		for table in ("roles",):
			if table in values:
				doc.set(table, [])
		doc.update(values)
		doc.save(ignore_permissions=True)
		return name
	doc = frappe.get_doc({"doctype": doctype, **values})
	doc.insert(ignore_permissions=True)
	return doc.name


def _has_field(doctype, fieldname):
	return bool(frappe.get_meta(doctype).get_field(fieldname))


def setup_management_dashboard(company: str | None = None, force: bool = False) -> dict:
	company = company or frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {})
	vat_account = frappe.db.get_value("Account", {"company": company, "account_name": "Goa State VAT"})
	currency = frappe.db.get_value("Company", company, "default_currency") or "INR"

	layout = []  # (title, [card names], [(chart name, col)])
	all_cards, all_charts = [], []
	for title, cards, charts in _sections(vat_account):
		card_names, chart_cols = [], []
		for c in cards:
			if c["field"] and not _has_field(c["doctype"], c["field"]):
				continue
			values = dict(label=c["label"], type="Document Type", document_type=c["doctype"], function=c["fn"],
				aggregate_function_based_on=c["field"], filters_json=c["filters"], color=c["color"], is_public=1,
				is_standard=0, module=MODULE, show_percentage_stats=0, show_full_number=1)
			if c["fn"] in ("Sum", "Average"):
				values["currency"] = currency
			card_names.append(_upsert("Number Card", c["label"], values, force))
		for ch in charts:
			kw = ch["kw"]
			field = kw.get("group_by_based_on")
			if field and not _has_field(kw["document_type"], field):
				continue  # e.g. a custom field not yet created on this site
			values = dict(chart_name=ch["name"], is_public=1, is_standard=0, module=MODULE, **kw)
			if ch["roles"]:
				values["roles"] = [{"role": r} for r in ch["roles"]]
			if kw.get("type") in ("Pie", "Donut", "Percentage"):
				values["custom_options"] = BRAND_COLORS
			money = kw.get("value_based_on") or kw.get("aggregate_function_based_on")
			if money and kw["document_type"] != "Material Request":
				values["currency"] = currency
			name = _upsert("Dashboard Chart", ch["name"], values, force)
			if "currency" not in values:  # counts, not money: drop the INR default the doctype applies
				frappe.db.set_value("Dashboard Chart", name, "currency", None, update_modified=False)
			chart_cols.append((name, ch["col"]))
		layout.append((title, card_names, chart_cols))
		all_cards += card_names
		all_charts += [n for n, _ in chart_cols]

	_upsert_tabs_block(force)
	dashboards = [_upsert_workspace(name, content, force) for name, content in _dashboards(layout)]
	sync_sidebar()
	frappe.db.commit()
	return {"workspace": WORKSPACE, "dashboards": dashboards, "number_cards": all_cards, "charts": all_charts}


def _label(name):
	# workspace blocks find their widget by the child-table label, so content and tables share this
	return name.removeprefix("BD ")


def _header(text):
	return {"type": "header", "data": {"text": f'<span class="h4"><b>{text}</b></span>', "col": 12}}


# One page per tab. "Overview" is the Management Dashboard itself (the sidebar link); the others
# reuse the same live cards and charts, one department each.
DASHBOARDS = [
	# workspace name, tab label, section title (None = overview), report shortcuts
	(WORKSPACE, "Overview", None, ["BD Outlet Sales and Collection", "BD Night Audit", "BD Indent Register",
		"BD Stock Movement", "BD GRN Register", "Accounts Receivable", "Accounts Payable", "Stock Balance"]),
	("Sales Dashboard", "Sales & Outlets", "Sales & Outlets",
		["BD Outlet Sales and Collection", "BD Night Audit", "Sales Payment Summary", "Sales Register"]),
	("Finance Dashboard", "Finance", "Finance",
		["Accounts Receivable", "Accounts Payable", "General Ledger", "Profit and Loss Statement"]),
	("Purchase Dashboard", "Purchasing", "Purchasing",
		["BD GRN Register", "Purchase Order Analysis", "Requested Items To Order and Receive", "Purchase Register"]),
	("Stores Dashboard", "Stores & Indents", "Stores & Indents",
		["BD Indent Register", "BD Stock Movement", "Stock Balance", "Stock Ledger"]),
	("Front Office Dashboard", "Front Office", "Front Office & Guest Passes", []),
]
OVERVIEW_CARDS = ["BD Sales Today", "BD Sales This Month", "BD Receivables", "BD Payables",
	"BD Purchases This Month", "BD Stock Value", "BD Open Indents", "BD Guest Passes Today"]
OVERVIEW_CHARTS = [("BD Daily Sales", 12), ("BD Sales by Outlet", 6), ("BD Collections by Payment Mode", 6),
	("BD Monthly Purchases", 6), ("BD Stock Value by Location", 6), ("BD Daily Guest Pass Revenue", 12)]
TABS_BLOCK = "BD Dashboard Tabs"


def _dashboards(layout):
	"""Yield (workspace name, content dict) for every tab."""
	sections = {title: (cards, charts) for title, cards, charts in layout}
	every_card = {c for cards, _ in sections.values() for c in cards}
	every_chart = {n for _, charts in sections.values() for n, _ in charts}
	for name, _tab, section, reports in DASHBOARDS:
		if section is None:
			groups = [("Key figures", [c for c in OVERVIEW_CARDS if c in every_card],
				[(n, col) for n, col in OVERVIEW_CHARTS if n in every_chart])]
		else:
			cards, charts = sections.get(section, ([], []))
			groups = [("Key figures", cards, charts)]
		yield name, {"groups": groups, "reports": [r for r in reports if frappe.db.exists("Report", r)]}


def _block(kind, key, name, col):
	return {"type": kind, "data": {key: _label(name), "col": col}}


def _layout(content):
	blocks = [{"type": "custom_block", "data": {"custom_block_name": _label(TABS_BLOCK), "col": 12}}]
	for title, cards, charts in content["groups"]:
		blocks += [_block("number_card", "number_card_name", c, 3) for c in cards]
		blocks += [_block("chart", "chart_name", n, col) for n, col in charts]
	if content["reports"]:
		blocks.append(_header("Reports"))
		blocks += [{"type": "shortcut", "data": {"shortcut_name": r, "col": 3}} for r in content["reports"]]
	for i, b in enumerate(blocks):
		b["id"] = f"bdmgmt{i:03d}"
	return blocks


def _upsert_workspace(name, content, force):
	if frappe.db.exists("Workspace", name) and not force:
		return name
	cards = [c for _, cs, _ in content["groups"] for c in cs]
	charts = [n for _, _, chs in content["groups"] for n, _ in chs]
	values = dict(
		label=name, title=name, public=1, module=MODULE, icon="chart", type="Workspace",
		sequence_id=0.5, content=json.dumps(_layout(content)),
		number_cards=[{"number_card_name": c, "label": _label(c)} for c in cards],
		charts=[{"chart_name": c, "label": _label(c)} for c in charts],
		custom_blocks=[{"custom_block_name": TABS_BLOCK, "label": _label(TABS_BLOCK)}],
		shortcuts=[{"type": "Report", "link_to": r, "label": r, "report_ref_doctype":
			frappe.db.get_value("Report", r, "ref_doctype")} for r in content["reports"]],
		roles=[{"role": r} for r in WORKSPACE_ROLES + DASHBOARD_ROLES.get(name, [])],
	)
	if frappe.db.exists("Workspace", name):
		doc = frappe.get_doc("Workspace", name)
		for table in ("number_cards", "charts", "custom_blocks", "shortcuts", "roles"):
			doc.set(table, [])
		doc.update(values)
		doc.save(ignore_permissions=True)
	else:
		doc = frappe.get_doc({"doctype": "Workspace", **values})
		doc.insert(ignore_permissions=True)
	return doc.name


TABS_HTML = '<nav class="bd-tabs" aria-label="Dashboards"></nav>'

TABS_CSS = """
:host { display: block; }
.bd-tabs { display: flex; flex-wrap: wrap; gap: 6px; }
.bd-tab { appearance: none; border: 1px solid transparent; background: transparent; color: var(--bd-text-2, #4a4658);
	font: 500 14px/1 Inter, system-ui, -apple-system, sans-serif; padding: 10px 16px; border-radius: 8px;
	cursor: pointer; white-space: nowrap; transition: background .15s, color .15s, border-color .15s; }
.bd-tab:hover { border-color: var(--bd-accent, #452f78); color: var(--bd-text, #1f1a2e); }
.bd-tab.active, .bd-tab.active:hover { background: #452f78; border-color: #452f78; color: #fff; font-weight: 600; }
.bd-tab:focus-visible { outline: 2px solid #a24eea; outline-offset: 2px; }
"""


def _tabs_script():
	tabs = json.dumps([[name, tab] for name, tab, _, _ in DASHBOARDS])
	return """
const TABS = %s;
const PAGE_TABS = [];  // the Control Tower now sits inside the Purchase Dashboard (1 Dec 2026)
const nav = root_element.querySelector(".bd-tabs");
const render = () => {
	const current = (frappe.get_route() || [])[1];
	nav.innerHTML = "";
	for (const [name, label] of TABS) {
		const slug = frappe.router.slug(name);
		// only the dashboards this user may open (frappe.workspaces is already permission-filtered)
		if (frappe.workspaces && !frappe.workspaces[slug]) continue;
		const b = document.createElement("button");
		b.type = "button";
		b.className = "bd-tab" + (name === current ? " active" : "");
		b.textContent = __(label);
		if (name === current) b.setAttribute("aria-current", "page");
		b.addEventListener("click", () => { if (name !== current) frappe.set_route(slug); });
		nav.appendChild(b);
	}
	// pages that are dashboards too (Purchase Control Tower), for the users allowed to open them
	for (const [route, label] of PAGE_TABS) {
		if (!(frappe.boot.allowed_pages || []).includes(route)) continue;
		const b = document.createElement("button");
		b.type = "button";
		b.className = "bd-tab";
		b.textContent = __(label);
		b.addEventListener("click", () => frappe.set_route(route));
		nav.appendChild(b);
	}
};
render();
""" % tabs


def _upsert_tabs_block(force):
	values = dict(html=TABS_HTML, style=TABS_CSS, script=_tabs_script(), private=0)
	if frappe.db.exists("Custom HTML Block", TABS_BLOCK):
		if force:
			doc = frappe.get_doc("Custom HTML Block", TABS_BLOCK)
			doc.update(values)
			doc.save(ignore_permissions=True)
		return TABS_BLOCK
	doc = frappe.get_doc({"doctype": "Custom HTML Block", "name": TABS_BLOCK, **values})
	doc.insert(ignore_permissions=True, set_name=TABS_BLOCK)
	return doc.name


def sync_sidebar():
	"""Load the app's Big Daddy sidebar file (it carries the Management Dashboard link) without a
	full migrate. The link is a Workspace item, so the desk only shows it to the workspace's roles."""
	from frappe.modules.import_file import import_file_by_path

	path = frappe.get_app_path("bigdaddy_hospitality", "big_daddy_hospitality", "sidebar", "big_daddy",
		"big_daddy.json")
	import_file_by_path(path, force=True)


def apply_chart_palette():
	"""Give the existing pie/donut charts the brand palette without touching anything else."""
	names = frappe.get_all("Dashboard Chart", filters={"module": MODULE, "type": ["in", ["Pie", "Donut", "Percentage"]],
		"custom_options": ["in", ["", None]]}, pluck="name")
	for n in names:
		frappe.db.set_value("Dashboard Chart", n, "custom_options", BRAND_COLORS)
	frappe.db.commit()
	return names


def setup_home_profiles(force: bool = False) -> list[str]:
	"""Create the BD Home Profiles (who sees what on the home screen) from the app's starting set.

	Created only when missing, so changes made in the UI are kept; force=True rebuilds them."""
	from bigdaddy_hospitality.api import DEFAULT_PROFILES, ITEM_KEYS

	if not frappe.db.table_exists("BD Home Profile"):
		return []
	key_to_type = {v: k for k, v in ITEM_KEYS.items()}
	names = []
	for key, p in DEFAULT_PROFILES.items():
		if frappe.db.exists("BD Home Profile", key) and not force:
			names.append(key)
			continue
		items = []
		for field in ("kpis", "trends", "panels", "tabs", "modules", "create", "attention", "recent"):
			items += [{"item_type": key_to_type[field], "item": v} for v in p.get(field) or []]
		items += [{"item_type": "Module Link", "item": v} for v in p.get("links") or []]
		items += [{"item_type": "Insight Chart", "item": c, "width": str(w)} for c, w in p.get("charts") or []]
		values = dict(profile_name=key, title=p["title"], enabled=1, priority=p["priority"],
			match_all_roles=int(bool(p.get("match_all"))), default_profile=int(bool(p.get("default"))),
			outlet_scoped=int(bool(p.get("outlet_scoped"))), roles=[{"role": r} for r in p["roles"]], items=items)
		if frappe.db.exists("BD Home Profile", key):
			doc = frappe.get_doc("BD Home Profile", key)
			doc.set("roles", [])
			doc.set("items", [])
			doc.update(values)
			doc.save(ignore_permissions=True)
		else:
			doc = frappe.get_doc({"doctype": "BD Home Profile", **values})
			doc.insert(ignore_permissions=True)
		names.append(doc.name)
	frappe.cache.delete_value("bd_home_profiles")
	frappe.db.commit()
	return names


def open_dashboards():
	"""after_migrate: add the department roles to the existing dashboard workspaces (layout and UI edits are kept)."""
	for name, roles in DASHBOARD_ROLES.items():
		if not frappe.db.exists("Workspace", name):
			continue
		doc = frappe.get_doc("Workspace", name)
		have = {r.role for r in doc.roles}
		missing = [r for r in roles if r not in have and frappe.db.exists("Role", r)]
		if not missing:
			continue
		for r in missing:
			doc.append("roles", {"role": r})
		doc.save(ignore_permissions=True)
