"""Buying setup: party IDs, PO approval workflow, TDS/TCS masters, receipt supplier, UI properties.

	bench --site <site> execute bigdaddy_hospitality.setup.purchase_setup.setup_purchase \
		--kwargs '{"company": "<Company>"}'

Create-only and idempotent. TDS rates/thresholds below follow the Income-tax Act as understood on
15 Nov 2026 and MUST be confirmed by the accountant before go-live (edit them in Tax Withholding Category).
"""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.utils import getdate, nowdate

from bigdaddy_hospitality.setup.operations import _account

WORKFLOW = "BD Purchase Order Approval"
RECEIPT_SUPPLIER = "Cash / Unregistered Supplier"
CHECK_NOTE = "Starting point - confirm rate and threshold with the accountant before go-live."

# name, rate %, single-bill threshold, yearly threshold
TDS_CATEGORIES = [
	("194C - Contractor (Company / Firm)", 2, 30000, 100000),
	("194C - Contractor (Individual / HUF)", 1, 30000, 100000),
	("194J - Professional Fees", 10, 50000, 0),
	("194J - Technical Services", 2, 50000, 0),
	("194I - Rent (Land / Building)", 10, 50000, 0),
	("194I - Rent (Plant / Machinery)", 2, 50000, 0),
	("194H - Commission / Brokerage", 2, 20000, 0),
	("194Q - Purchase of Goods", 0.1, 0, 5000000),
]


def setup_purchase(company: str) -> dict:
	out = {"naming": setup_party_naming(), "workflow": setup_po_workflow()}
	out["accounts"] = setup_withholding_accounts(company)
	out["tds_categories"] = setup_tds_categories(company, out["accounts"]["tds"])
	out["receipt_supplier"] = setup_receipt_supplier()
	out["accounts_po_read"] = grant_accounts_po_read()
	apply_purchase_ui()
	frappe.db.commit()
	return out


def setup_party_naming():
	"""New customers and suppliers get series IDs (CUST-/SUP-); existing records keep their names."""
	for single, field in (("Selling Settings", "cust_master_name"), ("Buying Settings", "supp_master_name")):
		doc = frappe.get_single(single)
		if doc.get(field) != "Naming Series":
			doc.set(field, "Naming Series")
			doc.flags.ignore_permissions = True
			doc.save()
	return {"customer": frappe.db.get_single_value("Selling Settings", "cust_master_name"),
		"supplier": frappe.db.get_single_value("Buying Settings", "supp_master_name")}


def setup_po_workflow():
	for state, style in (("Draft", ""), ("Pending Approval", "Warning"), ("Approved", "Success"),
			("Rejected", "Danger"), ("Cancelled", "Inverse")):
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(
				ignore_permissions=True)
	for action in ("Send for Approval", "Approve", "Reject", "Revise", "Cancel"):
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True)
	if frappe.db.exists("Workflow", WORKFLOW):
		return WORKFLOW  # keep any changes made in the desk
	wf = frappe.new_doc("Workflow")
	wf.update({"workflow_name": WORKFLOW, "document_type": "Purchase Order", "is_active": 1,
		"override_status": 0,  # keep ERPNext's To Receive and Bill / Completed statuses
		"send_email_alert": 0, "workflow_state_field": "workflow_state"})
	wf.set("states", [
		{"state": "Draft", "doc_status": "0", "allow_edit": "Purchase User"},
		{"state": "Pending Approval", "doc_status": "0", "allow_edit": "Purchase Manager"},
		{"state": "Rejected", "doc_status": "0", "allow_edit": "Purchase User"},
		{"state": "Approved", "doc_status": "1", "allow_edit": "Purchase Manager"},
		{"state": "Cancelled", "doc_status": "2", "allow_edit": "Purchase Manager"},
	])
	t = lambda s, a, n, role, self_ok=1: {"state": s, "action": a, "next_state": n, "allowed": role,
		"allow_self_approval": self_ok}
	wf.set("transitions", [
		t("Draft", "Send for Approval", "Pending Approval", "Purchase User"),
		t("Pending Approval", "Approve", "Approved", "Purchase Manager"),  # own POs too (client, 28 Nov)
		t("Pending Approval", "Reject", "Rejected", "Purchase Manager"),
		t("Rejected", "Revise", "Draft", "Purchase User"),
		t("Approved", "Cancel", "Cancelled", "Purchase Manager"),
	])
	wf.insert(ignore_permissions=True)
	return WORKFLOW


