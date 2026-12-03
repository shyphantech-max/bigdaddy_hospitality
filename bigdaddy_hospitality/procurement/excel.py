"""Structured Excel quotation template for an RFQ, and import of a filled template as a Supplier Quotation.

The template carries a hidden line key per row, so a supplier can only price the RFQ's own lines; the
import creates a DRAFT Supplier Quotation (through ERPNext's own RFQ mapper) for the purchaser to review.
"""

from io import BytesIO

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

SPEC = ["Technical Specifications", "Required Brand", "Required Model", "Size / Dimensions", "Material & Quality",
	"Instructions", "Delivery Location"]
SPEC_FIELD = ("bd_technical_specifications", "bd_brand", "bd_model", "bd_size_dimensions", "bd_material_quality",
	"bd_additional_instructions", "warehouse")
HEAD = ["RFQ Line", "Code", "Item Name", "Specification", *SPEC, "Qty", "UOM", "Required By", "Unit Price", "Discount %",
	"GST %", "Brand", "Model", "Capacity", "Offered Specifications", "Warranty", "Lead Time (days)",
	"Transportation", "Installation", "Other Charges", "Technical Deviations", "Commercial Deviations"]
FILL_FROM = HEAD.index("Unit Price")
FIELD = {"Unit Price": "rate", "Discount %": "discount_percentage", "Brand": "bd_brand", "Model": "bd_model",
	"Capacity": "bd_capacity", "Offered Specifications": "bd_specifications", "Warranty": "bd_warranty",
	"Lead Time (days)": "lead_time_days", "Transportation": "bd_transport_charges",
	"Installation": "bd_installation_charges", "Other Charges": "bd_other_charges",
	"Technical Deviations": "bd_technical_deviation", "Commercial Deviations": "bd_commercial_deviation"}
HEADER_ROWS = ("Supplier", "Payment Terms", "Credit Period (days)", "Quotation Valid Till")


@frappe.whitelist()
def download_quotation_template(rfq: str):
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Font, PatternFill, Protection

	doc = frappe.get_doc("Request for Quotation", rfq)
	doc.check_permission("read")
	wb = Workbook()
	ws = wb.active
	ws.title = "Quotation"
	bold = Font(bold=True)
	fill = PatternFill("solid", fgColor="FFF4D6")
	ws.append([_("Request for Quotation"), doc.name])
	ws.append([_("Company"), doc.company])
	ws.append([_("RFQ Deadline"), str(doc.get("bd_submission_deadline") or "")])
	for label in HEADER_ROWS:
		ws.append([label, ""])
		ws.cell(row=ws.max_row, column=2).fill = fill
		ws.cell(row=ws.max_row, column=2).protection = Protection(locked=False)
	ws.append([])
	ws.append(HEAD)
	head_row = ws.max_row
	for c in ws[head_row]:
		c.font = bold
		c.alignment = Alignment(wrap_text=True)
	for r in doc.items:
		ws.append([r.name, r.item_code, r.item_name, r.description, *[r.get(f) or "" for f in SPEC_FIELD], r.qty, r.uom,
			str(r.schedule_date or "")] +
			[""] * (len(HEAD) - FILL_FROM))
		for col in range(FILL_FROM + 1, len(HEAD) + 1):
			cell = ws.cell(row=ws.max_row, column=col)
			cell.fill = fill
			cell.protection = Protection(locked=False)
	ws.column_dimensions["A"].hidden = True
	for col, width in zip("BCDEFGHIJKLMNO", (14, 28, 32, 32, 14, 14, 16, 24, 24, 20, 8, 8, 12, 12)):
		ws.column_dimensions[col].width = width
	ws.protection.sheet = True  # only the shaded cells can be filled
	buf = BytesIO()
	wb.save(buf)
	frappe.response["filename"] = f"{doc.name.replace('/', '-')} quotation.xlsx"
	frappe.response["filecontent"] = buf.getvalue()
	frappe.response["type"] = "binary"


