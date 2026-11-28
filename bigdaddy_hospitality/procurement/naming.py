"""Company-specific, financial-year based document numbers: GGHL/PR/26-27/00001.

Naming-series variables (registered in hooks.naming_series_variables):
	BDCO  company document code (Company.bd_company_code, else the company abbreviation)
	BDFY  financial year of the document date as "26-27" (fiscal years start 1 April)

Frappe's series counter (tabSeries, SELECT ... FOR UPDATE) keeps numbers unique under concurrent saves; the
financial year is part of the key, so each year restarts at 00001. The series is forced on the server in
`before_naming`, so a user cannot pick or type another one. Cancelled documents keep their numbers;
amendments get Frappe's "-1" suffix.
"""

import frappe
from frappe import _
from frappe.utils import getdate

from bigdaddy_hospitality.procurement import numbering_enabled

DIGITS = "#####"


def company_code(company: str | None) -> str:
	if not company:
		frappe.throw(_("Select the company first: document numbers are company-specific"))
	code, abbr = frappe.db.get_value("Company", company, ["bd_company_code", "abbr"]) or (None, None)
	return (code or abbr or "").strip().upper()


def financial_year_label(date=None, company: str | None = None) -> str:
	from erpnext.accounts.utils import get_fiscal_year

	_name, start, end = get_fiscal_year(getdate(date) if date else getdate(), company=company)[:3]
	return f"{getdate(start):%y}-{getdate(end):%y}"


def _doc_date(doc):
	if not doc:
		return getdate()
	return doc.get("transaction_date") or doc.get("posting_date") or doc.get("start_date") or getdate()


# ---- naming_series_variables ------------------------------------------------------------------------


def parse_bdco(doc, part):
	return company_code(doc.get("company") if doc else frappe.defaults.get_user_default("company"))


def parse_bdfy(doc, part):
	return financial_year_label(_doc_date(doc), doc.get("company") if doc else None)


# ---- series per document -------------------------------------------------------------------------


def doc_code(doc) -> str | None:
	dt = doc.doctype
	if dt == "Material Request":
		if doc.material_request_type == "Purchase":
			return "PR"
		if doc.material_request_type in ("Material Transfer", "Material Issue"):
			return "MI"
		if doc.material_request_type == "Manufacture":
			return "WR"  # Work Order Requisition
		return None
	if dt == "Stock Entry":
		# Material Issue voucher (issue / transfer from the store), incl. those against an indent
		return "MIS" if doc.get("purpose") in ("Material Issue", "Material Transfer") else None
	return {
		"Request for Quotation": "RFQ",
		"Supplier Quotation": "SQ",
		"Purchase Order": "PO",
		"Purchase Receipt": "GRN",
		"BD Quotation Comparison": "QC",
		"BD Tender": "TND",
		"BD Rate Contract": "RC",
		"BD Procurement Task": "TASK",
	}.get(dt)


def series_for(doc) -> str | None:
	code = doc_code(doc)
	return f"BDCO./{code}/.BDFY./.{DIGITS}" if code else None


def before_naming(doc, method=None):
	if not numbering_enabled() or doc.get("amended_from"):
		return  # amendments keep the original number + "-1"
	series = series_for(doc)
	if series:
		doc.naming_series = series


def preview(doc) -> str:
	"""Next number for a document (no counter consumed)."""
	from frappe.model.naming import parse_naming_series

	series = series_for(doc)
	if not series:
		return ""
	prefix = parse_naming_series(series.replace(DIGITS, ""), doc=doc)
	row = frappe.db.sql("select current from `tabSeries` where name = %s", prefix)
	current = row[0][0] if row else 0
	return f"{prefix}{int(current) + 1:05d}"
