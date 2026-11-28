"""One print format per procurement document, company-aware, with status watermarks and page numbers.

Document               Print Format
Purchase Requisition   BD Requisition (Material Request, title by type)
Material Indent        BD Requisition (same format, "MATERIAL INDENT")
RFQ                    BD Request for Quotation
Supplier Quotation     BD Supplier Quotation
Quotation Comparison   BD Quotation Comparison
Tender                 BD Tender
Purchase Order         BD Purchase Order
Material Issue         BD Material Issue (Stock Entry)
Goods Receipt          BD Goods Receipt (Purchase Receipt)

Header: the document company's legal name, logo (Company > Logo, else the Big Daddy logo), the location's
GSTIN and registered address. Watermark: DRAFT / APPROVAL PENDING / CANCELLED; none once approved.
Templates are protected configuration and must be approved by the client before production use.
"""

import frappe

LOGO = "/assets/bigdaddy_hospitality/images/bd-logo-horizontal.png"

CSS = """<style>
.bdp{font-family:Helvetica,Arial,sans-serif;font-size:10.5px;color:#1d1430;position:relative}
.bdp-h{display:flex;justify-content:space-between;align-items:flex-start;border-bottom:3px solid #d3ad3c;padding-bottom:8px;margin-bottom:10px}
.bdp-h img{max-height:46px;max-width:170px}.bdp-h .co{font-weight:700;font-size:13px;color:#452f78}
.bdp-h .t{text-align:right}.bdp-h .t h2{margin:0;color:#452f78;font-size:17px;letter-spacing:.05em}.bdp-h .t div{color:#555}
.bdp-g{display:flex;gap:14px;margin-bottom:10px}.bdp-g>div{flex:1;border:1px solid #e6e0f0;border-radius:6px;padding:7px 8px}
.bdp-l{font-size:8.5px;text-transform:uppercase;color:#7a7390;letter-spacing:.06em}.bdp-v{font-weight:600;margin-bottom:4px}
table.bdp-t{width:100%;border-collapse:collapse;margin-top:6px}
.bdp-t th{background:#452f78;color:#fff;padding:5px 6px;text-align:left;font-size:9.5px}
.bdp-t td{border-bottom:1px solid #eee;padding:4px 6px;vertical-align:top}.r{text-align:right}
.bdp-low{background:#e4f5e9}.bdp-rec{font-weight:700}
.bdp-sec{margin-top:10px;font-weight:700;color:#452f78;font-size:11px}
.bdp-sign{display:flex;gap:20px;margin-top:36px}.bdp-sign div{flex:1;border-top:1px solid #999;text-align:center;padding-top:4px;color:#555}
.bdp-wm{position:fixed;top:38%;left:0;right:0;text-align:center;font-size:84px;font-weight:800;color:rgba(192,57,43,.13);
 transform:rotate(-28deg);letter-spacing:.08em;z-index:0;pointer-events:none}
.bdp-f{font-size:8.5px;color:#777;text-align:center}
</style>"""

WATERMARK = """{%- set _ws = (doc.get("workflow_state") or "") -%}
{%- if doc.docstatus == 2 -%}{%- set _wm = "CANCELLED" -%}
{%- elif doc.docstatus == 0 and (_ws.startswith("Pending") or _ws in ("Open", "Closed", "Returned for Correction")) -%}{%- set _wm = "APPROVAL PENDING" -%}
{%- elif doc.docstatus == 0 -%}{%- set _wm = "DRAFT" -%}
{%- else -%}{%- set _wm = "" -%}{%- endif -%}
{% if _wm %}<div class="bdp-wm">{{ _wm }}</div>{% endif %}"""

