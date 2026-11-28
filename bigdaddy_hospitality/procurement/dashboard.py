"""Role dashboards for procurement: Purchase Head, Purchase Executive ("My Procurement") and Approvals.

Ordinary Number Cards / Dashboard Charts / Workspaces (DB records, created when missing): every figure is
a live count of real records, evaluated with the viewer's permissions (a purchaser's counts include only
their own tasks), and every card opens the filtered list behind it (drill-down).
"""

import json

import frappe

from bigdaddy_hospitality.setup.dashboard import BRAND_COLORS, MODULE, _upsert

PURPLE, GOLD, BLUE, GREEN, ORANGE, RED = "#452f78", "#b8901f", "#2e86c1", "#1e8449", "#e67e22", "#c0392b"
MR, TASK, RFQ, COMP, PO, TND = ("Material Request", "BD Procurement Task", "Request for Quotation",
	"BD Quotation Comparison", "Purchase Order", "BD Tender")
ME = "frappe.session.user"
TODAY = "frappe.datetime.get_today()"
OPEN_TASK = ["status", "in", ["Open", "RFQ Sent", "Quotations Received", "In Comparison", "Commercially Approved"]]
PR = ["material_request_type", "=", "Purchase"]
OPEN_PR = ["status", "in", ["Pending", "Partially Ordered"]]


def _f(dt, *conds):
	return json.dumps([[dt, *c, False] for c in conds])


def _df(dt, *conds):
	return json.dumps([[dt, *c] for c in conds])


def card(name, dt, conds, color, dyn=None, fn="Count", field=None):
	return dict(name=name, dt=dt, conds=conds, color=color, dyn=dyn or [], fn=fn, field=field)


HEAD_CARDS = [
	card("BDP Approved Requisitions", MR, [PR, ["docstatus", "=", 1], OPEN_PR], PURPLE),
	card("BDP Unassigned Requisitions", MR, [PR, ["docstatus", "=", 1], OPEN_PR, ["bd_assignment_status", "=", "Unassigned"]], RED),
	card("BDP Assigned Requisitions", MR, [PR, ["docstatus", "=", 1], OPEN_PR,
		["bd_assignment_status", "in", ["Assigned", "Partially Assigned"]]], BLUE),
	card("BDP Urgent Requirements", MR, [PR, ["docstatus", "=", 1], ["bd_priority", "=", "Urgent"],
		["status", "not in", ["Ordered", "Stopped", "Cancelled"]]], RED),  # approved (purchase never sees unapproved)
	card("BDP Pending Procurement", TASK, [OPEN_TASK], ORANGE),
	card("BDP Overdue Assignments", TASK, [OPEN_TASK, ["is_overdue", "=", 1]], RED),
	card("BDP Open RFQs", RFQ, [["docstatus", "=", 0]], BLUE),
	card("BDP Awaiting Quotations", TASK, [["status", "=", "RFQ Sent"]], GOLD),
	card("BDP Pending Comparisons", TASK, [["status", "=", "Quotations Received"]], ORANGE),
	card("BDP Pending Commercial Approvals", COMP, [["status", "=", "Pending Approval"]], ORANGE),
	card("BDP Approved Awaiting PO", TASK, [["status", "=", "Commercially Approved"]], GREEN),
	card("BDP Purchase Orders This Month", PO, [["docstatus", "=", 1], ["transaction_date", "Timespan", "this month"]], PURPLE),
	card("BDP Open Tenders", TND, [["status", "in", ["Open", "Closed", "Pending Award Approval"]]], BLUE),
]
EXEC_CARDS = [
	card("BDP My Assigned Items", TASK, [OPEN_TASK], PURPLE, [["assigned_to", "=", ME]]),
	card("BDP My Urgent Tasks", TASK, [OPEN_TASK, ["priority", "=", "Urgent"]], RED, [["assigned_to", "=", ME]]),
	card("BDP My Open Tasks", TASK, [["status", "=", "Open"]], ORANGE, [["assigned_to", "=", ME]]),
	card("BDP My Pending RFQs", RFQ, [["docstatus", "=", 0]], BLUE, [["owner", "=", ME]]),
	card("BDP My Awaiting Quotations", TASK, [["status", "=", "RFQ Sent"]], GOLD, [["assigned_to", "=", ME]]),
	card("BDP My Pending Comparisons", TASK, [["status", "=", "Quotations Received"]], ORANGE, [["assigned_to", "=", ME]]),
	card("BDP My Pending Purchase Orders", TASK, [["status", "=", "Commercially Approved"]], GREEN, [["assigned_to", "=", ME]]),
	card("BDP My Upcoming Deadlines", TASK, [OPEN_TASK, ["is_overdue", "=", 0]], BLUE,
		[["assigned_to", "=", ME], ["target_date", ">=", TODAY], ["target_date", "<=", "frappe.datetime.add_days(frappe.datetime.get_today(), 7)"]]),
	card("BDP My Overdue Tasks", TASK, [OPEN_TASK, ["is_overdue", "=", 1]], RED, [["assigned_to", "=", ME]]),
	card("BDP My Completed Tasks", TASK, [["status", "in", ["Ordered", "Completed"]]], GREEN, [["assigned_to", "=", ME]]),
]
APPROVAL_CARDS = [
	card("BDP Awaiting Department Head", MR, [["workflow_state", "=", "Pending Department Head"]], ORANGE),
	card("BDP Awaiting Finance", MR, [["workflow_state", "=", "Pending Finance Approval"]], ORANGE),
	card("BDP Awaiting Operations", MR, [["workflow_state", "=", "Pending Operations Approval"]], ORANGE),
	card("BDP Awaiting Corporate", MR, [["workflow_state", "=", "Pending Corporate Approval"]], ORANGE),
	card("BDP Awaiting Ownership", MR, [["workflow_state", "=", "Pending Ownership Approval"]], ORANGE),
	card("BDP Comparisons Awaiting Approval", COMP, [["status", "=", "Pending Approval"]], GOLD),
	card("BDP Urgent Awaiting Approval", MR, [["bd_priority", "=", "Urgent"], ["docstatus", "=", 0],
		["workflow_state", "like", "Pending%"]], RED),
]

