"""Configuration of standard ERPNext features for Big Daddy operations (idempotent, per company).

	bench --site <site> execute bigdaddy_hospitality.setup.operations.setup_operations \
		--kwargs '{"company": "<Company>"}'

Everything here is ordinary ERPNext configuration (Workflow, roles/permissions, accounts, tax templates,
tax rules, POS Profiles, settings) created from code so it is reviewable and reproducible.
"""

import frappe
from frappe.utils import flt
from frappe.permissions import add_permission, update_permission_property

REQUESTER = "BD Department Requester"
WORKFLOW = "BD Requisition and Indent Approval"
PURCHASE = "doc.material_request_type in ('Purchase', 'Manufacture')"  # Purchase / Work Order Requisition
INDENT = "doc.material_request_type in ('Material Transfer', 'Material Issue')"
OTHER = "doc.material_request_type not in ('Purchase', 'Manufacture', 'Material Transfer', 'Material Issue')"

VAT_RATE_DEFAULT = 22.0  # historical client requirement - NOT a verified legal rate; accountant must approve
VAT_GROUP = "Alcoholic Beverages"


def setup_operations(company: str, vat_rate: float = VAT_RATE_DEFAULT):
	ensure_requester_role()
	setup_requisition_workflow()
	vat = setup_state_vat(company, vat_rate)
	setup_outlet_pos_profiles(company, vat["sales_template"])
	frappe.db.set_single_value("Buying Settings", "bd_auto_create_po", 1)
	frappe.db.commit()
	return vat


# ---- roles ------------------------------------------------------------------------------------


def _grant(doctype, role, rights):
	if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}):
		add_permission(doctype, role, 0)
	for ptype in ("read", "select", "write", "create", "submit", "cancel", "delete", "amend", "print", "email",
			"report", "export", "share"):
		update_permission_property(doctype, role, 0, ptype, 1 if ptype in rights else 0, validate=False)


def ensure_requester_role():
	if not frappe.db.exists("Role", REQUESTER):
		frappe.get_doc({"doctype": "Role", "role_name": REQUESTER, "desk_access": 1,
			"description": "Department staff who raise Material Indents and Purchase Requisitions"}).insert(
			ignore_permissions=True)
	_grant("Material Request", REQUESTER, ("read", "write", "create", "submit", "print", "email", "report"))
	for dt in ("Item", "Warehouse", "Department", "UOM", "Item Group"):
		_grant(dt, REQUESTER, ("read", "select"))
	frappe.clear_cache()


# ---- workflow -----------------------------------------------------------------------------------


def setup_requisition_workflow():
	for state, style in (("Draft", ""), ("Pending Approval", "Warning"), ("Approved", "Success"),
			("Rejected", "Danger"), ("Requested", "Primary"), ("Submitted", "Primary"), ("Cancelled", "Inverse")):
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(
				ignore_permissions=True)
	for action in ("Send for Approval", "Approve", "Reject", "Revise", "Submit Indent", "Submit", "Cancel"):
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True)

	wf = frappe.get_doc("Workflow", WORKFLOW) if frappe.db.exists("Workflow", WORKFLOW) else frappe.new_doc("Workflow")
	wf.update({
		"workflow_name": WORKFLOW,
		"document_type": "Material Request",
		"is_active": 1,
		"override_status": 0,  # keep ERPNext's own Pending/Partially Ordered/Issued statuses
		"send_email_alert": 0,
		"workflow_state_field": "workflow_state",
	})
	wf.set("states", [
		{"state": "Draft", "doc_status": "0", "allow_edit": "All"},
		{"state": "Pending Approval", "doc_status": "0", "allow_edit": "Purchase Manager"},
		{"state": "Rejected", "doc_status": "0", "allow_edit": "All"},
		{"state": "Approved", "doc_status": "1", "allow_edit": "Purchase Manager"},
		{"state": "Requested", "doc_status": "1", "allow_edit": "Stock Manager"},
		{"state": "Submitted", "doc_status": "1", "allow_edit": "Stock Manager"},
		{"state": "Cancelled", "doc_status": "2", "allow_edit": "Stock Manager"},
	])
	t = lambda s, a, n, role, cond, self_ok=1: {"state": s, "action": a, "next_state": n, "allowed": role,
		"condition": cond, "allow_self_approval": self_ok}
	wf.set("transitions", [
		t("Draft", "Send for Approval", "Pending Approval", "All", PURCHASE),
		# approvers may approve their own requisitions (client, 28 Nov: the Purchase Head raises and approves PRs)
		t("Pending Approval", "Approve", "Approved", "Purchase Manager", PURCHASE),
		t("Pending Approval", "Reject", "Rejected", "Purchase Manager", PURCHASE),
		t("Rejected", "Revise", "Draft", "All", PURCHASE),
		t("Draft", "Submit Indent", "Requested", "All", INDENT),
		t("Draft", "Submit", "Submitted", "Stock Manager", OTHER),
		t("Approved", "Cancel", "Cancelled", "Purchase Manager", ""),
		t("Requested", "Cancel", "Cancelled", "Stock Manager", ""),
		t("Submitted", "Cancel", "Cancelled", "Stock Manager", ""),
	])
	wf.save(ignore_permissions=True)