HEAD = """{%- set _h = bd_doc_header(doc) -%}
<div class="bdp-h"><div><img src="{{ _h.logo }}">
 <div class="co">{{ _h.company_name }}</div>
 {% if _h.gstin %}<div>{{ _h.address|safe }}</div><div><b>GSTIN:</b> {{ _h.gstin }} &middot; {{ _h.location_name }}</div>
 {% elif _h.pan %}<div><b>PAN:</b> {{ _h.pan }}</div>{% endif %}</div>
 <div class="t"><h2>__TITLE__</h2><div><b>{{ doc.name }}</b></div><div>__DATE__</div></div></div>"""

FOOT = """<div id="footer-html" class="visible-pdf"><div class="bdp-f">{{ doc.name }} &middot; Printed by {{ frappe.get_fullname(frappe.session.user) }}
 on {{ frappe.utils.format_datetime(frappe.utils.now_datetime(), "dd-MM-yyyy HH:mm") }} &middot; Page <span class="page"></span> of <span class="topage"></span></div></div>"""

APPROVALS = """{% if doc.get("bd_approval_log") %}<div class="bdp-sec">Approvals</div>
<table class="bdp-t"><tr><th>Level</th><th>Action</th><th>By</th><th>On</th><th>Remarks</th></tr>
{% for a in doc.bd_approval_log %}<tr><td>{{ "L" ~ a.level if a.level else "" }}</td><td>{{ a.action }}</td><td>{{ a.full_name or a.user }}</td>
<td>{{ frappe.utils.format_datetime(a.at, "dd-MM-yyyy HH:mm") }}</td><td>{{ a.remarks or "" }}</td></tr>{% endfor %}</table>{% endif %}"""

REMARKS = """{% if doc.get("terms") %}<div class="bdp-sec">Voucher Remarks</div><div>{{ doc.terms }}</div>{% endif %}"""


def page(title, date, body, extra_after=""):
	return CSS + '<div class="bdp">' + WATERMARK + HEAD.replace("__TITLE__", title).replace("__DATE__", date) + body + \
		extra_after + "</div>" + FOOT


DATE = "{{ frappe.utils.formatdate(doc.transaction_date) }}"

