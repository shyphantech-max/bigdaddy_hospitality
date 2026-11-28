"""Import an item export from Zoho Inventory into ERPNext (Item, Item Group, UOM, Item Price).

Everything is written through normal document inserts, so ERPNext's own validations, naming and
permissions apply exactly as if the items were entered on screen. Re-running is safe: an item whose
code (the Zoho SKU) already exists is skipped, never overwritten.

    from bigdaddy_hospitality.migration.zoho_items import import_items
    import_items("/path/Item_10_Part_1.csv", dry_run=1)   # validates everything, then rolls back
    import_items("/path/Item_10_Part_1.csv", dry_run=0)   # writes and commits

Opening stock is deliberately not posted here (it needs warehouses and valuation confirmed).
"""

import csv
import re
from collections import Counter, defaultdict

import frappe
from frappe.utils import flt

# Zoho unit name (upper case) -> ERPNext UOM, and whether quantities must be whole numbers
UOM_MAP = {
	"BOTTLE": ("Bottle", 1), "BOTTLES": ("Bottle", 1), "BTL": ("Bottle", 1), "BTLS": ("Bottle", 1),
	"LITRE": ("Litre", 0), "L": ("Litre", 0), "LTR": ("Litre", 0),
	"MILLI LITRE": ("Millilitre", 0), "ML": ("Millilitre", 0),
	"KILOGRAMS": ("Kg", 0), "KG": ("Kg", 0),
	"NOS": ("Nos", 1), "NO": ("Nos", 1), "PIECES": ("Nos", 1), "PCS": ("Nos", 1),
	"GRAMS": ("Gram", 0), "G": ("Gram", 0),
	"CAN": ("Can", 1), "TIN": ("Tin", 1), "JAR": ("Jar", 1), "ROLL": ("Roll", 1),
	"PKT": ("Packet", 1), "CASE": ("Case", 1),
}
VALUATION = {"wac": "Moving Average", "fifo": "FIFO"}
GROUP_ROOT = "All Item Groups"
ALCOHOL_TAX_TEMPLATE = "Goa State VAT - Alcohol"  # + " - <company abbr>"


def _money(v):
	return flt(str(v or "").replace("INR", "").replace(",", "").strip())


def _qty(v):
	return flt(str(v or "").strip())


def _true(v):
	return str(v or "").strip().lower() == "true"


def _uom(name):
	return UOM_MAP.get(str(name or "").strip().upper(), (None, 0))[0]


def _is_header(row):
	"""Zoho item-group header rows carry a 1-2 digit SKU and are not real products."""
	return len(row["SKU"].strip()) <= 2


def _pack(row, stock_uom):
	"""Parse Zoho's unit group ("24 Btl Case", "750 ml Bottle", "1 Litre Can") into (uom, factor)."""
	m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(.*?)\s*$", row["Unit Group Name"] or "")
	if not m:
		return None
	n, rest = flt(m.group(1)), m.group(2).split()
	if not rest or n <= 0:
		return None
	container = _uom(rest[-1]) or ("Case" if rest[-1].lower() == "case" else None)
	inner = _uom(rest[0]) if len(rest) > 1 else None
	if inner == "Litre" and stock_uom == "Millilitre":
		n *= 1000
	if inner == "Millilitre" and stock_uom == "Litre":
		n /= 1000
	if container == stock_uom:
		container = "Case"  # "12 Bottle" on a bottle item = a case of 12
	if not container or container == stock_uom:
		return None
	return container, n


def _build_groups(rows, report):
	"""Item Group tree from Zoho categories. Returns {row index: item group}."""
	parents = {r["Parent Category"].strip() for r in rows if r["Parent Category"].strip()}
	leaf_of = {}
	for i, r in enumerate(rows):
		cat = r["Category Name"].strip()
		leaf_of[i] = cat or None
	# categories left blank: use the most common category of the same 3-digit SKU series
	series = defaultdict(Counter)
	for i, r in enumerate(rows):
		if leaf_of[i] and not _is_header(r):
			series[r["SKU"].strip()[:3]][leaf_of[i]] += 1
	header_names = {re.sub(r"\s+", " ", r["Item Name"]).strip() for r in rows if _is_header(r)}
	for i, r in enumerate(rows):
		if not leaf_of[i] and not _is_header(r):
			guess = series[r["SKU"].strip()[:3]].most_common(1)
			product = re.sub(r"\s+", " ", r["Product Name"]).strip()
			if guess:
				leaf_of[i] = guess[0][0]
				report["group_from_sku_series"] += 1
			elif product in header_names:
				# Zoho group header such as "Fish & Seafood - KG": the group is the name without the unit
				leaf_of[i] = re.sub(r"\s*-\s*[A-Za-z]+\s*$", "", product).strip() or product
				report["group_from_zoho_header"] += 1
			else:
				leaf_of[i] = "Uncategorised (Zoho)"
				report["group_uncategorised"] += 1
	parent_of = {}
	for r in rows:
		cat, par = r["Category Name"].strip(), r["Parent Category"].strip()
		if cat and par and cat != par:
			parent_of.setdefault(cat, par)
	for p in parents:
		parent_of.setdefault(p, GROUP_ROOT)
	# a category that is also a parent cannot hold items in ERPNext: its own items go to "<name> - Others"
	group_of = {}
	for i, cat in leaf_of.items():
		if cat in parents:
			other = f"{cat} - Others"
			parent_of.setdefault(other, cat)
			group_of[i] = other
		else:
			group_of[i] = cat
			parent_of.setdefault(cat, GROUP_ROOT)
	return group_of, parent_of, parents


