"""Requisition, RFQ and Supplier Quotation enhancements (client feedback, 27 Nov 2026).

Active when "BD Procurement Settings > Requisition & RFQ Enhancements" is ticked (or the full controls are on),
so it can run on a site whose approval levels are not configured yet. Reuses the procurement fields, the
Quotation Comparison and the PO guards; it adds:

Purchase Requisition
  * Regular: Required By at least N days (default 7) after the requisition date, header and every line.
    Urgent: earlier dates allowed with a reason AND evidence (image or notes).
  * Last purchase price / location / date per line (latest submitted receipt, bill or order of the same
    company; drafts, cancelled documents and returns are ignored). "No Purchase History Available" otherwise.
  * Rate, amount, tax and estimated value only for authorised (purchase / finance / management) roles
    (permission level 1); the estimate is kept from history so budgets still work. Finance may set a rate.
  * Specifications tab: one row per line (linked by a line key), copied to the RFQ once the PR is approved.
RFQ
  * Series hidden, number generated; mandatory RFQ Deadline (not before the RFQ date), shown in the list
    (Overdue highlighted), the PDF and the supplier e-mail; quotations received "n of m".
  * Warehouse shown as Delivery Location; item specifications from the PR, locked on linked lines.
Supplier Quotation
  * No "Create > Quotation"; one live quotation per supplier per RFQ (cancel + amend to revise).
  * Compare Supplier Quotations -> the Quotation Comparison (side-by-side, item-wise selection, justification,
    commercial approval). Orders against a supplier quotation need that approved comparison.
"""

import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, formatdate, getdate, nowdate

from bigdaddy_hospitality.procurement import SETTINGS, enabled, features_enabled

NO_HISTORY = "No Purchase History Available"
# who sees (read) / sets (write) commercial values on requisitions (permission level 1); pending client confirmation
VALUE_READ_ROLES = ("System Manager", "Purchase Manager", "Purchase User", "BD Purchase Head", "BD Purchase Executive",
	"Accounts Manager", "Accounts User", "BD Finance Approver", "BD Operations Head", "BD Corporate Management",
	"BD Ownership", "Auditor", "BD Implementation Team")
VALUE_WRITE_ROLES = ("System Manager", "Accounts Manager", "Accounts User", "BD Finance Approver", "Purchase Manager",
	"BD Purchase Head")
VALUE_FIELDS = {
	"Material Request": ("bd_estimated_value",),  # the price list stays level 0 (ERPNext fills it in); hidden in the form
	"Material Request Item": ("rate", "amount", "price_list_rate", "bd_tax_rate", "bd_tax_amount", "bd_total_with_tax",
		"bd_last_purchase_rate"),
}
SPEC_FIELDS = ("technical_specifications", "brand", "model", "size_dimensions", "material_quality",
	"additional_instructions", "reference_image", "supporting_document")
DEADLINE_LINE = re.compile(r"RFQ deadline: [^<\n]*")


def _setting(field, default=None):
	try:
		if frappe.get_meta(SETTINGS).has_field(field):
			value = frappe.db.get_single_value(SETTINGS, field)
			return default if value in (None, "") else value
	except Exception:
		pass
	return default


def min_days() -> int:
	return cint(_setting("min_required_days", 7))


REQUISITION_TYPES = ("Purchase", "Manufacture")  # Purchase Requisition, Work Order Requisition


def is_pr(doc) -> bool:
	return doc.material_request_type in REQUISITION_TYPES


# ---- Purchase Requisition ------------------------------------------------------------------------------


def mr_validate(doc, method=None):
	if not features_enabled() or doc.docstatus == 2:
		return
	if frappe.flags.get("bd_migration"):  # historical requisitions (Control Tower migration): no live-entry rules
		_sync_specs(doc) if is_pr(doc) else None
		_estimate(doc) if is_pr(doc) else None
		return
	no_repeat_items(doc)
	if not is_pr(doc):
		if doc.get("bd_specifications"):
			doc.set("bd_specifications", [])
		return
	_check_priority(doc)
	_check_required_dates(doc)
	_sync_specs(doc)
	if doc.docstatus == 0:
		_fill_history(doc)
	_estimate(doc)


def _check_priority(doc):
	if not doc.meta.has_field("bd_priority"):
		return
	doc.bd_priority = doc.get("bd_priority") or "Regular"
	if doc.bd_priority != "Urgent":
		return
	if not (doc.get("bd_urgency_justification") or "").strip():
		frappe.throw(_("An Urgent requisition needs the reason for urgency"), title=_("Urgent requisition"))
	if not (doc.get("bd_urgency_evidence") or (doc.get("bd_urgency_notes") or "").strip()):
		frappe.throw(_("An Urgent requisition needs evidence: upload an image or write evidence notes"),
			title=_("Urgent requisition"))


def add_working_days(start, days: int):
	"""start + N working days; Sundays are not counted (client rule, 27 Nov 2026)."""
	d, left = getdate(start), cint(days)
	while left > 0:
		d = add_days(d, 1)
		if d.weekday() != 6:  # Sunday
			left -= 1
	return d


def earliest_date(transaction_date) -> object:
	return add_working_days(transaction_date or nowdate(), min_days())


def _check_required_dates(doc):
	if (doc.get("bd_priority") or "Regular") == "Urgent":
		return  # earlier dates allowed; reason + evidence checked above, the approvers see both
	from bigdaddy_hospitality.procurement.categories import min_days_for

	days = min_days_for(doc)  # per Purchase Category (Routine 7, Bulk 15, Capex 30, Project 45 by default)
	earliest = getdate(add_working_days(doc.transaction_date or nowdate(), days))
	cat = doc.get("bd_purchase_category")
	hint = _("Choose Urgent priority with a reason and evidence if it is needed earlier.")
	if not doc.get("schedule_date"):
		doc.schedule_date = earliest
	for row in doc.items:  # lines first: ERPNext copies the earliest line date to the header
		if not row.schedule_date:
			row.schedule_date = doc.schedule_date
		if getdate(row.schedule_date) < earliest:
			frappe.throw(_("Row {0} ({1}): Required By {2} is earlier than {3} ({4} working days from the requisition date, Sundays not counted). {5}").format(
				row.idx, row.item_code or "", formatdate(row.schedule_date), formatdate(earliest), days, hint),
				title=_("Required By too early"))
	if getdate(doc.schedule_date) < earliest:
		frappe.throw(_("{0}: Required By must be on or after {1} ({2} working days from the requisition date, Sundays not counted). {3}").format(
			_(cat) if cat else _("Regular requisition"), formatdate(earliest), days, hint), title=_("Required By too early"))


def _sync_specs(doc):
	"""One specification row per line, in line order; rows of deleted lines are dropped."""
	if not doc.meta.has_field("bd_specifications"):
		return
	by_key = {}
	for s in doc.get("bd_specifications") or []:
		if s.spec_key and s.spec_key not in by_key:
			by_key[s.spec_key] = s
	ordered, seen = [], set()
	for row in doc.items:
		copy_from = None
		if not row.get("bd_spec_key") or row.bd_spec_key in seen:  # new line, or a duplicated line
			copy_from = by_key.get(row.get("bd_spec_key")) if row.get("bd_spec_key") else None
			row.bd_spec_key = frappe.generate_hash(length=12)
		seen.add(row.bd_spec_key)
		s = by_key.pop(row.bd_spec_key, None)
		if s is None:
			values = {"spec_key": row.bd_spec_key}
			if copy_from:
				values.update({f: copy_from.get(f) for f in SPEC_FIELDS})
			s = doc.append("bd_specifications", values)
		s.item_code, s.item_name = row.item_code, row.item_name
		ordered.append(s)
	for i, s in enumerate(ordered, 1):
		s.idx = i
	doc.bd_specifications = ordered


def _allowed_locations(user=None) -> list[str] | None:
	user = user or frappe.session.user
	if user == "Administrator":
		return None
	locs = frappe.get_all("User Permission", {"user": user, "allow": "BD Location"}, pluck="for_value")
	return locs or None


def purchase_history(company: str, item_codes, user=None) -> dict:
	"""Latest submitted purchase (receipt, bill or order; no drafts, cancellations or returns) per item for the
	company. Returns {item_code: {rate (per stock UOM), date, location, doctype, name, supplier}}."""
	codes = sorted({c for c in item_codes or [] if c})
	if not codes or not company:
		return {}
	locs = _allowed_locations(user)
	found = []
	for dt, child, date_field, extra in (
			("Purchase Receipt", "Purchase Receipt Item", "posting_date", "and p.is_return = 0"),
			("Purchase Invoice", "Purchase Invoice Item", "posting_date", "and p.is_return = 0"),
			("Purchase Order", "Purchase Order Item", "transaction_date", "")):
		has_loc = frappe.get_meta(dt).has_field("bd_location")
		loc_col = "p.bd_location" if has_loc else "null"
		loc_cond = "and (p.bd_location is null or p.bd_location in %(locs)s)" if (has_loc and locs) else ""
		found += frappe.db.sql(f"""select i.item_code, i.base_net_rate, i.conversion_factor, i.warehouse,
				{loc_col} as location, p.{date_field} as date, p.creation, p.name, p.supplier, '{dt}' as doctype
			from `tab{child}` i join `tab{dt}` p on p.name = i.parent
			where p.docstatus = 1 and p.company = %(company)s and i.item_code in %(codes)s {extra} {loc_cond}""",
			{"company": company, "codes": codes, "locs": locs or [""]}, as_dict=True)
	found.sort(key=lambda r: (getdate(r.date), r.creation), reverse=True)
	names = {}
	out = {}
	for r in found:
		if r.item_code in out:
			continue
		if r.location and r.location not in names:
			names[r.location] = frappe.get_cached_value("BD Location", r.location, "location_name") or r.location
		out[r.item_code] = frappe._dict(rate=flt(r.base_net_rate) / (flt(r.conversion_factor) or 1), date=r.date,
			location=names.get(r.location) or r.warehouse or "", doctype=r.doctype, name=r.name, supplier=r.supplier)
	return out


