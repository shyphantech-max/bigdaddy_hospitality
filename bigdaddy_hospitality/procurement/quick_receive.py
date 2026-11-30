"""After the Purchase Order, in one step, while the store module is not in use yet (client, 30 Nov 2026).

"Quick Receive" on an approved order: confirm what arrived (pending quantity by default), the supplier's challan /
invoice number and date, and it creates AND submits the Goods Receipt (ERPNext's own Purchase Receipt, so stock,
accounts and the order's received % are exactly as with the full form). Optionally it also prepares the Purchase
Bill as a draft for accounts, with the supplier's invoice number filled in.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


def _rows(lines):
	lines = frappe.parse_json(lines) if isinstance(lines, str) else (lines or [])
	return {l.get("po_detail"): flt(l.get("qty")) for l in lines if l.get("po_detail")}


@frappe.whitelist()
def pending_lines(purchase_order: str) -> list[dict]:
	po = frappe.get_doc("Purchase Order", purchase_order)
	po.check_permission("read")
	out = []
	for r in po.items:
		pending = flt(r.qty) - flt(r.received_qty)
		if pending > 1e-9:
			out.append({"po_detail": r.name, "item_code": r.item_code, "item_name": r.item_name, "uom": r.uom,
				"ordered": flt(r.qty), "received": flt(r.received_qty), "pending": pending, "qty": pending,
				"warehouse": r.warehouse})
	return out


@frappe.whitelist(methods=["POST"])
def receive(purchase_order: str, lines=None, posting_date: str | None = None, supplier_delivery_note: str | None = None,
		bill_no: str | None = None, bill_date: str | None = None, remarks: str | None = None, make_bill: int = 0) -> dict:
	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt

	po = frappe.get_doc("Purchase Order", purchase_order)
	po.check_permission("read")
	if po.docstatus != 1:
		frappe.throw(_("Approve (submit) the Purchase Order before receiving against it."))
	if po.status in ("Closed", "On Hold", "Completed", "Delivered"):
		frappe.throw(_("Purchase Order {0} is {1}: nothing can be received against it.").format(po.name, _(po.status)))
	if not frappe.has_permission("Purchase Receipt", "create"):
		frappe.throw(_("You cannot create Goods Receipts. Ask the store or the Purchase Head."), frappe.PermissionError)
	wanted = _rows(lines)
	pr = make_purchase_receipt(po.name)
	keep = []
	for row in pr.items:
		pending = flt(row.qty)
		qty = wanted.get(row.purchase_order_item, pending) if wanted else pending
		if qty <= 1e-9:
			continue
		if qty > pending + 1e-9:
			frappe.throw(_("Row {0} ({1}): receiving {2} is more than the {3} still to come on the order.").format(
				row.idx, row.item_code, qty, pending), title=_("Too much"))
		row.qty = qty
		row.received_qty = qty
		row.rejected_qty = 0
		keep.append(row)
	if not keep:
		frappe.throw(_("Enter the quantity received on at least one line."))
	pr.set("items", keep)
	if posting_date:
		if getdate(posting_date) > getdate(nowdate()):
			frappe.throw(_("The receipt date cannot be in the future."))
		pr.set_posting_time = 1
		pr.posting_date = posting_date
	if supplier_delivery_note:
		pr.supplier_delivery_note = supplier_delivery_note
	if remarks and pr.meta.has_field("remarks"):
		pr.remarks = remarks
	if pr.meta.has_field("bd_prepared_by") and not pr.get("bd_prepared_by"):
		pr.bd_prepared_by = frappe.session.user
	pr.flags.bd_quick_receive = True
	pr.insert()
	pr.submit()
	pr.add_comment("Info", _("Quick Receive against {0} (store module not in use): received and posted in one step").format(po.name))
	out = {"receipt": pr.name, "invoice": None, "bill_note": None}
	if int(make_bill or 0) and not frappe.has_permission("Purchase Invoice", "create"):
		out["bill_note"] = _("The Purchase Bill was not prepared: your role cannot create bills. Accounts can bill it from the Goods Receipt.")
	elif int(make_bill or 0):
		from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

		pi = make_purchase_invoice(pr.name)
		if bill_no:
			pi.bill_no = bill_no
		if bill_date:
			pi.bill_date = bill_date
		pi.insert()
		out["invoice"] = pi.name
	return out
