"""Control Tower register -> real ERP documents (client, 1 Dec 2026).

	bench --site <site> execute bigdaddy_hospitality.migration.control_tower_erp.run --kwargs "{'dry_run': 0}"

Reads the migrated BD Control Tower PR / PO records (see control_tower.py) and creates, choices agreed with the client:
* Items: the requisition item names as NON-STOCK items in "Migrated Items" (no rates, so no stock value is posted).
* Departments: the register's department names, per company, where missing.
* Purchase Requisitions: one per PR No. block / company / department, created as Approved (submitted), with the
  register PR No. kept in "Register PR No." Live-entry rules (7-day rule, urgent evidence, one line per item) and the
  approval steps do not apply to this history; no alerts and no automatic Purchase Orders.
* Purchase Orders: one summary line "Purchase as per register" for the PO amount; the register PO No. kept in
  Reference; linked to its requisition through the PR No. Approved -> submitted, Pending / Verbal approval -> draft
  in Pending Approval, Draft -> draft; Closed -> submitted and closed. No receipts, bills or payments.
* Each Control Tower record is linked to the document made from it, and the two stay in step from then on
  (procurement/control_tower_sync.py).
Re-runnable: records already linked to a document are skipped.
"""

import re
from collections import OrderedDict

import frappe
from frappe.utils import add_days, flt, getdate

ITEM_GROUP = "Migrated Items"
PO_ITEM = "PURCHASE-AS-PER-REGISTER"
NOTE = "Migrated from the Purchase Control Tower workbook"
UOM_MAP = {"nos": "Nos", "pcs": "Nos", "ltr": "Litre", "mtr": "Meter", "kgs": "Kg", "kg": "Kg", "grms": "Gram", "box": "Box",
	"pkt": "Packet", "bag": "Bag", "cum": "Cubic Meter", "set": "Set", "sht": "Sheet", "rll": "Roll", "pair": "Pair",
	"case": "Case", "btl": "Bottle"}
DEFAULT_COMPANY_FOR_UNKNOWN = "Golden Globe Hotels Private Limited"


# ---------------------------------------------------------------------------------------------- masters
def _uom(u):
	name = UOM_MAP.get((u or "nos").strip().lower(), (u or "Nos").strip().title())
	if not frappe.db.exists("UOM", name):
		frappe.get_doc({"doctype": "UOM", "uom_name": name, "must_be_whole_number": 0}).insert(ignore_permissions=True)
	return name


def _item_group():
	if not frappe.db.exists("Item Group", ITEM_GROUP):
		frappe.get_doc({"doctype": "Item Group", "item_group_name": ITEM_GROUP, "parent_item_group": "All Item Groups",
			"is_group": 0}).insert(ignore_permissions=True)
	return ITEM_GROUP


def _code(name):
	return re.sub(r"\s+", " ", (name or "").strip())[:140]


def ensure_item(item_name, uom, cache):
	key = _code(item_name).lower()
	if key in cache:
		return cache[key]
	code = frappe.db.get_value("Item", {"item_name": _code(item_name)}, "name") or \
		(frappe.db.exists("Item", _code(item_name)) and _code(item_name))
	if not code:
		code = _code(item_name)
		frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": code, "item_group": _item_group(),
			"stock_uom": _uom(uom), "is_stock_item": 0, "is_purchase_item": 1, "is_sales_item": 0,
			"include_item_in_manufacturing": 0, "description": f"{code}<br><small>{NOTE}</small>"}).insert(ignore_permissions=True)
	cache[key] = code
	return code


def ensure_po_item():
	if not frappe.db.exists("Item", PO_ITEM):
		frappe.get_doc({"doctype": "Item", "item_code": PO_ITEM, "item_name": "Purchase as per register", "item_group": _item_group(),
			"stock_uom": "Nos", "is_stock_item": 0, "is_purchase_item": 1, "is_sales_item": 0, "include_item_in_manufacturing": 0,
			"description": "Purchase Order value as booked in the Purchase Control Tower register (item lines not recorded there)"
			}).insert(ignore_permissions=True)
	return PO_ITEM


def ensure_department(name, company, cache):
	if not name or not company:
		return None
	key = (name.lower(), company)
	if key in cache:
		return cache[key]
	d = frappe.db.sql("""select name from `tabDepartment` where company = %s and lower(department_name) = %s and is_group = 0
		limit 1""", (company, name.lower()))
	if d:
		cache[key] = d[0][0]
		return d[0][0]
	parent = frappe.db.get_value("Department", {"is_group": 1, "parent_department": ["in", ["", None]]}, "name") or "All Departments"
	doc = frappe.get_doc({"doctype": "Department", "department_name": name, "company": company, "parent_department": parent})
	doc.insert(ignore_permissions=True)
	cache[key] = doc.name
	return doc.name


