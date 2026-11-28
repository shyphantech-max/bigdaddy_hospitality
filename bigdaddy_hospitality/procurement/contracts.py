"""Rate contracts and their link to Purchase Orders, plus the e-tender supplier tools (Excel bid template / import,
WhatsApp invitation). Active with the Requisition & RFQ enhancements switch (or the full controls).

Contract   one per awarded supplier of a BD Tender (or entered directly by the Purchase Head); agreed rate per item,
		   optional contracted quantity, validity. Status Active / Expiring Soon (30 days) / Expired, refreshed daily,
		   reminders to the Purchase Head 15 and 7 days before expiry. Validity is extended with a reason (logged).
PO         a line of the contract's supplier for a contracted item, dated inside the validity, is linked and priced
		   from the contract automatically (before validate); a linked line may not exceed the agreed rate or the
		   remaining contracted quantity. Utilisation (ordered qty / value) updates on PO submit and cancel.
"""

from io import BytesIO

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, flt, formatdate, get_url, getdate, nowdate

from bigdaddy_hospitality.procurement import features_enabled

EXPIRING_DAYS = 30
REMIND_AT = (15, 7)


def _on() -> bool:
	return features_enabled() and frappe.db.exists("DocType", "BD Rate Contract")


# ---- contract status / overlap -------------------------------------------------------------------------


def set_status(doc, save=False):
	today = getdate(nowdate())
	if doc.docstatus == 2:
		status = "Cancelled"
	elif doc.docstatus == 0:
		status = "Draft"
	elif getdate(doc.valid_to) < today:
		status = "Expired"
	elif date_diff(doc.valid_to, today) <= EXPIRING_DAYS:
		status = "Expiring Soon"
	else:
		status = "Active"
	days = max(date_diff(doc.valid_to, today), 0) if doc.docstatus == 1 else None
	if save:
		doc.db_set({"status": status, "days_left": days}, update_modified=False)
	else:
		doc.status, doc.days_left = status, days


def check_overlap(doc):
	codes = [r.item_code for r in doc.items]
	if not codes:
		return
	hit = frappe.db.sql("""select c.name, i.item_code from `tabBD Rate Contract` c join `tabBD Rate Contract Item` i on i.parent = c.name
		where c.docstatus = 1 and c.name != %(n)s and c.company = %(co)s and c.supplier = %(s)s and i.item_code in %(codes)s
		and c.valid_from <= %(to)s and c.valid_to >= %(fr)s limit 1""",
		{"n": doc.name or "", "co": doc.company, "s": doc.supplier, "codes": codes, "fr": doc.valid_from, "to": doc.valid_to},
		as_dict=True)
	if hit:
		frappe.throw(_("{0} already has an active contract {1} with this supplier for these dates").format(
			hit[0].item_code, hit[0].name), title=_("Overlapping contract"))


def refresh_usage(name: str):
	"""Ordered quantity / value per item from submitted Purchase Orders."""
	if not frappe.get_meta("Purchase Order Item").has_field("bd_rate_contract"):
		return
	doc = frappe.get_doc("BD Rate Contract", name)
	used = {r.item_code: r for r in frappe.db.sql("""select i.item_code, sum(i.stock_qty) qty, sum(i.base_net_amount) value
		from `tabPurchase Order Item` i join `tabPurchase Order` p on p.name = i.parent
		where i.bd_rate_contract = %s and p.docstatus = 1 group by i.item_code""", name, as_dict=True)}
	total = 0
	for r in doc.items:
		u = used.get(r.item_code)
		qty = flt(u.qty) if u else 0
		total += flt(u.value) if u else 0
		r.db_set({"ordered_qty": qty, "balance_qty": max(flt(r.contracted_qty) - qty, 0) if flt(r.contracted_qty) else 0},
			update_modified=False)
	doc.db_set({"ordered_value": total, "utilisation": (total / flt(doc.contract_value) * 100) if flt(doc.contract_value) else 0},
		update_modified=False)


