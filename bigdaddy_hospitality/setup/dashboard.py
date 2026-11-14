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


REPORTS = ["BD Outlet Sales and Collection", "BD Night Audit", "BD Indent Register", "BD Stock Movement",
	"BD GRN Register", "Accounts Receivable", "Accounts Payable", "Stock Balance", "Purchase Order Analysis",
	"Sales Payment Summary", "General Ledger", "Profit and Loss Statement"]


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

	ws = _upsert_workspace(layout, all_cards, all_charts, force)
	sync_sidebar()
	frappe.db.commit()
	return {"workspace": ws, "number_cards": all_cards, "charts": all_charts}


def _label(name):
	# workspace blocks find their widget by the child-table label, so content and tables share this
	return name.removeprefix("BD ")


def _header(text):
	return {"type": "header", "data": {"text": f'<span class="h4"><b>{text}</b></span>', "col": 12}}


def _layout(layout, reports):
	blocks = []
	for title, cards, charts in layout:
		if not cards and not charts:
			continue
		blocks.append(_header(title))
		blocks += [{"type": "number_card", "data": {"number_card_name": _label(c), "col": 3}} for c in cards]
		blocks += [{"type": "chart", "data": {"chart_name": _label(n), "col": col}} for n, col in charts]
	if reports:
		blocks.append(_header("Reports"))
		blocks += [{"type": "shortcut", "data": {"shortcut_name": r, "col": 3}} for r in reports]
	for i, b in enumerate(blocks):
		b["id"] = f"bdmgmt{i:03d}"
	return blocks


def _upsert_workspace(layout, cards, charts, force):
	if frappe.db.exists("Workspace", WORKSPACE) and not force:
		return WORKSPACE
	reports = [r for r in REPORTS if frappe.db.exists("Report", r)]
	values = dict(
		label=WORKSPACE, title=WORKSPACE, public=1, module=MODULE, icon="chart", type="Workspace",
		sequence_id=0.5, content=json.dumps(_layout(layout, reports)),
		number_cards=[{"number_card_name": c, "label": _label(c)} for c in cards],
		charts=[{"chart_name": c, "label": _label(c)} for c in charts],
		shortcuts=[{"type": "Report", "link_to": r, "label": r, "report_ref_doctype":
			frappe.db.get_value("Report", r, "ref_doctype")} for r in reports],
		roles=[{"role": r} for r in WORKSPACE_ROLES],
	)
	if frappe.db.exists("Workspace", WORKSPACE):
		doc = frappe.get_doc("Workspace", WORKSPACE)
		for table in ("number_cards", "charts", "shortcuts", "roles"):
			doc.set(table, [])
		doc.update(values)
		doc.save(ignore_permissions=True)
	else:
		doc = frappe.get_doc({"doctype": "Workspace", **values})
		doc.insert(ignore_permissions=True)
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
