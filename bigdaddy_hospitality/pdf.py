"""PDF compatibility: render every PDF with Frappe's own Chrome engine when wkhtmltopdf can't be used.

Print Settings on these sites use the Chrome PDF engine and wkhtmltopdf is not installed. Document
prints already honour that, but a few Frappe/ERPNext features still call the base
`frappe.utils.pdf.get_pdf`, which always runs wkhtmltopdf and fails with "No wkhtmltopdf executable
found": report Print / PDF (report_to_pdf), Auto Email Reports, PDF email attachments and Process
Statement of Accounts. This routes those calls to `frappe.utils.pdf.get_chrome_pdf` (the same engine
document PDFs use). If wkhtmltopdf is installed and selected in Print Settings, the original runs.

Applied at the start of every request and background job (hooks: before_request / before_job).
"""

import shutil

import frappe

# modules that did `from frappe.utils.pdf import get_pdf` and so hold their own reference
_CALLERS = (
	"frappe.utils.pdf",
	"frappe.utils.print_format",
	"frappe.email.email_body",
	"frappe.email.doctype.auto_email_report.auto_email_report",
	"erpnext.accounts.doctype.process_statement_of_accounts.process_statement_of_accounts",
)
_ORIGINAL = None
_WKHTML = None
_DROP = ("proxy", "bypass-proxy-for", "load-error-handling", "disable-javascript", "disable-local-file-access",
	"quiet", "print-media-type", "background", "images", "encoding", "disable-smart-shrinking")


def _wkhtmltopdf_installed() -> bool:
	global _WKHTML
	if _WKHTML is None:
		_WKHTML = bool(shutil.which("wkhtmltopdf"))
	return _WKHTML


def _use_chrome() -> bool:
	try:
		engine = frappe.db.get_single_value("Print Settings", "pdf_generator")
	except Exception:
		engine = None
	return engine not in (None, "", "wkhtmltopdf") or not _wkhtmltopdf_installed()


def get_pdf(html, options=None, output=None, smart_shrinking=False):
	from frappe.utils import pdf as fpdf

	if not _use_chrome():
		return _ORIGINAL(html, options, output=output, smart_shrinking=smart_shrinking)

	options = {k: v for k, v in (options or {}).items() if k not in _DROP}
	password = options.pop("password", None)
	html = fpdf.scrub_urls(html)
	pdf = fpdf.get_chrome_pdf(None, html, options, None, pdf_generator="chrome")
	if not pdf:
		frappe.throw(frappe._("Could not create the PDF. Please try again."))
	if not isinstance(pdf, (bytes, bytearray)):  # a PdfWriter
		pdf = fpdf.get_file_data_from_writer(pdf)
	if password:
		pdf = fpdf.encrypt_pdf(pdf, password)
	if output is not None:
		from io import BytesIO

		from pypdf import PdfReader

		for page in PdfReader(BytesIO(pdf)).pages:
			output.add_page(page)
		return output
	return pdf


def apply():
	"""Point the base get_pdf (and the modules that imported it) at the Chrome-capable version."""
	global _ORIGINAL
	import importlib
	import sys

	from frappe.utils import pdf as fpdf

	if _ORIGINAL is None:
		current = fpdf.get_pdf
		_ORIGINAL = getattr(current, "__bd_original__", current)
	get_pdf.__bd_original__ = _ORIGINAL
	for name in _CALLERS:
		module = sys.modules.get(name)
		if module is None:
			try:
				module = importlib.import_module(name)
			except Exception:
				continue
		if getattr(module, "get_pdf", None) is not get_pdf and hasattr(module, "get_pdf"):
			module.get_pdf = get_pdf
