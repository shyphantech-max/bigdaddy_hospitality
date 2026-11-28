"""Install hooks, branding and Big Daddy master data.

Master data comes from the public website bigdaddy.in (read 14 Nov 2026). Prices, inclusions and
outlet names must be confirmed by the client before go-live; every seeded record says so.
"""

import frappe
from frappe import _

from bigdaddy_hospitality.setup.custom_fields import make_custom_fields
from bigdaddy_hospitality.setup.permissions import ensure_cashier_permissions

ROLES = {
	"Big Daddy Manager": "Configures plans/outlets, issues complimentary passes, reverses redemptions",
	"Entry Desk": "Sells and issues guest passes, checks guests in",
	"Outlet Captain": "Redeems pass entitlements at restaurants, bars and lounges",
}

ASSET = "/assets/bigdaddy_hospitality/images"
BRAND = {
	"app_name": "Big Daddy ERP",
	"logo": f"{ASSET}/bd-logo-horizontal.png",
	"emblem": f"{ASSET}/bd-emblem.png",
	"favicon": f"{ASSET}/bd-favicon.png",
	"stacked": f"{ASSET}/bd-logo-stacked.png",
}

SOURCE_NOTE = "Seeded from bigdaddy.in on 14 Nov 2026 - confirm with Big Daddy before go-live."

# name, type, has its own stock (F&B)
OUTLETS = [
	("Aish-O-Rum Bar and Restaurant", "Restaurant", True, "Buffet and bar"),
	("High Tide Rooftop Restaurant", "Restaurant", True, "Rooftop restaurant with river view"),
	("Hazoor Sheesha Lounge", "Lounge", True, "Hookah lounge"),
	("Daddy's Club", "Members Lounge", True, "Members and high-roller lounge"),
	("Gaming Floor", "Gaming Floor", False, "Casino gaming across 3 levels"),
	("Kids Room", "Kids Zone", False, "Supervised kids section"),
	("Entry Desk", "Entry Desk", False, "Ticketing, ID/age verification and check-in"),
]

AISH = "Aish-O-Rum Bar and Restaurant"
HIGH_TIDE = "High Tide Rooftop Restaurant"

# plan, price, persons, inclusions [(benefit, outlet, unlimited, qty, voucher_value, description)]
PLANS = [
	(
		"Signature Combo",
		4000,
		1,
		[
			("Promotional Voucher", "Gaming Floor", 0, 1, 1000, "Promotional voucher worth INR 1,000"),
			("Buffet Dinner", AISH, 0, 1, 0, "Buffet dinner"),
			("House Brand Drinks", None, 1, 0, 0, "House brand drinks (alcoholic and non-alcoholic)"),
			("Live Entertainment", None, 1, 0, 0, "Live entertainment"),
		],
	),
	(
		"Premium Combo",
		5000,
		1,
		[
			("Snacks", None, 1, 0, 0, "Snacks"),
			("Buffet Dinner", None, 0, 1, 0, "Buffet dinner"),
			("Premium Drinks", None, 1, 0, 0, "Premium drinks"),
			("House Brand Drinks", None, 1, 0, 0, "House brand drinks (alcoholic and non-alcoholic)"),
			("Lounge Access", HIGH_TIDE, 0, 1, 0, "Exclusive 'High Tide' access"),
		],
	),
	(
		"VIP Combo",
		6000,
		1,
		[
			("Imported Drinks", None, 1, 0, 0, "Imported drinks"),
			("Premium Drinks", None, 1, 0, 0, "Premium drinks"),
			("House Brand Drinks", None, 1, 0, 0, "House brand drinks (alcoholic and non-alcoholic)"),
		],
	),
	(
		"Poker Tournament (Couple)",
		10000,
		2,
		[
			("Tournament Entry", "Gaming Floor", 0, 2, 0, "Poker tournament entry for 2"),
			("Promotional Voucher", "Gaming Floor", 0, 1, 2000, "Promotional voucher worth INR 2,000"),
		],
	),
]


# ---- hooks ------------------------------------------------------------------------------------


def before_install():
	create_roles()


def after_install():
	create_roles()
	make_custom_fields()
	ensure_cashier_permissions()
	from bigdaddy_hospitality.setup.permissions import grant_address_read

	grant_address_read()
	from bigdaddy_hospitality.setup.permissions import grant_department_read

	grant_department_read()
	apply_branding()


def after_migrate():
	create_roles()
	make_custom_fields()
	ensure_cashier_permissions()
	if frappe.db.exists("Company", {}):
		from bigdaddy_hospitality.setup.dashboard import setup_management_dashboard

		setup_management_dashboard()  # creates only what is missing; UI edits are kept
		from bigdaddy_hospitality.setup.dashboard import setup_home_profiles

		setup_home_profiles()
	from bigdaddy_hospitality.setup.print_styles import apply_print_styles

	apply_print_styles()  # print tables fit the page + signatures; desk edits to the letterhead are kept
	from bigdaddy_hospitality.setup.inventory_links import (add_inventory_report_links, add_location_link,
		hide_duplicate_dashboard_links, rename_sidebar_links, rename_sidebar_titles, add_comparison_link,
		arrange_procurement_sidebar)

	add_inventory_report_links()  # Issue Register under Inventory > Reports
	rename_sidebar_links()
	add_location_link()
	hide_duplicate_dashboard_links()
	rename_sidebar_titles()
	add_comparison_link()
	arrange_procurement_sidebar()
	from bigdaddy_hospitality.setup.purchase_setup import apply_purchase_ui

	apply_purchase_ui()  # item name column on PO/GRN/bill lines, supplier optional on receipts


