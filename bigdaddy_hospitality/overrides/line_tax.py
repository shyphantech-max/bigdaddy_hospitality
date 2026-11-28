"""Tax per item line on buying and selling documents (Tax %, Tax Amt, Total incl. Tax).

When the document has tax rows, the figures are ERPNext's own item-wise tax breakup, so they add up
to the document's taxes. Documents with no tax rows (indents/requisitions, or a PO raised without a
purchase tax template) show the rate from the item's Item Tax Template as an estimate.
Display fields only: nothing here changes rates, totals or ledger postings.
"""

import json

import frappe
from frappe.utils import flt

SELLING = ("Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice")
BUYING = ("Material Request", "Supplier Quotation", "Purchase Order", "Purchase Receipt", "Purchase Invoice")
DOCTYPES = SELLING + BUYING


BUCKETS = ("vat", "cgst", "sgst", "igst")


def tax_bucket(account: str | None) -> str | None:
	a = (account or "").lower()
	for key in ("cgst", "sgst", "igst"):
		if key in a:
			return key
	if "vat" in a:
		return "vat"
	return None


def _is_withholding(tax) -> bool:
	"""TDS rows (ERPNext withholding) and our TCS row are shown separately, not as line tax."""
	return bool(tax.get("is_tax_withholding_account")) or (tax.account_head or "").startswith("TCS Receivable")


def set_line_tax(doc, method=None):
	items = doc.get("items") or []
	if not items:
		return
	if items[0].meta.has_field("bd_vat_amount"):
		_set_breakup(doc)
	actual = _actual_breakup(doc) if doc.get("taxes") else None
	estimates = None
	for item in items:
		base = flt(item.get("net_amount")) if item.get("net_amount") is not None else flt(item.get("amount"))
		if not base:
			base = flt(item.get("amount"))
		if actual is not None:
			rate, amount = actual.get(id(item), (0.0, 0.0))
		else:
			if estimates is None:
				estimates = template_rates([i.item_code for i in items if i.item_code], _side(doc.doctype),
					{i.item_code: i.get("item_tax_template") for i in items if i.get("item_tax_template")})
			rate = flt(estimates.get(item.item_code, {}).get("rate"))
			amount = base * rate / 100
		item.bd_tax_rate = flt(rate, 3)
		item.bd_tax_amount = flt(amount, 2)
		item.bd_total_with_tax = flt(base + amount, 2)


def _set_breakup(doc):
	"""VAT / CGST / SGST / IGST per line (from ERPNext's item-wise tax) and per document (from tax rows)."""
	per_item = {id(i): dict.fromkeys(BUCKETS, 0.0) for i in doc.items}
	rows = doc.get("_item_wise_tax_details")
	if rows:
		for r in rows:
			b = tax_bucket(r.tax.account_head)
			if b and not _is_withholding(r.tax) and id(r.item) in per_item:
				per_item[id(r.item)][b] += flt(r.amount) * (-1 if r.tax.get("add_deduct_tax") == "Deduct" else 1)
	elif doc.get("taxes"):
		by_name = {i.name: i for i in doc.items}
		taxes = {t.name: t for t in doc.taxes}
		for r in doc.get("item_wise_tax_details") or []:
			item, tax = by_name.get(r.item_row), taxes.get(r.tax_row)
			b = tax_bucket(tax.account_head) if tax else None
			if item and b and not _is_withholding(tax):
				per_item[id(item)][b] += flt(r.amount)
	for item in doc.items:
		for b in BUCKETS:
			item.set(f"bd_{b}_amount", flt(per_item[id(item)][b], 2))
	if doc.meta.has_field("bd_total_vat"):
		totals = dict.fromkeys(BUCKETS, 0.0)
		for t in doc.get("taxes") or []:
			b = tax_bucket(t.account_head)
			if b and not _is_withholding(t):
				totals[b] += flt(t.tax_amount_after_discount_amount) * (-1 if t.get("add_deduct_tax") == "Deduct" else 1)
		for b in BUCKETS:
			doc.set(f"bd_total_{b}", flt(totals[b], 2))


