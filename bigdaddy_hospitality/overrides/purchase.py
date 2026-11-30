"""Purchase Order / Receipt / Invoice additions on top of ERPNext's own buying flow.

* TDS / TCS per line (bd_apply_tds, bd_tds_category) and for the whole order (bd_tds_tcs):
  - TCS (the supplier collects it) becomes a real "Actual" tax row, so totals, the Receipt and the Bill
    include it through ERPNext's normal mapping.
  - TDS is estimated on the order; on the Purchase Bill the same choices are copied into ERPNext's
    native withholding fields (apply_tds, item tax_withholding_category), which post the actual TDS.
* Supplier optional on Purchase Receipt (Buying Settings): a receipt saved without one is booked
  against the configured supplier, so stock and accounting entries stay complete.
* Purchase Order approval notifications (in-app, instant) for the BD Purchase Order Approval workflow.
"""

import frappe
from frappe import _
from frappe.utils import flt, fmt_money, getdate, nowdate

from bigdaddy_hospitality.notifications import notify, users_with_roles

TCS_ACCOUNT = "TCS Receivable"


def tcs_account(company):
	abbr = frappe.get_cached_value("Company", company, "abbr")
	name = f"{TCS_ACCOUNT} - {abbr}"
	return name if frappe.db.exists("Account", name) else None


def category_rate(category, date) -> float:
	if not category:
		return 0.0
	date = getdate(date or nowdate())
	for r in frappe.get_all("Tax Withholding Rate", {"parent": category, "parenttype": "Tax Withholding Category"},
			["tax_withholding_rate", "from_date", "to_date"], order_by="from_date desc"):
		if (not r.from_date or getdate(r.from_date) <= date) and (not r.to_date or getdate(r.to_date) >= date):
			return flt(r.tax_withholding_rate)
	return 0.0


def _line_base(item):
	return flt(item.get("net_amount")) or flt(item.get("amount")) or flt(item.get("qty")) * flt(item.get("rate"))


def _settle_tcs_amount(doc):
	"""Line amounts are final only after ERPNext's validate; re-total if the TCS row needs adjusting."""
	acct = tcs_account(doc.company) if doc.get("company") else None
	if not acct or doc.get("bd_tds_tcs") != "TCS" or not flt(doc.get("bd_tcs_rate")):
		return
	base = sum(flt(i.get("net_amount")) for i in doc.get("items") or [] if i.get("bd_apply_tds"))
	amount = flt(base * flt(doc.bd_tcs_rate) / 100, 2)
	row = next((t for t in doc.get("taxes") or [] if t.account_head == acct), None)
	if row and flt(row.tax_amount) != amount:
		row.tax_amount = amount
		doc.calculate_taxes_and_totals()


def _doc_date(doc):
	return doc.get("posting_date") or doc.get("transaction_date") or nowdate()


# ---- shared hooks (Purchase Order, Purchase Receipt, Purchase Invoice) ---------------------------


IN_STATE_TEMPLATE = "In-State VAT and GST (Purchase)"
OUT_STATE_TEMPLATE = "GST Out-State (Purchase)"


@frappe.whitelist()
def gst_template_for(supplier: str, company: str) -> str | None:
	"""Purchase tax template for the supplier's GST state: Goa = VAT + CGST + SGST, other states = IGST.
	None when the supplier has no GSTIN (keep ERPNext's default Tax Rule)."""
	from bigdaddy_hospitality.overrides.gstin import home_state_code

	code = frappe.get_cached_value("Supplier", supplier, "bd_gst_state_code") if supplier else None
	if not code:
		return None
	abbr = frappe.get_cached_value("Company", company, "abbr")
	name = f"{IN_STATE_TEMPLATE if code == home_state_code() else OUT_STATE_TEMPLATE} - {abbr}"
	return name if frappe.db.exists("Purchase Taxes and Charges Template", name) else None