def setup_withholding_accounts(company):
	abbr = frappe.db.get_value("Company", company, "abbr")
	tds = _account(company, "TDS Payable", f"Duties and Taxes - {abbr}", "Tax")
	tcs_parent = f"Tax Assets - {abbr}" if frappe.db.exists("Account", f"Tax Assets - {abbr}") else f"Current Assets - {abbr}"
	tcs = _account(company, "TCS Receivable", tcs_parent, "Tax")
	return {"tds": tds, "tcs": tcs}


def _fiscal_year_dates(company):
	from erpnext.accounts.utils import get_fiscal_year

	fy = get_fiscal_year(nowdate(), company=company, as_dict=True)
	return getdate(fy.year_start_date), getdate(fy.year_end_date)


def setup_tds_categories(company, account):
	start, end = _fiscal_year_dates(company)
	made = []
	for name, rate, single, cumulative in TDS_CATEGORIES:
		if frappe.db.exists("Tax Withholding Category", name):
			continue
		doc = frappe.get_doc({"doctype": "Tax Withholding Category", "name": name, "category_name": name,
			"tax_deduction_basis": "Net Total",
			"rates": [{"from_date": start, "to_date": end, "tax_withholding_rate": rate,
				"single_threshold": single, "cumulative_threshold": cumulative}],
			"accounts": [{"company": company, "account": account}]})
		doc.insert(ignore_permissions=True)
		made.append(name)
	return made


def setup_receipt_supplier():
	settings = frappe.get_single("Buying Settings")
	name = settings.get("bd_receipt_supplier") or frappe.db.get_value("Supplier", {"supplier_name": RECEIPT_SUPPLIER})
	if not name:
		group = frappe.db.get_value("Supplier Group", {"is_group": 0}) or "All Supplier Groups"
		doc = frappe.get_doc({"doctype": "Supplier", "supplier_name": RECEIPT_SUPPLIER, "supplier_group": group,
			"supplier_type": "Company", "bd_gst_category": "Unregistered",
			"supplier_details": "Used for Purchase Receipts saved without a supplier (cash / walk-in purchases)."})
		doc.insert(ignore_permissions=True)
		name = doc.name
	frappe.db.set_single_value("Buying Settings", {"bd_receipt_supplier": name, "bd_pr_supplier_optional": 1})
	return name


def grant_accounts_po_read():
	"""Accounts can open (view / print) Purchase Orders so they can use Bill on the order.
	Read-only: no create, edit, submit or approval rights. Approved by the client on 15 Nov 2026."""
	from bigdaddy_hospitality.setup.operations import _grant

	for role in ("Accounts User", "Accounts Manager"):
		if not frappe.db.get_value("Custom DocPerm", {"parent": "Purchase Order", "role": role, "permlevel": 0}, "read"):
			_grant("Purchase Order", role, ("read", "print", "report"))
	frappe.clear_cache(doctype="Purchase Order")
	return ["Accounts User", "Accounts Manager"]


ITEM_TABLES = ("Material Request Item", "Supplier Quotation Item", "Purchase Order Item", "Purchase Receipt Item",
	"Purchase Invoice Item", "Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item",
	"POS Invoice Item", "Stock Entry Detail")


def _item_name_first(doctype):
	"""Field order with Item Name just before Item Code (keeps any other ordering already saved)."""
	import json

	frappe.clear_cache(doctype=doctype)
	order = [f.fieldname for f in frappe.get_meta(doctype).fields]
	if "item_name" not in order or "item_code" not in order or order.index("item_name") < order.index("item_code"):
		return False
	order.remove("item_name")
	order.insert(order.index("item_code"), "item_name")
	make_property_setter(doctype, None, "field_order", json.dumps(order), "Data", for_doctype=True,
		validate_fields_for_doctype=False)
	return True


