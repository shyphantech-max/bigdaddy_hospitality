"""Material Request = Purchase Requisition (type Purchase) and Material Indent (Material Transfer / Issue).

Native ERPNext keeps the quantities: `ordered_qty` on each line is the qty already ordered (Purchase)
or issued/transferred by submitted Stock Entries (Indent). This module only adds classification,
department/requester, pending/indent status for display & reports, availability, notifications and
auto-creation of Purchase Orders on approval.
"""

import frappe
from frappe import _
from frappe.utils import flt, get_link_to_form

from bigdaddy_hospitality.notifications import notify, users_with_roles
from bigdaddy_hospitality.procurement import enabled as procurement_enabled

INDENT_TYPES = ("Material Transfer", "Material Issue")


def requisition_type(mr_type: str) -> str:
	if mr_type == "Purchase":
		return "Purchase Requisition"
	if mr_type in INDENT_TYPES:
		return "Material Indent"
	if mr_type == "Manufacture":
		return "Work Order Requisition"
	return "Other"


def source_warehouse(mr, row) -> str | None:
	"""Warehouse the material leaves from (the 'store')."""
	if mr.material_request_type == "Material Transfer":
		return row.from_warehouse or mr.set_from_warehouse
	if mr.material_request_type == "Material Issue":
		return row.warehouse or mr.set_warehouse
	return row.warehouse or mr.set_warehouse


def available_qty(item_code: str, warehouse: str | None) -> float:
	if not (item_code and warehouse):
		return 0.0
	return flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty"))


@frappe.whitelist()
def get_line_context(item_code: str, warehouse: str | None = None, company: str | None = None) -> dict:
	"""Called from the form as soon as an item/warehouse is chosen (no save needed)."""
	if not frappe.has_permission("Item", "read", item_code):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	item = frappe.db.get_value("Item", item_code, ["is_stock_item", "stock_uom"], as_dict=True) or {}
	supplier = None
	if company:
		supplier = frappe.db.get_value("Item Default", {"parent": item_code, "company": company}, "default_supplier")
	return {
		"is_stock_item": item.get("is_stock_item"),
		"stock_uom": item.get("stock_uom"),
		"available_qty": available_qty(item_code, warehouse),
		"default_supplier": supplier,
	}


# ---- doc events ---------------------------------------------------------------------------------


def _lock_requested_by(doc):
	"""Requested By is the person who raised the requisition (client, 2 Dec 2026): the signed-in user on a new one,
	never changed afterwards. Imports, migrations and system-created requisitions keep what they bring."""
	system = (frappe.flags.in_import or frappe.flags.in_migrate or frappe.flags.in_patch or frappe.flags.in_install
		or doc.flags.get("bd_system") or frappe.session.user in ("Administrator", "Guest"))
	if doc.is_new():
		if not system or not doc.bd_requested_by:
			doc.bd_requested_by = frappe.session.user
		return
	before = frappe.db.get_value("Material Request", doc.name, "bd_requested_by")
	if before and doc.bd_requested_by != before and not system:
		doc.bd_requested_by = before
	elif not doc.bd_requested_by:
		doc.bd_requested_by = before or doc.owner


def validate(doc, method=None):
	doc.bd_requisition_type = requisition_type(doc.material_request_type)
	_lock_requested_by(doc)
	if doc.bd_requisition_type == "Material Indent" and not doc.bd_department and not procurement_enabled():
		frappe.throw(_("Select the Requesting Department for this Indent"))  # procurement controls default it

	for row in doc.items:
		row.bd_source_available_qty = available_qty(row.item_code, source_warehouse(doc, row))
		if doc.material_request_type == "Purchase" and not row.bd_supplier:
			row.bd_supplier = frappe.db.get_value(
				"Item Default", {"parent": row.item_code, "company": doc.company}, "default_supplier"
			)
		row.bd_pending_qty = max(flt(row.stock_qty) - flt(row.ordered_qty), 0)
	if doc.docstatus == 0 and doc.bd_requisition_type == "Material Indent":
		doc.bd_indent_status = "Pending"