def _apply_gst_template(doc):
	"""Switch between the in-state and out-state GST templates by supplier state. Rows that are not
	part of those templates (TCS, freight and other charges) are kept."""
	if doc.docstatus != 0 or not doc.get("supplier") or doc.get("is_return"):
		return
	want = gst_template_for(doc.supplier, doc.company)
	current = doc.get("taxes_and_charges")
	if not want or current == want:
		return
	abbr = frappe.get_cached_value("Company", doc.company, "abbr")
	ours = {f"{IN_STATE_TEMPLATE} - {abbr}", f"{OUT_STATE_TEMPLATE} - {abbr}"}
	if current and current not in ours:
		return  # a different template was chosen on purpose
	from erpnext.controllers.accounts_controller import get_taxes_and_charges

	old_accounts = set()
	for t in ours:
		old_accounts |= set(frappe.get_all("Purchase Taxes and Charges", {"parent": t,
			"parenttype": "Purchase Taxes and Charges Template"}, pluck="account_head"))
	kept = [r for r in doc.get("taxes") or [] if r.account_head not in old_accounts]
	doc.set("taxes", [])
	for row in get_taxes_and_charges("Purchase Taxes and Charges Template", want) or []:
		doc.append("taxes", row)
	for r in kept:
		doc.append("taxes", r)
	doc.taxes_and_charges = want


def before_validate(doc, method=None):
	_apply_gst_template(doc)
	if doc.doctype == "Purchase Receipt":
		_default_receipt_supplier(doc)
	if doc.is_new() and not doc.get("bd_tds_tcs") and doc.doctype == "Purchase Order" and doc.supplier:
		cat = frappe.get_cached_value("Supplier", doc.supplier, "tax_withholding_category")
		if cat:
			doc.bd_tds_tcs, doc.bd_tds_category = "TDS", cat
	for item in doc.get("items") or []:
		if item.get("bd_apply_tds") is None:
			item.bd_apply_tds = 1
		if doc.get("bd_tds_tcs") == "TDS" and not item.get("bd_tds_category") and item.item_code:
			item.bd_tds_category = frappe.get_cached_value("Item", item.item_code, "purchase_tax_withholding_category")
	_apply_tcs_row(doc)
	if doc.doctype == "Purchase Invoice":
		_map_tds_to_bill(doc)


def validate(doc, method=None):
	"""After ERPNext has totalled the document: settle the TCS row, show TDS / TCS and net payable."""
	_settle_tcs_amount(doc)
	total = flt(doc.get("rounded_total")) or flt(doc.get("grand_total"))
	kind = doc.get("bd_tds_tcs")
	amount = 0.0
	if kind == "TCS":
		acct = tcs_account(doc.company)
		amount = sum(flt(t.tax_amount) for t in doc.get("taxes") or [] if t.account_head == acct)
	elif kind == "TDS":
		if doc.doctype == "Purchase Invoice":  # ERPNext's own computed deduction
			amount = sum(abs(flt(t.tax_amount)) for t in doc.get("taxes") or [] if t.get("is_tax_withholding_account"))
		else:
			date = _doc_date(doc)
			for item in doc.get("items") or []:
				if item.get("bd_apply_tds"):
					rate = category_rate(item.get("bd_tds_category") or doc.get("bd_tds_category"), date)
					amount += flt(item.get("base_net_amount") or _line_base(item)) * rate / 100
			total -= amount
	doc.bd_tds_tcs_amount = flt(amount, 2)
	doc.bd_net_payable = flt(total, 2)
	_line_withholding(doc)
	if doc.doctype == "Purchase Invoice":
		doc.bd_invoice_no = doc.name


def _line_withholding(doc):
	"""TDS and TCS per line. Bill: ERPNext's own item-wise TDS; order / receipt: estimate at the section rate."""
	items = doc.get("items") or []
	if not items or not items[0].meta.has_field("bd_tds_amount"):
		return
	kind, date = doc.get("bd_tds_tcs"), _doc_date(doc)
	actual_tds = {}
	if doc.doctype == "Purchase Invoice":
		for r in doc.get("_item_wise_tax_details") or []:
			if r.tax.get("is_tax_withholding_account"):
				actual_tds[id(r.item)] = actual_tds.get(id(r.item), 0) + abs(flt(r.amount))
	for item in items:
		base = flt(item.get("net_amount"))
		tds = tcs = 0.0
		if item.get("bd_apply_tds") and kind == "TDS":
			tds = actual_tds.get(id(item), 0.0) if doc.doctype == "Purchase Invoice" else \
				base * category_rate(item.get("bd_tds_category") or doc.get("bd_tds_category"), date) / 100
		elif item.get("bd_apply_tds") and kind == "TCS":
			tcs = base * flt(doc.get("bd_tcs_rate")) / 100
		item.bd_tds_amount, item.bd_tcs_amount = flt(tds, 2), flt(tcs, 2)


