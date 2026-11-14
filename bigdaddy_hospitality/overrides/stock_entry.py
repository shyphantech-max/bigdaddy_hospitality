"""Stock Entry as Issue Voucher against a Material Indent.

Stock moves and the indent's issued qty are 100% native ERPNext (Stock Ledger + Material Request
`ordered_qty`). This adds: pick a pending indent, fetch its outstanding lines, an explicit authorisation
gate for issuing above the pending qty, status refresh and notifications.
"""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt

from bigdaddy_hospitality.notifications import notify, users_with_roles
from bigdaddy_hospitality.overrides.material_request import refresh_indent_status

PENDING_FILTERS = {
	"docstatus": 1,
	"bd_requisition_type": "Material Indent",
	"status": ["not in", ["Stopped", "Cancelled", "Issued", "Transferred"]],
	"per_ordered": ["<", 100],
}


@frappe.whitelist()
def get_indent_items(indent: str) -> dict:
	"""Map a pending indent to an Issue Voucher using ERPNext's own make_stock_entry (pending qty only)."""
	from erpnext.stock.doctype.material_request.material_request import make_stock_entry

	mr = frappe.get_doc("Material Request", indent)
	mr.check_permission("read")
	if not frappe.db.exists("Material Request", {"name": indent, **PENDING_FILTERS}):
		frappe.throw(_("Indent {0} has no pending quantity (fully issued, stopped or cancelled)").format(indent))

	se = make_stock_entry(indent)
	by_row = {d.name: d for d in mr.items}
	items = []
	for it in se.items:
		src = by_row.get(it.material_request_item)
		if not src or flt(it.qty) <= 0:
			continue
		it.bd_requested_qty = src.qty
		it.bd_pending_qty = flt(it.qty)
		items.append(it.as_dict())
	return {
		"stock_entry_type": se.stock_entry_type,
		"purpose": se.purpose,
		"from_warehouse": se.from_warehouse,
		"to_warehouse": se.to_warehouse,
		"bd_department": mr.bd_department,
		"bd_requested_by": mr.bd_requested_by,
		"items": items,
	}


def validate(doc, method=None):
	if doc.bd_indent:
		for d in doc.items:
			if not d.material_request:
				d.material_request = doc.bd_indent
		if doc.purpose not in ("Material Issue", "Material Transfer"):
			frappe.throw(_("An Issue Voucher against an Indent must be a Material Issue or Material Transfer"))
		if not doc.bd_issued_by:
			doc.bd_issued_by = frappe.session.user
	validate_pending_qty(doc)


def validate_pending_qty(doc):
	"""Issuing less than pending is fine (partial issue). More than pending needs explicit authorisation."""
	issue = defaultdict(float)
	for d in doc.items:
		if d.material_request and d.material_request_item:
			issue[d.material_request_item] += flt(d.transfer_qty) or flt(d.qty) * flt(d.conversion_factor or 1)
	if not issue:
		return

	rows = frappe.get_all(
		"Material Request Item",
		filters={"name": ["in", list(issue)]},
		fields=["name", "parent", "item_code", "stock_qty", "qty", "ordered_qty"],
	)
	authorised = bool(doc.bd_authorised_excess) and "Stock Manager" in frappe.get_roles()
	if doc.bd_authorised_excess and not authorised:
		frappe.throw(_("Only a Stock Manager can authorise issuing above the pending quantity"), frappe.PermissionError)

	for r in rows:
		# validate runs before ERPNext's on_submit hook adds this voucher to ordered_qty
		pending = max(flt(r.stock_qty) - flt(r.ordered_qty), 0)
		for d in doc.items:
			if d.material_request_item == r.name:
				d.bd_requested_qty = r.qty
				d.bd_pending_qty = pending
		if issue[r.name] > pending + 1e-9 and not authorised:
			frappe.throw(
				_("{0}: issuing {1} but only {2} is pending on Indent {3}. Reduce the quantity, or a Stock Manager "
				  "must tick 'Authorise issue above pending qty'.").format(
					frappe.bold(r.item_code), issue[r.name], pending, r.parent),
				title=_("Over-issue blocked"),
			)


def _after_change(doc, verb):
	indents = {d.material_request for d in doc.items if d.material_request}
	for name in indents:
		if frappe.db.get_value("Material Request", name, "bd_requisition_type") != "Material Indent":
			continue
		status = refresh_indent_status(name)
		mr = frappe.get_doc("Material Request", name)
		if verb == "issued":
			subject = (_("Indent {0} fully issued ({1})") if status == "Fully Issued"
				else _("Indent {0} partially issued ({1}); balance pending")).format(name, doc.name)
		else:
			subject = _("Issue Voucher {0} cancelled; Indent {1} is {2} again").format(doc.name, name, status)
		notify([mr.bd_requested_by, mr.owner] + users_with_roles("Stock Manager"), subject, mr)


def on_submit(doc, method=None):
	_after_change(doc, "issued")


def on_cancel(doc, method=None):
	_after_change(doc, "cancelled")
