"""Purchase Order print in the client's own layout (sample PO GG/26-27/PO-0537, 1 Dec 2026): print format
"BD Purchase Order Classic", the default for Purchase Orders.

Bordered page: logo + company block and PURCHASE ORDER; order no. / date / terms | place of supply / location /
prepared by; vendor address | deliver to; department; # / Item & Description / UOM / Qty / Rate / Amount;
items in total | sub total, taxes, total; terms & conditions | authorised signatory.
"""

import frappe
from frappe.utils import escape_html, flt

LOGO = "/assets/bigdaddy_hospitality/images/bd-logo-stacked.png"
FORMAT = "BD Purchase Order Classic"
GST_STATES = {"01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand",
	"06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
	"12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya",
	"18": "Assam", "19": "West Bengal", "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh",
	"24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra", "29": "Karnataka", "30": "Goa",
	"31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry", "35": "Andaman and Nicobar Islands",
	"36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh"}


def _addr(name):
	if not name or not frappe.db.exists("Address", name):
		return None
	a = frappe.db.get_value("Address", name, ["address_title", "address_line1", "address_line2", "city", "state", "pincode",
		"country", "phone", "email_id", "bd_gstin" if frappe.get_meta("Address").has_field("bd_gstin") else "gstin"], as_dict=True)
	return a


def _party_address(doctype, party):
	name = frappe.db.sql("""select a.name from `tabAddress` a join `tabDynamic Link` l on l.parent = a.name
		where l.link_doctype = %s and l.link_name = %s and a.disabled = 0 order by a.is_primary_address desc, a.creation limit 1""",
		(doctype, party))
	return _addr(name[0][0]) if name else None


def _lines(a, with_contact=False):
	if not a:
		return []
	city = " ".join(x for x in (a.city, a.pincode) if x)
	out = [a.address_line1, a.address_line2, city, a.state, a.country]
	if with_contact:
		out += [a.phone, a.email_id]
	return [escape_html(x) for x in out if x]


def bd_po_print(doc) -> dict:
	"""Jinja helper: everything the format shows, read with the system's rights (a purchase user can print)."""
	co = frappe.db.get_value("Company", doc.company, ["company_name", "bd_legal_name" if frappe.get_meta("Company").has_field(
		"bd_legal_name") else "company_name", "company_logo", "phone_no", "email"], as_dict=True) or frappe._dict()
	loc = None
	if doc.get("bd_location"):
		loc = frappe.db.get_value("BD Location", doc.bd_location, ["location_name", "gstin", "billing_address", "delivery_address"],
			as_dict=True)
	if not loc:
		loc = frappe.db.get_value("BD Location", {"company": doc.company, "is_head_office": 1},
			["location_name", "gstin", "billing_address", "delivery_address"], as_dict=True)
	loc = loc or frappe._dict()
	bill = _addr(doc.get("billing_address")) or _addr(loc.billing_address) or _party_address("Company", doc.company)
	gstin = loc.gstin or (bill and (bill.get("bd_gstin") or bill.get("gstin")))
	ship = _addr(doc.get("shipping_address")) or _addr(loc.delivery_address) or bill
	sup = _addr(doc.get("supplier_address")) or _party_address("Supplier", doc.supplier)
	sup_gstin = frappe.db.get_value("Supplier", doc.supplier, "bd_gstin") if frappe.get_meta("Supplier").has_field("bd_gstin") else None
	sup_gstin = sup_gstin or frappe.db.get_value("Supplier", doc.supplier, "tax_id")
	state_code = (gstin or "")[:2]
	pos = doc.get("place_of_supply") or (f"{GST_STATES.get(state_code)} ({state_code})" if GST_STATES.get(state_code) else
		(bill.state if bill else ""))
	dept = frappe.db.get_value("Department", doc.get("bd_department"), "department_name") if doc.get("bd_department") else ""
	prepared = doc.get("bd_prepared_by_name") or (frappe.utils.get_fullname(doc.get("bd_prepared_by")) if doc.get("bd_prepared_by")
		else frappe.utils.get_fullname(doc.owner))
	terms = doc.get("payment_terms_template") or ""
	if not terms and frappe.db.exists("DocType", "BD Control Tower PO"):  # migrated orders: the register's payment terms
		terms = frappe.db.get_value("BD Control Tower PO", {"purchase_order": doc.name}, "payment_terms") or ""
	if not terms and doc.get("payment_schedule"):
		terms = "; ".join(p.description for p in doc.payment_schedule if p.description)
	company_name = co.get("bd_legal_name") or co.company_name or doc.company
	return {
		"logo": co.company_logo or LOGO, "company_name": company_name,
		"company_lines": _lines(bill) + ([f"GSTIN {escape_html(gstin)}"] if gstin else []) +
			[escape_html(x) for x in ((bill.phone if bill else None) or co.phone_no, (bill.email_id if bill else None) or co.email) if x],
		"place_of_supply": pos, "location": dept or loc.location_name or "", "prepared_by": prepared, "terms": terms,
		"vendor_name": doc.supplier_name, "vendor_lines": _lines(sup) + ([f"GSTIN {escape_html(sup_gstin)}"] if sup_gstin else []),
		"deliver_name": (ship.address_title if ship and ship.address_title else company_name),
		"deliver_lines": (_lines(ship) + ([f"GSTIN {escape_html(gstin)}"] if gstin else []) +
			[escape_html(x) for x in ((ship.phone if ship else None), (ship.email_id if ship else None)) if x]) if ship
			else [escape_html(doc.get("set_warehouse") or "")],
		"department": dept, "items_total": flt(sum(flt(i.qty) for i in doc.items)),
		"po_no": doc.get("bd_reference") if doc.get("bd_reference") and doc.get("bd_reference") != doc.name else None,
	}