def can_see_values(user=None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	return bool(set(frappe.get_roles(user)) & set(VALUE_READ_ROLES))


@frappe.whitelist()
def get_purchase_history(company: str, items: str | list) -> dict:
	"""For the form: history of the chosen items (price only for authorised roles)."""
	items = frappe.parse_json(items) if isinstance(items, str) else items
	if not frappe.has_permission("Material Request", "read"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if company not in frappe.get_list("Company", pluck="name"):  # respects company user permissions
		frappe.throw(_("Not permitted for {0}").format(company), frappe.PermissionError)
	show_rate = can_see_values()
	out = {}
	for code, h in purchase_history(company, items).items():
		out[code] = {"date": h.date, "location": h.location, "rate": h.rate if show_rate else None}
	return {"history": out, "show_rate": show_rate, "no_history": _(NO_HISTORY)}


def _fill_history(doc):
	if not doc.meta.get_field("items") or not frappe.get_meta("Material Request Item").has_field("bd_last_purchase_date"):
		return
	hist = purchase_history(doc.company, [r.item_code for r in doc.items])
	for r in doc.items:
		h = hist.get(r.item_code)
		r.bd_last_purchase_rate = h.rate if h else 0
		r.bd_last_purchase_date = h.date if h else None
		r.bd_last_purchase_location = h.location if h else None
		r.bd_purchase_history_note = (f"{formatdate(h.date)} · {h.location}" if h.location else formatdate(h.date)) \
			if h else _(NO_HISTORY)


def can_write_values(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & set(VALUE_WRITE_ROLES))


def _estimate(doc):
	"""Indicative value at historical prices (Finance can set a rate where there is none); budgets use it.
	Frappe does not reset level-1 child values on a NEW document, so rates sent by a user who may not set them
	are dropped here and re-estimated."""
	if (doc.get("__islocal") or doc.flags.in_insert) and not can_write_values():
		for r in doc.items:
			r.rate = 0
	total = 0
	for r in doc.items:
		if not flt(r.rate) and r.item_code:
			per_stock_unit = flt(r.get("bd_last_purchase_rate")) or flt(
				frappe.db.get_value("Item", r.item_code, "last_purchase_rate")) or flt(
				frappe.db.get_value("Item", r.item_code, "valuation_rate"))
			if per_stock_unit:
				r.rate = per_stock_unit * (flt(r.conversion_factor) or 1)
		r.amount = flt(r.qty) * flt(r.rate)
		total += r.amount
	if doc.meta.has_field("bd_estimated_value"):
		doc.bd_estimated_value = total


# ---- RFQ ---------------------------------------------------------------------------------------------


def _check_required_dates_rfq(doc):
	"""Required Date (header and lines) cannot be before the RFQ date."""
	if not doc.transaction_date:
		return
	start = getdate(doc.transaction_date)
	if doc.get("schedule_date") and getdate(doc.schedule_date) < start:
		frappe.throw(_("Required Date {0} cannot be before the RFQ date {1}.").format(formatdate(doc.schedule_date), formatdate(start)),
			title=_("Required Date"))
	bad = [r.idx for r in doc.items if r.get("schedule_date") and getdate(r.schedule_date) < start]
	if bad:
		frappe.throw(_("Required Date on line(s) {0} cannot be before the RFQ date {1}.").format(", ".join(map(str, bad)), formatdate(start)),
			title=_("Required Date"))


def _shipping_company(doc):
	"""Billing stays with the RFQ company; the goods may go to another group company (client, 28 Nov)."""
	if not doc.meta.has_field("bd_shipping_company"):
		return
	if not doc.bd_shipping_company:
		doc.bd_shipping_company = doc.company
	if doc.get("shipping_address") and not frappe.db.exists("Dynamic Link", {"parenttype": "Address",
			"parent": doc.shipping_address, "link_doctype": "Company", "link_name": doc.bd_shipping_company}):
		frappe.throw(_("Shipping address {0} is not an address of {1}").format(frappe.bold(doc.shipping_address),
			frappe.bold(doc.bd_shipping_company)), title=_("Shipping Company"))


def _check_requisition(doc):
	"""RFQ header requisition: filled from the lines when they all come from one; must be an approved requisition."""
	if not doc.meta.has_field("bd_material_request"):
		return
	mrs = {r.material_request for r in doc.items if r.get("material_request")}
	has_source = doc.meta.has_field("bd_rfq_source")
	if has_source and mrs:  # lines from a requisition: it is a requisition RFQ
		doc.bd_rfq_source = "Purchase Requisition"
	if has_source and not doc.bd_rfq_source:
		doc.bd_rfq_source = "Purchase Requisition" if (mrs or doc.bd_material_request) else "Direct"
	if has_source and doc.bd_rfq_source == "Direct":
		doc.bd_material_request = None
		if not (doc.get("bd_direct_reason") or "").strip():
			frappe.throw(_("Give the reason for a direct RFQ (no purchase requisition)."), title=_("Direct RFQ"))
		return
	if not doc.bd_material_request and len(mrs) == 1:
		doc.bd_material_request = mrs.pop()
	if not doc.bd_material_request:
		if has_source and doc.docstatus == 0 and not mrs:
			frappe.throw(_("Select the purchase requisition, or choose Source: Direct."), title=_("Purchase Requisition"))
		return
	mr = frappe.db.get_value("Material Request", doc.bd_material_request,
		["docstatus", "material_request_type", "company", "status"], as_dict=True)
	if not mr or mr.docstatus != 1 or mr.material_request_type != "Purchase":
		frappe.throw(_("{0} is not an approved purchase requisition.").format(doc.bd_material_request), title=_("Purchase Requisition"))
	if mr.company != doc.company:
		frappe.throw(_("Requisition {0} belongs to {1}, not {2}.").format(doc.bd_material_request, mr.company, doc.company),
			title=_("Purchase Requisition"))
	if has_source and doc.bd_rfq_source == "Purchase Requisition" and doc.docstatus == 0:
		_lines_match_requisition(doc)


def _open_qty(mr_name):
	"""Quantity still open per requisition line (in the line's UOM), as ERPNext maps it to an RFQ."""
	from frappe.utils import flt

	out = {}
	for m in frappe.get_all("Material Request Item", filters={"parent": mr_name},
			fields=["name", "item_code", "uom", "warehouse", "stock_qty", "ordered_qty", "received_qty", "conversion_factor"]):
		m.open = (flt(m.stock_qty) - flt(m.ordered_qty or m.received_qty)) / (flt(m.conversion_factor) or 1)
		out[m.name] = m
	return out


@frappe.whitelist()
def rfq_line_limits(material_request):
	"""For the RFQ form: the most that may be asked per requisition line."""
	frappe.get_doc("Material Request", material_request).check_permission("read")
	return {k: v.open for k, v in _open_qty(material_request).items()}


def _lines_match_requisition(doc):
	"""Requisition RFQ: only the requisition's lines; a quantity may be lowered, never raised above what is still open."""
	from frappe.utils import flt

	bad = [r.idx for r in doc.items if r.get("material_request") != doc.bd_material_request or not r.get("material_request_item")]
	if bad:
		frappe.throw(_("Line(s) {0} are not from requisition {1}. An RFQ from a requisition can only carry its lines; use Source: Direct for other items.")
			.format(", ".join(map(str, bad)), doc.bd_material_request), title=_("Lines locked"))
	keys = [r.material_request_item for r in doc.items]
	if len(keys) != len(set(keys)):
		frappe.throw(_("A requisition line appears twice."), title=_("Lines locked"))
	src = _open_qty(doc.bd_material_request)
	cols = ("item_code", "uom", "warehouse")
	for r in doc.items:
		m = src.get(r.material_request_item)
		if not m:
			frappe.throw(_("Line {0} is not on requisition {1}.").format(r.idx, doc.bd_material_request), title=_("Lines locked"))
		if any((r.get(c) or "") != (m.get(c) or "") for c in cols):
			frappe.throw(_("Line {0} ({1}) differs from the requisition. Only the quantity can be lowered.").format(r.idx, r.item_code),
				title=_("Lines locked"))
		if flt(r.qty) <= 0:
			frappe.throw(_("Line {0} ({1}): the quantity must be more than 0.").format(r.idx, r.item_code), title=_("Quantity"))
		if flt(r.qty) - m.open > 0.0001:
			frappe.throw(_("Line {0} ({1}): {2} is more than the requisition's {3}. The quantity can be lowered, not raised.")
				.format(r.idx, r.item_code, flt(r.qty), flt(m.open)), title=_("Quantity"))
	if doc.is_new():
		return
	saved = {r.material_request_item: r for r in frappe.get_all("Request for Quotation Item", filters={"parent": doc.name},
		fields=["material_request_item", "schedule_date"])}
	if set(saved) != set(keys):
		frappe.throw(_("Lines of an RFQ from a requisition cannot be added or removed."), title=_("Lines locked"))
	for r in doc.items:
		if str(r.get("schedule_date") or "") != str(saved[r.material_request_item].get("schedule_date") or ""):
			frappe.throw(_("Line {0} ({1}): the required date comes from requisition {2} and cannot be changed.").format(
				r.idx, r.item_code, doc.bd_material_request), title=_("Lines locked"))


def has_outgoing_email() -> bool:
	return bool(frappe.db.exists("Email Account", {"enable_outgoing": 1}))


def rfq_before_submit(doc, method=None):
	"""No outgoing mail account yet: submit the RFQ without the supplier e-mails instead of failing (the ticks stay,
	so 'Send Emails to Suppliers' works once e-mail is set up)."""
	wanted = [r.supplier_name or r.supplier for r in doc.suppliers if r.send_email and r.email_id]
	if wanted and not has_outgoing_email():
		doc.send_to_supplier = lambda *a, **k: None
		frappe.msgprint(_("The RFQ is submitted, but no e-mail was sent to {0}: the system has no outgoing e-mail account yet. "
			"Use the WhatsApp buttons now, or set up e-mail (Settings > Email Account) and press Send Emails to Suppliers.")
			.format(", ".join(wanted)), title=_("E-mails not sent"), indicator="orange")


@frappe.whitelist()
def rfq_email_ready() -> dict:
	return {"ready": has_outgoing_email()}


def no_repeat_items(doc):
	"""An item can be on one line only (requisition / RFQ): raise the quantity instead of adding it again."""
	seen = {}
	for r in doc.get("items") or []:
		if not r.get("item_code"):
			continue
		if r.item_code in seen:
			frappe.throw(_("{0} is already on line {1} (line {2} repeats it). An item can be added only once: change the quantity on line {1} instead.")
				.format(frappe.bold(r.item_name or r.item_code), seen[r.item_code], r.idx), title=_("Item repeated"))
		seen[r.item_code] = r.idx


OLD_TEMPLATE_MARKS = (">Required by</th>", ">RFQ Deadline</th>", "<p>{{ company }} invites")  # earlier BD RFQ e-mails


# earlier greeting: the contact's first name ("Dear DEMO,"); now the supplier's name (client, 28 Nov)
OLD_GREETING = '<p>Dear {{ (contact.first_name if contact and contact.first_name else supplier_name) or "Supplier" }},</p>'
GREETING = '<p style="margin:0 0 12px">Dear {{ supplier_name or supplier or "Supplier" }},</p>'


def _current_greeting(doc):
	"""Swap only the greeting line, so other edits made to an RFQ's message are kept."""
	for f in ("mfs_html", "message_for_supplier"):
		if OLD_GREETING in (doc.get(f) or ""):
			doc.set(f, doc.get(f).replace(OLD_GREETING, GREETING))


def _current_template(doc):
	"""Draft RFQ on the BD template still holding an older copy of its text: use the current one (RFQ Deadline column)."""
	if doc.docstatus != 0:
		return
	_current_greeting(doc)
	if doc.get("email_template") != RFQ_TEMPLATE:
		return
	for f in ("mfs_html", "message_for_supplier"):
		if any(m in (doc.get(f) or "") for m in OLD_TEMPLATE_MARKS):
			doc.set(f, RFQ_BODY)


def _no_internal_remarks(doc):
	"""A new RFQ made from a requisition does not carry the requisition's internal remarks to suppliers."""
	if not doc.is_new() or not doc.get("bd_material_request") or doc.get("bd_terms"):
		return
	mr_terms = frappe.db.get_value("Material Request", doc.bd_material_request, "terms") or ""
	if mr_terms and (doc.get("terms") or "").strip() == mr_terms.strip():
		doc.terms = ""


def required_text(doc) -> str:
	"""'Required by' for the supplier e-mail: the header Required Date, or the one date every line shares (else per line)."""
	if doc.get("schedule_date"):
		return formatdate(doc.schedule_date)
	dates = {str(getdate(r.schedule_date)) for r in doc.items if r.get("item_code") and r.get("schedule_date")}
	return formatdate(dates.pop()) if len(dates) == 1 else ""


def rfq_validate(doc, method=None):
	if not features_enabled() or doc.docstatus == 2:
		return
	deadline = doc.get("bd_submission_deadline")
	if not deadline:
		frappe.throw(_("RFQ Deadline is required"), title=_("RFQ Deadline"))
	if getdate(deadline) < getdate(doc.transaction_date):
		frappe.throw(_("RFQ Deadline cannot be before the RFQ date ({0})").format(formatdate(doc.transaction_date)),
			title=_("RFQ Deadline"))
	need = [getdate(d) for d in [doc.get("schedule_date")] + [r.get("schedule_date") for r in doc.items] if d]
	if doc.docstatus == 0 and need and getdate(deadline) > min(need):
		frappe.throw(_("RFQ Deadline {0} cannot be after the Required Date {1}: suppliers must quote before the items are needed.")
			.format(formatdate(deadline), formatdate(min(need))), title=_("RFQ Deadline"))
	no_repeat_items(doc)
	_check_required_dates_rfq(doc)
	_check_requisition(doc)
	_shipping_company(doc)
	_no_internal_remarks(doc)
	_current_template(doc)
	copy_specs(doc)
	_deadline_in_message(doc)
	set_quote_status(doc)
	if doc.meta.has_field("bd_deadline_text"):
		doc.bd_deadline_text = formatdate(deadline)
	if doc.meta.has_field("bd_required_text"):
		doc.bd_required_text = required_text(doc)


def copy_specs(doc):
	"""Lines from an approved requisition carry its specifications (overwritten every save: not editable here)."""
	meta = frappe.get_meta("Request for Quotation Item")
	if not meta.has_field("bd_technical_specifications"):
		return
	mr_items = [r.material_request_item for r in doc.items if r.get("material_request_item")]
	if not mr_items:
		return
	keys = {r.name: r for r in frappe.db.sql("""select i.name, i.parent, i.bd_spec_key, m.docstatus
		from `tabMaterial Request Item` i join `tabMaterial Request` m on m.name = i.parent
		where i.name in %s""", [mr_items], as_dict=True)}
	parents = list({k.parent for k in keys.values()})
	specs = {(s.parent, s.spec_key): s for s in frappe.get_all("BD Requisition Specification",
		{"parent": ["in", parents], "parenttype": "Material Request"}, ["parent", "spec_key", *SPEC_FIELDS])}
	for r in doc.items:
		k = keys.get(r.get("material_request_item"))
		if not k or k.docstatus != 1:
			continue
		s = specs.get((k.parent, k.bd_spec_key))
		for f in SPEC_FIELDS:
			r.set("bd_" + f, s.get(f) if s else None)


def _deadline_in_message(doc):
	line = _("RFQ deadline: {0}. Please submit your quotation on or before this date.").format(
		formatdate(doc.bd_submission_deadline))
	msg = doc.get("message_for_supplier") or ""
	if DEADLINE_LINE.search(msg):
		doc.message_for_supplier = DEADLINE_LINE.sub(line, msg, count=1)
	else:
		doc.message_for_supplier = (msg + f"<p>{line}</p>") if msg else f"<p>{line}</p>"


def set_quote_status(doc):
	if not doc.meta.has_field("bd_quotes_received"):
		return
	total = len(doc.suppliers or [])
	got = sum(1 for s in doc.suppliers or [] if s.get("quote_status") == "Received")
	doc.bd_quotes_received = _("{0} of {1} received").format(got, total) if total else ""


def refresh_rfq_status(rfqs):
	for name in {r for r in rfqs if r}:
		if not frappe.db.exists("Request for Quotation", name):
			continue
		rfq = frappe.get_doc("Request for Quotation", name)
		before = rfq.get("bd_quotes_received")
		set_quote_status(rfq)
		if rfq.get("bd_quotes_received") != before:
			rfq.db_set("bd_quotes_received", rfq.bd_quotes_received, update_modified=False)


# ---- Supplier Quotation ------------------------------------------------------------------------------


def _rfqs_of(doc):
	return {i.request_for_quotation for i in doc.items if i.get("request_for_quotation")}


def sq_validate(doc, method=None):
	if not features_enabled() or doc.docstatus == 2:
		return
	for rfq in _rfqs_of(doc):
		other = frappe.db.sql("""select distinct q.name from `tabSupplier Quotation` q
			join `tabSupplier Quotation Item` i on i.parent = q.name
			where q.supplier = %s and q.docstatus < 2 and q.name != %s and i.request_for_quotation = %s limit 1""",
			(doc.supplier, doc.name or "", rfq))
		if other:
			frappe.throw(_("{0} already has quotation {1} for {2}. Cancel and amend it to revise the offer.").format(
				doc.supplier_name or doc.supplier, other[0][0], rfq), title=_("Duplicate quotation"))


def sq_after_change(doc, method=None):
	"""on_submit / on_cancel: ERPNext updates the RFQ supplier's quote status; refresh 'n of m received'."""
	if features_enabled():
		refresh_rfq_status(_rfqs_of(doc))


@frappe.whitelist()
def make_quotation(source_name: str, target_doc=None):
	"""Replaces Supplier Quotation > Create > Quotation (a customer quotation): not part of the buying process."""
	if features_enabled():
		frappe.throw(_("A customer Quotation is not made from a Supplier Quotation. Use Compare Supplier Quotations on the RFQ."))
	from erpnext.buying.doctype.supplier_quotation.supplier_quotation import make_quotation as _make

	return _make(source_name, target_doc)


@frappe.whitelist(methods=["POST"])
def open_comparison(rfq: str) -> str:
	"""Compare Supplier Quotations: the RFQ's draft comparison, or a new one filled with its submitted quotations."""
	doc = frappe.get_doc("Request for Quotation", rfq)
	doc.check_permission("read")
	if doc.docstatus != 1:
		frappe.throw(_("Submit the RFQ first"))
	draft = frappe.db.get_value("BD Quotation Comparison", {"request_for_quotation": rfq, "docstatus": 0})
	if draft:
		return draft
	if not frappe.has_permission("BD Quotation Comparison", "create"):
		frappe.throw(_("Not permitted to create a Quotation Comparison"), frappe.PermissionError)
	comp = frappe.new_doc("BD Quotation Comparison")
	comp.update({"request_for_quotation": rfq, "company": doc.company, "bd_location": doc.get("bd_location"),
		"transaction_date": nowdate(), "prepared_by": frappe.session.user})
	comp.get_quotations()
	comp.insert()
	return comp.name


def approved_comparison(comp) -> bool:
	"""Commercially approved: submitted through the approval workflow, or submitted where no workflow is set."""
	if comp.docstatus != 1:
		return False
	if comp.get("workflow_state"):
		return comp.workflow_state == "Approved"
	return not frappe.db.exists("Workflow", {"document_type": "BD Quotation Comparison", "is_active": 1})


# ---- Purchase Order --------------------------------------------------------------------------------------


def po_validate(doc, method=None):
	"""Without the full controls (which guard every PO): an order against a supplier quotation needs the
	approved comparison, its supplier and no more than its rate."""
	if features_enabled():
		from bigdaddy_hospitality.procurement.suppliers import check_order_supplier

		check_order_supplier(doc)
	if not features_enabled() or enabled():
		return
	from bigdaddy_hospitality.procurement.sourcing import approved_line

	for row in doc.items:
		if row.get("supplier_quotation") and not row.get("bd_quotation_comparison_item"):
			frappe.throw(_("Row {0}: an order against Supplier Quotation {1} is raised from its approved Quotation Comparison "
				"(Compare Supplier Quotations on the RFQ)").format(row.idx, row.supplier_quotation),
				title=_("Commercial approval required"))
		if not row.get("bd_quotation_comparison_item"):
			continue
		line = approved_line(row)
		if not line or not line.ok:
			frappe.throw(_("Row {0}: the Quotation Comparison is not approved").format(row.idx),
				title=_("Commercial approval required"))
		if line.supplier != doc.supplier:
			frappe.throw(_("Row {0}: approved supplier is {1}").format(row.idx, line.supplier))
		if flt(row.rate) > flt(line.rate) + 0.005:
			frappe.throw(_("Row {0}: rate {1} is above the approved rate {2}").format(row.idx,
				frappe.format(row.rate, "Currency"), frappe.format(line.rate, "Currency")), title=_("Rate not approved"))


# ---- setup (re-runnable) ------------------------------------------------------------------------------
#   bench --site <site> execute bigdaddy_hospitality.procurement.enhancements.apply_enhancements


def _from_setup(dt, name, **over):
	from bigdaddy_hospitality.procurement.setup import FIELDS

	f = dict(next(x for x in FIELDS[dt] if x["fieldname"] == name))
	f.update(over)
	return f


def _last_field(dt) -> str:
	return frappe.get_meta(dt).fields[-1].fieldname


def _field_before(dt, fieldname) -> str:
	names = [f.fieldname for f in frappe.get_meta(dt).fields]
	return names[names.index(fieldname) - 1]


def _fields() -> dict:
	from bigdaddy_hospitality.procurement.setup import FIELDS as SETUP_FIELDS

	urgent = "eval:doc.bd_priority=='Urgent'"
	ro_linked = "eval:doc.material_request_item"
	F = dict
	return {
		"Material Request": [
			_from_setup("Material Request", "bd_priority"),
			_from_setup("Material Request", "bd_urgency_justification"),
			F(fieldname="bd_urgency_evidence", label="Evidence (image)", fieldtype="Attach Image", insert_after="bd_urgency_justification",
				depends_on=urgent, description="Photo of the breakdown, shortage or instruction. An image or evidence notes is required."),
			F(fieldname="bd_urgency_notes", label="Evidence Notes", fieldtype="Small Text", insert_after="bd_urgency_evidence",
				depends_on=urgent),
			_from_setup("Material Request", "bd_estimated_value", insert_after="bd_urgency_notes"),
			F(fieldname="bd_purchase_history_html", label="Purchase History", fieldtype="HTML", insert_after="items"),
			F(fieldname="bd_status_html", label="Status", fieldtype="HTML", insert_after="connections_tab"),
			F(fieldname="bd_specifications_tab", label="Specifications", fieldtype="Tab Break",
				insert_after=None),  # placed just before the Terms tab (set in _create)
			F(fieldname="bd_specifications", label="Item Specifications", fieldtype="Table", options="BD Requisition Specification",
				insert_after="bd_specifications_tab",
				description="One row per item line. Brand, model and size are optional. Copied to the RFQ once the requisition is approved."),
		],
		"ToDo": [
			F(fieldname="bd_items", label="Items", fieldtype="Small Text", insert_after="description", read_only=1,
				description="Set when the task covers selected item lines of the document"),
			F(fieldname="bd_item_rows", label="Item Lines", fieldtype="Small Text", insert_after="bd_items", read_only=1,
				hidden=1),
		],
		"Material Request Item": [
			F(fieldname="bd_spec_key", label="Specification Key", fieldtype="Data", insert_after="item_code", hidden=1,
				read_only=1),
			F(fieldname="bd_history_section", label="Purchase History", fieldtype="Section Break", insert_after=None),
			F(fieldname="bd_last_purchase_rate", label="Last Purchase Price (per stock UOM)", fieldtype="Currency",
				insert_after="bd_history_section", read_only=1, no_copy=1),
			F(fieldname="bd_last_purchase_date", label="Last Purchase Date", fieldtype="Date",
				insert_after="bd_last_purchase_rate", read_only=1, no_copy=1),
			F(fieldname="bd_history_cb", fieldtype="Column Break", insert_after="bd_last_purchase_date"),
			F(fieldname="bd_last_purchase_location", label="Last Purchase Location", fieldtype="Data",
				insert_after="bd_history_cb", read_only=1, no_copy=1),
			F(fieldname="bd_purchase_history_note", label="Last Purchase", fieldtype="Data",
				insert_after="bd_last_purchase_location", read_only=1, no_copy=1),
		],
		"Request for Quotation": [
			F(fieldname="bd_rfq_source", label="Source", fieldtype="Select", options="Purchase Requisition\nDirect",
				default="Purchase Requisition", insert_after="naming_series", reqd=1, in_standard_filter=1, in_list_view=1),
			F(fieldname="bd_material_request", label="Purchase Requisition", fieldtype="Link", options="Material Request",
				insert_after="bd_rfq_source", no_copy=1),
			F(fieldname="bd_direct_reason", label="Reason for Direct RFQ", fieldtype="Small Text", insert_after="bd_material_request",
				depends_on="eval:doc.bd_rfq_source=='Direct'", mandatory_depends_on="eval:doc.bd_rfq_source=='Direct'",
				description="Why there is no purchase requisition (e.g. annual rate enquiry, market price check)."),
			F(fieldname="bd_rfq_req_col", fieldtype="Column Break", insert_after="bd_material_request"),
			F(fieldname="bd_requisition_info", label="Requisition", fieldtype="HTML", insert_after="bd_rfq_req_col"),
			F(fieldname="bd_rfq_head_section", fieldtype="Section Break", insert_after="bd_requisition_info"),
			_from_setup("Request for Quotation", "bd_submission_deadline"),
			F(fieldname="bd_terms", label="Terms", fieldtype="Table MultiSelect", options=TERMS_CHILD, insert_after="named_place",
				description="Pick one or more terms templates; their text is put together below (in the order picked)."),
			F(fieldname="bd_quotes_received", label="Quotations", fieldtype="Data", insert_after="bd_submission_deadline",
				read_only=1, allow_on_submit=1, in_list_view=1, no_copy=1),
			F(fieldname="bd_required_text", label="Required By (text)", fieldtype="Data", insert_after="bd_quotes_received",
				hidden=1, read_only=1, no_copy=1, description="For the supplier e-mail template"),
			F(fieldname="bd_deadline_text", label="RFQ Deadline (text)", fieldtype="Data", insert_after="bd_quotes_received",
				hidden=1, read_only=1, no_copy=1, description="For the supplier e-mail template"),
			# Address & Contact tab: the GST details of the company's billing / shipping address (client, 28 Nov)
			F(fieldname="bd_billing_gstin", label="Company GSTIN", fieldtype="Data", insert_after="billing_address_display",
				read_only=1, fetch_from="billing_address.bd_gstin"),
			F(fieldname="bd_billing_gst_state", label="GST State", fieldtype="Data", insert_after="bd_billing_gstin",
				read_only=1, fetch_from="billing_address.state"),
			F(fieldname="bd_company_pan", label="Company PAN", fieldtype="Data", insert_after="bd_billing_gst_state",
				read_only=1, fetch_from="company.tax_id"),
			F(fieldname="bd_shipping_company", label="Shipping Company", fieldtype="Link", options="Company",
				insert_after="column_break_czul"),
			# Bill To / Ship To layout: a company line on each side, then the address and one card with its GST details
			F(fieldname="bd_bill_to_col", label="Bill To", fieldtype="Column Break", insert_after="address_and_contact_tab"),
			F(fieldname="bd_billing_company", label="Billing Company", fieldtype="Data", insert_after="bd_bill_to_col",
				read_only=1, fetch_from="company.company_name", description="The RFQ's company (Details tab)"),
			F(fieldname="bd_bill_to_card", label="Bill To", fieldtype="HTML", insert_after="billing_address"),
			F(fieldname="bd_ship_to_card", label="Ship To", fieldtype="HTML", insert_after="shipping_address"),
			F(fieldname="bd_shipping_gstin", label="Shipping GSTIN", fieldtype="Data", insert_after="shipping_address_display",
				read_only=1, fetch_from="shipping_address.bd_gstin"),
			F(fieldname="bd_shipping_gst_state", label="Shipping GST State", fieldtype="Data",
				insert_after="bd_shipping_gstin", read_only=1, fetch_from="shipping_address.state"),
		],
		"Request for Quotation Item": [
			F(fieldname="bd_spec_section", label="Specifications", fieldtype="Section Break", insert_after=None),
			F(fieldname="bd_technical_specifications", label="Technical Specifications", fieldtype="Small Text",
				insert_after="bd_spec_section", read_only_depends_on=ro_linked),
			F(fieldname="bd_brand", label="Brand", fieldtype="Data", insert_after="bd_technical_specifications",
				read_only_depends_on=ro_linked),
			F(fieldname="bd_model", label="Model", fieldtype="Data", insert_after="bd_brand", read_only_depends_on=ro_linked),
			F(fieldname="bd_size_dimensions", label="Size / Dimensions", fieldtype="Data", insert_after="bd_model",
				read_only_depends_on=ro_linked),
			F(fieldname="bd_spec_cb", fieldtype="Column Break", insert_after="bd_size_dimensions"),
			F(fieldname="bd_material_quality", label="Material & Quality Requirements", fieldtype="Small Text",
				insert_after="bd_spec_cb", read_only_depends_on=ro_linked),
			F(fieldname="bd_additional_instructions", label="Additional Instructions", fieldtype="Small Text",
				insert_after="bd_material_quality", read_only_depends_on=ro_linked),
			F(fieldname="bd_reference_image", label="Reference Image", fieldtype="Attach Image",
				insert_after="bd_additional_instructions", read_only_depends_on=ro_linked),
			F(fieldname="bd_supporting_document", label="Supporting Document", fieldtype="Attach",
				insert_after="bd_reference_image", read_only_depends_on=ro_linked),
		],
		"Supplier Quotation": [
			_from_setup("Supplier Quotation", "bd_payment_terms"),
			_from_setup("Supplier Quotation", "bd_credit_days"),
		],
		"Supplier Quotation Item": [dict(f) for f in SETUP_FIELDS["Supplier Quotation Item"]],
		"Supplier": [_from_setup("Supplier", "bd_rating", insert_after="supplier_name"),
			F(fieldname="bd_whatsapp_primary", label="WhatsApp (Primary)", fieldtype="Data", options="Phone",
				insert_after="mobile_no", description="Used first by the WhatsApp buttons on RFQs and tenders"),
			F(fieldname="bd_whatsapp_secondary", label="WhatsApp (Secondary)", fieldtype="Data", options="Phone",
				insert_after="bd_whatsapp_primary"),
			F(fieldname="bd_approval_status", label="Approval", fieldtype="Select", options="Approved\nPending Approval\nRejected",
				insert_after="bd_supplier_status", read_only=1, in_list_view=1, in_standard_filter=1, no_copy=1,
				description="Approved when added on the full form; suppliers added from an RFQ wait for the Purchase Head."),
			F(fieldname="bd_added_from", label="Added From", fieldtype="Data", insert_after="bd_approval_status", read_only=1, no_copy=1),
			F(fieldname="bd_approved_by", label="Approved / Rejected By", fieldtype="Link", options="User", insert_after="bd_added_from",
				read_only=1, no_copy=1),
			F(fieldname="bd_approved_on", label="Decided On", fieldtype="Datetime", insert_after="bd_approved_by", read_only=1, no_copy=1),
			F(fieldname="bd_approval_remarks", label="Approval Remarks", fieldtype="Small Text", insert_after="bd_approved_on",
				read_only=1, no_copy=1),
		],
		"Purchase Order": [_from_setup("Purchase Order", "bd_quotation_comparison", insert_after="supplier"),
			_from_setup("Purchase Order", "bd_tender", insert_after="bd_quotation_comparison")],
		"Purchase Order Item": [_from_setup("Purchase Order Item", "bd_quotation_comparison"),
			_from_setup("Purchase Order Item", "bd_quotation_comparison_item"),
			_from_setup("Purchase Order Item", "bd_tender"),
			F(fieldname="bd_rate_contract", label="Rate Contract", fieldtype="Link", options="BD Rate Contract",
				insert_after="bd_tender", read_only=1, no_copy=1,
				description="Set automatically when the supplier has an active rate contract for the item")],
	}


def _create(fields: dict) -> list[str]:
	"""Create the fields a site is missing. Fields that already exist (e.g. from the full procurement setup) are
	left as they are, so the two setups never fight over positions."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	made = []
	for dt, defs in fields.items():
		todo = {}
		for f in defs:
			if frappe.db.exists("Custom Field", {"dt": dt, "fieldname": f["fieldname"]}):
				continue
			f = dict(f)
			if f.get("insert_after") is None:
				f["insert_after"] = _field_before(dt, "terms_tab") if f["fieldtype"] == "Tab Break" else _last_field(dt)
			create_custom_fields({dt: [f]}, update=True)  # one by one: later fields insert after earlier ones
			frappe.clear_cache(doctype=dt)
			made.append(f"{dt}.{f['fieldname']}")
	return made


def _ps(dt, field, prop, value, ptype="Check"):
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	if field and not frappe.get_meta(dt).has_field(field):
		return
	make_property_setter(dt, field, prop, value, ptype, for_doctype=not field, validate_fields_for_doctype=False)


def _properties():
	frappe.db.delete("Property Setter", {"doc_type": "Material Request", "field_name": "buying_price_list",
		"property": "permlevel"})  # earlier setting: a level-1 price list made ERPNext re-fill it for requisitioners
	for dt, fields in VALUE_FIELDS.items():
		for f in fields:
			_ps(dt, f, "permlevel", 1, "Int")
	_ps("Material Request", "bd_urgency_justification", "label", "Reason for Urgency", "Data")
	_ps("Material Request", "schedule_date", "description",
		"Regular requisitions: at least 7 working days after the requisition date (Sundays are not counted). "
		"Urgent requisitions may be earlier, with a reason and evidence.", "Small Text")
	# requisition form: no "Items" section heading (the table keeps its label) and no barcode scanner
	_ps("Material Request", "scan_barcode", "hidden", 1)
	# no Price List on requisitions (client, 28 Nov): ERPNext still fills the default buying list in the background
	_ps("Material Request", "buying_price_list", "hidden", 1)
	# no Download / Upload on the item table for now (client, 27 Nov): turn allow_bulk_edit back on to use them
	_ps("Material Request", "items", "allow_bulk_edit", 0)
	# user fields (Requested By, Prepared By ...) show the person's name, not the login e-mail
	_ps("User", None, "show_title_field_in_link", 1)
	_ps("Material Request Item", "warehouse", "label", "Location", "Data")  # the store the line is delivered to
	_ps("Material Request", "terms", "label", "Remarks", "Data")
	_ps("Material Request", "terms_tab", "label", "Additional Remarks", "Data")
	_ps("Material Request", "connections_tab", "label", "Status", "Data")
	_ps("Request for Quotation", "bd_material_request", "depends_on", "eval:doc.bd_rfq_source!='Direct'", "Code")
	_ps("Supplier", None, "show_title_field_in_link", 1)  # supplier links show the name, not SUP-2026-00012
	_ps("Supplier", None, "title_field", "supplier_name", "Data")
	_ps("Request for Quotation", "email_template", "hidden", 1)  # kept as default in the background; the preview shows the mail
	for f in ("incoterm", "named_place", "tc_name",  # replaced by the multi-select Terms (bd_terms)
			"select_print_heading", "letter_head",  # printing settings: the letter head default still applies
			"opportunity", "title"):  # More Information (the title is still set automatically)
		_ps("Request for Quotation", f, "hidden", 1)
	_ps("Request for Quotation", "bd_material_request", "mandatory_depends_on", "eval:doc.bd_rfq_source!='Direct'", "Code")  # task / progress dashboard (links shown inside)
	_ps("Material Request", "terms_tab", "hidden", 0)
	_ps("Material Request", "terms_section_break", "label", "", "Data")
	_ps("Material Request", "tc_name", "hidden", 1)  # no terms template on requisitions
	_ps("Material Request", "more_info_tab", "hidden", 1)
	# Purpose: requisitions (Purchase / Work Order) and indents (Transfer / Issue) only; the form shows each family's pair
	_ps("Material Request", "material_request_type", "options", "Purchase\nManufacture\nMaterial Transfer\nMaterial Issue", "Text")
	if frappe.get_meta("Material Request").has_field("bd_requisition_type"):
		_ps("Material Request", "bd_requisition_type", "options",
			"Purchase Requisition\nWork Order Requisition\nMaterial Indent\nOther", "Text")
	_ps("Material Request", "set_warehouse", "label", "Delivery Location (Store)", "Data")
	for sec in ("warehouse_section", "items_section"):  # the "Items" heading sits on either, by ERPNext version
		_ps("Material Request", sec, "label", "", "Data")
	_ps("Request for Quotation", "bd_submission_deadline", "label", "RFQ Deadline", "Data")
	for prop in ("reqd", "in_list_view", "in_standard_filter", "bold"):
		_ps("Request for Quotation", "bd_submission_deadline", prop, 1)
	_ps("Request for Quotation", "naming_series", "hidden", 1)
	_ps("Request for Quotation", "naming_series", "reqd", 0)
	_ps("Request for Quotation", None, "allow_rename", 0)
	for dt in ("Request for Quotation Item", "Supplier Quotation Item"):
		_ps(dt, "warehouse", "label", "Delivery Location", "Data")
	_ps("Request for Quotation Supplier", "quote_status", "in_list_view", 1)
	_ps("Request for Quotation Supplier", "quote_status", "label", "Quotation", "Data")
	_ps("Request for Quotation Supplier", "quote_status", "columns", 1, "Int")


def _header_layout():
	"""Requisition header in two even columns: priority and what on the left, when / who / value on the right."""
	import json

	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	frappe.clear_cache(doctype="Material Request")
	order = [f.fieldname for f in frappe.get_meta("Material Request").fields]
	before = list(order)

	def move(fields, after):
		fields = [f for f in fields if f in order and f != after]
		if after not in order:
			return
		for f in fields:
			order.remove(f)
		at = order.index(after) + 1
		order[at:at] = fields

	move(["company"], "bd_requisition_type")
	# Priority first (client, 27 Nov); the urgency reason / evidence right under it
	move(["bd_priority", "bd_urgency_justification", "bd_urgency_evidence", "bd_urgency_notes"], "type_section")
	move(["bd_requested_by", "bd_estimated_value"], "schedule_date")
	# the Terms tab becomes "Additional Remarks" (remarks only); the approval trail stays on the Details tab
	move(["terms"], "terms_section_break" if "terms_section_break" in order else "terms_tab")
	move(["bd_approval_section", "bd_approval_log"], "bd_purchase_history_html" if "bd_purchase_history_html" in order else "items")
	# the store below the header: left column, where the (hidden) barcode scanner was
	if "warehouse_section" in order and "set_warehouse" in order and order.index("set_warehouse") > order.index("warehouse_section"):
		move(["set_warehouse"], "warehouse_section")
	if order != before:
		make_property_setter("Material Request", None, "field_order", json.dumps(order), "Data", for_doctype=True,
			validate_fields_for_doctype=False)
	frappe.clear_cache(doctype="Material Request")


# requisition lines grid (sites without the full controls, which set their own grid): 10 column units
PR_GRID = [("item_code", 2), ("item_name", 2), ("qty", 1), ("uom", 1), ("schedule_date", 1),
	("bd_source_available_qty", 1), ("warehouse", 2)]


def _grid_layout():
	import json

	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	if enabled():
		return
	dt = "Material Request Item"
	frappe.clear_cache(doctype=dt)
	meta = frappe.get_meta(dt)
	wanted = dict(PR_GRID)
	for df in meta.fields:
		if df.in_list_view and df.fieldname not in wanted:
			_ps(dt, df.fieldname, "in_list_view", 0)
	for f, cols in PR_GRID:
		_ps(dt, f, "in_list_view", 1)
		_ps(dt, f, "columns", cols, "Int")
	_ps(dt, "bd_source_available_qty", "label", "Available", "Data")
	order = [f.fieldname for f in meta.fields]
	grid = [f for f, _c in PR_GRID if f in order]
	first = min(order.index(f) for f in grid)
	rest = [f for f in order if f not in grid]
	new = rest[:first] + grid + rest[first:]
	if new != order:
		make_property_setter(dt, None, "field_order", json.dumps(new), "Data", for_doctype=True,
			validate_fields_for_doctype=False)
	frappe.clear_cache(doctype=dt)


def _rfq_address_layout():
	"""Address & Contact tab as Bill To | Ship To (client, 28 Nov): the address cards (bd_procurement.js) show the
	address and its GST details, so the raw display and GST fields are kept (print, e-mail) but hidden."""
	if not frappe.get_meta("Request for Quotation").has_field("bd_bill_to_card"):
		return
	_ps("Request for Quotation", "column_break_czul", "label", "Ship To", "Data")
	_ps("Request for Quotation", "billing_address", "label", "Billing Address", "Data")
	_ps("Request for Quotation", "shipping_address", "label", "Shipping Address", "Data")
	_ps("Request for Quotation", "bd_shipping_company", "description", "Who receives the goods", "Text")
	for f in ("billing_address_display", "shipping_address_display", "bd_billing_gstin", "bd_billing_gst_state",
			"bd_company_pan", "bd_shipping_gstin", "bd_shipping_gst_state"):
		_ps("Request for Quotation", f, "hidden", 1)
	# the tab in this order (the saved field order lists standard fields only, so new ones land at the end)
	import json

	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	frappe.clear_cache(doctype="Request for Quotation")
	order = [f.fieldname for f in frappe.get_meta("Request for Quotation").fields]
	tab = ["bd_bill_to_col", "bd_billing_company", "billing_address", "bd_bill_to_card", "billing_address_display",
		"bd_billing_gstin", "bd_billing_gst_state", "bd_company_pan", "column_break_czul", "bd_shipping_company",
		"shipping_address", "bd_ship_to_card", "shipping_address_display", "bd_shipping_gstin", "bd_shipping_gst_state"]
	tab = [f for f in tab if f in order]
	if "address_and_contact_tab" in order:
		new = [f for f in order if f not in tab]
		at = new.index("address_and_contact_tab") + 1
		new[at:at] = tab
		if new != order:
			make_property_setter("Request for Quotation", None, "field_order", json.dumps(new), "Data", for_doctype=True,
				validate_fields_for_doctype=False)
	frappe.clear_cache(doctype="Request for Quotation")


def _rfq_layout():
	"""RFQ header: Company / deadline / quotations on the left, dates and status on the right."""
	import json

	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	frappe.clear_cache(doctype="Request for Quotation")
	order = [f.fieldname for f in frappe.get_meta("Request for Quotation").fields]
	before = list(order)
	# requisition row on top (picker | summary), then the header section starting with Company
	top = [f for f in ("bd_rfq_source", "bd_material_request", "bd_direct_reason", "bd_rfq_req_col", "bd_requisition_info",
		"bd_rfq_head_section") if f in order]
	if top and "company" in order:
		for f in top:
			order.remove(f)
		at = order.index("company")
		order[at:at] = top
	anchor = "bd_gstin" if "bd_gstin" in order else "company"
	block = [f for f in ("bd_submission_deadline", "bd_quotes_received") if f in order]
	if anchor in order and block:
		for f in block:
			order.remove(f)
		at = order.index(anchor) + 1
		order[at:at] = block
	if order != before:
		make_property_setter("Request for Quotation", None, "field_order", json.dumps(order), "Data", for_doctype=True,
			validate_fields_for_doctype=False)
	frappe.clear_cache(doctype="Request for Quotation")


RFQ_SUBMIT_ROLES = ("Purchase User",)  # every purchase executive; ERPNext lets only Purchase Manager submit an RFQ


def _rfq_submit_permission() -> list[str]:
	"""Anyone in purchase may submit an RFQ (client, 28 Nov). Cancelling stays with the Purchase Manager."""
	from frappe.permissions import setup_custom_perms, update_permission_property

	setup_custom_perms("Request for Quotation")
	done = []
	for role in RFQ_SUBMIT_ROLES:
		name = frappe.db.get_value("Custom DocPerm", {"parent": "Request for Quotation", "role": role, "permlevel": 0}, "name")
		if name and not frappe.db.get_value("Custom DocPerm", name, "submit"):
			update_permission_property("Request for Quotation", role, 0, "submit", 1)
		if name:
			done.append(role)
	frappe.clear_cache(doctype="Request for Quotation")
	return done


def _value_permissions() -> list[str]:
	"""Permission level 1 on Material Request: read for VALUE_READ_ROLES, write for VALUE_WRITE_ROLES."""
	from frappe.permissions import add_permission, setup_custom_perms

	setup_custom_perms("Material Request")
	done = []
	for role in VALUE_READ_ROLES:
		if not frappe.db.exists("Role", role):
			continue
		name = frappe.db.get_value("Custom DocPerm", {"parent": "Material Request", "role": role, "permlevel": 1}, "name")
		if not name:
			add_permission("Material Request", role, 1)
			name = frappe.db.get_value("Custom DocPerm", {"parent": "Material Request", "role": role, "permlevel": 1}, "name")
		frappe.db.set_value("Custom DocPerm", name, {"read": 1, "write": 1 if role in VALUE_WRITE_ROLES else 0})
		done.append(role)
	frappe.clear_cache(doctype="Material Request")
	return done


TERMS_CHILD = "BD Selected Terms"
STARTER_TERMS = {
	"Payment Terms": "<p><b>Payment:</b> 30 days from the date of receipt of goods and a correct GST invoice, by bank transfer. "
		"No advance payment unless agreed in writing in the purchase order.</p>",
	"Delivery and Inspection": "<p><b>Delivery:</b> to the delivery location shown on each line, on or before the required date, "
		"freight and unloading included. Goods are accepted only after inspection at our store; short, damaged or "
		"non-conforming goods are returned at the supplier's cost.</p>",
	"Warranty": "<p><b>Warranty:</b> equipment and durable items carry the manufacturer's warranty (state the period); "
		"defects within the warranty are repaired or replaced free of charge, including parts and labour, within 7 days of notice.</p>",
	"GST and Invoicing": "<p><b>GST and invoicing:</b> quote prices excluding GST and show the GST rate and HSN/SAC code per item. "
		"Invoices must carry our purchase order number, GSTIN and delivery address; e-invoice/e-way bill rules apply where required.</p>",
	"Quotation Validity": "<p><b>Validity:</b> prices must stay valid for at least 30 days from the RFQ deadline. "
		"Any deviation from the specifications must be stated separately in the quotation.</p>",
}


def setup_terms():
	"""Child table for the RFQ multi-select Terms, and starter purchase terms templates (only when none exist)."""
	if not frappe.db.exists("DocType", TERMS_CHILD):
		frappe.get_doc({"doctype": "DocType", "name": TERMS_CHILD, "module": "Big Daddy Hospitality", "custom": 1, "istable": 1,
			"editable_grid": 1, "fields": [{"fieldname": "terms", "fieldtype": "Link", "options": "Terms and Conditions",
				"label": "Terms", "in_list_view": 1, "reqd": 1}]}).insert(ignore_permissions=True)
	made = []
	if not frappe.get_all("Terms and Conditions", filters={"buying": 1}, limit=1):
		for title, text in STARTER_TERMS.items():
			if not frappe.db.exists("Terms and Conditions", title):
				frappe.get_doc({"doctype": "Terms and Conditions", "title": title, "buying": 1, "selling": 0, "terms": text}).insert(
					ignore_permissions=True)
				made.append(title)
	return made


def apply_enhancements(on: int = 1) -> dict:
	from bigdaddy_hospitality.procurement import reset_cache
	from bigdaddy_hospitality.procurement.print_formats import setup_print_formats

	for d in ("bd_procurement_settings", "bd_requisition_specification", "bd_quotation_comparison",
			"bd_quotation_comparison_item", "bd_tender_corrigendum", "bd_tender_item", "bd_tender_supplier", "bd_tender_bid",
			"bd_tender", "bd_rate_contract_item", "bd_rate_contract"):
		frappe.reload_doc("big_daddy_hospitality", "doctype", d)
	out = {"terms": setup_terms()}
	out["fields"] = _create(_fields())
	_properties()
	_header_layout()
	_rfq_layout()
	_rfq_address_layout()
	_grid_layout()
	out["value_roles"] = _value_permissions()
	out["rfq_submit"] = _rfq_submit_permission()
	out["email_templates"] = setup_supplier_templates()
	out["print_formats"] = setup_print_formats(only=("BD Request for Quotation", "BD Supplier Quotation",
		"BD Quotation Comparison", "BD Tender", "BD Rate Contract"))
	from bigdaddy_hospitality.setup.inventory_links import arrange_procurement_sidebar

	out["sidebar"] = arrange_procurement_sidebar()
	if on is not None:
		frappe.db.set_single_value(SETTINGS, "sourcing_enhancements", 1 if int(on) else 0)
		if not frappe.db.get_single_value(SETTINGS, "min_required_days"):
			frappe.db.set_single_value(SETTINGS, "min_required_days", 7)
	reset_cache()
	frappe.clear_cache()
	frappe.db.commit()
	out["enabled"] = features_enabled()
	return out


def after_migrate():
	"""Sites with the enhancements on: re-apply their structure from code (the switch itself is never touched)."""
	if features_enabled():
		apply_enhancements(on=None)


# ---- quick item from the requisition line (client request 27 Nov 2026) -----------------------------------
QUICK_ITEM_ROLES = ("Purchase User", "Purchase Manager", "BD Purchase Executive", "BD Purchase Head", "Stock Manager",
	"Item Manager", "System Manager")


def can_quick_create_item(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & set(QUICK_ITEM_ROLES))


def _item_code_for(name: str) -> str:
	base = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")[:28] or "ITEM"
	code, n = base, 1
	while frappe.db.exists("Item", code):
		n += 1
		code = f"{base}-{n}"
	return code


@frappe.whitelist(methods=["POST"])
def quick_create_item(item_name: str, item_group: str, stock_uom: str = "Nos", is_stock_item: int = 1,
		description: str | None = None) -> dict:
	"""A purchase / stores user creates a missing item while raising a requisition. The item master team reviews
	it afterwards (comment on the item). Same-name items are refused, so the master stays clean."""
	if not can_quick_create_item():
		frappe.throw(_("Ask the purchase team to add this item"), frappe.PermissionError)
	item_name = re.sub(r"\s+", " ", (item_name or "").strip())
	if len(item_name) < 3:
		frappe.throw(_("Enter the item name"))
	same = frappe.db.sql("select name from tabItem where lower(item_name) = lower(%s) limit 1", item_name)
	if same:
		frappe.throw(_("{0} already exists as item {1}: choose it from the list").format(item_name, same[0][0]),
			frappe.DuplicateEntryError)
	if not frappe.db.get_value("Item Group", item_group, "is_group") == 0:
		frappe.throw(_("Choose an item group (not a heading group)"))
	if not frappe.db.exists("UOM", stock_uom):
		frappe.throw(_("Unknown UOM {0}").format(stock_uom))
	item = frappe.get_doc({"doctype": "Item", "item_code": _item_code_for(item_name), "item_name": item_name,
		"item_group": item_group, "stock_uom": stock_uom, "is_stock_item": cint(is_stock_item), "is_purchase_item": 1,
		"description": description or item_name})
	item.insert(ignore_permissions=True)
	item.add_comment("Info", _("Created from a Purchase Requisition by {0}: please review (group, tax, accounts).").format(
		frappe.utils.get_fullname()))
	return {"item_code": item.name, "item_name": item.item_name, "stock_uom": item.stock_uom}


QUICK_SUPPLIER_ROLES = ("Purchase User", "Purchase Manager", "BD Purchase Executive", "BD Purchase Head", "System Manager")


def can_quick_create_supplier(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & set(QUICK_SUPPLIER_ROLES))


@frappe.whitelist()
def quick_create_supplier(supplier_name: str, supplier_group: str | None = None, contact_person: str | None = None,
		email_id: str | None = None, mobile_no: str | None = None, gstin: str | None = None, reference: str | None = None) -> dict:
	"""A purchase user adds a missing supplier while preparing an RFQ. It starts as Prospective (it can be invited to
	quote; registration is completed by the purchase team before any order)."""
	from frappe.utils import validate_email_address

	if not can_quick_create_supplier():
		frappe.throw(_("Ask the purchase team to add this supplier"), frappe.PermissionError)
	supplier_name = re.sub(r"\s+", " ", (supplier_name or "").strip())
	if len(supplier_name) < 3:
		frappe.throw(_("Enter the supplier name"))
	same = frappe.db.sql("select name from tabSupplier where lower(supplier_name) = lower(%s) limit 1", supplier_name)
	if same:
		frappe.throw(_("{0} already exists as supplier {1}: choose it from the list").format(supplier_name, same[0][0]),
			frappe.DuplicateEntryError)
	email_id = (email_id or "").strip()
	if email_id and not validate_email_address(email_id):
		frappe.throw(_("{0} is not a valid e-mail address").format(email_id))
	mobile_no = re.sub(r"[^0-9+]", "", mobile_no or "")
	gstin = (gstin or "").strip().upper()
	if gstin and not re.match(r"^[0-9]{2}[A-Z0-9]{13}$", gstin):
		frappe.throw(_("GSTIN must be 15 characters"))
	group = supplier_group if supplier_group and frappe.db.exists("Supplier Group", supplier_group) else (
		frappe.db.get_single_value("Buying Settings", "supplier_group") or "Local")
	from bigdaddy_hospitality.procurement.assignments import can_track
	from bigdaddy_hospitality.procurement import suppliers as S

	approver = can_track()
	doc = frappe.get_doc({"doctype": "Supplier", "supplier_name": supplier_name, "supplier_type": "Company",
		"supplier_group": group, "country": "India"})
	if doc.meta.has_field("bd_supplier_status"):
		doc.bd_supplier_status = "Registered" if approver else "Prospective"
	if doc.meta.has_field("bd_approval_status"):
		doc.bd_approval_status = S.APPROVED if approver else S.PENDING
		ref = str(reference or "")
		doc.bd_added_from = (ref if "RFQ" in ref.upper() else _("RFQ {0}").format(ref)) if ref and not ref.startswith("new-") else _("RFQ (not saved yet)")
		if approver:
			doc.bd_approved_by, doc.bd_approved_on = frappe.session.user, frappe.utils.now_datetime()
	if gstin and doc.meta.has_field("bd_gstin"):
		doc.bd_gstin = gstin
		if doc.meta.has_field("bd_gst_category"):
			doc.bd_gst_category = "Registered Regular"
	frappe.flags.bd_quick_supplier = True
	try:
		doc.insert(ignore_permissions=True)
	finally:
		frappe.flags.bd_quick_supplier = False
	contact = None
	if email_id or mobile_no or contact_person:
		first = (contact_person or supplier_name).strip()
		c = frappe.get_doc({"doctype": "Contact", "first_name": first[:140], "is_primary_contact": 1,
			"links": [{"link_doctype": "Supplier", "link_name": doc.name}]})
		if email_id:
			c.append("email_ids", {"email_id": email_id, "is_primary": 1})
		if mobile_no:
			c.append("phone_nos", {"phone": mobile_no, "is_primary_mobile_no": 1})
		c.insert(ignore_permissions=True)
		contact = c.name
		doc.db_set({"supplier_primary_contact": contact, "email_id": email_id or None, "mobile_no": mobile_no or None})
	if approver:
		doc.add_comment("Info", _("Added and approved by {0}{1}.").format(frappe.utils.get_fullname(), _(" from {0}").format(reference) if reference else ""))
	else:
		doc.add_comment("Info", _("Added by {0}{1}: waiting for the Purchase Head's approval. Please complete address, bank and GST.")
			.format(frappe.utils.get_fullname(), _(" from {0}").format(reference) if reference else ""))
		S.notify_new(doc, reference)
	return {"supplier": doc.name, "supplier_name": doc.supplier_name, "email_id": email_id, "contact": contact,
		"approval": doc.get("bd_approval_status")}


def _supplier_contact(supplier: str, first_name: str, email_id: str | None = None):
	"""Add a contact to a supplier (primary when it has none); returns the contact."""
	s = frappe.db.get_value("Supplier", supplier, ["name", "supplier_name", "email_id", "supplier_primary_contact"], as_dict=True)
	if not s:
		frappe.throw(_("Unknown supplier {0}").format(supplier))
	parts = (first_name or s.supplier_name).strip().split(" ", 1)
	c = frappe.get_doc({"doctype": "Contact", "first_name": parts[0][:140], "last_name": parts[1][:140] if len(parts) > 1 else "",
		"is_primary_contact": 0 if s.supplier_primary_contact else 1, "links": [{"link_doctype": "Supplier", "link_name": s.name}]})
	if email_id:
		c.append("email_ids", {"email_id": email_id, "is_primary": 1})
	c.insert(ignore_permissions=True)
	if not s.supplier_primary_contact:
		frappe.db.set_value("Supplier", s.name, {"supplier_primary_contact": c.name, "email_id": email_id or s.email_id})
	return c


@frappe.whitelist()
def quick_supplier_contact(supplier: str, contact_name: str, email_id: str | None = None) -> dict:
	"""Contact typed on the RFQ row that the supplier does not have yet: created on the supplier."""
	from frappe.utils import validate_email_address

	if not can_quick_create_supplier():
		frappe.throw(_("Ask the purchase team to add this contact"), frappe.PermissionError)
	contact_name = re.sub(r"\s+", " ", (contact_name or "").strip())
	if len(contact_name) < 2:
		frappe.throw(_("Enter the contact's name"))
	email_id = (email_id or "").strip()
	if email_id and not validate_email_address(email_id):
		email_id = ""
	linked = frappe.get_all("Dynamic Link", filters={"link_doctype": "Supplier", "link_name": supplier, "parenttype": "Contact"},
		pluck="parent")
	for name in linked:
		full = frappe.db.get_value("Contact", name, "full_name") or ""
		if full.strip().lower() == contact_name.lower():
			if email_id:
				quick_supplier_email(supplier, email_id, name)
			return {"contact": name, "full_name": full, "email_id": email_id or frappe.db.get_value("Contact", name, "email_id")}
	c = _supplier_contact(supplier, contact_name, email_id)
	return {"contact": c.name, "full_name": c.full_name or contact_name, "email_id": email_id}


@frappe.whitelist()
def quick_supplier_email(supplier: str, email_id: str, contact: str | None = None) -> dict:
	"""E-mail typed on the RFQ row: saved on the row's contact (or a new primary contact) when the supplier lacks it."""
	from frappe.utils import validate_email_address

	if not can_quick_create_supplier():
		return {}
	email_id = (email_id or "").strip()
	if not email_id or not validate_email_address(email_id):
		return {}
	if contact and frappe.db.exists("Contact", contact):
		c = frappe.get_doc("Contact", contact)
		if not any(e.email_id == email_id for e in c.email_ids):
			c.append("email_ids", {"email_id": email_id, "is_primary": 0 if c.email_ids else 1})
			c.save(ignore_permissions=True)
		if not frappe.db.get_value("Supplier", supplier, "email_id"):
			frappe.db.set_value("Supplier", supplier, "email_id", email_id)
		return {"contact": c.name, "full_name": c.full_name}
	s = frappe.db.get_value("Supplier", supplier, ["email_id", "supplier_primary_contact", "supplier_name"], as_dict=True)
	if not s or s.email_id:
		return {}
	if s.supplier_primary_contact:
		return quick_supplier_email(supplier, email_id, s.supplier_primary_contact)
	c = _supplier_contact(supplier, s.supplier_name, email_id)
	return {"contact": c.name, "full_name": c.full_name}


# ---- supplier communication: RFQ e-mail template (one per supplier, personalised) and WhatsApp click-to-chat ----
RFQ_TEMPLATE = "BD RFQ to Supplier"
# ERPNext renders the RFQ e-mail once per supplier with the RFQ's fields at the top level plus supplier,
# supplier_name, contact, portal_link and user_fullname (no "doc", no frappe helpers).
RFQ_SUBJECT = "Request for Quotation {{ name }} - {{ company }} (quote by {{ bd_deadline_text }})"
RFQ_BODY = """<p style="margin:0 0 12px">Dear {{ supplier_name or supplier or "Supplier" }},</p>
<p style="margin:0 0 12px">{{ company }} invites <b>{{ supplier_name }}</b> to quote for the items below against Request for Quotation <b>{{ name }}</b>.
Please send your best price, GST, delivery lead time, warranty and payment terms <b>on or before {{ bd_deadline_text }}</b>.</p>
<table role="presentation" cellpadding="0" cellspacing="0" style="border-collapse:collapse;margin:2px 0 14px"><tr><td style="padding:8px 14px;background:#f4f1fa;border-radius:8px;font-size:13px;color:#3d3553">RFQ <b>{{ name }}</b> &nbsp;&middot;&nbsp; Quote by <b>{{ bd_deadline_text }}</b> &nbsp;&middot;&nbsp; {{ items|length }} item{{ "" if items|length == 1 else "s" }}</td></tr></table>
<table role="presentation" cellpadding="0" cellspacing="0" style="border-collapse:collapse;width:100%;font-size:13px;line-height:1.45;border:1px solid #e4e1ec">
<tr style="background:#452f78;color:#ffffff"><th style="padding:9px 10px;text-align:left;width:26px">#</th><th style="padding:9px 10px;text-align:left">Item</th><th style="padding:9px 10px;text-align:right;white-space:nowrap">Qty</th><th style="padding:9px 10px;text-align:left">Deliver to</th></tr>
{% for i in items %}<tr style="background:{{ '#faf9fc' if loop.index is even else '#ffffff' }}"><td style="padding:8px 10px;vertical-align:top;border-top:1px solid #ece9f2;color:#8a8499">{{ i.idx }}</td>
<td style="padding:8px 10px;vertical-align:top;border-top:1px solid #ece9f2"><b>{{ i.item_name }}</b>{% if i.item_name != i.item_code %}<br><span style="color:#8a8499;font-size:12px">{{ i.item_code }}</span>{% endif %}
{% if i.bd_technical_specifications %}<br><span style="color:#555">Specification: {{ i.bd_technical_specifications }}</span>{% endif %}
{% if i.bd_brand or i.bd_model %}<br><span style="color:#555">Brand / model: {{ [i.bd_brand, i.bd_model]|select|join(" / ") }}</span>{% endif %}
{% if i.bd_size_dimensions %}<br><span style="color:#555">Size: {{ i.bd_size_dimensions }}</span>{% endif %}
{% if i.bd_material_quality %}<br><span style="color:#555">Material / quality: {{ i.bd_material_quality }}</span>{% endif %}
{% if i.bd_additional_instructions %}<br><span style="color:#555">Instructions: {{ i.bd_additional_instructions }}</span>{% endif %}</td>
<td style="padding:8px 10px;vertical-align:top;border-top:1px solid #ece9f2;text-align:right;white-space:nowrap"><b>{{ (i.qty|int) if (i.qty|float) == (i.qty|int) else i.qty }}</b> {{ i.uom }}</td>
<td style="padding:8px 10px;vertical-align:top;border-top:1px solid #ece9f2">{{ (i.warehouse or "").rsplit(" - ", 1)[0] }}</td></tr>{% endfor %}</table>
<p style="margin:0 0 12px">The Request for Quotation (PDF) is attached for your reference.</p>
<p style="margin:0 0 12px">If you need any clarification on the items or specifications, or any support while preparing your quotation, please feel free to reach out to us. We will be happy to help.</p>
{% if portal_link %}<p style="margin:0 0 12px">{{ portal_link }}</p>{% endif %}
<p style="margin:0 0 12px">Regards,<br>{{ user_fullname }}<br>{{ company }}</p>"""


def setup_supplier_templates() -> list[str]:
	"""Procurement e-mail templates (no automatic notifications here) and the personalised RFQ template as the
	RFQ default, with the RFQ PDF attached."""
	from bigdaddy_hospitality.procurement.communication import TEMPLATES

	made = []
	for name, subject, body in [(n, s, b) for n, s, b, _x in TEMPLATES] + [(RFQ_TEMPLATE, RFQ_SUBJECT, RFQ_BODY)]:
		values = {"subject": subject, "response": body, "use_html": 1, "response_html": body}
		if frappe.db.exists("Email Template", name):
			frappe.get_doc("Email Template", name).update(values).save(ignore_permissions=True)
		else:
			frappe.get_doc({"doctype": "Email Template", "name": name, **values}).insert(ignore_permissions=True)
		made.append(name)
	_ps("Request for Quotation", "email_template", "default", RFQ_TEMPLATE, "Text")
	# New Email starts from the document's template (bd_composer.js fills it in at once; requisitions by state)
	_ps("Request for Quotation", None, "default_email_template", RFQ_TEMPLATE, "Data")
	for dt, t in (("Purchase Order", "BD Purchase Order"), ("BD Tender", "BD Tender Invitation"),
			("BD Quotation Comparison", "BD Commercial Approval"), ("BD Procurement Task", "BD Procurement Assignment"),
			("Material Request", "BD PR Submitted")):
		if frappe.db.exists("DocType", dt) and frappe.db.exists("Email Template", t):
			_ps(dt, None, "default_email_template", t, "Data")
	_ps("Request for Quotation", "send_document_print", "default", "1", "Text")
	return made


PHONE_IN_TEXT = re.compile(r"\+?\d[\d\s-]{8,}\d")  # a phone number typed into a contact's name


def _wa_digits(number) -> str:
	"""A number as wa.me wants it: country code and digits (10-digit Indian numbers get 91)."""
	digits = re.sub(r"\D", "", number or "")
	if len(digits) == 11 and digits.startswith("0"):
		digits = digits[1:]
	if len(digits) == 10:
		digits = "91" + digits
	return digits if 10 <= len(digits) <= 15 else ""


def whatsapp_numbers(supplier: str, contact: str | None = None) -> list[dict]:
	"""Every WhatsApp-able number of a supplier, best first: its Primary and Secondary WhatsApp, then the RFQ row's
	contact and the supplier's other contacts (mobile, phone, phone list, or a number typed as the contact's name),
	then the supplier's mobile. Repeats are dropped."""
	found = []

	def add(number, label):
		d = _wa_digits(number)
		if d and d not in {f["number"] for f in found}:
			found.append({"number": d, "label": label})

	meta = frappe.get_meta("Supplier")
	wa = [f for f in ("bd_whatsapp_primary", "bd_whatsapp_secondary") if meta.has_field(f)]
	sup = frappe.db.get_value("Supplier", supplier, ["mobile_no", *wa], as_dict=True) or frappe._dict()
	add(sup.get("bd_whatsapp_primary"), _("Primary WhatsApp"))
	add(sup.get("bd_whatsapp_secondary"), _("Secondary WhatsApp"))
	others = [c for c, in frappe.db.sql("""select c.name from `tabContact` c
		join `tabDynamic Link` l on l.parent = c.name and l.parenttype = 'Contact'
		where l.link_doctype = 'Supplier' and l.link_name = %s order by c.is_primary_contact desc, c.creation""", supplier)]
	for c in ([contact] if contact else []) + [c for c in others if c != contact]:
		d = frappe.db.get_value("Contact", c, ["first_name", "last_name", "full_name", "mobile_no", "phone"], as_dict=True)
		if not d:
			continue
		who = _("Contact {0}").format(d.full_name or c)
		add(d.mobile_no, who)
		add(d.phone, who)
		for p in frappe.get_all("Contact Phone", {"parent": c, "parenttype": "Contact"}, ["phone"],
				order_by="is_primary_mobile_no desc, idx asc"):
			add(p.phone, who)
		for m in PHONE_IN_TEXT.findall(f"{d.first_name or ''} {d.last_name or ''}"):
			add(m, who)
	add(sup.get("mobile_no"), _("Supplier mobile"))
	return found


def _whatsapp_number(rfq, supplier) -> str:
	row = next((s for s in rfq.suppliers if s.supplier == supplier), None)
	nums = whatsapp_numbers(supplier, row.get("contact") if row else None)
	return nums[0]["number"] if nums else ""


@frappe.whitelist()
def save_supplier_whatsapp(supplier: str, number: str) -> str:
	"""A number typed when sending on WhatsApp becomes the supplier's Primary WhatsApp (or Secondary when Primary is
	taken). Purchase staff may not edit suppliers, so only these two fields are written."""
	frappe.has_permission("Supplier", "read", doc=supplier, throw=True)
	if not ({"Purchase User", "Purchase Manager", "System Manager"} & set(frappe.get_roles())):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	d = _wa_digits(number)
	if not d or not frappe.get_meta("Supplier").has_field("bd_whatsapp_primary"):
		return ""
	cur = frappe.db.get_value("Supplier", supplier, ["bd_whatsapp_primary", "bd_whatsapp_secondary"], as_dict=True)
	if d in {_wa_digits(cur.bd_whatsapp_primary), _wa_digits(cur.bd_whatsapp_secondary)}:
		return d
	field = "bd_whatsapp_primary" if not cur.bd_whatsapp_primary else "bd_whatsapp_secondary" if not cur.bd_whatsapp_secondary else None
	if field:
		frappe.db.set_value("Supplier", supplier, field, "+" + d)
		frappe.get_doc("Supplier", supplier).add_comment("Info", _("WhatsApp number {0} saved while sending").format("+" + d))
	return d


@frappe.whitelist()
def rfq_whatsapp(rfq: str, supplier: str) -> dict:
	"""wa.me click-to-chat for one supplier: personalised text with a link to this RFQ's PDF (a share key, valid
	until 30 days after the deadline; no WhatsApp API is used)."""
	from urllib.parse import quote

	from frappe.utils import get_url

	doc = frappe.get_doc("Request for Quotation", rfq)
	doc.check_permission("read")
	row = next((s for s in doc.suppliers if s.supplier == supplier), None)
	if not row:
		frappe.throw(_("{0} is not invited on {1}").format(supplier, rfq))
	if doc.docstatus != 1:
		frappe.throw(_("Submit the RFQ before sending it to suppliers"))
	expires = add_days(doc.get("bd_submission_deadline") or nowdate(), 30)
	key = doc.get_document_share_key(expires_on=expires)
	pdf = (f"{get_url()}/api/method/frappe.utils.print_format.download_pdf?doctype={quote(doc.doctype)}"
		f"&name={quote(doc.name)}&format={quote(doc.meta.default_print_format or 'Standard')}&no_letterhead=0&key={key}")
	name = row.supplier_name or frappe.db.get_value("Supplier", supplier, "supplier_name") or supplier
	lines = [_("Dear {0},").format(name), "",
		_("{0} invites you to quote against Request for Quotation {1}.").format(doc.company, doc.name)]
	for i in doc.items:
		spec = i.get("bd_technical_specifications")
		lines.append(f"- {i.item_name}: {frappe.format(i.qty)} {i.uom}" + (f" ({spec})" if spec else ""))
	if doc.get("bd_submission_deadline"):
		lines += ["", _("Please quote on or before {0}.").format(formatdate(doc.bd_submission_deadline))]
	lines += ["", _("RFQ (PDF): {0}").format(pdf), "", _("Regards,"), frappe.utils.get_fullname(), doc.company]
	doc.add_comment("Info", _("WhatsApp message prepared for {0}").format(name))
	phones = whatsapp_numbers(supplier, row.get("contact"))
	return {"phone": phones[0]["number"] if phones else "", "phones": phones, "text": "\n".join(lines),
		"supplier_name": name, "pdf": pdf}


@frappe.whitelist()
def rfq_email_preview(doc: str | dict, supplier: str | None = None) -> dict:
	"""The supplier e-mail exactly as ERPNext will render it for one supplier (works on an unsaved RFQ)."""
	data = frappe.parse_json(doc) if isinstance(doc, str) else doc
	if not frappe.has_permission("Request for Quotation", "read"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	rfq = frappe.get_doc(data)
	rows = [s for s in rfq.suppliers if s.supplier]
	if not rows:
		return {"empty": _("Add a supplier to see the e-mail they will receive.")}
	row = next((s for s in rows if s.supplier == supplier), rows[0])
	if not row.get("supplier_name"):
		row.supplier_name = frappe.db.get_value("Supplier", row.supplier, "supplier_name")
	if rfq.get("bd_submission_deadline"):
		rfq.bd_deadline_text = formatdate(rfq.bd_submission_deadline)
	rfq.bd_required_text = required_text(rfq) if rfq.meta.has_field("bd_required_text") else ""
	for i in rfq.items:  # an unsaved form sends dates as text
		if i.get("schedule_date"):
			i.schedule_date = getdate(i.schedule_date)
	if rfq.get("schedule_date"):
		rfq.schedule_date = getdate(rfq.schedule_date)
	if (rfq.name or "").startswith("new-"):
		rfq.name = _("(number given on save)")
	_current_greeting(rfq)  # an open form may still hold the earlier greeting until it is saved
	for f in ("mfs_html", "message_for_supplier"):  # ... or an earlier copy of the whole template
		if any(m in (rfq.get(f) or "") for m in OLD_TEMPLATE_MARKS):
			rfq.set(f, RFQ_BODY)
	rfq.items = [i for i in rfq.items if i.item_code] or rfq.items  # not the empty starter row ("None (None)")
	if not (rfq.mfs_html if rfq.use_html else rfq.message_for_supplier):
		return {"empty": _("Choose an e-mail template or write the message.")}
	out = rfq.supplier_rfq_mail(frappe._dict(row.as_dict()), "#", "#", preview=True)
	return {"subject": out["subject"], "message": out["message"], "supplier": row.supplier,
		"supplier_name": row.supplier_name, "suppliers": [[s.supplier, s.supplier_name or s.supplier] for s in rows]}


@frappe.whitelist()
def assignment_context(users: str | list | None = None) -> dict:
	"""For the Assign To note: full names of the people being assigned and the sender's signature details."""
	users = frappe.parse_json(users) if isinstance(users, str) else (users or [])
	names = {u: frappe.db.get_value("User", u, "full_name") or u for u in users[:50] if u}
	me = frappe.db.get_value("User", frappe.session.user, ["full_name", "email", "bd_designation", "bd_department", "mobile_no",
		"phone"], as_dict=True) if frappe.get_meta("User").has_field("bd_designation") else frappe.db.get_value(
		"User", frappe.session.user, ["full_name", "email", "mobile_no", "phone"], as_dict=True)
	return {"names": names, "me": me or {}}


@frappe.whitelist()
def items_from_possible_suppliers(source_name: str, target_doc=None):
	"""RFQ Get Items From > Possible Supplier, for several suppliers (client, 28 Nov). Frappe's map_docs calls this once
	per supplier on the same RFQ: ERPNext's own mapper (open purchase requisition lines whose item the supplier
	supplies), then a requisition line already on the RFQ is not added again (two suppliers of one item)."""
	import json

	from erpnext.buying.doctype.request_for_quotation.request_for_quotation import (
		get_item_from_material_requests_based_on_supplier,
	)
	from frappe.model.document import Document

	before = target_doc if isinstance(target_doc, (dict, Document)) else json.loads(target_doc or "{}")
	company = before.get("company")  # read first: mapping a requisition copies its company onto the RFQ
	doc = get_item_from_material_requests_based_on_supplier(source_name, target_doc)
	if not isinstance(doc, Document):  # no requisition lines for this supplier: the RFQ comes back unchanged
		doc = frappe.get_doc(json.loads(doc) if isinstance(doc, str) else doc)
	if company:
		doc.company = company
	# ERPNext's mapper reads requisitions of every company: keep only this RFQ's company
	mrs = {r.material_request for r in doc.get("items") or [] if r.get("material_request")}
	company_of = dict(frappe.get_all("Material Request", filters={"name": ["in", list(mrs)]}, fields=["name", "company"],
		as_list=True)) if mrs else {}
	seen, keep = set(), []
	for row in doc.get("items") or []:
		key = row.get("material_request_item")
		if key:  # lines typed in by hand have no requisition line and are always kept
			if key in seen or (doc.company and company_of.get(row.material_request) != doc.company):
				continue
			seen.add(key)
		keep.append(row)
	doc.set("items", keep)
	return doc


@frappe.whitelist()
def possible_supplier_options(company: str | None = None) -> list[dict]:
	"""Suppliers for the Possible Supplier picker, with the number of open purchase requisition lines (of `company`)
	whose item they supply (Item > Supplier Items). Suppliers with lines first."""
	frappe.has_permission("Supplier", "read", throw=True)
	filters = {"disabled": 0}
	if frappe.get_meta("Supplier").has_field("bd_supplier_status"):
		filters["bd_supplier_status"] = ["!=", "Blocked"]
	sups = frappe.get_list("Supplier", filters=filters, fields=["name", "supplier_name", "supplier_group"],
		order_by="supplier_name asc", limit_page_length=0)
	counts = dict(frappe.db.sql(f"""
		select isup.supplier, count(distinct mri.name)
		from `tabItem Supplier` isup
		join `tabMaterial Request Item` mri on mri.item_code = isup.parent
		join `tabMaterial Request` mr on mr.name = mri.parent
		where isup.parenttype = 'Item' and mr.docstatus = 1 and mr.material_request_type = 'Purchase'
			and mr.status != 'Stopped' and mr.per_ordered < 99.99 {"and mr.company = %(company)s" if company else ""}
		group by isup.supplier""", {"company": company}))
	for s in sups:
		s["lines"] = counts.get(s.name, 0)
	return sorted(sups, key=lambda s: (-s["lines"], (s.supplier_name or s.name).lower()))


@frappe.whitelist()
def company_addresses(company: str) -> list[dict]:
	"""Addresses of a company for the RFQ Billing / Shipping Address dropdowns: street, city, PIN and GSTIN."""
	frappe.has_permission("Company", ptype="select", doc=company, throw=True)  # as ERPNext's company address lookup
	names = frappe.get_all("Dynamic Link", filters={"parenttype": "Address", "link_doctype": "Company", "link_name": company},
		pluck="parent")
	if not names:
		return []
	gst = ["bd_gstin"] if frappe.get_meta("Address").has_field("bd_gstin") else []
	rows = frappe.get_all("Address", filters={"name": ["in", names], "disabled": 0},
		fields=["name", "address_line1", "city", "pincode", "is_primary_address", "is_shipping_address", *gst],
		order_by="is_primary_address desc, name asc")
	out = []
	for r in rows:
		where = ", ".join(x for x in (r.address_line1, r.city, r.pincode) if x)
		out.append({"value": r.name, "description": " · ".join(x for x in (where, r.get("bd_gstin") and f"GSTIN {r.bd_gstin}") if x)})
	return out


@frappe.whitelist()
def group_addresses(first: str | None = None) -> list[dict]:
	"""RFQ Shipping Address dropdown: the addresses of every group company the user may choose, grouped by company
	(the RFQ's company first). Each row's group is its company, which becomes the Shipping Company."""
	companies = frappe.get_list("Company", pluck="name", order_by="name asc")  # user permissions apply
	companies.sort(key=lambda c: c != first)
	out = []
	for co in companies:
		for a in company_addresses(co):
			out.append({**a, "group": co, "label": a["value"].removeprefix(co + " - ").removesuffix("-Billing")
				.removesuffix("-Shipping") or a["value"]})
	return out


@frappe.whitelist()
def supplier_whatsapp_numbers(supplier: str) -> list[dict]:
	"""The supplier's WhatsApp numbers (see whatsapp_numbers), for buttons that build their own message."""
	frappe.has_permission("Supplier", "read", doc=supplier, throw=True)
	return whatsapp_numbers(supplier)


def requisition_list_tidy():
	"""after_migrate: no "Purpose" (material_request_type) quick filter or column on the requisition list, and a
	Priority column after Status; no Series field on the form (client, 1-2 Dec 2026): the list is already titled Purchase Requisition / Material Indent and shows the Requisition Type.
	The field stays on the form, and links that filter on it (e.g. Material Indents) still work."""
	import json

	_ps("Material Request", "material_request_type", "in_standard_filter", 0)
	_ps("Material Request", "material_request_type", "in_list_view", 0)
	_ps("Material Request", "bd_priority", "in_list_view", 1)
	# no "Series" on the form: the number is set on save (company short form, e.g. GGHPL-PR-00112; naming.before_naming)
	_ps("Material Request", "naming_series", "hidden", 1)
	# Requested By: the signed-in user, filled in and locked (overrides/material_request.py keeps it on the server)
	_ps("Material Request", "bd_requested_by", "default", "__user", "Text")
	_ps("Material Request", "bd_requested_by", "read_only", 1)
	if frappe.db.exists("List View Settings", "Material Request"):
		lvs = frappe.get_doc("List View Settings", "Material Request")
		cols = json.loads(lvs.fields or "[]")
		keep = [c for c in cols if c.get("fieldname") != "material_request_type"]
		if not any(c.get("fieldname") == "bd_priority" for c in keep):  # Priority right after Status (coloured pill)
			at = next((i + 1 for i, c in enumerate(keep) if c.get("fieldname") in ("status_field", "status")), 1)
			keep.insert(at, {"fieldname": "bd_priority", "label": "Priority"})
		if keep != cols:
			lvs.fields = json.dumps(keep)
			lvs.flags.ignore_permissions = True
			lvs.save()
	frappe.clear_cache(doctype="Material Request")