def po_header_layout():
	"""Purchase Order header in three balanced columns (client request 27 Nov 2026):
	Supplier | Reference # | Department  -  Date | Required By | Prepared By  -  Company | Is Subcontracted."""
	import json

	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	# layout-only breaks for the Tax Summary (no data)
	create_custom_fields({"Purchase Order": [
		dict(fieldname="bd_tax_col2", fieldtype="Column Break", insert_after="bd_total_igst"),
		dict(fieldname="bd_delivery_section", label="Shipping and Incoterm", fieldtype="Section Break",
			insert_after="bd_net_payable", collapsible=0),
	]}, update=True)
	frappe.clear_cache(doctype="Purchase Order")
	order = [f.fieldname for f in frappe.get_meta("Purchase Order").fields]
	original = list(order)
	# Tax Summary: VAT, CGST | SGST, IGST | TDS / TCS; then Shipping Rule | Incoterm (client request 27 Nov 2026)
	segment = ["bd_total_vat", "bd_total_cgst", "bd_withholding_col", "bd_total_sgst", "bd_total_igst", "bd_tax_col2",
		"bd_tds_tcs", "bd_tds_category", "bd_tcs_rate", "bd_tds_tcs_amount", "bd_net_payable", "bd_delivery_section",
		"shipping_rule", "column_break_50", "incoterm", "named_place"]
	if "bd_withholding_section" in order and all(f in order for f in segment):
		for f in segment:
			order.remove(f)
		at = order.index("bd_withholding_section") + 1
		order[at:at] = segment
	moves = [("bd_reference", "order_confirmation_no"), ("bd_department", "order_confirmation_no"),
		("schedule_date", "bd_prepared_by"),
	]
	for field, before in moves:
		if field in order and before in order:
			order.remove(field)
			order.insert(order.index(before), field)
	if order != original:
		make_property_setter("Purchase Order", None, "field_order", json.dumps(order), "Data", for_doctype=True,
			validate_fields_for_doctype=False)
	if frappe.get_meta("Purchase Order").has_field("bd_reference"):  # hint inside the box keeps the rows aligned
		make_property_setter("Purchase Order", "bd_reference", "placeholder", "Quotation / supplier ref.",
			"Data", validate_fields_for_doctype=False)
		make_property_setter("Purchase Order", "bd_reference", "description", "", "Text", validate_fields_for_doctype=False)
	if frappe.get_meta("Purchase Order").has_field("bd_tds_tcs"):  # short note keeps the three columns even
		make_property_setter("Purchase Order", "bd_tds_tcs", "description",
			"TDS is deducted on the Purchase Bill; TCS is added to this order.", "Text", validate_fields_for_doctype=False)
	frappe.clear_cache(doctype="Purchase Order")
	i = order.index("bd_withholding_section") if "bd_withholding_section" in order else 0
	return order[i: i + 18]


def apply_purchase_ui():
	"""Property setters (safe to re-run on every migrate)."""
	po_header_layout()
	# Item Name shown before Item Code on every item table (grid column and row form)
	for child in ITEM_TABLES:
		make_property_setter(child, "item_name", "in_list_view", 1, "Check", validate_fields_for_doctype=False)
		make_property_setter(child, "item_name", "columns", 2, "Int", validate_fields_for_doctype=False)
		_item_name_first(child)
	# expense / stock account visible as a grid column on order and bill lines
	for child in ("Purchase Order Item", "Purchase Invoice Item"):
		make_property_setter(child, "expense_account", "in_list_view", 1, "Check", validate_fields_for_doctype=False)
		make_property_setter(child, "expense_account", "columns", 2, "Int", validate_fields_for_doctype=False)
	# Purchase Receipt details: Reference # is the one reference field (supplier delivery note hidden, data kept)
	make_property_setter("Purchase Receipt", "supplier_delivery_note", "hidden", 1, "Check",
		validate_fields_for_doctype=False)
	if frappe.db.exists("Print Format", "Big Daddy GRN"):
		make_property_setter("Purchase Receipt", None, "default_print_format", "Big Daddy GRN", "Data",
			for_doctype=True, validate_fields_for_doctype=False)
	# Supplier optional on Purchase Receipt; the server fills the fallback supplier (overrides/purchase.py)
	make_property_setter("Purchase Receipt", "supplier", "reqd", 0, "Check", validate_fields_for_doctype=False)
	make_property_setter("Purchase Receipt", "supplier", "description",
		"Optional: leave blank for cash / walk-in purchases (Buying Settings decides the supplier used)", "Small Text",
		validate_fields_for_doctype=False)


# ---- GST / VAT tax rules (fixes 18% GST items being charged 72%) ---------------------------------
# ERPNext India pattern: Item Tax Templates hold every GST account with its rate; the document's tax
# rows decide which of them apply (default rule = in-state; out-state by supplier GSTIN state). With
# "Add taxes from Item Tax Template" on, ERPNext instead adds ALL template accounts (input + output,
# CGST + SGST + IGST), which is what produced 72%.
IN_STATE, OUT_STATE = "In-State", "Out-State"


