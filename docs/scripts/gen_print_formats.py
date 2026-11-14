"""Write Big Daddy standard print formats into the app (run once; output is committed)."""

import json
import os
import sys

BASE = os.path.join(sys.argv[1], "big_daddy_hospitality", "print_format")
LOGO = "/assets/bigdaddy_hospitality/images/bd-logo-horizontal.png"
FOOT = "Big Daddy Casino, Goa &middot; A unit of Golden Globe Hotels Private Limited"

CSS = """<style>
.bd{font-family:Helvetica,Arial,sans-serif;font-size:11px;color:#1d1430}
.bd-h{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid #d3ad3c;padding-bottom:8px;margin-bottom:10px}
.bd-h img{height:46px}.bd-h .t{text-align:right}.bd-h .t h2{margin:0;color:#452f78;font-size:18px;letter-spacing:.04em}
.bd-h .t div{color:#555}
.bd-grid{display:flex;gap:16px;margin-bottom:10px}.bd-grid>div{flex:1;border:1px solid #e6e0f0;border-radius:6px;padding:8px}
.bd-l{font-size:9px;text-transform:uppercase;color:#7a7390;letter-spacing:.06em}.bd-v{font-weight:600;margin-bottom:4px}
table.bd-t{width:100%;border-collapse:collapse;margin-top:6px}
.bd-t th{background:#452f78;color:#fff;padding:5px 6px;text-align:left;font-size:10px}
.bd-t td{border-bottom:1px solid #eee;padding:5px 6px;vertical-align:top}
.r,.bd-t th.r{text-align:right}.tot td{border:none;padding:3px 6px}.tot .g td{font-weight:700;font-size:13px;border-top:2px solid #452f78}
.bd-sign{display:flex;gap:20px;margin-top:40px}.bd-sign div{flex:1;border-top:1px solid #999;text-align:center;padding-top:4px;color:#555}
.bd-f{margin-top:14px;font-size:9px;color:#777;text-align:center}
</style>"""

PRINTED = """<div class="bd-f">Printed by {{ frappe.get_fullname(frappe.session.user) }} on {{ frappe.utils.format_datetime(frappe.utils.now_datetime(), "dd-MM-yyyy HH:mm") }} &middot; """ + FOOT + "</div>"


def header(title, sub):
	return f"""<div class="bd-h"><img src="{LOGO}"><div class="t"><h2>{title}</h2><div>{sub}</div></div></div>"""


def taxes_and_totals():
	return """
<table class="bd-t tot" style="width:45%;margin-left:55%">
 <tr><td>Net Total</td><td class="r">{{ doc.get_formatted("net_total") }}</td></tr>
 {% for t in doc.taxes %}{% if t.tax_amount %}<tr><td>{{ t.description }}{% if t.rate %} @ {{ t.rate }}%{% endif %}</td><td class="r">{{ t.get_formatted("tax_amount") }}</td></tr>{% endif %}{% endfor %}
 {% if doc.discount_amount %}<tr><td>Discount</td><td class="r">- {{ doc.get_formatted("discount_amount") }}</td></tr>{% endif %}
 <tr class="g"><td>Grand Total</td><td class="r">{{ doc.get_formatted("grand_total") }}</td></tr>
 {% if doc.rounded_total and doc.rounded_total != doc.grand_total %}<tr><td>Rounded Total</td><td class="r">{{ doc.get_formatted("rounded_total") }}</td></tr>{% endif %}
</table>
<div style="margin-top:4px"><b>In words:</b> {{ doc.in_words }}</div>"""