@frappe.whitelist(methods=["POST"])
def import_quotation(rfq: str, file_url: str) -> str:
	from openpyxl import load_workbook

	from erpnext.buying.doctype.request_for_quotation.request_for_quotation import make_supplier_quotation_from_rfq

	doc = frappe.get_doc("Request for Quotation", rfq)
	doc.check_permission("read")
	if not frappe.has_permission("Supplier Quotation", "create"):
		frappe.throw(_("Not permitted to create Supplier Quotations"), frappe.PermissionError)
	if doc.docstatus != 1:
		frappe.throw(_("Submit the RFQ first"))
	f = frappe.get_doc("File", {"file_url": file_url})
	wb = load_workbook(BytesIO(f.get_content()), data_only=True)
	ws = wb["Quotation"] if "Quotation" in wb.sheetnames else wb.active
	rows = list(ws.iter_rows(values_only=True))
	if not rows or rows[0][1] != doc.name:
		frappe.throw(_("This file is not the quotation template of {0}").format(doc.name))
	header = {str(r[0]).strip(): r[1] for r in rows if r and r[0] in HEADER_ROWS}
	supplier = _match_supplier(doc, header.get("Supplier"))
	try:
		start = next(i for i, r in enumerate(rows) if r and list(r[: len(HEAD)]) == HEAD) + 1
	except StopIteration:
		frappe.throw(_("The item table header was changed; download a fresh template"))
	offers = {}
	for r in rows[start:]:
		if not r or not r[0]:
			continue
		values = dict(zip(HEAD, r))
		if values.get("Unit Price") in (None, ""):
			continue
		offers[values["RFQ Line"]] = values
	if not offers:
		frappe.throw(_("No prices were filled in"))
	sq = make_supplier_quotation_from_rfq(doc.name, for_supplier=supplier)
	keep = []
	for item in sq.items:
		v = offers.get(item.request_for_quotation_item)
		if not v:
			continue
		for col, field in FIELD.items():
			if v.get(col) not in (None, ""):
				item.set(field, flt(v[col]) if field in ("rate", "discount_percentage", "bd_transport_charges",
					"bd_installation_charges", "bd_other_charges") else cint(v[col]) if field == "lead_time_days" else str(v[col]))
		if flt(item.get("discount_percentage")):
			item.price_list_rate = flt(v["Unit Price"])
			item.rate = flt(v["Unit Price"]) * (1 - flt(item.discount_percentage) / 100)
		keep.append(item)
	unknown = set(offers) - {i.request_for_quotation_item for i in sq.items}
	if unknown:
		frappe.throw(_("The file has lines that are not on {0}").format(doc.name))
	# the vendor's own file is the only way a quotation enters (procurement/vendor_quotes.py): a revised file from the
	# same vendor updates their draft quotation for this RFQ instead of making a second one
	draft = frappe.db.sql("""select distinct sq.name from `tabSupplier Quotation` sq
		join `tabSupplier Quotation Item` i on i.parent = sq.name
		where i.request_for_quotation = %s and sq.supplier = %s and sq.docstatus = 0
		order by sq.creation limit 1""", (doc.name, supplier))
	if frappe.db.exists("Supplier Quotation", {"supplier": supplier, "docstatus": 1, "name": ["in",
			frappe.get_all("Supplier Quotation Item", filters={"request_for_quotation": doc.name}, pluck="parent") or [""]]}):
		frappe.throw(_("{0} already has a submitted quotation for {1}.").format(supplier, doc.name))
	if draft:
		target = frappe.get_doc("Supplier Quotation", draft[0][0])
		target.set("items", [])
		for item in keep:
			row = item.as_dict(no_default_fields=True)
			row.pop("parent", None), row.pop("parentfield", None), row.pop("parenttype", None)
			target.append("items", row)
		sq = target
	else:
		sq.set("items", keep)
	sq.bd_payment_terms = header.get("Payment Terms") or None
	sq.bd_credit_days = cint(header.get("Credit Period (days)") or 0) or None
	if header.get("Quotation Valid Till"):
		sq.valid_till = getdate(header["Quotation Valid Till"])
	if sq.meta.has_field("bd_vendor_file"):
		sq.bd_vendor_file = f.file_url
	sq.flags.bd_vendor_import = True
	frappe.flags.bd_vendor_import = True
	try:
		sq.save() if not sq.is_new() else sq.insert()
	finally:
		frappe.flags.bd_vendor_import = False
	# the vendor's file stays on the quotation as proof
	if not frappe.db.exists("File", {"file_url": f.file_url, "attached_to_doctype": "Supplier Quotation", "attached_to_name": sq.name}):
		frappe.get_doc({"doctype": "File", "file_url": f.file_url, "file_name": f.file_name, "is_private": f.is_private,
			"attached_to_doctype": "Supplier Quotation", "attached_to_name": sq.name}).insert(ignore_permissions=True)
	sq.add_comment("Info", _("{0} from the vendor's Excel file {1}").format(
		_("Updated") if draft else _("Imported"), f.file_name))
	return sq.name


def _match_supplier(rfq, value):
	value = (str(value or "")).strip()
	if not value:
		frappe.throw(_("Enter the supplier name in the template"))
	for s in rfq.suppliers:
		if value.lower() in {(s.supplier or "").lower(), (s.supplier_name or "").lower()}:
			return s.supplier
	frappe.throw(_("{0} is not invited on {1}").format(value, rfq.name))
