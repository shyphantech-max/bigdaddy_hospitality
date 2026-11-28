"""Purchase Requisition (Material Request type Purchase) and Material Indent (Transfer / Issue).

Two separate flows on ERPNext's Material Request, each with its own number series, menu entry, form title
and approval path:
	Material Indent       Draft -> Department Head -> Sent to Store (submitted) -> Issue Vouchers -> closure
	Purchase Requisition  Draft -> L1 Department Head -> L2 Finance -> L3 Operations [-> L4 -> L5 by value]
						  -> Approved (submitted) -> Purchase Head assigns -> RFQ -> quotations -> comparison
						  -> commercial approval -> Purchase Order
Approval never creates a Purchase Order.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from bigdaddy_hospitality.notifications import notify, users_with_roles
from bigdaddy_hospitality.procurement import approval, enabled, is_material_indent, is_purchase_requisition, settings

FIRST_PENDING = "Pending Department Head"
INDENT_DONE = "Sent to Store"

FULL_VIEW_ROLES = {"System Manager", "BD Implementation Team", "BD Finance Approver", "BD Operations Head",
	"BD Corporate Management", "BD Ownership", "BD Store Head", "Stock Manager", "Accounts Manager", "Auditor"}
SCOPED_ROLES = {"BD Department Head", "BD Department Requester", "BD Purchase Head", "BD Purchase Executive", "Stock User"}


def label(doc) -> str:
	return _("Purchase Requisition") if is_purchase_requisition(doc) else _("Material Indent")


# ---- validate ------------------------------------------------------------------------------------


def validate(doc, method=None):
	if not enabled():
		return
	if doc.material_request_type not in ("Purchase", "Material Transfer", "Material Issue"):
		frappe.throw(_("Only Purchase Requisitions and Material Indents are used: choose Purchase, Material Transfer or Material Issue"))
	if doc.is_new() and not doc.get("bd_requested_by"):
		doc.bd_requested_by = frappe.session.user
	if not doc.get("bd_department"):
		doc.bd_department = frappe.db.get_value("User", doc.bd_requested_by or frappe.session.user, "bd_department")
	if not doc.get("bd_department"):
		frappe.throw(_("Requesting Department is required (set it on your user, or ask the implementation team)"))
	doc.bd_priority = doc.get("bd_priority") or "Regular"
	if doc.bd_priority == "Urgent" and not (doc.get("bd_urgency_justification") or "").strip():
		frappe.throw(_("An Urgent requisition needs the reason for urgency"))
	_validate_dates(doc)
	_estimate_value(doc)
	if is_purchase_requisition(doc):
		doc.bd_required_levels = approval.required_levels_for(doc.bd_estimated_value) \
			if approval.basis_includes("estimated") else 3
		doc.bd_required_levels = max(3, cint(doc.bd_required_levels))
	else:
		doc.bd_required_levels = 1

	tr = approval.guard_transition(doc, "requisition")
	approval.retrigger_on_material_change(doc, FIRST_PENDING)
	if tr and tr["to"] == FIRST_PENDING:
		stock_check(doc)


def _validate_dates(doc):
	tdate = getdate(doc.transaction_date)
	if doc.get("schedule_date") and getdate(doc.schedule_date) < tdate:
		frappe.throw(_("Required By cannot be before the requisition date"))
	for row in doc.items:
		if row.schedule_date and getdate(row.schedule_date) < tdate:
			frappe.throw(_("Row {0}: Required By ({1}) cannot be before the requisition date ({2})").format(
				row.idx, frappe.format(row.schedule_date, "Date"), frappe.format(tdate, "Date")))


def _set_cost_centers(doc):
	"""Lines carry the requesting department's budget cost centre (else the location's) unless one was chosen,
	so budgets (ours and ERPNext's own check) see the right cost centre."""
	cc = (frappe.get_cached_value("Department", doc.bd_department, "bd_cost_center") if doc.get("bd_department") else None) \
		or (frappe.get_cached_value("BD Location", doc.bd_location, "cost_center") if doc.get("bd_location") else None)
	if not cc:
		return
	default = frappe.get_cached_value("Company", doc.company, "cost_center")
	for row in doc.items:
		if not row.get("cost_center") or row.cost_center == default:
			row.cost_center = cc


def _estimate_value(doc):
	_set_cost_centers(doc)
	total = 0
	for row in doc.items:
		if not flt(row.rate) and row.item_code:
			rate = flt(frappe.db.get_value("Item", row.item_code, "last_purchase_rate")) or flt(
				frappe.db.get_value("Item", row.item_code, "valuation_rate"))
			if rate:
				row.rate = rate * (flt(row.conversion_factor) or 1)
		row.amount = flt(row.qty) * flt(row.rate)
		total += row.amount
	doc.bd_estimated_value = total


def store_of(doc, row=None):
	if row is not None and doc.material_request_type == "Material Transfer":
		return row.from_warehouse or doc.set_from_warehouse
	if row is not None and row.warehouse:
		return row.warehouse
	if doc.get("set_warehouse"):
		return doc.set_warehouse
	if doc.get("bd_location"):
		return frappe.get_cached_value("BD Location", doc.bd_location, "default_warehouse")
	return None


def availability(doc) -> list[dict]:
	out = []
	for row in doc.items:
		wh = store_of(doc, row)
		if doc.material_request_type == "Purchase" and doc.get("bd_location"):
			wh = frappe.get_cached_value("BD Location", doc.bd_location, "default_warehouse") or wh
		avail = flt(frappe.db.get_value("Bin", {"item_code": row.item_code, "warehouse": wh}, "actual_qty")) if wh else 0
		is_stock = frappe.get_cached_value("Item", row.item_code, "is_stock_item")
		out.append({"row": row.idx, "name": row.name, "item_code": row.item_code, "qty": flt(row.stock_qty) or flt(row.qty),
			"available": avail, "store": wh, "is_stock_item": is_stock,
			"status": "na" if not is_stock else ("full" if avail >= (flt(row.stock_qty) or flt(row.qty)) else
				("partial" if avail > 0 else "none"))})
	return out


def stock_check(doc):
	"""At Send for Approval: guide to a Material Indent when the store already holds the material."""
	if is_material_indent(doc):
		short = [a for a in availability(doc) if a["status"] in ("partial", "none")]
		if short:
			frappe.msgprint(_("The store does not hold the full quantity of: {0}. The store can issue part now; the rest stays pending.").format(
				", ".join(a["item_code"] for a in short)), indicator="orange", alert=True)
		return
	if doc.get("bd_purpose") == "Store Replenishment":
		return
	mode = settings().stock_check or "Warn"
	if mode == "Off":
		return
	avail = availability(doc)
	full = [a for a in avail if a["status"] == "full"]
	part = [a for a in avail if a["status"] == "partial"]
	if not (full or part):
		return
	msg = _("The store already holds stock for this requisition:") + "<ul>" + "".join(
		f"<li>{a['item_code']}: {_('need')} {a['qty']:g}, {_('in store')} {a['available']:g}</li>" for a in full + part) + "</ul>"
	msg += _("Raise a Material Indent for the available quantity (use <b>Split by Stock</b> on the requisition).")
	if mode == "Block" and len(full) == len(avail):
		frappe.throw(msg, title=_("Use a Material Indent"))
	frappe.msgprint(msg, title=_("Stock available"), indicator="orange")


@frappe.whitelist(methods=["POST"])
def split_by_stock(name: str) -> dict:
	"""Draft PR -> Material Indent for what the store holds + PR reduced to the shortfall."""
	doc = frappe.get_doc("Material Request", name)
	doc.check_permission("write")
	if doc.docstatus != 0 or doc.material_request_type != "Purchase" or doc.workflow_state not in (None, "", "Draft",
			"Returned for Correction"):
		frappe.throw(_("Only a draft Purchase Requisition can be split"))
	avail = {a["name"]: a for a in availability(doc)}
	indent_rows, keep = [], []
	for row in doc.items:
		a = avail[row.name]
		take = min(a["available"], a["qty"]) if a["is_stock_item"] else 0
		factor = flt(row.conversion_factor) or 1
		if take > 0:
			indent_rows.append({"item_code": row.item_code, "qty": take / factor, "uom": row.uom,
				"conversion_factor": factor, "schedule_date": row.schedule_date, "warehouse": a["store"],
				"description": row.description})
		rest = a["qty"] - take
		if rest > 1e-9:
			row.qty = rest / factor
			keep.append(row)
	if not indent_rows:
		frappe.throw(_("Nothing in store to issue"))
	indent = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Material Issue",
		"company": doc.company, "bd_location": doc.get("bd_location"), "bd_department": doc.bd_department,
		"bd_requested_by": doc.bd_requested_by, "transaction_date": doc.transaction_date,
		"schedule_date": doc.schedule_date, "set_warehouse": doc.get("set_warehouse"),
		"bd_priority": doc.get("bd_priority"), "bd_urgency_justification": doc.get("bd_urgency_justification"),
		"terms": doc.get("terms"), "items": indent_rows})
	indent.insert()
	result = {"indent": indent.name, "requisition": None}
	if keep:
		doc.set("items", keep)
		doc.save()
		result["requisition"] = doc.name
	else:
		frappe.delete_doc("Material Request", doc.name)
	return result


