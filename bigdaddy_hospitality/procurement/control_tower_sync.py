"""Purchase Control Tower <-> ERP, kept in step (client, 1 Dec 2026).

* Every Purchase Order has a Control Tower row: POs raised in the ERP appear by themselves; migrated rows are linked
  to the PO made from them. Approval, release, expected delivery, receipts (delivery status / date), bills (invoice
  no. / date / value, due date) and payments (advance paid, outstanding) flow from the ERP into the row.
* Every submitted Purchase Requisition has its lines in the Control Tower PR register (ordered / received / pending).
* Migrated rows keep what the workbook said until the ERP has something newer (a receipt, a bill, a payment, closing).
* Follow-up dates and payment remarks stay the Control Tower's own (the ERP has no such fields).
Runs on the documents' own events; nothing here changes an ERP document.
"""

import frappe
from frappe.utils import flt, getdate, nowdate
from frappe.utils.user import get_user_fullname

CT_PO, CT_PR = "BD Control Tower PO", "BD Control Tower PR"
ERP_BATCH = "ERP"
STATE = {"Approved": "Approved", "Pending Approval": "Pending Approval", "Rejected": "Rejected", "Cancelled": "Cancelled",
	"Draft": "Draft"}


def _skip():
	return frappe.flags.in_install or frappe.flags.in_migrate or frappe.flags.in_patch or frappe.flags.get("bd_migration") \
		or not frappe.db.exists("DocType", CT_PO)


def _dept_name(dept):
	return frappe.get_cached_value("Department", dept, "department_name") if dept else None


# ---------------------------------------------------------------------------------------------- purchase orders
def sync_po(name):
	po = frappe.get_doc("Purchase Order", name)
	ct_name = frappe.db.get_value(CT_PO, {"purchase_order": name}, "name")
	if not ct_name and po.docstatus == 2:
		return None
	ct = frappe.get_doc(CT_PO, ct_name) if ct_name else frappe.new_doc(CT_PO)
	migrated = bool(ct_name and ct.import_batch and ct.import_batch != ERP_BATCH)
	mrs = sorted({r.material_request for r in po.items if r.material_request})
	v = {"purchase_order": po.name, "company": po.company, "supplier": po.supplier, "vendor_name": po.supplier_name,
		"currency": po.currency, "po_amount": flt(po.grand_total), "po_date": po.transaction_date}
	if not migrated:
		mr = frappe.db.get_value("Material Request", mrs[0], ["transaction_date", "bd_purchase_category"], as_dict=True) \
			if mrs and frappe.get_meta("Material Request").has_field("bd_purchase_category") else None
		v.update({"po_no": po.name, "pr_no": ", ".join(mrs) or None, "pr_date": mr.transaction_date if mr else None,
			"purchase_category": mr.bd_purchase_category if mr else None, "department": _dept_name(po.get("bd_department")),
			"payment_terms": po.get("payment_terms_template"), "expected_delivery_date": po.schedule_date,
			"buyer": po.owner, "buyer_manager": get_user_fullname(po.owner), "import_batch": ERP_BATCH})
	# approval / status
	if po.docstatus == 2:
		v.update(approval_status="Cancelled", po_status="Cancelled", delivery_status="Cancelled")
	elif po.docstatus == 1:
		v["approval_status"] = "Approved"
		if not ct.get("po_release_date") and not migrated:  # released now; an older order: its order date
			v["po_release_date"] = po.transaction_date if frappe.flags.get("bd_backfill") else getdate(nowdate())
	elif not migrated or po.get("workflow_state") in ("Rejected", "Cancelled"):
		v["approval_status"] = STATE.get(po.get("workflow_state") or "Draft", "Draft")
	# delivery (receipts)
	received = flt(po.per_received)
	if po.docstatus == 1 and (received > 0 or not migrated):
		v["delivery_status"] = "Delivered" if received >= 99.99 else "Partially Delivered" if received > 0 else "Pending"
		last = frappe.db.sql("""select max(pr.posting_date) from `tabPurchase Receipt` pr join `tabPurchase Receipt Item` i
			on i.parent = pr.name where pr.docstatus = 1 and i.purchase_order = %s""", po.name)[0][0]
		v["actual_delivery_date"] = last if received >= 99.99 else None
	if po.docstatus == 1:
		status = po.status
		if status == "Closed" or status == "Completed" and received >= 99.99:
			v["po_status"] = "Closed" if status == "Closed" or flt(po.per_billed) >= 99.99 else "Fully Delivered"
		elif received >= 99.99:
			v["po_status"] = "Fully Delivered"
		elif received > 0:
			v["po_status"] = "Partially Delivered"
		elif not migrated:
			v["po_status"] = "Released"
	elif po.docstatus == 0 and not migrated:
		v["po_status"] = "Pending Approval" if po.get("workflow_state") == "Pending Approval" else "Draft"
	# bills and payments
	bills = frappe.db.sql("""select distinct pi.name, pi.bill_no, pi.bill_date, pi.posting_date, pi.grand_total, pi.outstanding_amount,
			pi.due_date from `tabPurchase Invoice` pi join `tabPurchase Invoice Item` i on i.parent = pi.name
		where pi.docstatus = 1 and i.purchase_order = %s""", po.name, as_dict=True)
	if bills:
		v["invoice_no"] = ", ".join(b.bill_no or b.name for b in bills)
		v["invoice_date"] = max(getdate(b.bill_date or b.posting_date) for b in bills)
		v["invoice_value"] = sum(flt(b.grand_total) for b in bills)
		paid_on_bills = sum(flt(b.grand_total) - flt(b.outstanding_amount) for b in bills)
		v["advance_paid"] = flt(po.advance_paid) + paid_on_bills
		open_bills = [b for b in bills if flt(b.outstanding_amount) > 0 and b.due_date]
		v["payment_due_date"] = min(getdate(b.due_date) for b in open_bills) if open_bills else None
	elif flt(po.advance_paid) > 0 or not migrated:
		v["advance_paid"] = flt(po.advance_paid) or None
	ct.update(v)
	ct.flags.ignore_permissions = True
	ct.save()
	return ct.name