BUY_ROLES = ["BD Purchase Head", "Purchase Manager", "Accounts Manager", "System Manager"]
CHARTS = [
	dict(chart_name="BDP Purchase Orders by Company", chart_type="Sum", document_type=PO, group_by_type="Sum",
		group_by_based_on="company", aggregate_function_based_on="base_grand_total", type="Bar", number_of_groups=6,
		filters_json=_f(PO, ["docstatus", "=", 1], ["transaction_date", "Timespan", "this year"]), col=6),
	dict(chart_name="BDP Purchase Spend by Category", chart_type="Group By", document_type="Purchase Order Item",
		parent_document_type=PO, group_by_type="Sum", group_by_based_on="item_group",
		aggregate_function_based_on="base_amount", type="Donut", number_of_groups=8,
		filters_json=_f("Purchase Order Item", ["docstatus", "=", 1]), roles=BUY_ROLES, col=6),
	dict(chart_name="BDP Procurement Pipeline", chart_type="Group By", document_type=TASK, group_by_type="Count",
		group_by_based_on="status", type="Bar", number_of_groups=8,
		filters_json=_f(TASK, ["status", "!=", "Cancelled"]), col=6),
	dict(chart_name="BDP Team Workload", chart_type="Group By", document_type=TASK, group_by_type="Count",
		group_by_based_on="assigned_to", type="Bar", number_of_groups=10, filters_json=_f(TASK, OPEN_TASK), col=6),
]
for c in CHARTS:
	if c["chart_type"] == "Sum":  # Sum over groups is a Group By chart with group_by_type Sum
		c["chart_type"] = "Group By"

WORKSPACES = [
	("Purchase Head Dashboard", ["BD Purchase Head", "System Manager"], HEAD_CARDS, CHARTS,
		["BD Procurement Aging", "BD Procurement Team Performance", "Purchase Order Analysis",
			"Requested Items To Order and Receive"],
		[("Procurement Tasks", "BD Procurement Task"), ("Purchase Teams", "BD Purchase Team"),
			("Quotation Comparisons", COMP), ("Tenders", TND), ("Suppliers", "Supplier")]),
	("My Procurement", ["BD Purchase Executive"], EXEC_CARDS, [],
		["BD Procurement Aging"],
		[("My Tasks", "BD Procurement Task"), ("Requests for Quotation", RFQ), ("Supplier Quotations", "Supplier Quotation"),
			("Quotation Comparisons", COMP), ("Purchase Orders", PO)]),
	("Approvals", ["BD Department Head", "BD Finance Approver", "BD Operations Head", "BD Corporate Management",
		"BD Ownership", "System Manager"], APPROVAL_CARDS, [], [],
		[("Requisitions and Indents", MR), ("Quotation Comparisons", COMP), ("Tenders", TND)]),
]


