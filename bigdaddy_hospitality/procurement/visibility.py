"""Who sees which procurement figures on the dashboards (client, 1 Dec 2026).

* The Purchase Head and the authority above them (FULL_VIEW_ROLES) see everything, as before.
* A purchase team member (BD Purchase Executive / Purchase User without a full-view role) sees only their own
  work, so team members never see each other's figures:
    - Purchase Control Tower register (BD Control Tower PO / PR): rows where they are the buyer. Enforced as a
      record permission, so the register lists, the Control Tower page and its drill-downs all agree.
    - ERP documents on the dashboards (requisitions, RFQs, quotations, POs, receipts, bills, payments): documents
      they created, prepared, requested, or that are assigned to them. Applied to the home KPIs and tabs, the
      dashboard Number Cards / Charts (including Frappe's own workspace cards and charts) and the Control Tower
      pipeline. ERP list views keep their normal role rules (the team still works on shared documents).
* A team lead (BD Purchase Team > Team Lead) also sees the members of the teams they lead.
* Everyone else (accounts, stores, approvers) is not a purchase team member and keeps their usual access.
"""

import json

import frappe

FULL_VIEW_ROLES = {"BD Purchase Head", "Purchase Manager", "System Manager", "BD Implementation Team",
	"BD Corporate Management", "BD Ownership", "BD Operations Head", "BD Finance Approver", "Accounts Manager",
	"Auditor"}
TEAM_ROLES = {"BD Purchase Executive", "Purchase User"}
CT_DOCTYPES = ("BD Control Tower PO", "BD Control Tower PR")
# ERP documents scoped on the dashboards; child tables are scoped through their parent
ERP_DOCTYPES = {"Material Request", "Request for Quotation", "Supplier Quotation", "BD Quotation Comparison", "BD Tender",
	"Purchase Order", "Purchase Receipt", "Purchase Invoice", "Payment Entry"}
CHILD_OF = {"Material Request Item": "Material Request", "Request for Quotation Item": "Request for Quotation",
	"Supplier Quotation Item": "Supplier Quotation", "Purchase Order Item": "Purchase Order",
	"Purchase Receipt Item": "Purchase Receipt", "Purchase Invoice Item": "Purchase Invoice"}
OWN_FIELDS = ("bd_prepared_by", "bd_requested_by", "bd_received_by", "buyer", "prepared_by")
# where a document comes from: (child or own table, field, source doctype). A document belongs to an executive when
# they created / prepared / were assigned it, OR it was made from one of their own documents (their requisition's
# RFQ, quotations, PO, receipt, bill and payment), so the whole chain of their work stays visible to them.
SOURCES = {
	"Request for Quotation": [("Request for Quotation", "bd_material_request", "Material Request"),
		("Request for Quotation Item", "material_request", "Material Request")],
	"Supplier Quotation": [("Supplier Quotation Item", "material_request", "Material Request"),
		("Supplier Quotation Item", "request_for_quotation", "Request for Quotation")],
	"BD Quotation Comparison": [("BD Quotation Comparison", "request_for_quotation", "Request for Quotation")],
	"Purchase Order": [("Purchase Order Item", "material_request", "Material Request"),
		("Purchase Order Item", "supplier_quotation", "Supplier Quotation"),
		("Purchase Order Item", "bd_quotation_comparison", "BD Quotation Comparison")],
	"Purchase Receipt": [("Purchase Receipt Item", "purchase_order", "Purchase Order"),
		("Purchase Receipt Item", "material_request", "Material Request")],
	"Purchase Invoice": [("Purchase Invoice Item", "purchase_order", "Purchase Order"),
		("Purchase Invoice Item", "purchase_receipt", "Purchase Receipt")],
	"Payment Entry": [("Payment Entry Reference", "reference_name", "Purchase Order"),
		("Payment Entry Reference", "reference_name", "Purchase Invoice")],
}


def _cache() -> dict:
	if not hasattr(frappe.local, "bd_visibility"):
		frappe.local.bd_visibility = {}
	return frappe.local.bd_visibility


