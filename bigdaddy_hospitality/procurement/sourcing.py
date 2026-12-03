"""RFQ, supplier quotations, supplier classification and Purchase Order guards.

RFQ        made from approved + assigned requisition lines (BD Procurement Task); a line's RFQ quantities can
		   never exceed its assigned quantity; registered AND prospective suppliers may be invited.
Supplier   classified Prospective / Registered / Blocked. Prospective suppliers can receive RFQs and quote;
		   only Registered suppliers can receive Purchase Orders. Registration is restricted. Duplicates are
		   refused by GSTIN, PAN, legal name, email and mobile.
PO         only from an approved Quotation Comparison (or awarded Tender), to a registered supplier, for no
		   more than the approved quantity and at no more than the approved rate.
"""

import re

import frappe
from frappe import _
from frappe.utils import add_days, flt, get_fullname, getdate, now_datetime, nowdate

from bigdaddy_hospitality.procurement import enabled, settings
from bigdaddy_hospitality.procurement.assignment import set_task_status

SUPPLIER_ADMIN_ROLES = {"BD Purchase Head", "System Manager", "BD Implementation Team", "Purchase Master Manager"}


# ---- RFQ ---------------------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def make_rfq(tasks: str | list) -> str:
	"""Draft RFQ from procurement tasks (all of the same company)."""
	tasks = frappe.parse_json(tasks) if isinstance(tasks, str) else tasks
	if not tasks:
		frappe.throw(_("Select at least one task"))
	docs = []
	for t in tasks:
		task = frappe.get_doc("BD Procurement Task", t)
		task.check_permission("read")
		if task.status == "Cancelled":
			frappe.throw(_("Task {0} is cancelled").format(t))
		docs.append(task)
	companies = {d.company for d in docs}
	if len(companies) > 1:
		frappe.throw(_("Tasks of different companies cannot share one RFQ"))
	company = companies.pop()
	s = settings()
	rfq = frappe.new_doc("Request for Quotation")
	rfq.company = company
	rfq.bd_location = docs[0].bd_location
	rfq.transaction_date = nowdate()
	rfq.bd_submission_deadline = add_days(nowdate(), int(s.default_rfq_days or 7))
	rfq.schedule_date = min(getdate(d.schedule_date) for d in docs if d.schedule_date) if any(
		d.schedule_date for d in docs) else None
	rfq.subject = _("Request for Quotation - {0}").format(", ".join(sorted({d.material_request for d in docs})))
	rfq.message_for_supplier = _("Please quote your best price, delivery lead time, warranty and payment terms for the items below by {0}.").format(
		frappe.format(rfq.bd_submission_deadline, "Date"))
	for d in docs:
		remaining = flt(d.qty) - rfq_qty(d.name)
		if remaining <= 0:
			frappe.throw(_("Task {0} ({1}) is already fully covered by RFQs").format(d.name, d.item_name))
		mr_row = frappe.db.get_value("Material Request Item", d.material_request_item,
			["conversion_factor", "stock_uom"], as_dict=True) or {}
		rfq.append("items", {"item_code": d.item_code, "item_name": d.item_name, "description": d.description or d.item_name,
			"qty": remaining, "uom": d.uom, "stock_uom": mr_row.get("stock_uom") or d.uom,
			"conversion_factor": mr_row.get("conversion_factor") or 1, "schedule_date": d.schedule_date or rfq.schedule_date,
			"warehouse": d.warehouse, "material_request": d.material_request,
			"material_request_item": d.material_request_item, "bd_procurement_task": d.name})
	rfq.flags.ignore_mandatory = True  # suppliers are added by the purchaser on the form
	rfq.insert()
	return rfq.name


def rfq_qty(task: str, exclude_rfq: str | None = None) -> float:
	cond = "and parent != %(ex)s" if exclude_rfq else ""
	return flt(frappe.db.sql(f"""select sum(i.qty) from `tabRequest for Quotation Item` i
		join `tabRequest for Quotation` r on r.name = i.parent
		where i.bd_procurement_task = %(t)s and r.docstatus < 2 {cond}""", {"t": task, "ex": exclude_rfq})[0][0])