def _actual_breakup(doc) -> dict:
	"""{id(item row): (rate %, tax amount)} from the breakup ERPNext computed during this validate."""
	out = {}
	rows = doc.get("_item_wise_tax_details")
	if rows:
		for r in rows:
			if r.tax.get("category") == "Valuation" or _is_withholding(r.tax):
				continue
			sign = -1 if r.tax.get("add_deduct_tax") == "Deduct" else 1
			rate, amount = out.get(id(r.item), (0.0, 0.0))
			out[id(r.item)] = (rate + sign * flt(r.rate), amount + sign * flt(r.amount))
		return out
	# saved breakup (e.g. tax rows marked "don't recompute")
	by_name = {i.name: i for i in doc.get("items")}
	taxes = {t.name: t for t in doc.get("taxes")}
	for r in doc.get("item_wise_tax_details") or []:
		item, tax = by_name.get(r.item_row), taxes.get(r.tax_row)
		if not item or not tax or tax.get("category") == "Valuation" or _is_withholding(tax):
			continue
		sign = -1 if tax.get("add_deduct_tax") == "Deduct" else 1
		rate, amount = out.get(id(item), (0.0, 0.0))
		out[id(item)] = (rate + sign * flt(r.rate), amount + sign * flt(r.amount))
	if not out:  # tax rows present but no breakup yet: fall back to the simple On Net Total formula
		for item in doc.get("items"):
			item_map = json.loads(item.get("item_tax_rate") or "{}")
			rate = 0.0
			for tax in doc.get("taxes"):
				if tax.charge_type != "On Net Total" or tax.get("category") == "Valuation" or _is_withholding(tax):
					continue
				r = item_map.get(tax.account_head, tax.rate)
				if r == "N/A":
					continue
				rate += (-1 if tax.get("add_deduct_tax") == "Deduct" else 1) * flt(r)
			out[id(item)] = (rate, flt(item.net_amount) * rate / 100)
	return out


def _side(doctype: str) -> str:
	return "buying" if doctype in BUYING else "selling"


def _template_rate(template: str, side: str) -> float:
	rows = frappe.get_all("Item Tax Template Detail", {"parent": template}, ["tax_type", "tax_rate"])
	want = "input" if side == "buying" else "output"
	picked = [r for r in rows if want in (r.tax_type or "").lower()] or [
		r for r in rows if not any(k in (r.tax_type or "").lower() for k in ("input", "output"))
	] or rows
	igst = [flt(r.tax_rate) for r in picked if "igst" in (r.tax_type or "").lower()]
	if igst:  # CGST + SGST (intra-state) equals IGST (inter-state): show the GST rate once
		return max(igst)
	return sum(flt(r.tax_rate) for r in picked)


def _item_template(item_code: str, cache: dict) -> str | None:
	"""Item's own Item Tax row, else the nearest item group's (ERPNext's lookup order)."""
	tpl = frappe.db.get_value("Item Tax", {"parenttype": "Item", "parent": item_code}, "item_tax_template",
		order_by="idx asc")
	if tpl:
		return tpl
	group = frappe.db.get_value("Item", item_code, "item_group")
	while group:
		if group in cache:
			return cache[group]
		tpl = frappe.db.get_value("Item Tax", {"parenttype": "Item Group", "parent": group}, "item_tax_template",
			order_by="idx asc")
		if tpl:
			cache[group] = tpl
			return tpl
		group = frappe.db.get_value("Item Group", group, "parent_item_group")
	return None


def template_rates(item_codes, side: str, given: dict | None = None) -> dict:
	given, groups, rates, out = given or {}, {}, {}, {}
	for code in set(item_codes or []):
		tpl = given.get(code) or _item_template(code, groups)
		if tpl and tpl not in rates:
			rates[tpl] = _template_rate(tpl, side)
		out[code] = {"template": tpl, "rate": rates.get(tpl, 0.0) if tpl else 0.0}
	return out


@frappe.whitelist()
def item_tax_rates(items, doctype: str) -> dict:
	"""{item_code: {template, rate}} for the form's live Tax % column."""
	if isinstance(items, str):
		items = json.loads(items)
	if doctype not in DOCTYPES:
		frappe.throw(frappe._("Not supported for {0}").format(doctype))
	frappe.has_permission(doctype, "read", throw=True)
	return template_rates([i for i in items if i][:500], _side(doctype))