def is_restricted(user: str | None = None) -> bool:
	"""True for a purchase team member who is not the Purchase Head (or above)."""
	user = user or frappe.session.user
	if user in ("Administrator", "Guest"):
		return False
	key = ("restricted", user)
	c = _cache()
	if key not in c:
		roles = set(frappe.get_roles(user))
		c[key] = bool(roles & TEAM_ROLES) and not roles & FULL_VIEW_ROLES
	return c[key]


def team_users(user: str | None = None) -> list[str]:
	"""The user plus the members of the active purchase teams they lead."""
	user = user or frappe.session.user
	key = ("team", user)
	c = _cache()
	if key not in c:
		users = {user}
		if frappe.db.table_exists("BD Purchase Team"):
			teams = frappe.get_all("BD Purchase Team", filters={"team_lead": user, "is_active": 1}, pluck="name")
			if teams:
				users.update(frappe.get_all("BD Purchase Team Member", filters={"parent": ["in", teams],
					"parenttype": "BD Purchase Team"}, pluck="user"))
		c[key] = sorted(u for u in users if u)
	return c[key]


def _in(users) -> str:
	return ", ".join(frappe.db.escape(u) for u in users)


# ---------------------------------------------------------------- Control Tower register: record permissions
def _ct_conditions(doctype, user=None) -> str:
	user = user or frappe.session.user
	if not is_restricted(user):
		return ""
	return f"`tab{doctype}`.`buyer` in ({_in(team_users(user))})"


def ct_po_conditions(user=None) -> str:
	return _ct_conditions("BD Control Tower PO", user)


def ct_pr_conditions(user=None) -> str:
	return _ct_conditions("BD Control Tower PR", user)


def ct_has_permission(doc, ptype=None, user=None) -> bool:
	"""Frappe treats ANY falsy return as a denial: return True whenever this module does not restrict."""
	user = user or frappe.session.user
	if not is_restricted(user) or doc.is_new():
		return True
	return doc.get("buyer") in team_users(user)


# ---------------------------------------------------------------- ERP documents on the dashboards
def _base_names(doctype, users) -> set:
	meta = frappe.get_meta(doctype)
	parts = [f"`owner` in ({_in(users)})"]
	parts += [f"`{f}` in ({_in(users)})" for f in OWN_FIELDS if meta.has_field(f)]
	parts += ["`_assign` like " + frappe.db.escape(f'%"{u}"%') for u in users]
	if doctype == "Material Request" and frappe.db.table_exists("BD Procurement Task"):
		parts.append(f"`name` in (select material_request from `tabBD Procurement Task` where assigned_to in ({_in(users)}) "
			"and status != 'Cancelled')")
	return set(frappe.db.sql_list(f"select name from `tab{doctype}` where {' or '.join(parts)}"))


def own_names(doctype: str, user: str | None = None) -> list[str]:
	"""Names of `doctype` documents that belong to the user (or the team they lead), following the document chain
	(see SOURCES)."""
	user = user or frappe.session.user
	key = ("names", doctype, user)
	c = _cache()
	if key in c:
		return c[key]
	c[key] = []  # guards against a loop while the chain is resolved
	names = _base_names(doctype, team_users(user))
	for table, field, source in SOURCES.get(doctype, []):
		if not frappe.db.table_exists(table) or not frappe.get_meta(table).has_field(field):
			continue
		src = own_names(source, user)
		if not src:
			continue
		col = "name" if table == doctype else "parent"
		extra = f" and parenttype = {frappe.db.escape(doctype)}" if col == "parent" else ""
		if table == "Payment Entry Reference":
			extra += f" and reference_doctype = {frappe.db.escape(source)}"
		names |= set(frappe.db.sql_list(f"select distinct {col} from `tab{table}` where `{field}` in ({_in(src)}){extra}"))
	# an amended copy (e.g. RFQ-0001-1, made when someone else cancels and amends it) stays with the original's owner
	if names and frappe.get_meta(doctype).has_field("amended_from"):
		frontier = set(names)
		while frontier:
			frontier = set(frappe.db.sql_list(f"select name from `tab{doctype}` where amended_from in ({_in(frontier)})")) - names
			names |= frontier
	c[key] = sorted(names)
	return c[key]