def _label(name):
	return name.removeprefix("BDP ")


def setup_dashboard(force: bool = False) -> dict:
	made = {"cards": [], "charts": [], "workspaces": []}
	for c in HEAD_CARDS + EXEC_CARDS + APPROVAL_CARDS:
		values = dict(label=c["name"], type="Document Type", document_type=c["dt"], function=c["fn"],
			aggregate_function_based_on=c["field"], filters_json=_f(c["dt"], *c["conds"]),
			dynamic_filters_json=_df(c["dt"], *c["dyn"]) if c["dyn"] else None, color=c["color"], is_public=1,
			is_standard=0, module=MODULE, show_percentage_stats=0, show_full_number=1)
		made["cards"].append(_upsert("Number Card", c["name"], values, force))
	for ch in CHARTS:
		values = {k: v for k, v in ch.items() if k not in ("col", "roles")}
		values.update(is_public=1, is_standard=0, module=MODULE)
		if ch.get("roles"):
			values["roles"] = [{"role": r} for r in ch["roles"]]
		if ch["type"] in ("Pie", "Donut"):
			values["custom_options"] = BRAND_COLORS
		name = _upsert("Dashboard Chart", ch["chart_name"], values, force)
		if not ch.get("aggregate_function_based_on"):
			frappe.db.set_value("Dashboard Chart", name, "currency", None, update_modified=False)
		made["charts"].append(name)
	for ws in WORKSPACES:
		made["workspaces"].append(_workspace(*ws, force=force))
	frappe.db.commit()
	return made


def _workspace(name, roles, cards, charts, reports, links, force=False):
	if frappe.db.exists("Workspace", name) and not force:
		return name
	reports = [r for r in reports if frappe.db.exists("Report", r)]
	blocks = [{"type": "header", "data": {"text": f'<span class="h4"><b>{name}</b></span>', "col": 12}}]
	blocks += [{"type": "number_card", "data": {"number_card_name": _label(c["name"]), "col": 3}} for c in cards]
	blocks += [{"type": "chart", "data": {"chart_name": _label(c["chart_name"]), "col": c["col"]}} for c in charts]
	blocks.append({"type": "header", "data": {"text": '<span class="h5"><b>Go to</b></span>', "col": 12}})
	blocks += [{"type": "shortcut", "data": {"shortcut_name": lab, "col": 3}} for lab, _dt in links]
	blocks += [{"type": "shortcut", "data": {"shortcut_name": r, "col": 3}} for r in reports]
	for i, b in enumerate(blocks):
		b["id"] = f"bdp-{frappe.scrub(name)[:16]}-{i:03d}"
	values = dict(label=name, title=name, public=1, module=MODULE, icon="buying", type="Workspace", sequence_id=0.6,
		content=json.dumps(blocks),
		number_cards=[{"number_card_name": c["name"], "label": _label(c["name"])} for c in cards],
		charts=[{"chart_name": c["chart_name"], "label": _label(c["chart_name"])} for c in charts],
		shortcuts=[{"type": "DocType", "link_to": dt, "label": lab, "doc_view": "List"} for lab, dt in links] +
			[{"type": "Report", "link_to": r, "label": r, "report_ref_doctype": frappe.db.get_value("Report", r, "ref_doctype")}
				for r in reports],
		roles=[{"role": r} for r in roles if frappe.db.exists("Role", r)])
	if frappe.db.exists("Workspace", name):
		doc = frappe.get_doc("Workspace", name)
		for t in ("number_cards", "charts", "shortcuts", "roles"):
			doc.set(t, [])
		doc.update(values)
		doc.save(ignore_permissions=True)
	else:
		doc = frappe.get_doc({"doctype": "Workspace", **values}).insert(ignore_permissions=True)
	return doc.name