@frappe.whitelist()
def get_availability(name: str) -> list[dict]:
	doc = frappe.get_doc("Material Request", name)
	doc.check_permission("read")
	return availability(doc)


# ---- events ------------------------------------------------------------------------------------------


def on_update(doc, method=None):
	if enabled():
		approval.notify_after_transition(doc, label(doc))


def on_submit(doc, method=None):
	if not enabled():
		return
	approval.notify_after_transition(doc, label(doc))
	if is_purchase_requisition(doc):
		doc.db_set("bd_assignment_status", "Unassigned", update_modified=False)
		notify(users_with_roles("BD Purchase Head"), _("Approved Purchase Requisition {0} is ready for assignment").format(
			doc.name), doc)
	else:
		notify(users_with_roles("BD Store Head", "Stock Manager"), _("Approved Material Indent {0} from {1}: issue from the store").format(
			doc.name, doc.bd_department), doc)


# ---- record visibility ------------------------------------------------------------------------------


def _departments_headed(user):
	heads = frappe.get_all("Department", {"bd_department_head": user}, ["name", "lft", "rgt"])
	names = set()
	for d in heads:
		names.update(frappe.get_all("Department", {"lft": [">=", d.lft], "rgt": ["<=", d.rgt]}, pluck="name"))
	return names


