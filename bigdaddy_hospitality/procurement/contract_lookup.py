"""Contracts on a Routine Purchase requisition (client, 2 Dec 2026).

When a Purchase Requisition's category is "Routine Purchase", each line is matched to the contracts in force:

* Rate Contract (BD Rate Contract, submitted, Active / Expiring Soon, valid on the requisition date, same company or none):
  the agreed supplier, rate, unit, validity and balance quantity. The line takes the contract's supplier and, when the
  units match, the contract rate (so the Estimated Value is the contractual value); the contract is noted on the line.
* Vendor Contract (BD Vendor Contract, the client's contract list: supplier, category, items covered, validity, no
  rates): matched through the line's supplier or the item's default supplier, else by the words of "Items Covered"
  against the item's name and group. Shown as information (vendor, contract no., coverage, days left).
* No contract: the panel says so (RFQ / quotations needed).

Rates are shown only to the users who may see commercial values (enhancements.can_see_values).
"""

import re

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate

ROUTINE = "Routine Purchase"
LIVE = ("Active", "Expiring Soon")
STOP = {"AND", "THE", "FOR", "WITH", "ITEMS", "ITEM", "OTHER", "OTHERS", "ALL", "SUPPLY", "SUPPLIES", "MATERIAL",
	"MATERIALS", "GENERAL", "ETC"}


def _on() -> bool:
	from bigdaddy_hospitality.procurement import features_enabled

	return features_enabled()


def is_routine(doc) -> bool:
	return doc.get("material_request_type") == "Purchase" and (doc.get("bd_purchase_category") or ROUTINE) == ROUTINE


# ---------------------------------------------------------------------------------------------- matching
def _rate_contract(company, item_code, on_date):
	if not frappe.db.table_exists("BD Rate Contract"):
		return None
	rows = frappe.db.sql("""select rc.name, rc.supplier, rc.supplier_name, rc.valid_from, rc.valid_to, rc.status, rc.payment_terms,
			rc.contract_value, rc.utilisation, i.rate, i.uom, i.contracted_qty, i.ordered_qty, i.balance_qty
		from `tabBD Rate Contract` rc join `tabBD Rate Contract Item` i on i.parent = rc.name
		where rc.docstatus = 1 and rc.status in %(live)s and i.item_code = %(item)s
			and (ifnull(rc.company, '') = '' or rc.company = %(company)s)
			and (rc.valid_from is null or rc.valid_from <= %(d)s) and (rc.valid_to is null or rc.valid_to >= %(d)s)
		order by i.rate asc, rc.valid_to desc limit 1""", {"live": LIVE, "item": item_code, "company": company, "d": on_date},
		as_dict=True)
	return rows[0] if rows else None


GENERIC_VENDOR = {"ENTERPRISES", "ENTERPRISE", "TRADERS", "TRADING", "TRDAING", "GLOBAL", "INDIA", "INDUSTRIES", "MARKETING",
	"SOLUTIONS", "TECHNOLOGIES", "SUPPLY", "SUPPLIERS", "AGENCIES", "AGENCY", "PRIVATE", "LIMITED", "COMPANY", "HYGIENE",
	"SERVICES", "FOODS", "BEVERAGES", "INTERNATIONAL", "DISTRIBUTORS", "CORPORATION", "PRODUCTS", "SALES", "GROUP",
	"SHREE", "SHRI", "NATIONAL", "GENERAL", "STORES", "CENTRE", "CENTER", "IMPEX", "EXPORTS", "IMPORTS", "VENTURES"}


def _stem(w):
	return w[:-2] if w.endswith("ES") and len(w) > 5 else w[:-1] if w.endswith("S") and len(w) > 4 else w


def _words(text) -> set:
	return {_stem(w) for w in re.split(r"[^A-Z0-9]+", (text or "").upper()) if len(w) >= 4 and w not in STOP}


def _covers(items_covered, vendor_name, item_text) -> bool:
	"""A contract covers an item when one of its "Items Covered" phrases (split on / , ; & +) is wholly in the item's
	name / group (e.g. "PRAWNS" in "SHRIMP PRAWNS (FROZEN)"), or the vendor's brand name is (e.g. BISLERI, DABUR)."""
	words = _words(item_text)
	for phrase in re.split(r"[/,;&+]|\bAND\b", (items_covered or "").upper()):
		need = _words(phrase)
		if need and need <= words:
			return True
	first = next((w for w in re.split(r"[^A-Z0-9]+", (vendor_name or "").upper()) if w), "")
	return len(first) >= 5 and first not in GENERIC_VENDOR and _stem(first) in words