def create_roles():
	for role, desc in ROLES.items():
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1, "description": desc}).insert(
				ignore_permissions=True
			)


def apply_branding():
	"""Idempotent. Re-run with: bench --site <site> execute bigdaddy_hospitality.setup.install.apply_branding"""
	ws = frappe.get_single("Website Settings")
	ws.app_name = BRAND["app_name"]
	ws.app_logo = BRAND["logo"]
	ws.splash_image = BRAND["emblem"]
	ws.favicon = BRAND["favicon"]
	ws.footer_logo = BRAND["logo"]
	ws.brand_html = f'<img src="{BRAND["logo"]}" alt="Big Daddy" style="max-height:32px">'
	ws.save(ignore_permissions=True)

	nb = frappe.get_single("Navbar Settings")
	nb.app_logo = BRAND["emblem"]
	nb.save(ignore_permissions=True)

	frappe.db.set_single_value("System Settings", "app_name", BRAND["app_name"])

	if not frappe.db.exists("Letter Head", "Big Daddy"):
		frappe.get_doc(
			{
				"doctype": "Letter Head",
				"letter_head_name": "Big Daddy",
				"source": "Image",
				"image": BRAND["logo"],
				"image_height": 60,
				"align": "Left",
				"is_default": 1,
				"footer_source": "HTML",
				"footer": '<div style="text-align:center;font-size:9px;color:#666">Big Daddy Casino, Goa '
				"&middot; A unit of Golden Globe Hotels Private Limited</div>",
			}
		).insert(ignore_permissions=True)
	frappe.clear_cache()


# ---- master data --------------------------------------------------------------------------------


def setup_big_daddy(company: str):
	"""Idempotent seed of outlets, warehouses, cost centres, package items, prices and plans.

	bench --site <site> execute bigdaddy_hospitality.setup.install.setup_big_daddy --kwargs '{"company": "..."}'
	"""
	if not frappe.db.exists("Company", company):
		frappe.throw(_("Company {0} not found").format(company))
	abbr = frappe.db.get_value("Company", company, "abbr")

	_ensure("Customer", "Walk-in Guest", customer_name="Walk-in Guest", customer_type="Individual",
		customer_group=_leaf("Customer Group", "Individual"), territory=_leaf("Territory", "India"))
	_ensure("Item Group", "Entry Packages", item_group_name="Entry Packages", parent_item_group="All Item Groups")

	wh_parent = frappe.db.get_value("Warehouse", {"company": company, "is_group": 1, "parent_warehouse": ["is", "not set"]})
	cc_parent = frappe.db.get_value("Cost Center", {"company": company, "is_group": 1, "parent_cost_center": ["is", "not set"]})

	for name, otype, has_stock, desc in OUTLETS:
		warehouse = None
		if has_stock:
			warehouse = f"{name} - {abbr}"
			_ensure("Warehouse", warehouse, warehouse_name=name, company=company, parent_warehouse=wh_parent)
		cost_center = f"{name} - {abbr}"
		_ensure("Cost Center", cost_center, cost_center_name=name, company=company, parent_cost_center=cc_parent)
		_ensure("Outlet", name, outlet_name=name, outlet_type=otype, company=company, warehouse=warehouse,
			cost_center=cost_center, description=f"{desc}. {SOURCE_NOTE}")

	price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list") or "Standard Selling"
	for plan, rate, persons, inclusions in PLANS:
		item_code = f"PKG-{plan.upper().replace(' ', '-').replace('(', '').replace(')', '')}"
		_ensure("Item", item_code, item_code=item_code, item_name=f"{plan} Entry Package", item_group="Entry Packages",
			stock_uom="Nos", is_stock_item=0, is_sales_item=1, is_purchase_item=0, include_item_in_manufacturing=0,
			description=f"{plan} - INR {rate:,}. {SOURCE_NOTE}")
		if not frappe.db.exists("Item Price", {"item_code": item_code, "price_list": price_list}):
			frappe.get_doc({"doctype": "Item Price", "item_code": item_code, "price_list": price_list,
				"price_list_rate": rate}).insert(ignore_permissions=True)
		_ensure("Package Plan", plan, plan_name=plan, company=company, item=item_code, rate=rate,
			persons_per_pass=persons, minimum_age=21, valid_for_days=1, notes=SOURCE_NOTE,
			inclusions=[{"benefit": b, "outlet": o, "unlimited": u, "quantity": q, "voucher_value": v, "description": d}
				for b, o, u, q, v, d in inclusions])
	frappe.db.commit()
	return "ok"


def _ensure(doctype, name, **fields):
	if frappe.db.exists(doctype, name):
		return frappe.get_doc(doctype, name)
	doc = frappe.get_doc({"doctype": doctype, **fields})
	# parties may be named by series (CUST-/SUP-): keep these masters at their fixed, linked names
	doc.insert(ignore_permissions=True, set_name=name if doctype in ("Customer", "Supplier") else None)
	return doc


def _leaf(doctype, preferred):
	if frappe.db.get_value(doctype, preferred, "is_group") == 0:
		return preferred
	return frappe.get_all(doctype, {"is_group": 0}, pluck="name", limit=1)[0]