def on_submit(doc, method=None):
	refresh_indent_status(doc.name)
	if frappe.flags.get("bd_migration"):  # migrated history: no alerts, no automatic Purchase Orders
		return
	if procurement_enabled():
		return  # procurement.requisition.on_submit notifies; approval never creates Purchase Orders
	if doc.bd_requisition_type == "Material Indent":
		notify(
			users_with_roles("Stock Manager"),
			_("New Indent {0} from {1}: {2} item(s) requested").format(doc.name, doc.bd_department, len(doc.items)),
			doc,
		)
	elif doc.bd_requisition_type == "Purchase Requisition":
		pos = auto_create_purchase_orders(doc)
		msg = _("Purchase Requisition {0} approved").format(doc.name)
		if pos:
			msg += ". " + _("Draft Purchase Order(s): {0}").format(", ".join(pos))
		# only the people it concerns (client, 30 Nov): the Purchase Head assigns it, the requester follows it;
		# executives hear about it when it is assigned to them
		from bigdaddy_hospitality.procurement.ownership import purchase_heads

		notify(purchase_heads() + [doc.bd_requested_by, doc.owner], msg, doc)


def on_cancel(doc, method=None):
	refresh_indent_status(doc.name)


def auto_create_purchase_orders(doc) -> list[str]:
	"""Approved requisition -> one draft PO per supplier, via ERPNext's own mapper (pending qty only)."""
	if procurement_enabled() or not frappe.db.get_single_value("Buying Settings", "bd_auto_create_po"):
		return []
	from erpnext.stock.doctype.material_request.material_request import make_purchase_orders_by_supplier

	rows, missing = [], []
	for d in doc.items:
		pending = flt(d.stock_qty) - flt(d.ordered_qty)
		if pending <= 0:
			continue
		if not d.bd_supplier:
			missing.append(d.item_code)
			continue
		rows.append({"material_request_item": d.name, "item_code": d.item_code, "supplier": d.bd_supplier,
			"qty": pending / (flt(d.conversion_factor) or 1)})
	if missing:
		frappe.msgprint(_("No supplier for {0}: create their Purchase Order manually").format(", ".join(missing)),
			indicator="orange")
	if not rows:
		return []
	frappe.flags.bd_auto_po = True  # flagged "Comparison Bypassed" with the automatic reason (procurement.direct_po)
	try:
		pos = make_purchase_orders_by_supplier(doc.name, rows)
	finally:
		frappe.flags.bd_auto_po = False
	frappe.msgprint(_("Draft Purchase Order(s) created: {0}").format(
		", ".join(get_link_to_form("Purchase Order", p) for p in pos)), indicator="green")
	return pos


# ---- status --------------------------------------------------------------------------------------


def compute_indent_status(mr) -> str | None:
	if requisition_type(mr.material_request_type) != "Material Indent":
		return None
	if mr.docstatus == 2:
		return "Cancelled"
	if mr.status == "Stopped":
		return "Stopped"
	if mr.docstatus == 0:
		return "Pending"
	issued = [flt(d.ordered_qty) for d in mr.items]
	if all(flt(d.ordered_qty) >= flt(d.stock_qty) - 1e-9 for d in mr.items):
		return "Fully Issued"
	if any(issued):
		return "Partially Issued"
	return "Pending"


def refresh_indent_status(mr_name: str) -> str | None:
	mr = frappe.get_doc("Material Request", mr_name)
	for d in mr.items:
		frappe.db.set_value("Material Request Item", d.name, "bd_pending_qty",
			max(flt(d.stock_qty) - flt(d.ordered_qty), 0), update_modified=False)
	status = compute_indent_status(mr)
	if status:
		frappe.db.set_value("Material Request", mr.name, "bd_indent_status", status, update_modified=False)
	return status


def on_update_after_submit(doc, method=None):
	refresh_indent_status(doc.name)