def _ensure_group(name, parent_of, parents, created, notes=None):
	if frappe.db.exists("Item Group", name):
		return
	parent = parent_of.get(name) or GROUP_ROOT
	if parent != GROUP_ROOT:
		_ensure_group(parent, parent_of, parents, created, notes)
		if not frappe.db.get_value("Item Group", parent, "is_group"):
			# an earlier file made the parent a leaf; it becomes a group only while it holds no items
			if frappe.db.count("Item", {"item_group": parent}):
				if notes is not None:
					notes.append(f"'{name}' placed at top level: its Zoho parent '{parent}' already holds items")
				parent = GROUP_ROOT
			else:
				frappe.db.set_value("Item Group", parent, "is_group", 1)
	frappe.get_doc({"doctype": "Item Group", "item_group_name": name, "parent_item_group": parent,
		"is_group": 1 if name in parents else 0}).insert()
	created.append(name)


def _ensure_uom(name, whole, created):
	if name and not frappe.db.exists("UOM", name):
		frappe.get_doc({"doctype": "UOM", "uom_name": name, "must_be_whole_number": whole}).insert()
		created.append(name)


def import_items(csv_path: str, company: str | None = None, dry_run: int = 1, report_path: str | None = None) -> dict:
	frappe.only_for("System Manager") if frappe.session.user != "Administrator" else None
	company = company or frappe.defaults.get_global_default("company")
	abbr = frappe.get_cached_value("Company", company, "abbr")
	income = frappe.get_cached_value("Company", company, "default_income_account")
	expense = frappe.get_cached_value("Company", company, "default_expense_account")
	vat_tpl = f"{ALCOHOL_TAX_TEMPLATE} - {abbr}"
	vat_tpl = vat_tpl if frappe.db.exists("Item Tax Template", vat_tpl) else None

	with open(csv_path, encoding="utf-8-sig") as f:
		rows = list(csv.DictReader(f))
	report = Counter()
	lines, notes = [], []
	group_of, parent_of, parents = _build_groups(rows, report)
	groups_created, uoms_created = [], []
	gst = Counter()

	for name, whole in {v for v in UOM_MAP.values()}:
		if any(_uom(r["Unit Name"]) == name or _uom(r["Default Purchase Unit Name"]) == name
				or _uom(r["Default Sales Unit Name"]) == name for r in rows) or name == "Case":
			_ensure_uom(name, whole, uoms_created)

	from bigdaddy_hospitality.migration.gst import gst_rate_from_zoho, item_tax_template_name

	created_now = set()
	for i, r in enumerate(rows):
		sku, name = r["SKU"].strip(), re.sub(r"\s+", " ", r["Item Name"]).strip()
		if _is_header(r):
			report["skipped_group_header"] += 1
			lines.append((sku, name, "skipped", "Zoho item-group header row (becomes an item group)"))
			continue
		if sku in created_now:
			report["duplicate_location_row"] += 1
			lines.append((sku, name, "skipped", f"same item again for location {r['Location Name']!r} (Zoho lists one row per location)"))
			continue
		if frappe.db.exists("Item", sku):
			report["skipped_existing"] += 1
			lines.append((sku, name, "skipped", "item code already exists - not overwritten"))
			continue
		stock_uom = _uom(r["Unit Name"]) or _uom(r["Unit"])
		if not stock_uom:
			report["error"] += 1
			lines.append((sku, name, "error", f"unknown unit {r['Unit Name']!r}"))
			continue
		group = group_of[i]
		_ensure_group(group, parent_of, parents, groups_created, notes)

		uoms = []
		pack = _pack(r, stock_uom)
		if pack:
			uoms.append({"uom": pack[0], "conversion_factor": pack[1]})
		factor = {stock_uom: 1, **({pack[0]: pack[1]} if pack else {})}
		sales_uom = _uom(r["Default Sales Unit Name"])
		purchase_uom = _uom(r["Default Purchase Unit Name"])
		sales_uom = sales_uom if sales_uom in factor else stock_uom
		purchase_uom = purchase_uom if purchase_uom in factor else stock_uom

		alcohol = not _true(r["Taxable"]) and r["Exemption Reason"].strip().upper() == "NOT TAXABLE"
		gst_rate = 0 if alcohol else gst_rate_from_zoho(r)
		gst_tpl = item_tax_template_name(gst_rate, company) if gst_rate > 0 else None
		if gst_tpl and not frappe.db.exists("Item Tax Template", gst_tpl):
			gst["missing template " + gst_tpl] += 1
			gst_tpl = None
		gst[f"GST {gst_rate:g}%" if gst_tpl else ("alcohol (VAT)" if alcohol else "GST 0% / not set")] += 1
		brand = (r.get("Brand") or "").strip()
		if brand and not frappe.db.exists("Brand", brand):
			frappe.get_doc({"doctype": "Brand", "brand": brand}).insert()
			report["brands_created"] += 1
		buy = _money(r["Purchase Price"])
		sell = _money(r["Selling Price"])
		if sell and abs(sell - buy) < 0.005:
			# Zoho fills "Selling Price" with the cost per purchase unit; that is not a menu price
			report["selling_price_equal_to_cost_skipped"] += 1
			sell = 0
		desc = (r["Sales Description"] or r["Purchase Description"] or "").strip()

		item = frappe.get_doc({
			"doctype": "Item",
			"item_code": sku,
			"item_name": name,
			"description": desc or name,
			"item_group": group,
			"stock_uom": stock_uom,
			"is_stock_item": 1 if _true(r["Track Inventory"]) else 0,
			"is_sales_item": 1 if _true(r["Sellable"]) else 0,
			"is_purchase_item": 1 if _true(r["Purchasable"]) else 0,
			"valuation_method": VALUATION.get(r["Inventory Valuation Method"].strip().lower(), ""),
			"valuation_rate": round(buy / factor.get(purchase_uom, 1), 4) if buy else 0,
			"sales_uom": sales_uom if sales_uom != stock_uom else None,
			"purchase_uom": purchase_uom if purchase_uom != stock_uom else None,
			"uoms": uoms,
			"item_defaults": [{"company": company, "income_account": income, "expense_account": expense}],
			"brand": brand or None,
			"taxes": ([{"item_tax_template": vat_tpl}] if alcohol and vat_tpl else [])
				+ ([{"item_tax_template": gst_tpl}] if gst_tpl else []),
			"disabled": 0 if r["Status"].strip() == "Active" else 1,
		})
		item.insert()
		created_now.add(sku)
		report["items_created"] += 1
		if alcohol and vat_tpl:
			report["alcohol_vat_template"] += 1

		for price_list, rate, uom in (("Standard Selling", sell, sales_uom), ("Standard Buying", buy, purchase_uom)):
			if rate and frappe.db.exists("Price List", price_list) and not frappe.db.exists(
					"Item Price", {"item_code": sku, "price_list": price_list, "uom": uom}):
				frappe.get_doc({"doctype": "Item Price", "item_code": sku, "price_list": price_list,
					"uom": uom, "price_list_rate": rate}).insert()
				report["prices_" + ("selling" if "Selling" in price_list else "buying")] += 1
		zoho_cat = r["Category Name"].strip()
		note = []
		if not zoho_cat:
			note.append("group from SKU series")
		if pack:
			note.append(f"1 {pack[0]} = {pack[1]:g} {stock_uom}")
		if _qty(r["Stock On Hand"]):
			note.append(f"Zoho stock on hand {_qty(r['Stock On Hand']):g} at {r['Location Name'] or 'no location'} (not posted)")
		lines.append((sku, name, "created", f"{group}; " + "; ".join(note)))

	food_in_tobacco = [r["SKU"].strip() for r in rows if r["SKU"].strip().startswith("80")
		and "TOBAC" in r["Category Name"].upper() and not _is_header(r)]
	if food_in_tobacco:
		notes.append(f"{len(food_in_tobacco)} food/bakery SKUs are filed under a tobacco category in Zoho "
			f"(kept as given): {', '.join(food_in_tobacco[:8])}{' ...' if len(food_in_tobacco) > 8 else ''}")
	vendors = sorted({r["Preferred Vendor"].strip() for r in rows if (r.get("Preferred Vendor") or "").strip()})
	if vendors:
		notes.append(f"preferred vendors in Zoho not linked (no such Supplier yet): {vendors}")
	result = {"dry_run": int(dry_run), "rows": len(rows), **report, "item_groups_created": groups_created,
		"uoms_created": uoms_created, "tax": dict(gst), "notes": notes,
		"stock_rows_not_posted": sum(1 for r in rows if _qty(r["Stock On Hand"]) and not _is_header(r))}
	if report_path:
		with open(report_path, "w", newline="") as f:
			w = csv.writer(f)
			w.writerow(["SKU", "Item Name", "Action", "Detail"])
			w.writerows(lines)
	if int(dry_run):
		frappe.db.rollback()
	else:
		frappe.db.commit()
	return result