def rfq_validate(doc, method=None):
	if not enabled():
		return
	if doc.get("bd_submission_deadline") and getdate(doc.bd_submission_deadline) < getdate(doc.transaction_date):
		frappe.throw(_("Quotation deadline cannot be before the RFQ date"))
	head = bool(set(frappe.get_roles()) & {"BD Purchase Head", "System Manager", "BD Implementation Team"}) or \
		frappe.session.user == "Administrator"
	per_task = {}
	for row in doc.items:
		if not row.get("bd_procurement_task"):
			frappe.throw(_("Row {0}: RFQs are raised only from assigned procurement tasks (use Create RFQ on the task)").format(row.idx))
		task = frappe.db.get_value("BD Procurement Task", row.bd_procurement_task,
			["material_request", "material_request_item", "item_code", "qty", "assigned_to", "status", "company"], as_dict=True)
		if not task or task.status == "Cancelled":
			frappe.throw(_("Row {0}: task {1} is not active").format(row.idx, row.bd_procurement_task))
		if task.company != doc.company or task.item_code != row.item_code:
			frappe.throw(_("Row {0}: does not match task {1}").format(row.idx, row.bd_procurement_task))
		if not head and task.assigned_to != frappe.session.user:
			frappe.throw(_("Row {0}: task {1} is not assigned to you").format(row.idx, row.bd_procurement_task),
				frappe.PermissionError)
		mr = frappe.db.get_value("Material Request", task.material_request, ["docstatus", "workflow_state"], as_dict=True)
		if not mr or mr.docstatus != 1 or mr.workflow_state != "Approved":
			frappe.throw(_("Row {0}: requisition {1} is not approved").format(row.idx, task.material_request))
		row.material_request, row.material_request_item = task.material_request, task.material_request_item
		per_task.setdefault(row.bd_procurement_task, [0, task.qty])
		per_task[row.bd_procurement_task][0] += flt(row.qty)
	for t, (qty, assigned) in per_task.items():
		if qty + rfq_qty(t, exclude_rfq=doc.name if not doc.is_new() else None) > flt(assigned) + 1e-9:
			frappe.throw(_("Task {0}: RFQ quantity exceeds the assigned quantity {1}").format(t, assigned))
	for s in doc.suppliers:
		if frappe.db.get_value("Supplier", s.supplier, "bd_supplier_status") == "Blocked":
			frappe.throw(_("Supplier {0} is blocked").format(s.supplier))


def rfq_on_submit(doc, method=None):
	if enabled():
		set_task_status([r.bd_procurement_task for r in doc.items], "RFQ Sent", request_for_quotation=doc.name)


def sq_on_submit(doc, method=None):
	if not enabled():
		return
	tasks = []
	for r in doc.items:
		if r.get("request_for_quotation_item"):
			tasks.append(frappe.db.get_value("Request for Quotation Item", r.request_for_quotation_item, "bd_procurement_task"))
	set_task_status(tasks, "Quotations Received")


def sq_validate(doc, method=None):
	if not enabled():
		return
	if frappe.db.get_value("Supplier", doc.supplier, "bd_supplier_status") == "Blocked":
		frappe.throw(_("Supplier {0} is blocked").format(doc.supplier))


# ---- suppliers ------------------------------------------------------------------------------------------


def _norm_name(name):
	name = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower())
	name = re.sub(r"\b(private|pvt|limited|ltd|llp|the|and|co|company|m s|ms)\b", " ", name)
	return re.sub(r"\s+", " ", name).strip()