def _vendor_contracts(company, item_code, item_name, item_group, suppliers, on_date, limit=3):
	if not frappe.db.table_exists("BD Vendor Contract"):
		return []
	rows = frappe.db.sql("""select name, supplier, vendor_name, contract_no, company, scope, status, valid_from, valid_till,
			category, items_covered, contract_by
		from `tabBD Vendor Contract`
		where status in %(live)s and (valid_till is null or valid_till >= %(d)s)
			and (scope in ('Group', 'Corporate') or ifnull(company, '') = '' or company = %(company)s)""",
		{"live": LIVE, "d": on_date, "company": company}, as_dict=True)
	text = f"{item_name} {item_group} {item_code}"
	listed = {}  # contracts that name this item in their Items table (exact), with the agreed rate if any
	if frappe.db.table_exists("BD Vendor Contract Item"):
		for parent, rate, uom in frappe.db.sql("""select parent, rate, uom from `tabBD Vendor Contract Item`
				where item_code = %s and parenttype = 'BD Vendor Contract'""", item_code):
			listed[parent] = (flt(rate), uom)
	scored = []
	for r in rows:
		score = 0
		if r.name in listed:
			score += 20
			r.agreed_rate, r.agreed_uom = listed[r.name]
		if r.supplier and r.supplier in suppliers:
			score += 10
		if r.name not in listed and _covers(r.items_covered, r.vendor_name, text):
			score += 5
		if score:
			r.days_left = date_diff(r.valid_till, on_date) if r.valid_till else None
			r.match = "contract item" if r.name in listed else "supplier" if r.supplier in suppliers else "items covered"
			scored.append((score, r))
	scored.sort(key=lambda x: (-x[0], x[1].valid_till or getdate("2999-12-31")))
	return [r for _s, r in scored[:limit]]


def contracts_for(company, on_date, items) -> dict:
	"""{item_code: {"rate_contract": {...} | None, "vendor_contracts": [...]}} for requisition lines
	(each: item_code, item_name, uom, bd_supplier)."""
	on_date = getdate(on_date or nowdate())
	out = {}
	for it in items:
		code = it.get("item_code")
		if not code or code in out:
			continue
		info = frappe.db.get_value("Item", code, ["item_name", "item_group"], as_dict=True) or {}
		suppliers = {s for s in (it.get("bd_supplier"),
			frappe.db.get_value("Item Default", {"parent": code, "company": company}, "default_supplier")) if s}
		rc = _rate_contract(company, code, on_date)
		if rc and rc.supplier:
			suppliers.add(rc.supplier)
		out[code] = {"rate_contract": rc,
			"vendor_contracts": _vendor_contracts(company, code, it.get("item_name") or info.get("item_name"),
				info.get("item_group"), suppliers, on_date)}
	return out


# ---------------------------------------------------------------------------------------------- requisition
def mr_validate(doc, method=None):
	"""Material Request validate (after the estimate): a Routine Purchase line under a rate contract takes the contract's
	supplier and rate; the contract is noted on the line, and the Estimated Value follows."""
	if not _on() or doc.docstatus != 0 or not is_routine(doc) or not doc.meta.has_field("bd_estimated_value"):
		return
	found = contracts_for(doc.company, doc.transaction_date, [r.as_dict() for r in doc.items])
	has_ref = frappe.get_meta("Material Request Item").has_field("bd_contract_ref")
	for r in doc.items:
		info = found.get(r.item_code) or {}
		rc = info.get("rate_contract")
		if not rc:  # a vendor contract that lists this item with an agreed rate prices it the same way
			vc = next((v for v in info.get("vendor_contracts") or [] if v.match == "contract item" and flt(v.get("agreed_rate"))), None)
			if vc:
				rc = frappe._dict(name=None, supplier=vc.supplier, rate=vc.agreed_rate, uom=vc.agreed_uom)
		if has_ref:
			r.bd_contract_ref = rc.name if rc else None
			r.bd_contract_rate = flt(rc.rate) if rc else 0
		if not rc:
			continue
		if rc.supplier and not r.get("bd_supplier"):
			r.bd_supplier = rc.supplier
		if not rc.uom or rc.uom == r.uom:
			r.rate = flt(rc.rate)
		elif rc.uom == r.get("stock_uom"):
			r.rate = flt(rc.rate) * (flt(r.conversion_factor) or 1)
		r.amount = flt(r.qty) * flt(r.rate)
	doc.bd_estimated_value = sum(flt(r.amount) for r in doc.items)