FORMATS = {
	"BD Requisition": ("Material Request", page(
		"{{ 'PURCHASE REQUISITION' if doc.material_request_type == 'Purchase' else 'MATERIAL INDENT' }}", DATE, """
<div class="bdp-g"><div><div class="bdp-l">Department</div><div class="bdp-v">{{ doc.bd_department or "" }}</div>
 <div class="bdp-l">Requested By</div><div class="bdp-v">{{ frappe.get_fullname(doc.bd_requested_by or doc.owner) }}</div></div>
 <div><div class="bdp-l">Delivery Location</div><div class="bdp-v">{{ doc.set_warehouse or "" }}</div>
 <div class="bdp-l">Priority</div><div class="bdp-v">{{ doc.bd_priority or "Regular" }}{% if doc.bd_priority == "Urgent" %} &middot; {{ doc.bd_urgency_justification }}{% endif %}</div></div>
 <div><div class="bdp-l">Status</div><div class="bdp-v">{{ doc.workflow_state or doc.status }}</div>
 {% if doc.material_request_type == "Purchase" %}<div class="bdp-l">Estimated Value</div><div class="bdp-v">{{ doc.get_formatted("bd_estimated_value") }}</div>{% endif %}</div></div>
<table class="bdp-t"><tr><th>#</th><th>Code</th><th>Item / Specification</th><th>UOM</th><th class="r">Qty</th>
{% if doc.material_request_type == "Purchase" %}<th class="r">Est. Rate</th><th class="r">Est. Amount</th>{% else %}<th class="r">Issued</th><th class="r">Pending</th>{% endif %}<th>Required By</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td>{{ i.item_code }}</td><td><b>{{ i.item_name }}</b>{% if i.description and i.description != i.item_name %}<br>{{ i.description }}{% endif %}</td>
<td>{{ i.uom }}</td><td class="r">{{ i.get_formatted("qty") }}</td>
{% if doc.material_request_type == "Purchase" %}<td class="r">{{ i.get_formatted("rate") }}</td><td class="r">{{ i.get_formatted("amount") }}</td>
{% else %}<td class="r">{{ i.get_formatted("ordered_qty") }}</td><td class="r">{{ i.get_formatted("bd_pending_qty") }}</td>{% endif %}
<td>{{ frappe.utils.formatdate(i.schedule_date) }}</td></tr>{% endfor %}</table>""" + REMARKS + APPROVALS + """
<div class="bdp-sign"><div>Requested by</div><div>Department Head</div><div>{{ "Store" if doc.material_request_type != "Purchase" else "Finance / Operations" }}</div></div>""")),
	"BD Request for Quotation": ("Request for Quotation", page("REQUEST FOR QUOTATION", DATE, """
<div class="bdp-g"><div><div class="bdp-l">RFQ Deadline</div><div class="bdp-v">{{ frappe.utils.formatdate(doc.bd_submission_deadline) if doc.get("bd_submission_deadline") else "" }}</div>
 <div class="bdp-l">Delivery Location</div><div class="bdp-v">{{ doc.items|map(attribute="warehouse")|select|unique|join(", ") }}</div></div>
 <div><div class="bdp-l">Against Requisition</div><div class="bdp-v">{{ doc.items|map(attribute="material_request")|select|unique|join(", ") }}</div>
 <div class="bdp-l">Payment Terms</div><div class="bdp-v">{{ doc.get("bd_payment_terms") or "As per quotation" }}</div></div></div>
<div>{{ doc.message_for_supplier or "" }}</div>
<table class="bdp-t"><tr><th>#</th><th>Code</th><th>Item / Specification</th><th>UOM</th><th class="r">Qty</th><th>RFQ Deadline</th><th>Delivery Location</th><th class="r">Your Rate</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td>{{ i.item_code }}</td><td><b>{{ i.item_name }}</b>{% if i.description and i.description != i.item_name %}<br>{{ i.description }}{% endif %}</td>
<td>{{ i.uom }}</td><td class="r">{{ i.get_formatted("qty") }}</td><td>{{ frappe.utils.formatdate(doc.bd_submission_deadline or i.schedule_date) }}</td><td>{{ i.warehouse or "" }}</td><td></td></tr>
{%- set _spec = [("Technical Specifications", i.get("bd_technical_specifications")), ("Brand", i.get("bd_brand")), ("Model", i.get("bd_model")),
	("Size / Dimensions", i.get("bd_size_dimensions")), ("Material & Quality", i.get("bd_material_quality")),
	("Instructions", i.get("bd_additional_instructions"))] -%}
{%- set _has = _spec|map("last")|select|list -%}
{%- set _files = [i.get("bd_reference_image"), i.get("bd_supporting_document")]|select|list -%}
{% if _has or _files %}<tr><td></td><td colspan="7" style="background:#faf8fd">
{% for k, v in _spec %}{% if v %}<div><span class="bdp-l">{{ k }}:</span> {{ v }}</div>{% endif %}{% endfor %}
{% if _files %}<div><span class="bdp-l">Attachments:</span> {{ _files|map("replace", "/private/files/", "")|map("replace", "/files/", "")|join(", ") }} (sent with this RFQ)</div>{% endif %}
</td></tr>{% endif %}{% endfor %}</table>
<div style="margin-top:6px;font-size:9.5px">All suppliers receive the same specifications. Quote for the item as specified; state any deviation separately.</div>
{% if doc.get("bd_commercial_terms") %}<div class="bdp-sec">Commercial Terms</div><div>{{ doc.bd_commercial_terms }}</div>{% endif %}
{% if doc.terms %}<div class="bdp-sec">Terms</div><div>{{ doc.terms }}</div>{% endif %}""")),
	"BD Supplier Quotation": ("Supplier Quotation", page("SUPPLIER QUOTATION", DATE, """
<div class="bdp-g"><div><div class="bdp-l">Supplier</div><div class="bdp-v">{{ doc.supplier_name }}</div></div>
 <div><div class="bdp-l">Payment Terms / Credit</div><div class="bdp-v">{{ doc.bd_payment_terms or "" }} {% if doc.bd_credit_days %}&middot; {{ doc.bd_credit_days }} days{% endif %}</div>
 <div class="bdp-l">Valid Till</div><div class="bdp-v">{{ frappe.utils.formatdate(doc.valid_till) if doc.valid_till else "" }}</div></div></div>
<table class="bdp-t"><tr><th>#</th><th>Item</th><th>Brand / Model</th><th>UOM</th><th class="r">Qty</th><th class="r">Rate</th><th class="r">Amount</th><th>Lead Time</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td><b>{{ i.item_code }}</b><br>{{ i.item_name }}</td><td>{{ i.bd_brand or "" }} {{ i.bd_model or "" }}</td>
<td>{{ i.uom }}</td><td class="r">{{ i.get_formatted("qty") }}</td><td class="r">{{ i.get_formatted("rate") }}</td><td class="r">{{ i.get_formatted("amount") }}</td>
<td>{{ i.lead_time_days or "" }}</td></tr>{% endfor %}</table>
<div class="r" style="margin-top:6px"><b>Grand Total:</b> {{ doc.get_formatted("grand_total") }}</div>""")),
	"BD Quotation Comparison": ("BD Quotation Comparison", page("QUOTATION COMPARISON", DATE, """
<div class="bdp-g"><div><div class="bdp-l">RFQ</div><div class="bdp-v">{{ doc.request_for_quotation or doc.tender or "" }}</div>
 <div class="bdp-l">Suppliers Compared</div><div class="bdp-v">{{ doc.quotation_count }} (minimum {{ doc.min_quotations }})</div></div>
 <div><div class="bdp-l">Recommended Landed Value</div><div class="bdp-v">{{ doc.get_formatted("recommended_value") }}</div>
 <div class="bdp-l">Lowest Landed Value</div><div class="bdp-v">{{ doc.get_formatted("lowest_value") }}</div></div>
 {% if doc.get("estimated_value") %}<div><div class="bdp-l">Requisition Estimate</div><div class="bdp-v">{{ doc.get_formatted("estimated_value") }}</div>
 <div class="bdp-l">Recommended vs Estimate</div><div class="bdp-v">{{ "%+.1f"|format(doc.variance_percent or 0) }}%</div></div>{% endif %}
 <div><div class="bdp-l">Status</div><div class="bdp-v">{{ doc.workflow_state or doc.status }}</div></div></div>
<table class="bdp-t"><tr><th>Item</th><th>Supplier</th><th>Brand / Model / Warranty</th><th class="r">Qty</th><th class="r">Basic</th><th class="r">Disc %</th>
<th class="r">GST %</th><th class="r">Freight+Inst.+Other</th><th class="r">Landed</th><th class="r">Per Unit</th><th>Lead / Terms</th><th>Rec.</th></tr>
{% for i in doc.items %}<tr class="{{ 'bdp-low' if i.is_lowest }} {{ 'bdp-rec' if i.recommended }}"><td>{{ i.item_code }}<br>{{ i.item_name }}</td><td>{{ bd_supplier_name(i.supplier) }}</td>
<td>{{ [i.brand, i.model, i.warranty]|select|join(" / ") }}</td><td class="r">{{ i.get_formatted("qty") }}</td><td class="r">{{ i.get_formatted("basic_rate") }}</td>
<td class="r">{{ i.discount_percent or 0 }}</td><td class="r">{{ i.gst_rate or 0 }}</td>
<td class="r">{{ frappe.format((i.transport_charges or 0) + (i.installation_charges or 0) + (i.other_charges or 0), {"fieldtype": "Currency"}) }}</td>
<td class="r">{{ i.get_formatted("landed_cost") }}</td><td class="r">{{ i.get_formatted("landed_unit_cost") }}</td>
<td>{{ (i.lead_time_days ~ " days") if i.lead_time_days else "" }} {{ i.payment_terms or "" }}</td><td>{{ "Yes" if i.recommended else "" }}</td></tr>
{% if i.recommended and i.justification %}<tr><td colspan="12"><i>Justification:</i> {{ i.justification }}</td></tr>{% endif %}
{% if i.technical_deviation or i.commercial_deviation %}<tr><td colspan="12"><i>Deviations:</i> {{ i.technical_deviation or "" }} {{ i.commercial_deviation or "" }}</td></tr>{% endif %}{% endfor %}</table>
<div style="margin-top:4px;font-size:9px;color:#555">Shaded rows: lowest comparable landed cost (highlighted, not auto-selected).</div>
{% if doc.justification %}<div class="bdp-sec">Overall Justification</div><div>{{ doc.justification }}</div>{% endif %}""" + APPROVALS + """
<div class="bdp-sign"><div>Prepared by {{ frappe.get_fullname(doc.prepared_by or doc.owner) }}</div><div>Purchase Head</div><div>Commercial Approval</div></div>""")),
	"BD Rate Contract": ("BD Rate Contract", page("RATE CONTRACT", "{{ frappe.utils.formatdate(doc.valid_from) }} to {{ frappe.utils.formatdate(doc.valid_to) }}", """
<div class="bdp-g"><div><div class="bdp-l">Supplier</div><div class="bdp-v">{{ doc.supplier_name or bd_supplier_name(doc.supplier) }}</div>
 <div class="bdp-l">From Tender</div><div class="bdp-v">{{ doc.tender or "Direct contract" }}</div></div>
 <div><div class="bdp-l">Validity</div><div class="bdp-v">{{ frappe.utils.formatdate(doc.valid_from) }} to {{ frappe.utils.formatdate(doc.valid_to) }}</div>
 <div class="bdp-l">Status</div><div class="bdp-v">{{ doc.status }}</div></div>
 <div><div class="bdp-l">Contract Value</div><div class="bdp-v">{{ doc.get_formatted("contract_value") }}</div>
 <div class="bdp-l">Payment Terms</div><div class="bdp-v">{{ doc.payment_terms or "" }}</div></div></div>
<table class="bdp-t"><tr><th>#</th><th>Code</th><th>Item / Specification</th><th>UOM</th><th class="r">Agreed Rate</th><th class="r">Contracted Qty</th><th class="r">Ordered</th><th class="r">Balance</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td>{{ i.item_code }}</td><td><b>{{ i.item_name }}</b>{% if i.specifications %}<br>{{ i.specifications }}{% endif %}</td>
<td>{{ i.uom }}</td><td class="r">{{ i.get_formatted("rate") }}</td><td class="r">{{ i.get_formatted("contracted_qty") }}</td>
<td class="r">{{ i.get_formatted("ordered_qty") }}</td><td class="r">{{ i.get_formatted("balance_qty") }}</td></tr>{% endfor %}</table>
<div style="margin-top:6px;font-size:9.5px">Purchase Orders within the validity are priced at the agreed rates above and may not exceed the contracted quantities.</div>
{% if doc.terms %}<div class="bdp-sec">Contract Terms</div><div>{{ doc.terms }}</div>{% endif %}
<div class="bdp-sign"><div>For {{ doc.company }}</div><div>Purchase Head</div><div>For {{ doc.supplier_name or doc.supplier }} (accepted)</div></div>""")),
	"BD Tender": ("BD Tender", page("TENDER", "{{ frappe.utils.formatdate(doc.start_date) }} to {{ frappe.utils.formatdate(doc.closing_date) }}", """
<div class="bdp-g"><div><div class="bdp-l">Title</div><div class="bdp-v">{{ doc.tender_title }}</div><div class="bdp-l">Category / Period</div>
 <div class="bdp-v">{{ doc.tender_category }} &middot; {{ doc.tender_period }}</div></div>
 <div><div class="bdp-l">Contract Validity</div><div class="bdp-v">{{ frappe.utils.formatdate(doc.valid_from) if doc.valid_from else "" }} {{ ("to " ~ frappe.utils.formatdate(doc.valid_to)) if doc.valid_to else "" }}</div>
 <div class="bdp-l">Status</div><div class="bdp-v">{{ doc.status }}</div></div></div>
<table class="bdp-t"><tr><th>Code</th><th>Item / Specification</th><th>UOM</th><th class="r">Avg Monthly Use</th><th class="r">Estimated Qty</th><th>Awarded To</th><th class="r">Agreed Rate</th></tr>
{% for i in doc.items %}<tr><td>{{ i.item_code }}</td><td><b>{{ i.item_name }}</b><br>{{ i.specifications or "" }}</td><td>{{ i.uom }}</td>
<td class="r">{{ i.avg_monthly_consumption or "" }}</td><td class="r">{{ i.estimated_qty }}</td><td>{{ bd_supplier_name(i.awarded_supplier) }}</td>
<td class="r">{{ i.get_formatted("awarded_rate") if i.awarded_rate else "" }}</td></tr>{% endfor %}</table>
{% if doc.bids %}<div class="bdp-sec">Quoted Rates</div><table class="bdp-t"><tr><th>Supplier</th><th>Item</th><th class="r">Rate</th><th class="r">GST %</th><th class="r">Landed</th><th>Brand</th><th>Award</th></tr>
{% for b in doc.bids %}<tr class="{{ 'bdp-low' if b.is_lowest }}"><td>{{ bd_supplier_name(b.supplier) }}</td><td>{{ b.item_code }}</td><td class="r">{{ b.get_formatted("rate") }}</td>
<td class="r">{{ b.gst_rate or 0 }}</td><td class="r">{{ b.get_formatted("landed_rate") }}</td><td>{{ b.brand or "" }}</td><td>{{ "Yes" if b.awarded else "" }}</td></tr>{% endfor %}</table>{% endif %}
{% if doc.technical_requirements %}<div class="bdp-sec">Technical Requirements</div><div>{{ doc.technical_requirements }}</div>{% endif %}
{% if doc.payment_terms %}<div class="bdp-sec">Payment Terms</div><div>{{ doc.payment_terms }}</div>{% endif %}
{% if doc.terms %}<div class="bdp-sec">Terms and Conditions</div><div>{{ doc.terms }}</div>{% endif %}""" + APPROVALS)),
	"BD Purchase Order": ("Purchase Order", page("PURCHASE ORDER", DATE, """
{%- set _s = bd_party_tax_ids("Supplier", doc.supplier) or {} -%}
<div class="bdp-g"><div><div class="bdp-l">Supplier</div><div class="bdp-v">{{ doc.supplier_name }}</div><div>{{ (doc.address_display or "")|safe }}</div>
 {% if _s.bd_gstin or _s.tax_id %}<div><span class="bdp-l">GSTIN</span> {{ _s.bd_gstin or _s.tax_id }}</div>{% endif %}</div>
 <div><div class="bdp-l">Bill To</div><div>{{ (doc.billing_address_display or "")|safe }}</div>
 <div class="bdp-l">Deliver To</div><div>{{ (doc.shipping_address_display or doc.set_warehouse or "")|safe }}</div></div>
 <div><div class="bdp-l">Required By</div><div class="bdp-v">{{ frappe.utils.formatdate(doc.schedule_date) }}</div>
 <div class="bdp-l">References</div><div class="bdp-v">{{ doc.items|map(attribute="material_request")|select|unique|join(", ") }}
 {{ doc.bd_quotation_comparison or "" }} {{ doc.bd_tender or "" }}</div></div></div>
<table class="bdp-t"><tr><th>#</th><th>Code</th><th>Item / Specification</th><th>UOM</th><th class="r">Qty</th><th class="r">Rate</th><th class="r">Tax</th><th class="r">Amount</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td>{{ i.item_code }}</td><td><b>{{ i.item_name }}</b>{% if i.description and i.description != i.item_name %}<br>{{ i.description }}{% endif %}</td>
<td>{{ i.uom }}</td><td class="r">{{ i.get_formatted("qty") }}</td><td class="r">{{ i.get_formatted("rate") }}</td><td class="r">{{ i.get("bd_tax_rate") or "" }}{{ "%" if i.get("bd_tax_rate") }}</td>
<td class="r">{{ i.get_formatted("amount") }}</td></tr>{% endfor %}</table>
<table class="bdp-t" style="width:42%;margin-left:58%"><tr><td>Net Total</td><td class="r">{{ doc.get_formatted("net_total") }}</td></tr>
{% for t in doc.taxes %}{% if t.tax_amount %}<tr><td>{{ t.description }}</td><td class="r">{{ t.get_formatted("tax_amount") }}</td></tr>{% endif %}{% endfor %}
<tr><td><b>Grand Total</b></td><td class="r"><b>{{ doc.get_formatted("grand_total") }}</b></td></tr></table>
<div><b>In words:</b> {{ doc.in_words }}</div>
{% if doc.payment_schedule %}<div class="bdp-sec">Payment Schedule</div>{% for p in doc.payment_schedule %}<div>{{ frappe.utils.formatdate(p.due_date) }}: {{ p.get_formatted("payment_amount") }} {{ p.description or "" }}</div>{% endfor %}{% endif %}
{% if doc.terms %}<div class="bdp-sec">Terms and Conditions</div><div>{{ doc.terms }}</div>{% endif %}
<div class="bdp-sign"><div>Prepared by {{ frappe.get_fullname(doc.owner) }}</div><div>Purchase Head</div><div>Authorised Signatory</div></div>""")),
	"BD Material Issue": ("Stock Entry", page("MATERIAL ISSUE", "{{ frappe.utils.formatdate(doc.posting_date) }}", """
<div class="bdp-g"><div><div class="bdp-l">Against Indent</div><div class="bdp-v">{{ doc.get("bd_indent") or "" }}</div>
 <div class="bdp-l">Purpose</div><div class="bdp-v">{{ doc.purpose }}</div></div>
 <div><div class="bdp-l">From Store</div><div class="bdp-v">{{ doc.from_warehouse or "" }}</div><div class="bdp-l">To</div><div class="bdp-v">{{ doc.to_warehouse or "" }}</div></div></div>
<table class="bdp-t"><tr><th>#</th><th>Code</th><th>Item</th><th>UOM</th><th class="r">Qty Issued</th><th>From</th><th>To</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td>{{ i.item_code }}</td><td>{{ i.item_name }}</td><td>{{ i.uom }}</td><td class="r">{{ i.get_formatted("qty") }}</td>
<td>{{ i.s_warehouse or "" }}</td><td>{{ i.t_warehouse or "" }}</td></tr>{% endfor %}</table>
{% if doc.remarks %}<div class="bdp-sec">Voucher Remarks</div><div>{{ doc.remarks }}</div>{% endif %}
<div class="bdp-sign"><div>Issued by</div><div>Received by</div><div>Store Head</div></div>""")),
	"BD Goods Receipt": ("Purchase Receipt", page("GOODS RECEIPT NOTE", "{{ frappe.utils.formatdate(doc.posting_date) }}", """
<div class="bdp-g"><div><div class="bdp-l">Supplier</div><div class="bdp-v">{{ doc.supplier_name }}</div>
 <div class="bdp-l">Supplier Ref.</div><div class="bdp-v">{{ doc.get("bill_no") or doc.get("supplier_delivery_note") or "" }}</div></div>
 <div><div class="bdp-l">Against</div><div class="bdp-v">{{ doc.items|map(attribute="purchase_order")|select|unique|join(", ") }}</div>
 <div class="bdp-l">Received Into</div><div class="bdp-v">{{ doc.set_warehouse or (doc.items[0].warehouse if doc.items else "") }}</div></div></div>
<table class="bdp-t"><tr><th>#</th><th>Code</th><th>Item</th><th>UOM</th><th class="r">Received</th><th class="r">Accepted</th><th class="r">Rejected</th><th class="r">Rate</th><th class="r">Amount</th></tr>
{% for i in doc.items %}<tr><td>{{ i.idx }}</td><td>{{ i.item_code }}</td><td>{{ i.item_name }}</td><td>{{ i.uom }}</td><td class="r">{{ i.get_formatted("received_qty") }}</td>
<td class="r">{{ i.get_formatted("qty") }}</td><td class="r">{{ i.get_formatted("rejected_qty") }}</td><td class="r">{{ i.get_formatted("rate") }}</td><td class="r">{{ i.get_formatted("amount") }}</td></tr>{% endfor %}</table>
<div class="r" style="margin-top:6px"><b>Grand Total:</b> {{ doc.get_formatted("grand_total") }}</div>
<div class="bdp-sign"><div>Received by</div><div>Checked by</div><div>Store Head</div></div>""")),
}