# ---------------------------------------------------------------- ERP documents: record permissions (lists, forms, links)
def _erp_conditions(doctype, user=None) -> str:
	user = user or frappe.session.user
	if not is_restricted(user):
		return ""
	names = own_names(doctype, user)
	listed = _in(names) if names else "''"
	return f"`tab{doctype}`.`name` in ({listed})"


def own_sql(doctype: str, alias: str, user=None) -> str:
	"""SQL condition for reports that query directly: `alias.name in (...)` for a team member, else ""."""
	cond = _erp_conditions(doctype, user)
	return cond.replace(f"`tab{doctype}`", alias) if cond else ""


def erp_conditions(user=None, doctype=None) -> str:
	"""permission_query_conditions for the procurement documents (see hooks): a team member lists only their own."""
	return _erp_conditions(doctype, user) if doctype in ERP_DOCTYPES else ""


def erp_has_permission(doc, ptype=None, user=None) -> bool:
	"""Frappe treats ANY falsy return as a denial: return True whenever this module does not restrict."""
	user = user or frappe.session.user
	if not is_restricted(user) or not doc.name or doc.is_new() or doc.doctype not in ERP_DOCTYPES:
		return True
	if not frappe.db.exists(doc.doctype, doc.name):
		return True
	return doc.name in own_names(doc.doctype, user)


def own_filter(doctype: str, user: str | None = None) -> list | None:
	"""[doctype, field, "in", names] that keeps a dashboard figure to the user's own documents; None when the
	user sees everything or the doctype is not scoped."""
	if not doctype or not is_restricted(user):
		return None
	parent = CHILD_OF.get(doctype)
	target = parent or doctype
	if target not in ERP_DOCTYPES:
		return None
	return [doctype, "parent" if parent else "name", "in", own_names(target, user) or [""]]


def own_dict(doctype: str, user: str | None = None) -> dict:
	"""own_filter as a {field: [op, value]} filter dict (for get_list(filters={...}))."""
	f = own_filter(doctype, user)
	return {f[1]: [f[2], f[3]]} if f else {}


def add_own(doctype: str, filters, user: str | None = None) -> list:
	"""filters (JSON / list / dict) plus the user's own-document condition, as a list."""
	filters = frappe.parse_json(filters) if isinstance(filters, str) else filters
	if isinstance(filters, dict):
		filters = [[doctype, k, *(v if isinstance(v, (list, tuple)) else ["=", v])] for k, v in filters.items()]
	filters = list(filters or [])
	f = own_filter(doctype, user)
	return filters + [f] if f else filters


# ---------------------------------------------------------------- Frappe's own Number Card / Dashboard Chart endpoints
@frappe.whitelist()
def number_card_result(doc, filters, to_date=None):
	"""Workspace Number Cards (e.g. Buying > Purchase Orders to Receive) with the user's own scope."""
	from frappe.desk.doctype.number_card import number_card

	d = frappe.parse_json(doc)
	if is_restricted() and d.get("document_type"):
		filters = add_own(d.document_type, filters)
	return number_card.get_result(doc, filters, to_date)


@frappe.whitelist()
def number_card_percentage(doc, filters, result):
	from frappe.desk.doctype.number_card import number_card

	d = frappe.parse_json(doc)
	if is_restricted() and d.get("document_type"):
		filters = add_own(d.document_type, filters)
	return number_card.get_percentage_difference(doc, filters, result)