HTML = r"""<style>
.bpo{font-family:"Open Sans",Helvetica,Arial,sans-serif;font-size:10.5px;color:#111;border:1px solid #444}
.bpo table{width:100%;border-collapse:collapse}
.bpo td,.bpo th{vertical-align:top}
.bpo .hd td{padding:10px 12px 6px}
.bpo .logo{width:150px}.bpo .logo img{width:140px}
.bpo .co b{font-size:15px}.bpo .co div{line-height:1.35}
.bpo .ttl{text-align:right;vertical-align:bottom;font-size:21px;letter-spacing:.02em;font-weight:500;padding-bottom:8px}
.bpo .box{border-top:1px solid #444}
.bpo .kv td{padding:3px 12px;border:0}.bpo .kv .k{width:118px;white-space:nowrap;font-weight:600}.bpo .kv .v{font-weight:600}
.bpo .half{width:50%}.bpo .half+.half{border-left:1px solid #444}
.bpo .sh{background:#f2f2f2;font-weight:700;padding:4px 12px;border-bottom:1px solid #444}
.bpo .ad{padding:6px 12px 10px;line-height:1.4}.bpo .ad b{font-size:11.5px}
.bpo .dept{padding:5px 12px;font-weight:600;border-top:1px solid #444}
.bpo .it th{border-top:1px solid #444;border-bottom:1px solid #444;padding:5px 8px;text-align:left;font-weight:700;background:#f7f7f7;color:#111}
.bpo .it td{padding:5px 8px;border-bottom:1px solid #bbb}
.bpo .it th+th,.bpo .it td+td{border-left:1px solid #bbb}
.bpo .r{text-align:right}.bpo .c{text-align:center}
.bpo .it .d{color:#333;font-size:10px}
.bpo .tot td{padding:4px 12px}.bpo .tot .gt td{font-size:13px;font-weight:700;border-top:1px solid #444}
.bpo .tc{padding:8px 12px 14px;line-height:1.45}.bpo .tc p{margin:0}
.bpo .sig{height:120px;vertical-align:bottom!important;text-align:center;padding:8px 12px}
.bpo-f{font-size:8.5px;color:#666;text-align:center}
</style>
{%- set p = bd_po_print(doc) -%}
<div class="bpo">
<table class="hd"><tr>
 <td class="logo"><img src="{{ p.logo }}"></td>
 <td class="co"><b>{{ p.company_name }}</b>{% for l in p.company_lines %}<div>{{ l }}</div>{% endfor %}</td>
 <td class="ttl">PURCHASE ORDER</td>
</tr></table>
<table class="box"><tr>
 <td class="half"><table class="kv">
  <tr><td class="k">Purchase Order#</td><td class="v">: {{ p.po_no or doc.name }}</td></tr>
  {% if p.po_no %}<tr><td class="k">ERP Reference</td><td class="v">: {{ doc.name }}</td></tr>{% endif %}
  <tr><td class="k">Date</td><td class="v">: {{ frappe.utils.formatdate(doc.transaction_date, "dd/MM/yyyy") }}</td></tr>
  <tr><td class="k">Terms</td><td class="v">: {{ p.terms }}</td></tr>
 </table></td>
 <td class="half"><table class="kv">
  <tr><td class="k">Place Of Supply</td><td class="v">: {{ p.place_of_supply }}</td></tr>
  <tr><td class="k">Location</td><td class="v">: {{ p.location }}</td></tr>
  <tr><td class="k">Prepared By</td><td class="v">: {{ p.prepared_by }}</td></tr>
  <tr><td class="k">Required By</td><td class="v">: {{ frappe.utils.formatdate(doc.schedule_date, "dd/MM/yyyy") }}</td></tr>
 </table></td>
</tr></table>
<table class="box"><tr>
 <td class="half"><div class="sh">Vendor Address</div><div class="ad"><b>{{ p.vendor_name }}</b>{% for l in p.vendor_lines %}<div>{{ l }}</div>{% endfor %}</div></td>
 <td class="half"><div class="sh">Deliver To</div><div class="ad"><b>{{ p.deliver_name }}</b>{% for l in p.deliver_lines %}<div>{{ l }}</div>{% endfor %}</div></td>
</tr></table>
{% if p.department %}<div class="dept">Department - {{ p.department }}</div>{% endif %}
<table class="it"><tr><th style="width:5%" class="c">#</th><th>Item &amp; Description</th><th style="width:9%">UOM</th>
 <th style="width:9%" class="r">Qty</th><th style="width:12%" class="r">Rate</th><th style="width:14%" class="r">Amount</th></tr>
{% for i in doc.items %}<tr><td class="c">{{ i.idx }}</td>
 <td><b>{{ i.item_name }}</b>{% if i.description and frappe.utils.strip_html(i.description) != i.item_name %}<div class="d">{{ frappe.utils.strip_html(i.description) }}</div>{% endif %}</td>
 <td>{{ (i.uom or "")|upper }}</td><td class="r">{{ frappe.utils.fmt_money(i.qty, precision=1) }}</td>
 <td class="r">{{ frappe.utils.fmt_money(i.rate, precision=2) }}</td><td class="r">{{ frappe.utils.fmt_money(i.amount, precision=2) }}</td></tr>{% endfor %}
</table>
<table><tr>
 <td class="half" style="padding:8px 12px">Items in Total {{ frappe.utils.fmt_money(p.items_total, precision=2) }}</td>
 <td class="half" style="padding:0"><table class="tot">
  <tr><td>Sub Total</td><td class="r">{{ frappe.utils.fmt_money(doc.net_total, precision=2) }}</td></tr>
  {% for t in doc.taxes %}{% if t.tax_amount %}<tr><td>{{ t.description }}</td><td class="r">{{ frappe.utils.fmt_money(t.tax_amount, precision=2) }}</td></tr>{% endif %}{% endfor %}
  {% if doc.rounding_adjustment %}<tr><td>Rounding</td><td class="r">{{ frappe.utils.fmt_money(doc.rounding_adjustment, precision=2) }}</td></tr>{% endif %}
  <tr class="gt"><td>Total</td><td class="r">{{ frappe.utils.fmt_money(doc.rounded_total or doc.grand_total, precision=2, currency=doc.currency) }}</td></tr>
 </table></td>
</tr></table>
<table class="box"><tr>
 <td class="half tc">{% if doc.terms %}<b>Terms &amp; Conditions</b><div>{{ doc.terms }}</div>{% endif %}</td>
 <td class="half sig">Authorised Signatory</td>
</tr></table>
</div>
<div id="footer-html" class="visible-pdf"><div class="bpo-f">{{ p.po_no or doc.name }} &middot; Page <span class="page"></span> of <span class="topage"></span></div></div>
"""


def setup(make_default: bool = True) -> str:
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	values = {"doc_type": "Purchase Order", "module": "Big Daddy Hospitality", "standard": "No", "custom_format": 1,
		"print_format_type": "Jinja", "html": HTML, "disabled": 0, "print_format_builder": 0,
		"margin_top": 10, "margin_bottom": 12, "margin_left": 10, "margin_right": 10}
	if frappe.db.exists("Print Format", FORMAT):
		doc = frappe.get_doc("Print Format", FORMAT)
		doc.update(values)
		doc.save(ignore_permissions=True)
	else:
		frappe.get_doc({"doctype": "Print Format", "name": FORMAT, **values}).insert(ignore_permissions=True)
	if make_default:
		make_property_setter("Purchase Order", None, "default_print_format", FORMAT, "Data", for_doctype=True,
			validate_fields_for_doctype=False)
	frappe.clear_cache(doctype="Purchase Order")
	return FORMAT