def daily_contract_status():
	"""Scheduler: refresh statuses / days left, remind the Purchase Head before expiry, expire awarded tenders."""
	if not _on():
		return
	from bigdaddy_hospitality.notifications import notify, users_with_roles

	for name in frappe.get_all("BD Rate Contract", {"docstatus": 1, "status": ["!=", "Expired"]}, pluck="name"):
		doc = frappe.get_doc("BD Rate Contract", name)
		set_status(doc, save=True)
		if doc.days_left in REMIND_AT:
			notify(users_with_roles("BD Purchase Head"), _("Rate contract {0} ({1}) expires in {2} days, on {3}").format(
				doc.name, doc.supplier_name, doc.days_left, formatdate(doc.valid_to)), doc)
	for t in frappe.get_all("BD Tender", {"docstatus": 1, "status": "Awarded", "valid_to": ["<", nowdate()]}, pluck="name"):
		frappe.db.set_value("BD Tender", t, "status", "Expired", update_modified=False)
	for t in frappe.get_all("BD Tender", {"docstatus": 0}, pluck="name"):  # Draft -> Open -> Closed by the calendar
		doc = frappe.get_doc("BD Tender", t)
		status = doc._status()
		if status != doc.status:
			frappe.db.set_value("BD Tender", t, "status", status, update_modified=False)


@frappe.whitelist(methods=["POST"])
def extend_validity(name: str, valid_to: str, reason: str) -> str:
	if frappe.session.user != "Administrator" and not (set(frappe.get_roles()) & {"BD Purchase Head", "Purchase Manager", "System Manager"}):
		frappe.throw(_("Only the Purchase Head extends contracts"), frappe.PermissionError)
	if not (reason or "").strip():
		frappe.throw(_("Give the reason for the extension"))
	doc = frappe.get_doc("BD Rate Contract", name)
	if doc.docstatus != 1:
		frappe.throw(_("Only an active contract can be extended"))
	if getdate(valid_to) <= getdate(doc.valid_to):
		frappe.throw(_("The new end date must be after {0}").format(formatdate(doc.valid_to)))
	old = doc.valid_to
	doc.valid_to = valid_to
	doc.flags.from_extension = True
	doc.save()
	doc.add_comment("Info", _("Validity extended by {0} from {1} to {2}: {3}").format(
		frappe.utils.get_fullname(), formatdate(old), formatdate(valid_to), reason))
	return doc.name


# ---- from the tender ---------------------------------------------------------------------------------------


def contracts_from_tender(tender) -> list[str]:
	"""One submitted (active) contract per awarded supplier."""
	if not frappe.db.exists("DocType", "BD Rate Contract"):
		return []
	by_supplier = {}
	for b in tender.bids:
		if b.awarded:
			by_supplier.setdefault(b.supplier, []).append(b)
	made = []
	for supplier, bids in by_supplier.items():
		c = frappe.new_doc("BD Rate Contract")
		c.update({"company": tender.company, "supplier": supplier, "tender": tender.name, "valid_from": tender.valid_from,
			"valid_to": tender.valid_to, "payment_terms": tender.payment_terms, "terms": tender.terms})
		for b in bids:
			row = next(r for r in tender.items if r.item_code == b.item_code)
			c.append("items", {"item_code": b.item_code, "uom": row.uom, "rate": flt(b.final_rate) or flt(b.rate),
				"contracted_qty": row.estimated_qty, "specifications": row.specifications})
		c.insert(ignore_permissions=True)
		c.submit()
		made.append(c.name)
	return made


def cancel_contracts_of_tender(tender: str):
	for name in frappe.get_all("BD Rate Contract", {"tender": tender, "docstatus": 1}, pluck="name"):
		c = frappe.get_doc("BD Rate Contract", name)
		c.flags.from_tender_cancel = True
		c.flags.ignore_permissions = True
		c.cancel()


# ---- Purchase Order -----------------------------------------------------------------------------------------


def active_contract(company, supplier, item_code, on_date=None) -> dict | None:
	rows = frappe.db.sql("""select c.name contract, c.tender, i.rate, i.contracted_qty, i.ordered_qty, i.uom, c.valid_to
		from `tabBD Rate Contract` c join `tabBD Rate Contract Item` i on i.parent = c.name
		where c.docstatus = 1 and c.company = %(co)s and c.supplier = %(s)s and i.item_code = %(i)s
		and c.valid_from <= %(d)s and c.valid_to >= %(d)s order by c.valid_from desc limit 1""",
		{"co": company, "s": supplier, "i": item_code, "d": getdate(on_date or nowdate())}, as_dict=True)
	return rows[0] if rows else None