def supplier_validate(doc, method=None):
	if not enabled():
		return
	roles = set(frappe.get_roles())
	admin = frappe.session.user == "Administrator" or bool(roles & SUPPLIER_ADMIN_ROLES) or frappe.flags.in_migrate \
		or frappe.flags.in_install
	before = doc.get_doc_before_save()
	old = before.get("bd_supplier_status") if before else None
	doc.bd_supplier_status = doc.get("bd_supplier_status") or "Prospective"
	if doc.bd_supplier_status != (old or "Prospective") and doc.bd_supplier_status != "Prospective" and not admin:
		frappe.throw(_("Only the Purchase Head can register or block suppliers"), frappe.PermissionError)
	if before and not admin and old == "Registered":
		frappe.throw(_("Registered suppliers can be changed only by the Purchase Head"), frappe.PermissionError)
	if doc.bd_supplier_status == "Registered" and old != "Registered":
		if not (doc.get("bd_gstin") or doc.get("bd_gst_category") == "Unregistered"):
			frappe.throw(_("A GSTIN (or GST category Unregistered) is required to register a supplier"))
		doc.bd_registered_by, doc.bd_registered_on = frappe.session.user, now_datetime()
	_duplicate_check(doc)


def _duplicate_check(doc):
	others = frappe.get_all("Supplier", {"name": ["!=", doc.name or ""], "disabled": 0},
		["name", "supplier_name", "bd_gstin", "bd_pan"])
	gstin, pan, nname = (doc.get("bd_gstin") or "").upper(), (doc.get("bd_pan") or "").upper(), _norm_name(doc.supplier_name)
	for o in others:
		if gstin and (o.bd_gstin or "").upper() == gstin:
			frappe.throw(_("GSTIN {0} already belongs to supplier {1}").format(gstin, o.name), frappe.DuplicateEntryError)
		if nname and _norm_name(o.supplier_name) == nname:
			frappe.throw(_("Supplier {0} already exists with the same name").format(o.name), frappe.DuplicateEntryError)
		if pan and (o.bd_pan or "").upper() == pan and not gstin:
			frappe.throw(_("PAN {0} already belongs to supplier {1}").format(pan, o.name), frappe.DuplicateEntryError)


@frappe.whitelist(methods=["POST"])
def register_supplier(supplier: str, remarks: str | None = None):
	if frappe.session.user != "Administrator" and not (set(frappe.get_roles()) & SUPPLIER_ADMIN_ROLES):
		frappe.throw(_("Only the Purchase Head can register suppliers"), frappe.PermissionError)
	doc = frappe.get_doc("Supplier", supplier)
	doc.bd_supplier_status = "Registered"
	doc.save()
	doc.add_comment("Info", _("Registered by {0}. {1}").format(get_fullname(), remarks or ""))
	return doc.name


@frappe.whitelist(methods=["POST"])
def quick_prospect(supplier_name: str, email: str | None = None, mobile: str | None = None, gstin: str | None = None,
		supplier_group: str | None = None) -> str:
	"""Prospective supplier from the RFQ form: name + contact, nothing else needed."""
	if not frappe.has_permission("Supplier", "create"):
		frappe.throw(_("Not permitted to add suppliers"), frappe.PermissionError)
	for value, field in ((email, "c.email_id"), (mobile, "c.mobile_no")):
		if not value:
			continue
		hit = frappe.db.sql(f"""select l.link_name from `tabContact` c join `tabDynamic Link` l
			on l.parent = c.name and l.parenttype = 'Contact' and l.link_doctype = 'Supplier'
			where {field} = %s limit 1""", value.strip())
		if hit:
			frappe.throw(_("{0} is already the contact of supplier {1}").format(value, hit[0][0]), frappe.DuplicateEntryError)
	group = supplier_group or frappe.db.get_value("Supplier Group", {"is_group": 0}) or "All Supplier Groups"
	sup = frappe.get_doc({"doctype": "Supplier", "supplier_name": supplier_name.strip(), "supplier_group": group,
		"bd_supplier_status": "Prospective", "bd_gstin": (gstin or "").strip().upper() or None})
	sup.insert()
	if email or mobile:
		c = frappe.get_doc({"doctype": "Contact", "first_name": supplier_name.strip()[:140],
			"links": [{"link_doctype": "Supplier", "link_name": sup.name}]})
		if email:
			c.append("email_ids", {"email_id": email, "is_primary": 1})
		if mobile:
			c.append("phone_nos", {"phone": mobile, "is_primary_mobile_no": 1})
		c.insert(ignore_permissions=True)
	return sup.name