@frappe.whitelist()
def requisition_contracts(company: str, transaction_date: str | None = None, items: str | list | None = None,
		purchase_category: str | None = None) -> dict:
	"""The contracts panel on the requisition form (Routine Purchase only)."""
	from bigdaddy_hospitality.procurement.enhancements import can_see_values

	if (purchase_category or ROUTINE) != ROUTINE:
		return {"routine": 0}
	items = frappe.parse_json(items) if isinstance(items, str) else (items or [])
	found = contracts_for(company, transaction_date, items)
	values = can_see_values()
	for v in found.values():
		rc = v.get("rate_contract")
		if rc and not values:
			for k in ("rate", "contract_value", "utilisation"):
				rc.pop(k, None)
		if not values:
			for vc in v.get("vendor_contracts") or []:
				vc.pop("agreed_rate", None)
	return {"routine": 1, "values": int(values), "items": found, "today": str(getdate(transaction_date or nowdate()))}


# ---------------------------------------------------------------------------------------------- set-up
def after_migrate():
	"""Requisition line: the contract it is priced from (read-only; the rate at value level 1); the panel on the form."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({
		"Material Request Item": [
			dict(fieldname="bd_contract_ref", label="Rate Contract", fieldtype="Link", options="BD Rate Contract",
				read_only=1, no_copy=1, insert_after="bd_supplier"),
			dict(fieldname="bd_contract_rate", label="Contract Rate", fieldtype="Currency", read_only=1, no_copy=1,
				permlevel=1, insert_after="bd_contract_ref", depends_on="eval:doc.bd_contract_ref"),
		],
		"Material Request": [
			dict(fieldname="bd_contract_html", label="Contracts", fieldtype="HTML", insert_after="bd_purchase_history_html",
				depends_on="eval:doc.material_request_type=='Purchase'"),
		],
	}, update=True)


@frappe.whitelist()
def estimate(doc: str | dict) -> dict:
	"""Live Estimated Value for an unsaved requisition (the form shows it as lines are added), computed exactly as on
	save: history / valuation rates, then rate contracts on a Routine Purchase. Nothing is saved."""
	from bigdaddy_hospitality.procurement import enhancements

	d = frappe.get_doc(frappe.parse_json(doc) if isinstance(doc, str) else doc)
	if not enhancements.can_see_values() or d.get("material_request_type") != "Purchase":
		return {}
	if not enhancements.can_write_values():
		for r in d.items:
			r.rate = 0  # re-estimated, as on save (only Finance / the Purchase Head may set a rate themselves)
	if hasattr(enhancements, "_fill_history"):
		enhancements._fill_history(d)
	enhancements._estimate(d)
	if _on() and is_routine(d):
		mr_validate(d)
	return {"estimated_value": flt(d.get("bd_estimated_value"))}


@frappe.whitelist()
def vendor_contract_item_suggestions(contract: str, limit: int = 60) -> list[dict]:
	"""Items in the item master that this vendor contract's "Items Covered" (or vendor brand) describes and that are not
	yet in its Items table: the Vendor Contract form offers them to add."""
	doc = frappe.get_doc("BD Vendor Contract", contract)
	doc.check_permission("read")
	have = {r.item_code for r in doc.get("contract_items") or []}
	out = []
	for it in frappe.get_all("Item", filters={"disabled": 0, "is_purchase_item": 1},
			fields=["name", "item_name", "item_group", "stock_uom"], limit_page_length=0):
		if it.name in have:
			continue
		if _covers(doc.items_covered, doc.vendor_name, f"{it.item_name} {it.item_group} {it.name}"):
			out.append(it)
			if len(out) >= int(limit):
				break
	return out