def po_before_validate(doc, method=None):
	"""Link and price contract lines (before the guards run, so the full controls see the tender reference)."""
	if not _on() or not frappe.get_meta("Purchase Order Item").has_field("bd_rate_contract") or doc.docstatus != 0:
		return
	priced = []
	for row in doc.items:
		if row.get("supplier_quotation") or row.get("bd_quotation_comparison_item"):
			continue
		c = active_contract(doc.company, doc.supplier, row.item_code, doc.transaction_date)
		if not c:
			if row.get("bd_rate_contract"):
				row.bd_rate_contract = None  # supplier / date changed: no longer under that contract
			continue
		factor = flt(row.conversion_factor) or 1
		if row.get("bd_rate_contract") != c.contract or not flt(row.rate) or flt(row.rate) > flt(c.rate) * factor + 0.005:
			row.rate = flt(c.rate) * factor
			row.price_list_rate = row.rate
			row.discount_percentage = 0
			priced.append(row.item_code)
		row.bd_rate_contract = c.contract
		if c.tender and row.meta.has_field("bd_tender"):
			row.bd_tender = c.tender
	if priced:
		frappe.msgprint(_("Priced from the rate contract: {0}").format(", ".join(priced)), alert=True, indicator="blue")


def po_validate(doc, method=None):
	if not _on() or not frappe.get_meta("Purchase Order Item").has_field("bd_rate_contract"):
		return
	for row in doc.items:
		name = row.get("bd_rate_contract")
		if not name:
			continue
		c = frappe.db.get_value("BD Rate Contract", name, ["docstatus", "company", "supplier", "valid_from", "valid_to"], as_dict=True)
		if not c or c.docstatus != 1:
			frappe.throw(_("Row {0}: rate contract {1} is not active").format(row.idx, name))
		if c.company != doc.company or c.supplier != doc.supplier:
			frappe.throw(_("Row {0}: contract {1} is with {2}").format(row.idx, name, c.supplier))
		if not (getdate(c.valid_from) <= getdate(doc.transaction_date) <= getdate(c.valid_to)):
			frappe.throw(_("Row {0}: contract {1} is valid {2} to {3}").format(row.idx, name, formatdate(c.valid_from),
				formatdate(c.valid_to)), title=_("Contract not valid"))
		line = frappe.db.get_value("BD Rate Contract Item", {"parent": name, "item_code": row.item_code},
			["rate", "contracted_qty", "ordered_qty"], as_dict=True)
		if not line:
			frappe.throw(_("Row {0}: {1} is not in contract {2}").format(row.idx, row.item_code, name))
		factor = flt(row.conversion_factor) or 1
		if flt(row.rate) > flt(line.rate) * factor + 0.005:
			frappe.throw(_("Row {0}: rate {1} is above the contract rate {2}").format(row.idx, frappe.format(row.rate, "Currency"),
				frappe.format(flt(line.rate) * factor, "Currency")), title=_("Above contract rate"))
		if flt(line.contracted_qty):
			others = flt(frappe.db.sql("""select sum(i.stock_qty) from `tabPurchase Order Item` i join `tabPurchase Order` p
				on p.name = i.parent where i.bd_rate_contract = %s and i.item_code = %s and p.docstatus = 1 and p.name != %s""",
				(name, row.item_code, doc.name or ""))[0][0])
			mine = sum(flt(r.stock_qty) or flt(r.qty) * (flt(r.conversion_factor) or 1) for r in doc.items
				if r.get("bd_rate_contract") == name and r.item_code == row.item_code)
			if others + mine > flt(line.contracted_qty) + 1e-9:
				frappe.throw(_("Row {0}: {1} would exceed the contracted quantity {2} (already ordered {3})").format(
					row.idx, row.item_code, line.contracted_qty, others), title=_("Contract quantity exceeded"))


def po_after_change(doc, method=None):
	if not _on() or not frappe.get_meta("Purchase Order Item").has_field("bd_rate_contract"):
		return
	for name in {r.get("bd_rate_contract") for r in doc.items if r.get("bd_rate_contract")}:
		refresh_usage(name)