def store_of(company, cache):
	if company not in cache:
		cache[company] = frappe.db.get_value("BD Location", {"company": company, "is_head_office": 1}, "default_warehouse") \
			or frappe.db.get_value("Warehouse", {"company": company, "is_group": 0, "warehouse_name": "Stores"}, "name") \
			or frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")
	return cache[company]


# ---------------------------------------------------------------------------------------------- run
def _no_workflow():
	"""This run only: documents are created in their final state (history), not walked through the approval steps."""
	from frappe.model.document import Document

	saved = Document.validate_workflow
	Document.validate_workflow = lambda self: None
	return lambda: setattr(Document, "validate_workflow", saved)


def _quiet():
	frappe.flags.bd_migration = True
	frappe.flags.mute_emails = True
	import bigdaddy_hospitality.notifications as N
	import frappe.desk.doctype.notification_log.notification_log as NL

	saved = (N.enqueue_create_notification, NL.enqueue_create_notification)
	N.enqueue_create_notification = NL.enqueue_create_notification = lambda *a, **k: None

	def restore():
		N.enqueue_create_notification, NL.enqueue_create_notification = saved
		frappe.flags.bd_migration = False
		frappe.flags.mute_emails = False
	return restore


def _groups():
	rows = frappe.get_all("BD Control Tower PR", fields=["name", "source_row", "pr_no", "pr_date", "due_date", "priority", "company",
		"department", "location", "buyer", "buyer_manager", "item_name", "uom", "ordered_qty", "material_request"], order_by="source_row")
	blocks, cur = [], None
	for r in rows:
		key = (r.pr_no, str(r.pr_date))
		if cur is None or key != cur[0]:
			cur = (key, [])
			blocks.append(cur)
		cur[1].append(r)
	groups = []
	for _key, lines in blocks:
		sub = OrderedDict()
		for r in lines:
			sub.setdefault((r.company, r.department), []).append(r)
		groups.extend(sub.values())
	return groups


def make_requisitions(out, caches):
	last_date = None
	for lines in _groups():
		if all(l.material_request for l in lines):
			out["pr_existing"] += 1
			last_date = lines[0].pr_date or last_date
			continue
		head = lines[0]
		tdate = getdate(head.pr_date or last_date or "2026-11-01")
		last_date = tdate
		company = head.company
		urgent = any(l.priority == "Urgent" for l in lines)
		store = store_of(company, caches["store"])
		items = []
		for l in lines:
			sched = max(getdate(l.due_date), tdate) if l.due_date else tdate
			items.append({"item_code": ensure_item(l.item_name, l.uom, caches["item"]), "qty": flt(l.ordered_qty) or 1,
				"uom": _uom(l.uom), "schedule_date": sched, "warehouse": store, "description": l.item_name})
		mr = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase", "company": company,
			"transaction_date": tdate, "schedule_date": max(i["schedule_date"] for i in items),
			"bd_department": ensure_department(head.department, company, caches["dept"]),
			"bd_requested_by": head.buyer or "Administrator", "set_warehouse": store,
			"bd_priority": "Urgent" if urgent else "Regular",
			"bd_urgency_justification": f"{NOTE} (marked URGENT there)" if urgent else None,
			"bd_urgency_notes": NOTE if urgent else None, "bd_register_no": head.pr_no,
			"terms": f"{NOTE}. Register PR No.: {head.pr_no or '-'}; location: {head.location or '-'}; buyer: {head.buyer_manager or '-'}.",
			"workflow_state": "Approved", "items": items})
		if mr.meta.has_field("bd_purchase_category"):
			mr.bd_purchase_category = "Routine Purchase"
		mr.flags.ignore_permissions = True
		mr.insert()
		mr.submit()
		for l in lines:
			frappe.db.set_value("BD Control Tower PR", l.name, "material_request", mr.name, update_modified=False)
		out["pr_created"] += 1


def _mr_for(pr_no, company):
	if not pr_no:
		return None
	return frappe.db.get_value("Material Request", {"bd_register_no": pr_no.strip(), "company": company, "docstatus": 1}, "name")