def bd_doc_header(doc) -> dict:
	"""Jinja helper for the header: legal name, logo, location GSTIN and registered address. Reads only display
	data of the document's own company / location, so users without Company / Address read rights can print."""
	from frappe.utils import escape_html

	co = frappe.db.get_value("Company", doc.get("company"), ["company_name", "bd_legal_name", "company_logo", "tax_id"],
		as_dict=True) or {}
	out = {"company_name": co.get("bd_legal_name") or co.get("company_name") or doc.get("company") or "",
		"logo": co.get("company_logo") or LOGO, "pan": co.get("tax_id"), "gstin": None, "location_name": None,
		"address": ""}
	if doc.get("bd_location"):
		loc = frappe.db.get_value("BD Location", doc.bd_location, ["location_name", "gstin", "billing_address"],
			as_dict=True) or {}
		addr = frappe.db.get_value("Address", loc.get("billing_address"), ["address_line1", "address_line2", "city",
			"state", "pincode"], as_dict=True) if loc.get("billing_address") else None
		lines = [addr.address_line1, addr.address_line2, ", ".join(x for x in (addr.city, addr.state) if x) +
			(f" - {addr.pincode}" if addr.pincode else "")] if addr else []
		out.update(gstin=loc.get("gstin"), location_name=loc.get("location_name"),
			address="<br>".join(escape_html(x) for x in lines if x))  # Frappe's renderer needs Address read rights
	return out