# ---- state VAT ---------------------------------------------------------------------------------


def _account(company, name, parent, account_type="Tax"):
	abbr = frappe.db.get_value("Company", company, "abbr")
	full = f"{name} - {abbr}"
	if not frappe.db.exists("Account", full):
		frappe.get_doc({"doctype": "Account", "account_name": name, "company": company, "parent_account": parent,
			"account_type": account_type, "is_group": 0}).insert(ignore_permissions=True)
	return full


def setup_state_vat(company: str, rate: float = VAT_RATE_DEFAULT) -> dict:
	"""Item-wise state VAT for alcohol using ERPNext's native tax engine.

	* ONE VAT control account ("Goa State VAT", under Duties and Taxes): sales VAT credits it, purchase VAT
	  debits it, the balance is net VAT payable. (Two accounts in one Item Tax Template would make ERPNext
	  v16 add both rows to every invoice via 'add taxes from item tax template'.)
	* Item Tax Template (the configurable rate) attached to the 'Alcoholic Beverages' item group
	* Sales / Purchase Taxes and Charges Templates with the VAT row at 0%, so only items carrying the item
	  tax template are taxed; Tax Rules apply them automatically on POs, receipts, invoices and POS
	* Kept apart from GST accounts. Final treatment (e.g. non-creditable purchase VAT -> category
	  'Valuation and Total') must be confirmed by the accountant.
	"""
	abbr = frappe.db.get_value("Company", company, "abbr")
	duties = frappe.db.get_value("Account", {"company": company, "account_name": "Duties and Taxes", "is_group": 1})
	vat_acc = _account(company, "Goa State VAT", duties)

	if not frappe.db.exists("Item Group", VAT_GROUP):
		frappe.get_doc({"doctype": "Item Group", "item_group_name": VAT_GROUP, "parent_item_group": "All Item Groups"}).insert(
			ignore_permissions=True)

	itt_title = "Goa State VAT - Alcohol"
	itt_name = frappe.db.get_value("Item Tax Template", {"title": itt_title, "company": company})
	itt = frappe.get_doc("Item Tax Template", itt_name) if itt_name else frappe.new_doc("Item Tax Template")
	itt.update({"title": itt_title, "company": company})
	if [(t.tax_type, flt(t.tax_rate)) for t in itt.get("taxes", [])] != [(vat_acc, flt(rate))]:
		itt.set("taxes", [{"tax_type": vat_acc, "tax_rate": rate}])
	itt.save(ignore_permissions=True)

	ig = frappe.get_doc("Item Group", VAT_GROUP)
	if not any(t.item_tax_template == itt.name for t in ig.taxes):
		ig.append("taxes", {"item_tax_template": itt.name})
		ig.save(ignore_permissions=True)

	stc = _upsert_template("Sales Taxes and Charges Template", "Goa State VAT", company,
		{"charge_type": "On Net Total", "account_head": vat_acc, "rate": 0, "description": "Goa State VAT"})
	ptc = _upsert_template("Purchase Taxes and Charges Template", "Goa State VAT (Purchase)", company,
		{"charge_type": "On Net Total", "account_head": vat_acc, "rate": 0, "category": "Total",
			"add_deduct_tax": "Add", "description": "Goa State VAT"})

	for tax_type, field, template in (("Sales", "sales_tax_template", stc), ("Purchase", "purchase_tax_template", ptc)):
		if not frappe.db.exists("Tax Rule", {"company": company, field: template}):
			frappe.get_doc({"doctype": "Tax Rule", "tax_type": tax_type, field: template, "company": company,
				"priority": 1}).insert(ignore_permissions=True)

	return {"item_tax_template": itt.name, "sales_template": stc, "purchase_template": ptc,
		"vat_account": vat_acc, "rate": rate, "abbr": abbr}


