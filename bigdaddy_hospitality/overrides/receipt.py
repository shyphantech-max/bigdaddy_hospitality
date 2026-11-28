"""Purchase Receipt: receipt number, Prepared By, and receiving status on top of ERPNext's own flow.

Receiving status (bd_receipt_status) is separate from ERPNext's billing status (To Bill / Completed):
  In Transit          draft receipt marked "in transit": goods are on the way, nothing posted to stock
  Partially Received  submitted; the purchase order still has quantity to come, or goods were rejected
  Received            submitted; everything ordered on the linked lines has arrived
Submitting ("Mark as Received") is ERPNext's normal submit, so stock and accounting entries are unchanged.
"""

import frappe
from frappe import _
from frappe.utils import flt

STATUS_FIELD = "bd_receipt_status"


def validate(doc, method=None):
	doc.bd_receipt_no = doc.name
	if doc.get("bd_prepared_by"):
		user = frappe.db.get_value("User", doc.bd_prepared_by, ["enabled", "user_type"], as_dict=True)
		if not user or not user.enabled or user.user_type != "System User":
			frappe.throw(_("Prepared By must be an active system user"), title=_("Invalid Prepared By"))
	if doc.docstatus == 0 and doc.get(STATUS_FIELD) not in (None, "", "In Transit"):
		doc.set(STATUS_FIELD, "In Transit")  # received statuses only come from submitting


def on_submit(doc, method=None):
	doc.db_set(STATUS_FIELD, None if doc.is_return else receiving_status(doc), update_modified=False)


def on_cancel(doc, method=None):
	doc.db_set(STATUS_FIELD, None, update_modified=False)


def receiving_status(doc) -> str:
	"""Received unless a linked purchase order still has quantity to come or something was rejected.
	Runs after ERPNext has updated the order's received quantities for this receipt."""
	if any(flt(i.rejected_qty) > 0 for i in doc.items):
		return "Partially Received"
	for po in {i.purchase_order for i in doc.items if i.purchase_order}:
		if flt(frappe.db.get_value("Purchase Order", po, "per_received")) < 99.99:
			return "Partially Received"
	return "Received"


def backfill(dry_run: bool = False) -> dict:
	"""One-off for receipts made before these fields existed: receipt no., status, and Gate Entry
	numbers copied into Reference # where that is empty (the Gate Entry field is now hidden)."""
	out = {"receipt_no": 0, "status": 0, "reference": 0}
	for r in frappe.get_all("Purchase Receipt", ["name", "docstatus", "is_return", "bd_receipt_no", STATUS_FIELD,
			"bd_reference", "bd_gate_entry_no"]):
		vals = {}
		if r.bd_receipt_no != r.name:
			vals["bd_receipt_no"] = r.name
			out["receipt_no"] += 1
		if r.docstatus == 1 and not r.is_return and not r.get(STATUS_FIELD):
			vals[STATUS_FIELD] = receiving_status(frappe.get_doc("Purchase Receipt", r.name))
			out["status"] += 1
		if r.bd_gate_entry_no and not r.bd_reference:
			vals["bd_reference"] = r.bd_gate_entry_no
			out["reference"] += 1
		if vals and not dry_run:
			frappe.db.set_value("Purchase Receipt", r.name, vals, update_modified=False)
	if not dry_run:
		frappe.db.commit()
	return out


@frappe.whitelist()
def system_users(doctype, txt, searchfield, start, page_len, filters):
	"""Prepared By picker: active system users only."""
	return frappe.db.sql(
		"""select name, full_name from `tabUser`
		where enabled = 1 and user_type = 'System User' and name not in ('Administrator', 'Guest')
			and (name like %(t)s or full_name like %(t)s)
		order by full_name limit %(start)s, %(len)s""",
		{"t": f"%{txt}%", "start": int(start), "len": int(page_len)},
	)