def po_event(doc, method=None):
	if not _skip():
		sync_po(doc.name)


def _pos_of(doc):
	pos = {r.get("purchase_order") for r in doc.get("items") or [] if r.get("purchase_order")}
	if doc.doctype == "Payment Entry":
		for ref in doc.get("references") or []:
			if ref.reference_doctype == "Purchase Order":
				pos.add(ref.reference_name)
			elif ref.reference_doctype == "Purchase Invoice":
				pos |= set(frappe.get_all("Purchase Invoice Item", filters={"parent": ref.reference_name}, pluck="purchase_order"))
	return {p for p in pos if p}


def linked_event(doc, method=None):
	"""Purchase Receipt / Purchase Invoice / Payment Entry submitted or cancelled: refresh their orders and requisitions."""
	if _skip():
		return
	for po in _pos_of(doc):
		sync_po(po)
	for mr in {r.get("material_request") for r in doc.get("items") or [] if r.get("material_request")}:
		if mr:
			sync_mr(mr)


# ---------------------------------------------------------------------------------------------- requisitions
def sync_mr(name):
	mr = frappe.get_doc("Material Request", name)
	if mr.material_request_type not in ("Purchase", "Manufacture"):
		return
	rows = frappe.get_all(CT_PR, filters={"material_request": name}, fields=["name", "import_batch", "item_name", "source_row"],
		order_by="source_row, creation")
	if mr.docstatus == 2:
		for r in rows:
			if r.import_batch == ERP_BATCH:
				frappe.delete_doc(CT_PR, r.name, ignore_permissions=True, force=True)
		return
	if mr.docstatus != 1:
		return
	migrated = any(r.import_batch and r.import_batch != ERP_BATCH for r in rows)
	by_item = {}
	for r in rows:
		by_item.setdefault((r.item_name or "").strip().lower(), []).append(r.name)
	buyers = frappe.get_all("ToDo", filters={"reference_type": "Material Request", "reference_name": name, "status": ["!=", "Cancelled"]},
		pluck="allocated_to")
	for it in mr.items:
		key = (it.item_name or it.item_code or "").strip().lower()
		names = by_item.get(key) or []
		ct = frappe.get_doc(CT_PR, names.pop(0)) if names else None
		if not ct:
			if migrated:
				continue  # a migrated requisition keeps its register lines
			ct = frappe.new_doc(CT_PR)
			ct.update({"import_batch": ERP_BATCH, "material_request": name})
		received = flt(it.received_qty)
		v = {"material_request": name, "company": mr.company}
		if not migrated:
			v.update({"pr_no": mr.name, "pr_date": mr.transaction_date, "due_date": it.schedule_date,
				"priority": "Urgent" if mr.get("bd_priority") == "Urgent" else "Regular",
				"department": _dept_name(mr.get("bd_department")), "item_name": it.item_name or it.item_code,
				"uom": it.uom, "ordered_qty": flt(it.qty), "received_qty": received,
				"buyer": buyers[0] if buyers else None, "buyer_manager": get_user_fullname(buyers[0]) if buyers else None})
		elif received > 0:
			v["received_qty"] = received
		ct.update(v)
		ct.flags.ignore_permissions = True
		ct.save()


def mr_event(doc, method=None):
	if not _skip() and doc.material_request_type in ("Purchase", "Manufacture"):
		sync_mr(doc.name)


# ---------------------------------------------------------------------------------------------- forms
@frappe.whitelist()
def control_tower_of(doctype: str, name: str) -> dict:
	"""For the PO / requisition form: the Control Tower record(s) of this document."""
	frappe.get_doc(doctype, name).check_permission("read")
	if doctype == "Purchase Order":
		return {"po": frappe.db.get_value(CT_PO, {"purchase_order": name}, "name")}
	return {"pr_lines": frappe.db.count(CT_PR, {"material_request": name})}


def resync_all():
	"""Daily, and after the migration: every linked order and requisition, so nothing drifts."""
	if not frappe.db.exists("DocType", CT_PO):
		return
	for po in frappe.get_all(CT_PO, filters={"purchase_order": ["is", "set"]}, pluck="purchase_order"):
		if frappe.db.exists("Purchase Order", po):
			sync_po(po)
	for mr in frappe.get_all(CT_PR, filters={"material_request": ["is", "set"]}, pluck="material_request", distinct=True):
		if frappe.db.exists("Material Request", mr):
			sync_mr(mr)
	frappe.db.commit()


def backfill():
	"""Orders and requisitions already in the ERP that have no Control Tower row yet."""
	done = {"po": 0, "pr": 0}
	frappe.flags.bd_backfill = True
	linked = set(frappe.get_all(CT_PO, filters={"purchase_order": ["is", "set"]}, pluck="purchase_order"))
	for po in frappe.get_all("Purchase Order", filters={"docstatus": ["<", 2]}, pluck="name"):
		if po not in linked:
			sync_po(po)
			done["po"] += 1
	have = set(frappe.get_all(CT_PR, filters={"material_request": ["is", "set"]}, pluck="material_request", distinct=True))
	for mr in frappe.get_all("Material Request", filters={"docstatus": 1, "material_request_type": ["in", ["Purchase", "Manufacture"]]},
			pluck="name"):
		if mr not in have:
			sync_mr(mr)
			done["pr"] += 1
	frappe.db.commit()
	return done