def _upsert_template(doctype, title, company, row):
	name = frappe.db.get_value(doctype, {"title": title, "company": company})
	doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)
	doc.update({"title": title, "company": company})
	if [(t.account_head) for t in doc.get("taxes", [])] != [row["account_head"]]:
		doc.set("taxes", [row])
	doc.save(ignore_permissions=True)
	return doc.name


# ---- POS billing locations -----------------------------------------------------------------------


def setup_outlet_pos_profiles(company: str, sales_template: str | None = None):
	"""One POS Profile per F&B outlet: outlet warehouse, cost centre, VAT, receipt format, payments."""
	abbr = frappe.db.get_value("Company", company, "abbr")
	bank_group = frappe.db.get_value("Account", {"company": company, "account_type": "Bank", "is_group": 1})
	settlement = _account(company, "Card and UPI Settlement", bank_group, account_type="Bank")
	for mop in ("UPI", "Credit Card"):
		if not frappe.db.exists("Mode of Payment", mop):
			frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": mop, "type": "Bank"}).insert(ignore_permissions=True)
		m = frappe.get_doc("Mode of Payment", mop)
		if not any(a.company == company for a in m.accounts):
			m.append("accounts", {"company": company, "default_account": settlement})
			m.save(ignore_permissions=True)

	write_off = frappe.db.get_value("Company", company, "write_off_account") or f"Write Off - {abbr}"
	customer = "Walk-in Guest" if frappe.db.exists("Customer", "Walk-in Guest") else None
	profiles = {}
	for outlet in frappe.get_all("Outlet", {"company": company, "warehouse": ["is", "set"], "is_active": 1},
			["name", "warehouse", "cost_center", "pos_profile"]):
		name = f"POS - {outlet.name}"
		doc = frappe.get_doc("POS Profile", name) if frappe.db.exists("POS Profile", name) else frappe.new_doc("POS Profile")
		doc.update({
			"__newname": name, "company": company, "bd_outlet": outlet.name, "warehouse": outlet.warehouse,
			"cost_center": outlet.cost_center, "currency": "INR", "customer": customer,
			"write_off_account": write_off, "write_off_cost_center": outlet.cost_center,
			"taxes_and_charges": sales_template, "print_format": "Big Daddy POS Receipt",
			"update_stock": 1,
		})
		if not doc.payments:
			doc.set("payments", [{"mode_of_payment": "Cash", "default": 1}, {"mode_of_payment": "UPI"},
				{"mode_of_payment": "Credit Card"}])
		doc.save(ignore_permissions=True)
		frappe.db.set_value("Outlet", outlet.name, "pos_profile", doc.name)
		profiles[outlet.name] = doc.name
	return profiles


def assign_pos_users(mapping: dict[str, list[str]]):
	"""{"POS - Outlet": ["user@..."]} -> restricts each POS profile (billing location) to its users."""
	for profile, users in mapping.items():
		doc = frappe.get_doc("POS Profile", profile)
		existing = {u.user for u in doc.applicable_for_users}
		for u in users:
			if frappe.db.exists("User", u) and u not in existing:
				# ERPNext allows one default POS profile per user (managers covering several outlets)
				has_default = frappe.db.exists("POS Profile User", {"user": u, "default": 1, "parent": ["!=", profile]})
				doc.append("applicable_for_users", {"user": u, "default": 0 if has_default else 1})
		doc.save(ignore_permissions=True)