# ---- Purchase Order -------------------------------------------------------------------------------------


def approved_line(row):
	"""Approved comparison / tender line behind a PO row, or None."""
	if row.get("bd_quotation_comparison_item"):
		line = frappe.db.get_value("BD Quotation Comparison Item", row.bd_quotation_comparison_item,
			["parent", "item_code", "supplier", "qty", "basic_rate", "discount_percent", "recommended",
				"material_request", "material_request_item", "procurement_task", "supplier_quotation",
				"supplier_quotation_item"], as_dict=True)
		if line:
			comp = frappe.db.get_value("BD Quotation Comparison", line.parent, ["docstatus", "status", "company"], as_dict=True)
			line.update(kind="comparison", ok=bool(comp and comp.docstatus == 1 and line.recommended),
				company=comp.company if comp else None,
				rate=flt(line.basic_rate) * (1 - flt(line.discount_percent) / 100))
		return line
	if row.get("bd_tender") and row.get("item_code"):
		bid = frappe.db.get_value("BD Tender Item", {"parent": row.bd_tender, "item_code": row.item_code},
			["awarded_supplier", "awarded_rate"], as_dict=True)
		t = frappe.db.get_value("BD Tender", row.bd_tender, ["docstatus", "status", "company", "valid_from", "valid_to"], as_dict=True)
		if bid and t:
			return frappe._dict(kind="tender", ok=t.docstatus == 1 and t.status == "Awarded", supplier=bid.awarded_supplier,
				rate=flt(bid.awarded_rate), qty=None, company=t.company, valid_from=t.valid_from, valid_to=t.valid_to)
	return None


def ordered_against(comparison_item: str, exclude_po: str | None) -> float:
	cond = "and i.parent != %(po)s" if exclude_po else ""
	return flt(frappe.db.sql(f"""select sum(i.qty) from `tabPurchase Order Item` i join `tabPurchase Order` p
		on p.name = i.parent where i.bd_quotation_comparison_item = %(c)s and p.docstatus < 2 {cond}""",
		{"c": comparison_item, "po": exclude_po})[0][0])


def po_validate(doc, method=None):
	if not enabled():
		return
	s = settings()
	status = frappe.db.get_value("Supplier", doc.supplier, "bd_supplier_status")
	if s.require_registered_supplier_for_po and status != "Registered":
		frappe.throw(_("Supplier {0} is {1}: register the supplier before raising a Purchase Order").format(
			doc.supplier, _(status or "Prospective")), title=_("Supplier not registered"))
	if not s.require_comparison_for_po:
		return
	for row in doc.items:
		line = approved_line(row)
		if not line:
			frappe.throw(_("Row {0}: Purchase Orders are raised only from an approved Quotation Comparison or awarded Tender").format(row.idx),
				title=_("Commercial approval required"))
		if not line.ok:
			frappe.throw(_("Row {0}: the comparison / tender is not approved").format(row.idx))
		if line.company != doc.company:
			frappe.throw(_("Row {0}: approved for another company").format(row.idx))
		if line.supplier != doc.supplier:
			frappe.throw(_("Row {0}: approved supplier is {1}").format(row.idx, line.supplier))
		if flt(row.rate) > flt(line.rate) + 0.005:
			frappe.throw(_("Row {0}: rate {1} is above the approved rate {2}").format(row.idx,
				frappe.format(row.rate, "Currency"), frappe.format(line.rate, "Currency")), title=_("Rate not approved"))
		if line.kind == "comparison":
			done = ordered_against(row.bd_quotation_comparison_item, None if doc.is_new() else doc.name)
			if flt(row.qty) + done > flt(line.qty) + 1e-9:
				frappe.throw(_("Row {0}: ordering {1} would exceed the approved quantity {2} (already ordered {3})").format(
					row.idx, row.qty, line.qty, done), title=_("Excess quantity"))
			row.material_request = row.material_request or line.material_request
			row.material_request_item = row.material_request_item or line.material_request_item
			row.supplier_quotation = row.supplier_quotation or line.supplier_quotation
			row.supplier_quotation_item = row.supplier_quotation_item or line.supplier_quotation_item
		elif line.valid_to and getdate(doc.transaction_date) > getdate(line.valid_to):
			frappe.throw(_("Row {0}: tender rate expired on {1}").format(row.idx, frappe.format(line.valid_to, "Date")))


