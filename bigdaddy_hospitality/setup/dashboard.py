"""Management dashboard for Administrator / GM.

Everything here is an ordinary database record (Number Card, Dashboard Chart, Workspace) that
queries live transactions every time it is viewed. Nothing is hard-coded, so migrated or newly
entered data appears as soon as it is saved. Records are created only when missing, so edits made
in the UI (Customize on the workspace, or editing a card) survive later migrations. Pass
force=True to rebuild them from this definition.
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

SUBMITTED = ["docstatus", "=", 1]
INDENT_TYPES = ["material_request_type", "in", ["Material Transfer", "Material Issue"]]


def _f(doctype, *conds):
	return json.dumps([[doctype, *c] for c in conds])


def _number_cards(vat_account):
	cards = [
		# label, doctype, function, field, filters, color
		("BD Sales Today", "Sales Invoice", "Sum", "grand_total",
			_f("Sales Invoice", SUBMITTED, ["posting_date", "Timespan", "today"]), "#452f78"),
		("BD Sales This Month", "Sales Invoice", "Sum", "grand_total",
			_f("Sales Invoice", SUBMITTED, ["posting_date", "Timespan", "this month"]), "#452f78"),
		("BD Receivables", "Sales Invoice", "Sum", "outstanding_amount",
			_f("Sales Invoice", SUBMITTED, ["outstanding_amount", ">", 0]), "#e67e22"),
		("BD Purchases This Month", "Purchase Order", "Sum", "grand_total",
			_f("Purchase Order", SUBMITTED, ["transaction_date", "Timespan", "this month"]), "#2e86c1"),
		("BD Payables", "Purchase Invoice", "Sum", "outstanding_amount",
			_f("Purchase Invoice", SUBMITTED, ["outstanding_amount", ">", 0]), "#c0392b"),
		("BD POs To Receive", "Purchase Order", "Count", None,
			_f("Purchase Order", SUBMITTED, ["status", "in", ["To Receive and Bill", "To Receive"]]), "#2e86c1"),
		("BD Requisitions Awaiting Approval", "Material Request", "Count", None,
			_f("Material Request", ["workflow_state", "=", "Pending Approval"]), "#d4ac0d"),
		("BD Open Indents", "Material Request", "Count", None,
			_f("Material Request", SUBMITTED, INDENT_TYPES, ["status", "in", ["Pending", "Partially Ordered"]]),
			"#d4ac0d"),
		("BD Stock Value", "Bin", "Sum", "stock_value", _f("Bin", ["actual_qty", ">", 0]), "#1e8449"),
		("BD Guest Passes Today", "Guest Pass", "Count", None,
			_f("Guest Pass", SUBMITTED, ["visit_date", "Timespan", "today"]), "#8e44ad"),
		("BD Guest Pass Revenue This Month", "Guest Pass", "Sum", "amount",
			_f("Guest Pass", SUBMITTED, ["visit_date", "Timespan", "this month"]), "#8e44ad"),
	]
	if vat_account:
		cards.append(("BD Goa VAT This Month", "GL Entry", "Sum", "credit",
			_f("GL Entry", ["account", "=", vat_account], ["is_cancelled", "=", 0],
				["posting_date", "Timespan", "this month"]), "#7b241c"))
	return cards


def _charts():
	# name, kwargs
	return [
		("BD Daily Sales", dict(chart_type="Sum", document_type="Sales Invoice", based_on="posting_date",
			value_based_on="grand_total", timeseries=1, timespan="Last Month", time_interval="Daily",
			type="Line", color="#452f78", filters_json=_f("Sales Invoice", SUBMITTED))),
		("BD Sales by Outlet", dict(chart_type="Group By", document_type="Sales Invoice",
			group_by_based_on="bd_outlet", group_by_type="Sum", aggregate_function_based_on="grand_total",
			number_of_groups=10, type="Bar", color="#452f78",
			filters_json=_f("Sales Invoice", SUBMITTED, ["bd_outlet", "is", "set"],
				["posting_date", "Timespan", "this month"]))),
		("BD Collections by Payment Mode", dict(chart_type="Group By", document_type="Sales Invoice Payment",
			parent_document_type="Sales Invoice", group_by_based_on="mode_of_payment", group_by_type="Sum",
			aggregate_function_based_on="amount", number_of_groups=8, type="Donut",
			# a child-table chart fails the doctype read check, so it is opened to these roles instead
			roles=[{"role": r} for r in ("Accounts Manager", "Accounts User", "Sales Manager", "Analytics")],
			filters_json=_f("Sales Invoice", SUBMITTED, ["posting_date", "Timespan", "this month"]))),
		("BD Monthly Purchases", dict(chart_type="Sum", document_type="Purchase Order",
			based_on="transaction_date", value_based_on="grand_total", timeseries=1, timespan="Last Year",
			time_interval="Monthly", type="Bar", color="#2e86c1", filters_json=_f("Purchase Order", SUBMITTED))),
		("BD Purchase Orders by Status", dict(chart_type="Group By", document_type="Purchase Order",
			group_by_based_on="status", group_by_type="Count", type="Donut",
			filters_json=_f("Purchase Order", SUBMITTED))),
		("BD Purchase by Supplier", dict(chart_type="Group By", document_type="Purchase Order",
			group_by_based_on="supplier", group_by_type="Sum", aggregate_function_based_on="grand_total",
			number_of_groups=8, type="Bar", color="#2e86c1",
			filters_json=_f("Purchase Order", SUBMITTED, ["transaction_date", "Timespan", "this year"]))),
		("BD Indents by Status", dict(chart_type="Group By", document_type="Material Request",
			group_by_based_on="status", group_by_type="Count", type="Pie",
			filters_json=_f("Material Request", INDENT_TYPES, ["docstatus", "<", 2]))),
		("BD Indents by Department", dict(chart_type="Group By", document_type="Material Request",
			group_by_based_on="bd_department", group_by_type="Count", number_of_groups=10, type="Bar",
			color="#d4ac0d", filters_json=_f("Material Request", INDENT_TYPES, SUBMITTED))),
		("BD Stock Value by Location", dict(chart_type="Group By", document_type="Bin",
			group_by_based_on="warehouse", group_by_type="Sum", aggregate_function_based_on="stock_value",
			number_of_groups=12, type="Bar", color="#1e8449", filters_json=_f("Bin", ["actual_qty", ">", 0]))),
		("BD Guest Passes by Package", dict(chart_type="Group By", document_type="Guest Pass",
			group_by_based_on="package_plan", group_by_type="Count", number_of_groups=10, type="Donut",
			filters_json=_f("Guest Pass", SUBMITTED, ["visit_date", "Timespan", "this month"]))),
		("BD Daily Guest Pass Revenue", dict(chart_type="Sum", document_type="Guest Pass",
			based_on="visit_date", value_based_on="amount", timeseries=1, timespan="Last Month",
			time_interval="Daily", type="Line", color="#8e44ad", filters_json=_f("Guest Pass", SUBMITTED))),
	]


def _upsert(doctype, name, values, force):
	if frappe.db.exists(doctype, name):
		if not force:
			return name
		doc = frappe.get_doc(doctype, name)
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

	cards = []
	for label, dt, fn, field, filters, color in _number_cards(vat_account):
		values = dict(label=label, type="Document Type", document_type=dt, function=fn,
			aggregate_function_based_on=field, filters_json=filters, color=color, is_public=1,
			is_standard=0, module=MODULE, show_percentage_stats=0, show_full_number=1)
		if fn == "Sum":
			values["currency"] = currency
		cards.append(_upsert("Number Card", label, values, force))

	charts = []
	for name, kw in _charts():
		field = kw.get("group_by_based_on")
		if field and not _has_field(kw["document_type"], field):
			continue  # e.g. a custom field not yet created on this site
		values = dict(chart_name=name, is_public=1, is_standard=0, module=MODULE, **kw)
		if kw.get("type") in ("Pie", "Donut", "Percentage"):
			values["custom_options"] = BRAND_COLORS
		if kw.get("value_based_on") or kw.get("aggregate_function_based_on"):
			if kw["document_type"] != "Material Request":
				values["currency"] = currency
		chart = _upsert("Dashboard Chart", name, values, force)
		if "currency" not in values:  # counts, not money: drop the INR default the doctype applies
			frappe.db.set_value("Dashboard Chart", chart, "currency", None, update_modified=False)
		charts.append(chart)

	ws = _upsert_workspace(cards, charts, force)
	sync_sidebar()
	frappe.db.commit()
	return {"workspace": ws, "number_cards": cards, "charts": charts}


def _label(name):
	# workspace blocks find their widget by the child-table label, so content and tables share this
	return name.removeprefix("BD ")


def _layout(cards, charts):
	blocks = [
		{"type": "header", "data": {"text": '<span class="h4"><b>Big Daddy at a glance</b></span>', "col": 12}},
	]
	head = ["BD Sales Today", "BD Sales This Month", "BD Receivables", "BD Goa VAT This Month"]
	ops = ["BD Purchases This Month", "BD Payables", "BD POs To Receive", "BD Requisitions Awaiting Approval"]
	rest = ["BD Open Indents", "BD Stock Value", "BD Guest Passes Today", "BD Guest Pass Revenue This Month"]
	for group in (head, ops, rest):
		blocks += [{"type": "number_card", "data": {"number_card_name": _label(c), "col": 3}} for c in group if c in cards]

	sections = [
		("Sales & Outlets", ["BD Daily Sales", "BD Sales by Outlet", "BD Collections by Payment Mode"]),
		("Purchasing", ["BD Monthly Purchases", "BD Purchase by Supplier", "BD Purchase Orders by Status"]),
		("Stores & Indents", ["BD Stock Value by Location", "BD Indents by Department", "BD Indents by Status"]),
		("Front Office & Guest Passes", ["BD Daily Guest Pass Revenue", "BD Guest Passes by Package"]),
	]
	for title, names in sections:
		present = [n for n in names if n in charts]
		if not present:
			continue
		blocks.append({"type": "header", "data": {"text": f'<span class="h4"><b>{title}</b></span>', "col": 12}})
		for i, n in enumerate(present):
			# first chart of a section is wide; the rest share a row
			col = 12 if (i == 0 and len(present) == 3) else 6
			blocks.append({"type": "chart", "data": {"chart_name": _label(n), "col": col}})

	blocks.append({"type": "header", "data": {"text": '<span class="h4"><b>Reports</b></span>', "col": 12}})
	for r in ["BD Outlet Sales and Collection", "BD Night Audit", "BD Indent Register", "BD Stock Movement",
			"BD GRN Register"]:
		blocks.append({"type": "shortcut", "data": {"shortcut_name": r, "col": 3}})
	for i, b in enumerate(blocks):
		b["id"] = f"bdmgmt{i:03d}"
	return blocks


def _upsert_workspace(cards, charts, force):
	if frappe.db.exists("Workspace", WORKSPACE) and not force:
		return WORKSPACE
	reports = [r for r in ["BD Outlet Sales and Collection", "BD Night Audit", "BD Indent Register",
		"BD Stock Movement", "BD GRN Register"] if frappe.db.exists("Report", r)]
	values = dict(
		label=WORKSPACE, title=WORKSPACE, public=1, module=MODULE, icon="chart", type="Workspace",
		sequence_id=0.5, content=json.dumps(_layout(cards, charts)),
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