def _template(doctype, title, company, rows):
	abbr = frappe.db.get_value("Company", company, "abbr")
	name = f"{title} - {abbr}"
	if not frappe.db.exists(doctype, name):
		rows = [(a, d) for a, d in rows if frappe.db.exists("Account", f"{a} - {abbr}")]  # sites without GST accounts
		if not rows:
			return None
		frappe.get_doc({"doctype": doctype, "title": title, "company": company,
			"taxes": [{"charge_type": "On Net Total", "account_head": f"{acct} - {abbr}", "description": desc,
				"rate": 0, **({"category": "Total", "add_deduct_tax": "Add"} if doctype.startswith("Purchase") else {})}
				for acct, desc in rows]}).insert(ignore_permissions=True)
	return name


def _rule(tax_type, template_field, template, company, category=None, rule_name=None):
	filters = {"tax_type": tax_type, "company": company, "tax_category": category or ["is", "not set"]}
	existing = frappe.db.get_value("Tax Rule", filters, "name")
	if existing:
		frappe.db.set_value("Tax Rule", existing, template_field, template)
		return existing
	return frappe.get_doc({"doctype": "Tax Rule", "tax_type": tax_type, "company": company,
		"tax_category": category, template_field: template, "priority": 1}).insert(ignore_permissions=True).name


def fix_gst_tax_setup(company: str) -> dict:
	p_in = _template("Purchase Taxes and Charges Template", "In-State VAT and GST (Purchase)", company,
		[("Goa State VAT", "Goa State VAT"), ("Input Tax CGST", "CGST"), ("Input Tax SGST", "SGST")])
	s_in = _template("Sales Taxes and Charges Template", "In-State VAT and GST", company,
		[("Goa State VAT", "Goa State VAT"), ("Output Tax CGST", "CGST"), ("Output Tax SGST", "SGST")])
	abbr = frappe.db.get_value("Company", company, "abbr")
	p_out, s_out = f"GST Out-State (Purchase) - {abbr}", f"GST Out-State - {abbr}"
	P, S = "Purchase Taxes and Charges Template", "Sales Taxes and Charges Template"
	p_out = p_out if frappe.db.exists(P, p_out) else None
	s_out = s_out if frappe.db.exists(S, s_out) else None
	# default rules = in-state; out-state purchases switch by the supplier's GSTIN state (overrides/purchase.py)
	rules = {}
	for key, ttype, field, tmpl in (("purchase_default", "Purchase", "purchase_tax_template", p_in),
			("sales_default", "Sales", "sales_tax_template", s_in)):
		if tmpl:
			rules[key] = _rule(ttype, field, tmpl, company)
	# POS counters bill in Goa: same in-state template (VAT for liquor, CGST + SGST for GST items)
	pos = []
	for name in frappe.get_all("POS Profile", {"company": company, "taxes_and_charges": f"Goa State VAT - {abbr}"}, pluck="name") if s_in else []:
		frappe.db.set_value("POS Profile", name, "taxes_and_charges", s_in)
		pos.append(name)
	frappe.db.set_single_value("Accounts Settings", "add_taxes_from_item_tax_template", 0)
	frappe.db.commit()
	return {"purchase_templates": [p_in, p_out], "sales_templates": [s_in, s_out], "rules": rules, "pos_profiles": pos}


def remove_tax_categories():
	"""Undo the In-State / Out-State tax categories (ERPNext matches item tax templates by category,
	and the items' templates carry none, so categories would hide item VAT/GST). The supplier's GST
	state now chooses the template instead (overrides/purchase.py)."""
	removed = {"rules": [], "categories": []}
	for r in frappe.get_all("Tax Rule", {"tax_category": ["in", [IN_STATE, OUT_STATE]]}, pluck="name"):
		frappe.delete_doc("Tax Rule", r, ignore_permissions=True, force=True)
		removed["rules"].append(r)
	for dt in ("Purchase Taxes and Charges Template", "Sales Taxes and Charges Template"):
		for n in frappe.get_all(dt, {"tax_category": ["in", [IN_STATE, OUT_STATE]]}, pluck="name"):
			frappe.db.set_value(dt, n, "tax_category", None)
	for dt in ("Supplier", "Customer"):
		frappe.db.sql(f"update `tab{dt}` set tax_category=null where tax_category in (%s, %s)", (IN_STATE, OUT_STATE))
	for cat in (IN_STATE, OUT_STATE):
		if frappe.db.exists("Tax Category", cat):
			try:
				frappe.delete_doc("Tax Category", cat, ignore_permissions=True)
				removed["categories"].append(cat)
			except frappe.LinkExistsError:
				pass
	frappe.db.commit()
	return removed