def bd_supplier_name(supplier: str | None) -> str:
	"""Jinja helper: a supplier's display name for prints (no Supplier read right needed)."""
	return (frappe.db.get_value("Supplier", supplier, "supplier_name") if supplier else "") or supplier or ""


def setup_print_formats(only=None) -> list[str]:
	"""Create / update the formats (protected: code is the source) and make each the only default.
	only: names to set up (a site without the full controls gets just the sourcing formats)."""
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	done = []
	for name, (doctype, html) in FORMATS.items():
		if only and name not in only:
			continue
		values = {"doc_type": doctype, "module": "Big Daddy Hospitality", "standard": "No", "custom_format": 1,
			"print_format_type": "Jinja", "html": html, "disabled": 0, "print_format_builder": 0,
			"margin_top": 15, "margin_bottom": 15, "margin_left": 12, "margin_right": 12}
		if frappe.db.exists("Print Format", name):
			doc = frappe.get_doc("Print Format", name)
			doc.update(values)
			doc.save(ignore_permissions=True)
		else:
			frappe.get_doc({"doctype": "Print Format", "name": name, **values}).insert(ignore_permissions=True)
		make_property_setter(doctype, None, "default_print_format", name, "Data", for_doctype=True,
			validate_fields_for_doctype=False)
		done.append(name)
	frappe.clear_cache()
	return done