def make_orders(out, caches):
	ensure_po_item()
	pr_company = {}
	for r in frappe.get_all("BD Control Tower PR", fields=["pr_no", "company"]):
		if r.pr_no and r.company:
			pr_company.setdefault(r.pr_no.strip(), set()).add(r.company)
	for ct in frappe.get_all("BD Control Tower PO", fields=["*"], order_by="source_row"):
		if ct.purchase_order and frappe.db.exists("Purchase Order", ct.purchase_order):
			out["po_existing"] += 1
			continue
		company, assumed = ct.company, False
		if not company and ct.pr_no and len(pr_company.get(ct.pr_no.strip(), ())) == 1:
			company = next(iter(pr_company[ct.pr_no.strip()]))
		if not company:
			company, assumed = DEFAULT_COMPANY_FOR_UNKNOWN, True
		pdate = getdate(ct.po_date)
		sched = max(getdate(ct.expected_delivery_date), pdate) if ct.expected_delivery_date else pdate
		mr = _mr_for(ct.pr_no, company)
		state = {"Approved": "Approved", "Pending Approval": "Pending Approval", "Verbal Approval": "Pending Approval"}.get(
			ct.approval_status, "Draft")
		draft_only = assumed or not flt(ct.po_amount)  # to be checked before it is approved
		if draft_only and state == "Approved":
			state = "Pending Approval"
		notes = [NOTE + ".", f"Register PO No.: {ct.po_no}."]
		if ct.payment_terms:
			notes.append(f"Payment terms: {ct.payment_terms}.")
		if assumed:
			notes.append("Company not given in the register: assumed Golden Globe Hotels, check before approving.")
		if not flt(ct.po_amount):
			notes.append("No PO amount in the register: enter the rate before approving.")
		po = frappe.get_doc({"doctype": "Purchase Order", "supplier": ct.supplier, "company": company, "transaction_date": pdate,
			"schedule_date": sched, "currency": ct.currency or "INR", "bd_reference": ct.po_no[:140],
			"bd_department": ensure_department(ct.department, company, caches["dept"]), "set_warehouse": store_of(company, caches["store"]),
			"terms": " ".join(notes), "workflow_state": state,
			"bd_bypass_reason": NOTE + " (no RFQ / comparison recorded there)",
			"items": [{"item_code": PO_ITEM, "item_name": "Purchase as per register", "qty": 1, "uom": "Nos", "rate": flt(ct.po_amount),
				"schedule_date": sched, "warehouse": store_of(company, caches["store"]), "material_request": mr,
				"description": f"Purchase as per register: {ct.po_no}" + (f" (PR {ct.pr_no})" if ct.pr_no else "")}]})
		if ct.currency and ct.currency != frappe.get_cached_value("Company", company, "default_currency"):
			from erpnext.setup.utils import get_exchange_rate

			po.conversion_rate = flt(get_exchange_rate(ct.currency, "INR", pdate)) or None
			if not po.conversion_rate:
				out["errors"].append(f"{ct.po_no}: no {ct.currency}->INR exchange rate for {pdate}; skipped")
				continue
		po.flags.ignore_permissions = True
		po.insert()
		if not flt(ct.po_amount) and flt(po.items[0].rate):  # ERPNext filled in the last price: the register has none
			po.items[0].rate = po.items[0].price_list_rate = 0
			po.save()
		if state == "Approved":
			po.submit()
			if ct.po_status == "Closed":
				po.update_status("Closed")
		frappe.db.set_value("BD Control Tower PO", ct.name, {"purchase_order": po.name, "company": company}, update_modified=False)
		out["po_created"] += 1
		out["po_states"][po.status if po.docstatus else f"Draft ({state})"] = out["po_states"].get(
			po.status if po.docstatus else f"Draft ({state})", 0) + 1
		if assumed:
			out["po_company_assumed"].append(f"{ct.po_no} -> {po.name}")


def setup_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	after = "bd_department" if frappe.get_meta("Material Request").has_field("bd_department") else None
	create_custom_fields({"Material Request": [dict(fieldname="bd_register_no", label="Register PR No.", fieldtype="Data",
		insert_after=after, read_only=1, in_standard_filter=1, no_copy=1,
		description="PR No. in the Purchase Control Tower workbook this requisition was migrated from")]}, update=True)
	frappe.clear_cache(doctype="Material Request")


def run(dry_run: int = 1) -> dict:
	"""dry_run=1 (default): build everything, report, then roll back."""
	frappe.set_user("Administrator")
	setup_fields()
	frappe.db.commit()
	out = {"pr_created": 0, "pr_existing": 0, "po_created": 0, "po_existing": 0, "po_states": {}, "po_company_assumed": [],
		"errors": [], "items_before": frappe.db.count("Item")}
	caches = {"item": {}, "dept": {}, "store": {}}
	restore_wf, restore_quiet = _no_workflow(), _quiet()
	real_commit = frappe.db.commit
	if int(dry_run):  # nothing may be saved half-way in a dry run
		out["commits_blocked"] = 0

		def _blocked(*a, **k):
			out["commits_blocked"] += 1
		frappe.db.commit = _blocked
	try:
		make_requisitions(out, caches)
		make_orders(out, caches)
		frappe.db.delete("Item Price", {"item_code": PO_ITEM})  # no default price for the summary line
		out["items_created"] = frappe.db.count("Item") - out.pop("items_before")
		out["departments_used"] = len(caches["dept"])
		if int(dry_run):
			frappe.db.rollback()
		else:
			frappe.db.commit()
	except Exception:
		frappe.db.rollback()
		raise
	finally:
		frappe.db.commit = real_commit
		restore_wf()
		restore_quiet()
	out["dry_run"] = int(dry_run)
	return out