@frappe.whitelist()
def dashboard_chart_get(chart_name=None, chart=None, no_cache=None, filters=None, from_date=None, to_date=None,
		timespan=None, time_interval=None, heatmap_year=None, refresh=None):
	"""Workspace Dashboard Charts. Frappe caches chart data per chart for everyone, so a scoped user gets a live,
	uncached result with their own-document condition added."""
	import inspect

	from frappe.desk.doctype.dashboard_chart import dashboard_chart

	args = dict(chart_name=chart_name, chart=chart, no_cache=no_cache, filters=filters, from_date=from_date,
		to_date=to_date, timespan=timespan, time_interval=time_interval, heatmap_year=heatmap_year, refresh=refresh)
	if not is_restricted():
		return dashboard_chart.get(**args)
	doc = frappe.get_doc("Dashboard Chart", chart_name) if chart_name else frappe._dict(frappe.parse_json(chart))
	if chart_name and not frappe.has_permission("Dashboard Chart", doc=doc):
		raise frappe.PermissionError
	base = frappe.parse_json(filters) if filters else frappe.parse_json(doc.filters_json or "[]")
	if doc.get("chart_type") == "Report" or not doc.get("document_type"):
		return dashboard_chart.get(**args)
	raw = inspect.unwrap(dashboard_chart.get)  # past the shared cache
	return raw(chart=json.dumps(doc.as_dict() if hasattr(doc, "as_dict") else doc, default=str),
		filters=json.dumps(add_own(doc.document_type, base), default=str), from_date=from_date, to_date=to_date,
		timespan=timespan, time_interval=time_interval, heatmap_year=heatmap_year)


# ---------------------------------------------------------------- reports that list every buyer's orders
# report -> (doctype, report filter that takes a list of document names)
SCOPED_REPORTS = {"Purchase Order Analysis": ("Purchase Order", "name"),  # its chart is on the Buying home
	"Supplier Quotation Comparison": ("Supplier Quotation", "supplier_quotation")}
# reports that read every buyer's documents straight from the database and cannot be narrowed to one person: the
# Purchase Head and above (and finance / stores, who are not purchase team members) only (2 Dec 2026)
TEAM_BLOCKED_REPORTS = {"Accounts Payable", "Accounts Payable Summary", "Consolidated Accounts Payable",
	"Consolidated Accounts Payable Summary", "Billed Items To Be Received", "Received Items To Be Billed",
	"Item-wise Purchase History", "Item-wise Purchase Register", "Purchase Register", "Purchase Analytics",
	"Purchase Order Trends", "Purchase Receipt Trends", "Purchase Invoice Trends", "Procurement Tracker",
	"Requested Items to Order and Receive", "Material Requests for which Supplier Quotations are not created",
	"TDS Computation Summary", "Tax Withholding Details", "Dimension-wise Accounts Balance Report",
	"Invalid Ledger Entries", "UAE VAT 201", "VAT Audit Report", "BD Direct Purchase Orders",
	"BD Procurement Team Performance"}


def report_blocked(report_name, user=None) -> bool:
	return report_name in TEAM_BLOCKED_REPORTS and is_restricted(user)


def _block(report_name):
	if report_blocked(report_name):
		frappe.throw(frappe._("{0} shows the whole purchase team's figures: the Purchase Head can open it.").format(
			frappe._(report_name)), frappe.PermissionError)


@frappe.whitelist()
def query_report_export(**kwargs):
	"""Report download: the same rule as running it."""
	from frappe.desk import query_report

	form = frappe._dict(kwargs or frappe.local.form_dict)
	_block(form.get("report_name"))
	return query_report.export_query()


@frappe.whitelist()
def query_report_run(report_name, filters=None, user=None, ignore_prepared_report=False, custom_columns=None,
		is_tree=False, parent_field=None, are_default_filters=True, js_filters=None):
	"""Query reports: the cross-team purchase reports show a team member only their own orders."""
	from frappe.desk import query_report

	_block(report_name)
	if report_name in SCOPED_REPORTS and is_restricted():
		dt, field = SCOPED_REPORTS[report_name]
		filters = frappe.parse_json(filters) if isinstance(filters, str) else dict(filters or {})
		mine = own_names(dt) or ["-"]
		asked = filters.get(field)
		asked = [asked] if isinstance(asked, str) and asked else (asked or [])
		filters[field] = [n for n in asked if n in mine] or (["-"] if asked else mine)
		filters = json.dumps(filters, default=str)
	return query_report.run(report_name, filters=filters, user=user, ignore_prepared_report=ignore_prepared_report,
		custom_columns=custom_columns, is_tree=is_tree, parent_field=parent_field,
		are_default_filters=are_default_filters, js_filters=js_filters)


def reset_cache(doc=None, method=None):
	"""after_insert of the procurement documents: a document made in this request counts as the user's own at once."""
	frappe.local.bd_visibility = {}
