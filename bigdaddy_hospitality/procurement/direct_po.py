"""Purchase Order straight from a requisition, skipping RFQ / quotations / comparison (client, 30 Nov 2026).

* "Create > Purchase Order" on a requisition first shows a confirmation that the comparison steps are being
  bypassed and asks why (bd_requisition.js); the reason is carried onto the new order.
* Every order with requisition lines that are not backed by an approved Quotation Comparison, Tender, Rate
  Contract or Supplier Quotation is flagged "Comparison Bypassed" on save, whichever way it was made
  (Create button, auto-created on approval, typed in). The reason is required before it is submitted.
* Captured for reporting: list filter / indicator, the BD Direct Purchase Orders report, and the dashboard's
  "needs attention" list for the Purchase Head.
"""

import frappe
from frappe import _
from frappe.utils import now_datetime

DT = "Purchase Order"
AUTO_REASON = "Created automatically when the requisition was approved (Buying Settings: auto-create Purchase Orders)"

FIELDS = [
	dict(fieldname="bd_comparison_bypassed", label="Comparison Bypassed", fieldtype="Check", read_only=1, no_copy=1,
		insert_after="bd_tender", in_standard_filter=1, bold=1,
		description="Raised straight from the requisition, without RFQ / quotations / comparison"),
	dict(fieldname="bd_bypass_reason", label="Reason for Bypassing Comparison", fieldtype="Small Text", no_copy=1,
		insert_after="bd_comparison_bypassed", depends_on="eval:doc.bd_comparison_bypassed",
		description="Required before the order is submitted"),
	dict(fieldname="bd_bypass_by", label="Bypassed By", fieldtype="Link", options="User", read_only=1, no_copy=1,
		insert_after="bd_bypass_reason", depends_on="eval:doc.bd_comparison_bypassed"),
	dict(fieldname="bd_bypass_on", label="Bypassed On", fieldtype="Datetime", read_only=1, no_copy=1,
		insert_after="bd_bypass_by", depends_on="eval:doc.bd_comparison_bypassed"),
]


def setup_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	meta = frappe.get_meta(DT)
	after = "bd_tender" if meta.has_field("bd_tender") else "supplier"
	defs = []
	for f in FIELDS:
		f = dict(f)
		if f["insert_after"] == "bd_tender":
			f["insert_after"] = after
		defs.append(f)
	create_custom_fields({DT: defs}, update=True)
	frappe.clear_cache(doctype=DT)


def after_migrate():
	setup_fields()


def _backed(row) -> bool:
	"""The line went through (or replaces) the commercial steps."""
	return bool(row.get("supplier_quotation") or row.get("bd_quotation_comparison_item") or row.get("bd_quotation_comparison")
		or row.get("bd_tender") or row.get("bd_rate_contract"))


def bypassed_lines(doc) -> list:
	return [r for r in doc.get("items") or [] if r.get("material_request") and not _backed(r)]


def po_validate(doc, method=None):
	if not doc.meta.has_field("bd_comparison_bypassed") or doc.docstatus == 2:
		return
	if doc.get("bd_quotation_comparison") or doc.get("bd_tender"):
		lines = []
	else:
		lines = bypassed_lines(doc)
	was = bool(doc.get("bd_comparison_bypassed"))
	doc.bd_comparison_bypassed = 1 if lines else 0
	if not lines:
		doc.bd_bypass_reason = doc.bd_bypass_by = doc.bd_bypass_on = None
		return
	if not doc.get("bd_bypass_reason") and frappe.flags.get("bd_auto_po"):
		doc.bd_bypass_reason = AUTO_REASON
	if not was or not doc.get("bd_bypass_by"):
		doc.bd_bypass_by = frappe.session.user
		doc.bd_bypass_on = now_datetime()


def po_before_submit(doc, method=None):
	if doc.get("bd_comparison_bypassed") and not (doc.get("bd_bypass_reason") or "").strip():
		frappe.throw(_("This order skips the RFQ / quotation comparison. Give the reason for bypassing comparison before submitting."),
			title=_("Comparison bypassed"))


def po_after_insert(doc, method=None):
	if doc.get("bd_comparison_bypassed"):
		doc.add_comment("Info", _("Raised directly from requisition {0}, bypassing RFQ / quotation comparison{1}").format(
			", ".join(sorted({r.material_request for r in bypassed_lines(doc)})),
			f": {frappe.utils.escape_html(doc.bd_bypass_reason)}" if doc.get("bd_bypass_reason") else ""))
