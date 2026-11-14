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


@frappe.whitelist()
def home_summary() -> dict:
	"""Everything the home screen shows, evaluated now with the signed-in user's permissions.

	figures: dashboard Number Cards the user may read; trend: submitted sales per day for the last
	7 days (if the user may read Sales Invoice); attention: open items needing action, plus the
	user's own open tasks. Nothing is stored or hard-coded."""
	from frappe.desk.doctype.number_card.number_card import get_result
	from frappe.utils import add_days, getdate, today

	figures = []
	for label, card, route in HOME_FIGURES:
		if not frappe.db.exists("Number Card", card):
			continue
		doc = frappe.get_cached_doc("Number Card", card)
		if not frappe.has_permission(doc.document_type, "read"):
			continue
		try:
			value = get_result(doc.as_dict(), doc.filters_json)
		except frappe.PermissionError:
			frappe.clear_last_message()
			continue
		figures.append({"label": label, "value": value, "currency": doc.currency if doc.function in ("Sum", "Average")
			else None, "route": route, "color": doc.color})

	trend = None
	if frappe.has_permission("Sales Invoice", "read"):
		start = add_days(today(), -6)
		rows = frappe.get_list("Sales Invoice", filters={"docstatus": 1, "posting_date": [">=", start]},
			fields=["posting_date", {"SUM": "base_grand_total", "as": "total"}], group_by="posting_date")
		by_day = {getdate(r.posting_date): flt(r.total) for r in rows}
		days = [getdate(add_days(start, i)) for i in range(7)]
		trend = {"labels": [d.strftime("%a %d") for d in days], "values": [by_day.get(d, 0) for d in days],
			"currency": frappe.db.get_default("currency") or "INR"}

	attention = []
	for label, doctype, filters, route in ATTENTION:
		if not frappe.has_permission(doctype, "read"):
			continue
		if "workflow_state" in filters and not frappe.get_meta(doctype).has_field("workflow_state"):
			continue
		count = frappe.db.count(doctype, filters) if frappe.session.user == "Administrator" else len(
			frappe.get_list(doctype, filters=filters, pluck="name", limit=1000))
		if count:
			attention.append({"label": label, "count": count, "route": route})
	tasks = frappe.db.count("ToDo", {"allocated_to": frappe.session.user, "status": "Open"})
	if tasks:
		attention.append({"label": "My open tasks", "count": tasks, "route": "/desk/todo?status=Open"})

	return {"figures": figures, "trend": trend, "attention": attention}