def po_on_submit(doc, method=None):
	if not enabled():
		return
	tasks = []
	for r in doc.items:
		if r.get("bd_quotation_comparison_item"):
			tasks.append(frappe.db.get_value("BD Quotation Comparison Item", r.bd_quotation_comparison_item, "procurement_task"))
	set_task_status(tasks, "Ordered", purchase_order=doc.name)
	for comp in {r.bd_quotation_comparison for r in doc.items if r.get("bd_quotation_comparison")}:
		frappe.db.set_value("BD Quotation Comparison", comp, "status", "Ordered")


def po_on_cancel(doc, method=None):
	if not enabled():
		return
	for r in doc.items:
		task = r.get("bd_quotation_comparison_item") and frappe.db.get_value(
			"BD Quotation Comparison Item", r.bd_quotation_comparison_item, "procurement_task")
		if task and frappe.db.get_value("BD Procurement Task", task, "purchase_order") == doc.name:
			frappe.db.set_value("BD Procurement Task", task, {"status": "Commercially Approved", "purchase_order": None})
	for comp in {r.bd_quotation_comparison for r in doc.items if r.get("bd_quotation_comparison")}:
		frappe.db.set_value("BD Quotation Comparison", comp, "status", "Approved")



@frappe.whitelist(methods=["POST"])
def make_supplier_quotations(rfq: str, suppliers: str | list) -> list[dict]:
	"""RFQ > Create > Supplier Quotation for several suppliers at once (client, 2 Dec 2026): one draft Supplier Quotation
	per supplier, made exactly as ERPNext makes a single one. A supplier that already has a quotation for this RFQ keeps
	it (no duplicate). Returns [{supplier, name, created}]."""
	from erpnext.buying.doctype.request_for_quotation.request_for_quotation import make_supplier_quotation_from_rfq

	suppliers = frappe.parse_json(suppliers) if isinstance(suppliers, str) else suppliers
	doc = frappe.get_doc("Request for Quotation", rfq)
	doc.check_permission("read")
	if doc.docstatus != 1:
		frappe.throw(_("Submit the Request for Quotation first"))
	frappe.has_permission("Supplier Quotation", "create", throw=True)
	on_rfq = {r.supplier for r in doc.suppliers}
	out = []
	for supplier in dict.fromkeys(s for s in suppliers or [] if s):
		if supplier not in on_rfq:
			frappe.throw(_("{0} is not a supplier on this Request for Quotation").format(supplier))
		name_of = frappe.db.get_value("Supplier", supplier, "supplier_name") or supplier
		existing = rfq_quotations(rfq).get(supplier)
		if existing:
			out.append({"supplier": supplier, "supplier_name": name_of, "name": existing[0]["name"], "created": 0})
			continue
		sq = make_supplier_quotation_from_rfq(rfq, for_supplier=supplier)
		sq.insert()
		out.append({"supplier": supplier, "supplier_name": name_of, "name": sq.name, "created": 1})
	return out


@frappe.whitelist()
def rfq_quotations(rfq: str) -> dict:
	"""Supplier Quotations already made for an RFQ, per supplier: {supplier: [{name, docstatus}]} (not cancelled)."""
	frappe.get_doc("Request for Quotation", rfq).check_permission("read")
	out = {}
	for name, supplier, docstatus in frappe.db.sql("""select distinct sq.name, sq.supplier, sq.docstatus
			from `tabSupplier Quotation` sq join `tabSupplier Quotation Item` i on i.parent = sq.name
			where i.request_for_quotation = %s and sq.docstatus < 2 order by sq.creation""", rfq):
		out.setdefault(supplier, []).append({"name": name, "docstatus": docstatus})
	return out
