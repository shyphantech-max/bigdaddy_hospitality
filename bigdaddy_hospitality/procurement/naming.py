"""Company-specific document numbers: GGHPL-PR-00001 for Purchase Requisitions, GGHL/PO/26-27/00001 for the rest.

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


# Purchase Requisitions: company short form + running number, e.g. GGHPL-PR-00001 (client, 1 Dec 2026); the prefix
# follows the company chosen on the requisition. Company > Short Form (bd_short_form), else the company code.
SHORT_FORMS = {"Golden Globe Hotels Private Limited": "GGHPL", "Worldwide Resorts and Entertainment Pvt. Ltd.": "WWREPL",
	"Golden Affairs and Entertainment Pvt. Ltd.": "GAEPL", "Lotto Entertainment Private Limited": "LEPL",
	"Poker Daddy Pvt Ltd": "PDPL"}
PR_SERIES = f"BDSF.-PR-.{DIGITS}"


def short_form(company: str | None) -> str:
	if not company:
		frappe.throw(_("Select the company first: requisition numbers start with the company's short form"))
	sf = frappe.db.get_value("Company", company, "bd_short_form") if frappe.get_meta("Company").has_field("bd_short_form") else None
	return (sf or SHORT_FORMS.get(company) or company_code(company)).strip().upper()


def parse_bdsf(doc, part):
	return short_form(doc.get("company") if doc else frappe.defaults.get_user_default("company"))


def series_for(doc) -> str | None:
	if doc.doctype == "Material Request" and doc.get("material_request_type") == "Purchase":
		return PR_SERIES
	code = doc_code(doc)
	return f"BDCO./{code}/.BDFY./.{DIGITS}" if code else None


@frappe.whitelist()
def next_number(company: str, material_request_type: str = "Purchase") -> str:
	"""For the new requisition form: the number it will get on save (changes with the company)."""
	if not numbering_enabled() or not company:
		return ""
	return preview(frappe._dict(doctype="Material Request", material_request_type=material_request_type, company=company,
		transaction_date=getdate()))


def setup_short_forms():
	"""after_migrate: Company > Short Form, filled with the agreed codes where empty."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	after = "bd_company_code" if frappe.get_meta("Company").has_field("bd_company_code") else "abbr"
	create_custom_fields({"Company": [dict(fieldname="bd_short_form", label="Short Form (Requisition No.)", fieldtype="Data",
		insert_after=after, description="Starts the Purchase Requisition numbers, e.g. GGHPL-PR-00001")]}, update=True)
	frappe.clear_cache(doctype="Company")
	for company, sf in SHORT_FORMS.items():
		if frappe.db.exists("Company", company) and not frappe.db.get_value("Company", company, "bd_short_form"):
			frappe.db.set_value("Company", company, "bd_short_form", sf, update_modified=False)


def renumber_requisitions(dry_run: int = 1) -> dict:
	"""One-off: existing Purchase Requisitions to the CODE-PR-00001 format, per company in date order. Links (orders,
	Control Tower, tasks, comments) follow through Frappe's rename. Sets each company's counter after the last one."""
	from frappe.model.rename_doc import rename_doc

	out = {}
	for company in frappe.get_all("Company", pluck="name"):
		rows = frappe.get_all("Material Request", filters={"company": company, "material_request_type": "Purchase"},
			fields=["name"], order_by="transaction_date asc, creation asc")
		if not rows:
			continue
		sf = short_form(company)
		prefix = f"{sf}-PR-"
		plan = [(r.name, f"{prefix}{i:05d}") for i, r in enumerate(rows, start=1)]
		out[company] = {"count": len(plan), "first": plan[0], "last": plan[-1]}
		if int(dry_run):
			continue
		for old, new in plan:
			if old != new and not frappe.db.exists("Material Request", new):
				rename_doc("Material Request", old, new, force=True, show_alert=False)
		frappe.db.sql("""insert into `tabSeries` (name, current) values (%s, %s)
			on duplicate key update current = greatest(current, values(current))""", (prefix, len(plan)))
		frappe.db.commit()
	return out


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
