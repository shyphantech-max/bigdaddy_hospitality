"""GST set-up on standard ERPNext (no India Compliance app): accounts, item tax templates per rate,
and in-state / out-of-state sales and purchase tax templates. Idempotent: anything that already
exists is left as it is.

    from bigdaddy_hospitality.migration.gst import setup_gst
    setup_gst(rates=[5, 18, 40])

An item's GST rate lives on the item (Item Tax Template "GST <rate>% - <abbr>"). The transaction
templates carry the GST accounts at 0%, and ERPNext applies each item's own rate to them.
"""

import frappe
from frappe.utils import flt

ACCOUNTS = ("Output Tax CGST", "Output Tax SGST", "Output Tax IGST", "Input Tax CGST", "Input Tax SGST", "Input Tax IGST")


def _abbr(company):
	return frappe.get_cached_value("Company", company, "abbr")


def _account(name, company):
	return f"{name} - {_abbr(company)}"


def item_tax_template_name(rate, company) -> str:
	return f"GST {flt(rate):g}% - {_abbr(company)}"


def setup_gst(company: str | None = None, rates=(5, 18, 40)) -> dict:
	company = company or frappe.defaults.get_global_default("company")
	abbr = _abbr(company)
	parent = frappe.db.get_value("Account", {"company": company, "account_name": "Duties and Taxes", "is_group": 1})
	if not parent:
		frappe.throw(f"No 'Duties and Taxes' group account in {company}")
	made = {"accounts": [], "item_tax_templates": [], "tax_templates": []}

	for acc in ACCOUNTS:
		if not frappe.db.exists("Account", _account(acc, company)):
			frappe.get_doc({"doctype": "Account", "account_name": acc, "parent_account": parent, "company": company,
				"account_type": "Tax", "is_group": 0}).insert()
			made["accounts"].append(_account(acc, company))

	for rate in rates:
		rate = flt(rate)
		name = item_tax_template_name(rate, company)
		if rate <= 0 or frappe.db.exists("Item Tax Template", name):
			continue
		half = rate / 2
		rows = [("Output Tax CGST", half), ("Output Tax SGST", half), ("Output Tax IGST", rate),
			("Input Tax CGST", half), ("Input Tax SGST", half), ("Input Tax IGST", rate)]
		frappe.get_doc({"doctype": "Item Tax Template", "title": f"GST {rate:g}%", "company": company,
			"taxes": [{"tax_type": _account(a, company), "tax_rate": r} for a, r in rows]}).insert()
		made["item_tax_templates"].append(name)

	def tax_template(doctype, title, accounts):
		if frappe.db.exists(doctype, f"{title} - {abbr}"):
			return
		frappe.get_doc({"doctype": doctype, "title": title, "company": company, "taxes": [
			{"charge_type": "On Net Total", "account_head": _account(a, company), "rate": 0,
				"description": a.replace("Output Tax ", "").replace("Input Tax ", "")} for a in accounts]}).insert()
		made["tax_templates"].append(f"{title} - {abbr}")

	tax_template("Sales Taxes and Charges Template", "GST In-State", ("Output Tax CGST", "Output Tax SGST"))
	tax_template("Sales Taxes and Charges Template", "GST Out-State", ("Output Tax IGST",))
	tax_template("Purchase Taxes and Charges Template", "GST In-State (Purchase)", ("Input Tax CGST", "Input Tax SGST"))
	tax_template("Purchase Taxes and Charges Template", "GST Out-State (Purchase)", ("Input Tax IGST",))
	return made


def gst_rate_from_zoho(row) -> float:
	"""The item's GST rate from a Zoho item row ("GST18" -> 18). 0 when not taxable or not set."""
	name = (row.get("Intra State Tax Name") or "").strip().upper()
	return flt(name[3:]) if name.startswith("GST") else 0.0


def apply_gst_to_items(csv_path: str, company: str | None = None, dry_run: int = 1) -> dict:
	"""Give items already imported from a Zoho export their GST item tax template (adds, never removes)."""
	import csv

	company = company or frappe.defaults.get_global_default("company")
	with open(csv_path, encoding="utf-8-sig") as f:
		rows = list(csv.DictReader(f))
	res = {"updated": 0, "already_set": 0, "zero_or_none": 0, "not_found": 0, "templates_missing": []}
	for r in rows:
		sku = r["SKU"].strip()
		if len(sku) <= 2:
			continue
		rate = gst_rate_from_zoho(r)
		if rate <= 0:
			res["zero_or_none"] += 1
			continue
		tpl = item_tax_template_name(rate, company)
		if not frappe.db.exists("Item Tax Template", tpl):
			res["templates_missing"].append(tpl)
			continue
		if not frappe.db.exists("Item", sku):
			res["not_found"] += 1
			continue
		item = frappe.get_doc("Item", sku)
		if any(t.item_tax_template == tpl for t in item.taxes):
			res["already_set"] += 1
			continue
		item.append("taxes", {"item_tax_template": tpl})
		item.save()
		res["updated"] += 1
	res["templates_missing"] = sorted(set(res["templates_missing"]))
	if int(dry_run):
		frappe.db.rollback()
	else:
		frappe.db.commit()
	return res