@frappe.whitelist(methods=["POST"])
def make_purchase_order(contract: str, items: str | list) -> str:
	"""Draft PO from a contract: {item_code: qty}."""
	items = frappe.parse_json(items) if isinstance(items, str) else items
	c = frappe.get_doc("BD Rate Contract", contract)
	c.check_permission("read")
	if not frappe.has_permission("Purchase Order", "create"):
		frappe.throw(_("Not permitted to create Purchase Orders"), frappe.PermissionError)
	if c.docstatus != 1 or c.status == "Expired":
		frappe.throw(_("Contract {0} is not active").format(contract))
	wh = None
	if frappe.db.exists("DocType", "BD Location"):
		wh = frappe.db.get_value("BD Location", {"company": c.company, "is_head_office": 1}, "default_warehouse")
	po = frappe.new_doc("Purchase Order")
	po.update({"company": c.company, "supplier": c.supplier, "transaction_date": nowdate(),
		"schedule_date": add_days(nowdate(), 3)})
	if po.meta.has_field("bd_tender") and c.tender:
		po.bd_tender = c.tender
	for r in c.items:
		qty = flt(items.get(r.item_code))
		if qty <= 0:
			continue
		po.append("items", {"item_code": r.item_code, "qty": qty, "uom": r.uom, "rate": r.rate, "price_list_rate": r.rate,
			"schedule_date": po.schedule_date, "warehouse": wh, "bd_rate_contract": c.name,
			"description": r.specifications or None, **({"bd_tender": c.tender} if c.tender else {})})
	if not po.items:
		frappe.throw(_("Enter a quantity for at least one item"))
	po.set_missing_values()
	po.insert()
	return po.name


# ---- e-tender supplier tools ---------------------------------------------------------------------------------
BID_HEAD = ["Item Code", "Item Name", "UOM", "Estimated Qty", "Specification", "Your Rate (per UOM)", "GST %", "Brand", "Remarks"]
BID_FILL = BID_HEAD.index("Your Rate (per UOM)")


@frappe.whitelist()
def download_bid_template(tender: str):
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Font, PatternFill, Protection

	doc = frappe.get_doc("BD Tender", tender)
	doc.check_permission("read")
	wb = Workbook()
	ws = wb.active
	ws.title = "Bid"
	fill = PatternFill("solid", fgColor="FFF4D6")
	for k, v in (("Tender", doc.name), ("Title", doc.tender_title), ("Company", doc.company),
			("Bids close on", formatdate(doc.closing_date)), ("Contract", f"{formatdate(doc.valid_from)} to {formatdate(doc.valid_to)}"
				if doc.valid_from and doc.valid_to else "")):
		ws.append([k, v])
	ws.append(["Supplier", ""])
	ws.cell(row=ws.max_row, column=2).fill = fill
	ws.cell(row=ws.max_row, column=2).protection = Protection(locked=False)
	ws.append([])
	ws.append(BID_HEAD)
	for c in ws[ws.max_row]:
		c.font = Font(bold=True)
		c.alignment = Alignment(wrap_text=True)
	for r in doc.items:
		ws.append([r.item_code, r.item_name, r.uom, r.estimated_qty, r.specifications or ""] + [""] * (len(BID_HEAD) - BID_FILL))
		for col in range(BID_FILL + 1, len(BID_HEAD) + 1):
			cell = ws.cell(row=ws.max_row, column=col)
			cell.fill = fill
			cell.protection = Protection(locked=False)
	for col, width in zip("ABCDEFGHI", (16, 30, 8, 12, 36, 16, 8, 16, 28)):
		ws.column_dimensions[col].width = width
	ws.protection.sheet = True
	buf = BytesIO()
	wb.save(buf)
	frappe.response["filename"] = f"{doc.name.replace('/', '-')} bid.xlsx"
	frappe.response["filecontent"] = buf.getvalue()
	frappe.response["type"] = "binary"