def mr_conditions(user=None) -> str:
	"""permission_query_conditions for Material Request."""
	if not enabled():
		return ""
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or roles & FULL_VIEW_ROLES:
		return ""
	esc = frappe.db.escape
	t = "`tabMaterial Request`"
	parts = [f"{t}.owner = {esc(user)}", f"{t}.bd_requested_by = {esc(user)}"]
	if "BD Department Head" in roles:
		depts = _departments_headed(user)
		if depts:
			parts.append(f"{t}.bd_department in ({', '.join(esc(d) for d in depts)})")
	if "BD Department Requester" in roles:
		dept = frappe.db.get_value("User", user, "bd_department")
		if dept:
			parts.append(f"{t}.bd_department = {esc(dept)}")
	if "BD Purchase Head" in roles:
		parts.append(f"({t}.material_request_type = 'Purchase' and {t}.docstatus = 1)")
	if "BD Purchase Executive" in roles:
		parts.append(f"{t}.name in (select material_request from `tabBD Procurement Task` "
			f"where assigned_to = {esc(user)} and status != 'Cancelled')")
	if "Stock User" in roles:  # store staff: approved indents to issue
		parts.append(f"({t}.material_request_type in ('Material Transfer', 'Material Issue') and {t}.docstatus = 1)")
	if not roles & SCOPED_ROLES:
		return ""  # roles this module does not scope (e.g. legacy Purchase User) keep ERPNext's own rules
	return "(" + " or ".join(parts) + ")"


def mr_has_permission(doc, ptype=None, user=None) -> bool:
	"""Frappe treats ANY falsy return as a denial: return True whenever this module does not restrict."""
	if not enabled() or not doc.name or doc.is_new() or not frappe.db.exists("Material Request", doc.name):
		return True  # controls off, or creation (governed by role permissions)
	cond = mr_conditions(user)
	if not cond:
		return True
	return bool(frappe.db.sql(f"select 1 from `tabMaterial Request` where name = %s and {cond}", doc.name))
