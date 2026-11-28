"""Print styling for ERPNext's standard print formats (Big Daddy letterhead).

* Item tables fit the page with all useful columns, bordered, and words never split mid-way.
* Material Request prints carry signature lines (requisition vs indent) in the letterhead footer.
* Rarely-used zero columns (picked / projected / reorder) only print when they have a value;
  "Stockable" is not printed. Everything is ordinary ERPNext config (Letter Head, Property Setter).

Re-applied after migrate only while the letterhead still holds this module's version (MARK), so edits
made later in the desk are kept.
"""

import frappe

MARK = "/* Big Daddy print tables"
CSS = """/* Big Daddy print tables: fit the page (all columns kept, text wraps) + bordered look */
.print-format table { width: 100% !important; max-width: 100%; }
.print-format table th, .print-format table td { white-space: normal !important; }
/* values (codes, numbers, quantities) never split inside a word; only long header words may wrap */
.print-format table td { overflow-wrap: break-word; word-break: normal; }
.print-format table td.text-right, .print-format table td .text-right { white-space: nowrap !important; }
.print-format table th { overflow-wrap: normal; word-break: normal; line-height: 1.25; }
.print-format table.table { border-collapse: collapse !important; border: 1px solid #cfc8de !important; margin-top: 8px; }
.print-format table.table > thead > tr > th {
	background: #f1edf8 !important; color: #2b1f4a !important; font-weight: 700 !important;
	border: 1px solid #cfc8de !important; padding: 7px 6px !important; vertical-align: bottom !important;
	-webkit-print-color-adjust: exact; print-color-adjust: exact; }
.print-format table.table > tbody > tr > td { border: 1px solid #e1dcea !important; padding: 6px 6px !important; vertical-align: top !important; }
.print-format table.table > tbody > tr:nth-child(even) > td { background: #faf9fc !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.print-format table.table .text-right { text-align: right !important; }
.print-format table.table:has(> thead > tr > th:nth-child(9)) { font-size: 0.85em; }
.print-format table.table:has(> thead > tr > th:nth-child(9)) :is(th, td) { padding: 5px 4px !important; }
.print-format table.table:has(> thead > tr > th:nth-child(13)) { font-size: 0.72em; }
.print-format table.table:has(> thead > tr > th:nth-child(13)) :is(th, td) { padding: 4px 3px !important; }
"""

FOOTER = '{%- if doc.doctype == "Material Request" -%}\n{%- set purchase = doc.material_request_type == "Purchase" -%}\n<table style="width:100%;margin:36px 0 10px;border:0;border-collapse:separate;border-spacing:24px 0;font-size:10px;color:#444">\n<tr>{% for label in (["Requested By", "Approved By (Purchase Head)", "Purchase Department"] if purchase else ["Requested By", "Issued By (Stores)", "Received By"]) %}\n<td style="border:0;border-top:1px solid #888;padding-top:5px;text-align:center;width:33%">{{ label }}</td>{% endfor %}</tr>\n</table>\n{%- endif %}\n<div style="text-align:center;font-size:9px;color:#666">Big Daddy Casino, Goa &middot; A unit of Golden Globe Hotels Private Limited</div>'


def apply_print_styles(force: bool = False) -> str | None:
	lh = frappe.db.get_value("Letter Head", {"is_default": 1}) or "Big Daddy"
	if not frappe.db.exists("Letter Head", lh):
		return None
	current = frappe.db.get_value("Letter Head", lh, "custom_css") or ""
	if force or not current.strip() or current.startswith(MARK):
		frappe.db.set_value("Letter Head", lh, {"custom_css": CSS, "footer_source": "HTML", "footer": FOOTER})
	_print_columns()
	frappe.clear_cache()
	return lh


def _print_columns():
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	dt = "Material Request Item"
	meta = frappe.get_meta(dt)
	for f in ("picked_qty", "projected_on_hand", "reorder_level", "reorder_qty"):
		if meta.get_field(f):
			make_property_setter(dt, f, "print_hide_if_no_value", 1, "Check", validate_fields_for_doctype=False)
	cf = frappe.db.get_value("Custom Field", {"dt": dt, "fieldname": "bd_is_stock_item"})
	if cf:
		frappe.db.set_value("Custom Field", cf, "print_hide", 1)