FORMATS = {
	"Big Daddy Purchase Order": ("Purchase Order", CSS + '<div class="bd">' + header("PURCHASE ORDER", "{{ doc.name }} &middot; {{ frappe.utils.formatdate(doc.transaction_date) }}") + """
<div class="bd-grid">
 <div><div class="bd-l">Supplier</div><div class="bd-v">{{ doc.supplier_name }}</div>
  {% set s = frappe.db.get_value("Supplier", doc.supplier, ["tax_id","mobile_no","email_id"], as_dict=1) %}
  <div>{{ (doc.address_display or "")|safe }}</div>
  {% if s.tax_id %}<div><span class="bd-l">GSTIN / Tax ID</span> {{ s.tax_id }}</div>{% endif %}
  {% if doc.contact_display %}<div><span class="bd-l">Contact</span> {{ doc.contact_display }} {{ doc.contact_mobile or s.mobile_no or "" }} {{ doc.contact_email or s.email_id or "" }}</div>{% endif %}</div>
 <div><div class="bd-l">Required By</div><div class="bd-v">{{ frappe.utils.formatdate(doc.schedule_date) }}</div>
  <div class="bd-l">Deliver To</div><div class="bd-v">{{ doc.set_warehouse or (doc.items[0].warehouse if doc.items else "") }}</div>
  {% set mrs = doc.items|map(attribute="material_request")|select|unique|list %}
  {% if mrs %}<div class="bd-l">Against Requisition</div><div class="bd-v">{{ mrs|join(", ") }}</div>{% endif %}
  <div class="bd-l">Status</div><div class="bd-v">{{ doc.status }}</div></div>
</div>
<table class="bd-t"><tr><th>#</th><th>Item</th><th>UOM</th><th class="r">Qty</th><th class="r">Rate</th><th class="r">Amount</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td><b>{{ i.item_code }}</b><br>{{ i.item_name }}</td><td>{{ i.uom }}</td>
<td class="r">{{ i.get_formatted("qty") }}</td><td class="r">{{ i.get_formatted("rate") }}</td><td class="r">{{ i.get_formatted("amount") }}</td></tr>{% endfor %}
</table>""" + taxes_and_totals() + """
{% if doc.terms %}<div style="margin-top:8px"><div class="bd-l">Terms</div>{{ doc.terms|safe }}</div>{% endif %}
<div class="bd-sign"><div>Prepared by {{ frappe.get_fullname(doc.owner) }}</div><div>Purchase Head</div><div>Authorised Signatory</div></div>
""" + PRINTED + "</div>"),

	"Big Daddy Issue Voucher": ("Stock Entry", CSS + '<div class="bd">' + header("{{ 'TRANSFER' if doc.purpose == 'Material Transfer' else 'ISSUE' }} VOUCHER", "{{ doc.name }} &middot; {{ frappe.utils.formatdate(doc.posting_date) }}") + """
<div class="bd-grid">
 <div><div class="bd-l">Department</div><div class="bd-v">{{ doc.bd_department or "-" }}</div>
  <div class="bd-l">Against Indent</div><div class="bd-v">{{ doc.bd_indent or "-" }}</div>
  <div class="bd-l">Requested By</div><div class="bd-v">{{ frappe.get_fullname(doc.bd_requested_by) if doc.bd_requested_by else "-" }}</div></div>
 <div><div class="bd-l">From (Store)</div><div class="bd-v">{{ doc.from_warehouse or (doc.items[0].s_warehouse if doc.items else "") }}</div>
  <div class="bd-l">To</div><div class="bd-v">{{ doc.to_warehouse or (doc.items[0].t_warehouse if doc.items and doc.items[0].t_warehouse else "Consumed by department") }}</div>
  <div class="bd-l">Issued By / Received By</div><div class="bd-v">{{ frappe.get_fullname(doc.bd_issued_by) if doc.bd_issued_by else "-" }} / {{ doc.bd_received_by or "-" }}</div></div>
</div>
<table class="bd-t"><tr><th>#</th><th>Item</th><th>UOM</th><th class="r">Indent Qty</th><th class="r">Pending</th><th class="r">Issued</th><th class="r">Balance</th><th class="r">Rate</th><th class="r">Amount</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td><b>{{ i.item_code }}</b><br>{{ i.item_name }}</td><td>{{ i.uom }}</td>
<td class="r">{{ i.bd_requested_qty or "-" }}</td><td class="r">{{ i.bd_pending_qty if i.material_request else "-" }}</td>
<td class="r"><b>{{ i.get_formatted("qty") }}</b></td>
<td class="r">{{ ((i.bd_pending_qty or 0) - (i.transfer_qty or i.qty))|round(3) if i.material_request else "-" }}</td>
<td class="r">{{ i.get_formatted("basic_rate") }}</td><td class="r">{{ i.get_formatted("amount") }}</td></tr>{% endfor %}
<tr class="tot g"><td colspan="8">Total Value</td><td class="r">{{ doc.get_formatted("total_outgoing_value") if doc.total_outgoing_value else doc.get_formatted("value_difference") }}</td></tr>
</table>
{% if doc.remarks %}<div style="margin-top:6px"><span class="bd-l">Remarks</span> {{ doc.remarks }}</div>{% endif %}
<div class="bd-sign"><div>Issued By</div><div>Received By</div><div>Store Manager</div></div>
""" + PRINTED + "</div>"),

	"Big Daddy GRN": ("Purchase Receipt", CSS + '<div class="bd">' + header("GOODS RECEIPT NOTE", "{{ doc.name }} &middot; {{ frappe.utils.formatdate(doc.posting_date) }}") + """
<div class="bd-grid">
 <div><div class="bd-l">Supplier</div><div class="bd-v">{{ doc.supplier_name }}</div>
  <div class="bd-l">Supplier Delivery Note</div><div class="bd-v">{{ doc.supplier_delivery_note or "-" }}</div>
  <div class="bd-l">Gate Entry / Inward No</div><div class="bd-v">{{ doc.bd_gate_entry_no or "-" }}</div></div>
 <div>{% set pos = doc.items|map(attribute="purchase_order")|select|unique|list %}
  <div class="bd-l">Against Purchase Order</div><div class="bd-v">{{ pos|join(", ") if pos else "Direct receipt (no PO)" }}</div>
  <div class="bd-l">Received Into</div><div class="bd-v">{{ doc.set_warehouse or (doc.items[0].warehouse if doc.items else "") }}</div>
  <div class="bd-l">Received By</div><div class="bd-v">{{ frappe.get_fullname(doc.bd_received_by) if doc.bd_received_by else "-" }}</div></div>
</div>
<table class="bd-t"><tr><th>#</th><th>Item</th><th>UOM</th><th class="r">Received</th><th class="r">Accepted</th><th class="r">Rejected</th><th class="r">Rate</th><th class="r">Amount</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td><b>{{ i.item_code }}</b><br>{{ i.item_name }}</td><td>{{ i.uom }}</td>
<td class="r">{{ i.get_formatted("received_qty") }}</td><td class="r">{{ i.get_formatted("qty") }}</td><td class="r">{{ i.get_formatted("rejected_qty") }}</td>
<td class="r">{{ i.get_formatted("rate") }}</td><td class="r">{{ i.get_formatted("amount") }}</td></tr>{% endfor %}
</table>""" + taxes_and_totals() + """
<div class="bd-sign"><div>Received By</div><div>Quality / Inspected By</div><div>Store Manager</div></div>
""" + PRINTED + "</div>"),

	"Big Daddy POS Receipt": ("Sales Invoice", """<style>
.rc{font-family:Helvetica,Arial,sans-serif;font-size:11px;width:72mm;margin:0 auto;color:#000}
.rc .c{text-align:center}.rc img{height:38px}.rc hr{border:none;border-top:1px dashed #000;margin:5px 0}
.rc table{width:100%;border-collapse:collapse}.rc td{padding:1px 0;vertical-align:top}.r{text-align:right}.rc td.r{padding-left:8px;white-space:nowrap}
.rc .g td{font-weight:700;font-size:13px;border-top:1px solid #000;padding-top:3px}.rc .s{font-size:9px}
</style>
<div class="rc">
<div class="c"><img src=\"""" + LOGO + """"><br><b>{{ doc.bd_outlet or doc.pos_profile or doc.company }}</b><br>
<span class="s">Golden Globe Hotels Private Limited</span></div><hr>
<table>
<tr><td>Bill No</td><td class="r">{{ doc.name }}</td></tr>
<tr><td>Date</td><td class="r">{{ frappe.utils.formatdate(doc.posting_date) }} {{ (doc.posting_time or "")|string|truncate(5, True, "") }}</td></tr>
<tr><td>Cashier</td><td class="r">{{ frappe.get_fullname(doc.owner) }}</td></tr>
<tr><td>Customer</td><td class="r">{{ doc.customer_name }}</td></tr>
{% set cu = frappe.db.get_value("Customer", doc.customer, ["mobile_no","bd_club_membership_no"], as_dict=1) or {} %}
{% if doc.contact_mobile or cu.mobile_no %}<tr><td>Mobile</td><td class="r">{{ doc.contact_mobile or cu.mobile_no }}</td></tr>{% endif %}
{% if cu.bd_club_membership_no %}<tr><td>Daddy's Club No</td><td class="r">{{ cu.bd_club_membership_no }}</td></tr>{% endif %}
</table><hr>
<table><tr><td><b>Item</b></td><td class="r"><b>Qty x Rate</b></td><td class="r"><b>Amt</b></td></tr>
{% for i in doc.items %}<tr><td>{{ i.item_name }}</td><td class="r">{{ i.qty|round(2) }} x {{ i.get_formatted("rate") }}</td><td class="r">{{ i.get_formatted("amount") }}</td></tr>{% endfor %}
</table><hr>
<table>
<tr><td>Net Total</td><td class="r">{{ doc.get_formatted("net_total") }}</td></tr>
{% for t in doc.taxes %}{% if t.tax_amount %}<tr><td>{{ t.description }}</td><td class="r">{{ t.get_formatted("tax_amount") }}</td></tr>{% endif %}{% endfor %}
{% if doc.discount_amount %}<tr><td>Discount</td><td class="r">- {{ doc.get_formatted("discount_amount") }}</td></tr>{% endif %}
<tr class="g"><td>TOTAL</td><td class="r">{{ doc.get_formatted("rounded_total") if doc.rounded_total else doc.get_formatted("grand_total") }}</td></tr>
</table><hr>
<table><tr><td colspan="2"><b>Payment</b></td></tr>
{% for p in doc.payments %}{% if p.amount %}<tr><td>{{ p.mode_of_payment }}</td><td class="r">{{ p.get_formatted("amount") }}</td></tr>{% endif %}{% endfor %}
{% if doc.change_amount %}<tr><td>Change</td><td class="r">{{ doc.get_formatted("change_amount") }}</td></tr>{% endif %}
</table><hr>
<div class="c s">Printed by {{ frappe.get_fullname(frappe.session.user) }} &middot; {{ frappe.utils.format_datetime(frappe.utils.now_datetime(), "dd-MM-yyyy HH:mm") }}<br>
Thank you for visiting Big Daddy &middot; Welcome to the Big Life</div>
</div>"""),
}

for name, (doctype, html) in FORMATS.items():
	folder = name.lower().replace(" ", "_")
	d = os.path.join(BASE, folder)
	os.makedirs(d, exist_ok=True)
	open(os.path.join(d, "__init__.py"), "a").close()
	pf = {
		"align_labels_right": 0, "creation": "2026-11-14 19:00:00.000000", "custom_format": 1,
		"default_print_language": "en", "disabled": 0, "doc_type": doctype, "docstatus": 0, "doctype": "Print Format",
		"font_size": 12, "html": html, "idx": 0, "line_breaks": 0, "margin_bottom": 8.0, "margin_left": 8.0,
		"margin_right": 8.0, "margin_top": 8.0, "modified": "2026-11-14 20:30:00.000000", "modified_by": "Administrator",
		"module": "Big Daddy Hospitality", "name": name, "owner": "Administrator", "page_number": "Hide",
		"print_format_builder": 0, "print_format_type": "Jinja", "raw_printing": 0, "show_section_headings": 0,
		"standard": "Yes",
	}
	json.dump(pf, open(os.path.join(d, folder + ".json"), "w"), indent=1, sort_keys=True)
	print("wrote", name)