@frappe.whitelist(methods=["POST"])
def import_bid(tender: str, file_url: str) -> dict:
	"""A supplier's filled bid template -> that supplier's bid lines (replacing earlier ones while the tender is open)."""
	from openpyxl import load_workbook

	doc = frappe.get_doc("BD Tender", tender)
	doc.check_permission("write")
	if doc.docstatus != 0 or doc.get("bids_opened_on"):
		frappe.throw(_("Bids are already opened"))
	f = frappe.get_doc("File", {"file_url": file_url})
	ws = load_workbook(BytesIO(f.get_content()), data_only=True).active
	rows = list(ws.iter_rows(values_only=True))
	if not rows or rows[0][1] != doc.name:
		frappe.throw(_("This file is not the bid template of {0}").format(doc.name))
	head = {str(r[0]).strip(): r[1] for r in rows if r and r[0]}
	value = str(head.get("Supplier") or "").strip().lower()
	match = next((s.supplier for s in doc.suppliers if value in {(s.supplier or "").lower(),
		(frappe.db.get_value("Supplier", s.supplier, "supplier_name") or "").lower()}), None)
	if not match:
		frappe.throw(_("Enter an invited supplier's name in the template ({0} is not invited)").format(head.get("Supplier") or "-"))
	try:
		start = next(i for i, r in enumerate(rows) if r and list(r[: len(BID_HEAD)]) == BID_HEAD) + 1
	except StopIteration:
		frappe.throw(_("The table header was changed; download a fresh template"))
	new = []
	items = {r.item_code for r in doc.items}
	for r in rows[start:]:
		if not r or not r[0]:
			continue
		v = dict(zip(BID_HEAD, r))
		if v["Item Code"] not in items or v["Your Rate (per UOM)"] in (None, ""):
			continue
		new.append({"supplier": match, "item_code": v["Item Code"], "rate": flt(v["Your Rate (per UOM)"]),
			"gst_rate": flt(v.get("GST %")), "brand": (str(v.get("Brand")) if v.get("Brand") else None),
			"remarks": (str(v.get("Remarks")) if v.get("Remarks") else None)})
	if not new:
		frappe.throw(_("No rates were filled in"))
	doc.set("bids", [b for b in doc.bids if b.supplier != match])
	for b in new:
		doc.append("bids", b)
	doc.save()
	doc.add_comment("Info", _("Bid of {0} imported from {1} ({2} lines)").format(match, f.file_name, len(new)))
	return {"supplier": match, "lines": len(new)}


@frappe.whitelist()
def tender_whatsapp(tender: str, supplier: str) -> dict:
	"""wa.me invitation: personalised text with a share-key link to the tender PDF (no WhatsApp API)."""
	from urllib.parse import quote

	from bigdaddy_hospitality.procurement.enhancements import _whatsapp_number

	doc = frappe.get_doc("BD Tender", tender)
	doc.check_permission("read")
	if supplier not in {s.supplier for s in doc.suppliers}:
		frappe.throw(_("{0} is not invited on {1}").format(supplier, tender))
	key = doc.get_document_share_key(expires_on=add_days(doc.closing_date, 30))
	pdf = (f"{get_url()}/api/method/frappe.utils.print_format.download_pdf?doctype={quote(doc.doctype)}"
		f"&name={quote(doc.name)}&format={quote(doc.meta.default_print_format or 'Standard')}&key={key}")
	name = frappe.db.get_value("Supplier", supplier, "supplier_name") or supplier
	lines = [_("Dear {0},").format(name), "", _("{0} invites you to tender {1}: {2} ({3}, {4}).").format(
		doc.company, doc.name, doc.tender_title, doc.tender_category, doc.tender_period)]
	lines += [f"- {r.item_name}: {frappe.format(r.estimated_qty)} {r.uom}" for r in doc.items[:15]]
	if len(doc.items) > 15:
		lines.append(_("... and {0} more items (see the tender document)").format(len(doc.items) - 15))
	lines += ["", _("Bids close on {0}.").format(formatdate(doc.closing_date))]
	if flt(doc.get("emd_amount")):
		lines.append(_("EMD: {0}").format(frappe.format(doc.emd_amount, "Currency")))
	lines += ["", _("Tender document (PDF): {0}").format(pdf), "", _("Regards,"), frappe.utils.get_fullname(), doc.company]
	doc.add_comment("Info", _("WhatsApp invitation prepared for {0}").format(name))
	phone = _whatsapp_number(frappe._dict(suppliers=[frappe._dict(supplier=supplier, contact=None)]), supplier)
	return {"phone": phone, "text": "\n".join(lines), "supplier_name": name, "pdf": pdf}