def _apply_tcs_row(doc):
	acct = tcs_account(doc.company) if doc.get("company") else None
	if not acct:
		return
	rows = [t for t in doc.get("taxes") or [] if t.account_head == acct]
	rate = flt(doc.get("bd_tcs_rate"))
	if doc.get("bd_tds_tcs") == "TCS" and rate:
		base = sum(_line_base(i) for i in doc.get("items") or [] if i.get("bd_apply_tds"))
		row = rows[0] if rows else doc.append("taxes", {"category": "Total", "add_deduct_tax": "Add",
			"account_head": acct})
		row.update({"charge_type": "Actual", "category": "Total", "add_deduct_tax": "Add",
			"tax_amount": flt(base * rate / 100, 2), "description": _("TCS @ {0}%").format(flt(rate, 3)),
			"cost_center": row.get("cost_center") or doc.get("cost_center")
				or frappe.get_cached_value("Company", doc.company, "cost_center")})
		extra = rows[1:]
	else:
		extra = rows
	for r in extra:
		doc.remove(r)
	for n, t in enumerate(doc.get("taxes") or [], 1):
		t.idx = n


def _map_tds_to_bill(doc):
	"""A bill made from a Purchase Order follows the order's TDS / TCS choice in ERPNext's native
	withholding fields. Bills entered directly keep ERPNext's normal behaviour (supplier default)."""
	from_po = any(i.get("purchase_order") for i in doc.items)
	if doc.get("bd_tds_tcs") != "TDS":
		if from_po:  # order said TCS or no withholding: do not also deduct the supplier's default TDS
			doc.apply_tds = 0
			for item in doc.items:
				item.apply_tds = 0
		return
	doc.apply_tds = 1
	for item in doc.items:
		cat = item.get("bd_tds_category") or doc.get("bd_tds_category")
		if cat and not item.get("tax_withholding_category"):
			item.tax_withholding_category = cat
		item.apply_tds = 1 if item.get("bd_apply_tds") else 0


def _default_receipt_supplier(doc):
	if doc.supplier:
		return
	settings = frappe.get_cached_doc("Buying Settings")
	if not settings.get("bd_pr_supplier_optional"):
		frappe.throw(_("Supplier is required on a Purchase Receipt"), title=_("Missing Supplier"))
	supplier = settings.get("bd_receipt_supplier")
	if not supplier:
		frappe.throw(_("Choose a supplier, or set 'Supplier for receipts without a supplier' in Buying Settings"),
			title=_("Missing Supplier"))
	doc.supplier = supplier
	doc.supplier_name = frappe.get_cached_value("Supplier", supplier, "supplier_name")


# ---- Purchase Order approval notifications --------------------------------------------------------


def _po_label(doc):
	return _("Purchase Order {0} - {1}, {2}").format(doc.name, doc.supplier_name or doc.supplier,
		fmt_money(doc.grand_total, currency=doc.currency))


def po_on_update(doc, method=None):
	if not doc.get("workflow_state") or not doc.has_value_changed("workflow_state"):
		return
	me = frappe.session.user
	if doc.workflow_state == "Pending Approval":
		approvers = [u for u in users_with_roles("Purchase Manager") if u != me]
		notify(approvers, _("Approval needed: {0}").format(_po_label(doc)), doc)
	elif doc.workflow_state == "Rejected":
		notify([doc.owner], _("Rejected: {0}").format(_po_label(doc)), doc)


def po_on_submit(doc, method=None):
	me = frappe.session.user
	# the order's own people (owner, assignees, the requisitions' assignees) and the store, not every purchase user
	from bigdaddy_hospitality.procurement.assignments import open_task_users
	from bigdaddy_hospitality.procurement.ownership import people_on, source_requisitions

	users = set(people_on(doc.doctype, doc.name, doc))
	for mr in source_requisitions(doc):
		users |= set(open_task_users("Material Request", mr))
	notify([u for u in users if u != me], _("Approved: {0}. Ready to receive and bill.").format(_po_label(doc)), doc)


# ---- Credit note against a Purchase Bill ----------------------------------------------------------


@frappe.whitelist()
def make_credit_note(source_name, target_doc=None):
	"""ERPNext's own return against the bill (make_debit_note -> a return Purchase Invoice).
	While the bill still has a balance to pay, the credit reduces that balance; once it is paid,
	the credit stays open on its own (ERPNext default) to be refunded or adjusted."""
	from erpnext.accounts.doctype.purchase_invoice.purchase_invoice import make_debit_note

	doc = make_debit_note(source_name, target_doc)
	if flt(frappe.db.get_value("Purchase Invoice", source_name, "outstanding_amount")) > 0:
		doc.update_outstanding_for_self = 0
	doc.remarks = _("Credit note against {0}").format(source_name)
	return doc
