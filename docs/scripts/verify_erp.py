"""End-to-end functional verification of a fresh ERPNext v16 site.

Run from <bench>/sites:  ../env/bin/python verify_erp.py <site>
Creates clearly-labelled VERIFY-* test documents; prints PASS/FAIL per check.
"""

import sys
import time
import traceback

import frappe
from frappe.utils import add_days, flt, nowdate

SITE = sys.argv[1]
results = []
CHECKS = []


def check(name):
	def deco(fn):
		def run():
			try:
				detail = fn()
				frappe.db.commit()
				results.append(("PASS", name, detail or ""))
			except Exception as e:
				frappe.db.rollback()
				results.append(("FAIL", name, f"{type(e).__name__}: {e}"))
				traceback.print_exc(file=sys.stderr)

		CHECKS.append(run)
		return run

	return deco


frappe.init(site=SITE, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
frappe.flags.mute_emails = True

COMPANY = frappe.get_all("Company", pluck="name")[0]
ABBR = frappe.db.get_value("Company", COMPANY, "abbr")
WH = f"Stores - {ABBR}"
ctx = {}


def ensure(doctype, name, **fields):
	if frappe.db.exists(doctype, name):
		return frappe.get_doc(doctype, name)
	d = frappe.get_doc({"doctype": doctype, **fields})
	d.insert()
	return d


@check("Database connection & site config")
def _():
	v = frappe.db.sql("select version()")[0][0]
	return f"DB {v}; setup_complete={frappe.is_setup_complete()}"


@check("Company / CoA / Fiscal Year / Cost Centres")
def _():
	c = frappe.get_doc("Company", COMPANY)
	assert c.default_currency == "INR" and c.country == "India"
	n_acc = frappe.db.count("Account", {"company": COMPANY})
	fy = frappe.get_all("Fiscal Year", pluck="name")
	cc = frappe.get_all("Cost Center", {"company": COMPANY}, pluck="name")
	assert n_acc > 50 and fy and cc
	return f"{COMPANY} ({ABBR}); {n_acc} accounts; FY {fy}; CC {cc}"


@check("Users & roles (create user, assign roles, permission check)")
def _():
	email = "verify.cashier@example.com"
	if not frappe.db.exists("User", email):
		u = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "Verify Cashier", "send_welcome_email": 0}
		)
		u.insert()
		u.add_roles("Sales User", "Accounts User", "Stock User")
	u = frappe.get_doc("User", email)
	roles = sorted(r.role for r in u.roles)
	can_si = frappe.has_permission("Sales Invoice", "create", user=email)
	cannot_co = not frappe.has_permission("Company", "delete", user=email)
	assert can_si and cannot_co
	return f"roles={roles}; can create SI={can_si}; blocked from deleting Company={cannot_co}"


@check("Masters: item, supplier, customer")
def _():
	leaf = lambda dt: frappe.get_all(dt, {"is_group": 0}, pluck="name", limit=1, order_by="name")[0]
	ensure("UOM", "Kg", uom_name="Kg")
	ig, sg, cg, terr = leaf("Item Group"), leaf("Supplier Group"), leaf("Customer Group"), leaf("Territory")
	ensure(
		"Item", "VERIFY-RAW-CHICKEN", item_code="VERIFY-RAW-CHICKEN", item_name="Verify Raw Chicken",
		item_group=ig, stock_uom="Kg", is_stock_item=1, valuation_rate=250,
	)
	ensure("Supplier", "VERIFY Supplier", supplier_name="VERIFY Supplier", supplier_group=sg)
	ensure("Customer", "VERIFY Customer", customer_name="VERIFY Customer", customer_group=cg, territory=terr)
	return f"VERIFY-RAW-CHICKEN (Kg, stock, group {ig}), VERIFY Supplier ({sg}), VERIFY Customer ({cg}/{terr})"


@check("Purchasing: PO -> Purchase Receipt -> Purchase Invoice -> Payment")
def _():
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt
	from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

	po = frappe.get_doc({
		"doctype": "Purchase Order", "company": COMPANY, "supplier": "VERIFY Supplier",
		"transaction_date": nowdate(), "schedule_date": add_days(nowdate(), 1),
		"items": [{"item_code": "VERIFY-RAW-CHICKEN", "qty": 20, "rate": 250, "warehouse": WH}],
	}).insert()
	po.submit()
	pr = make_purchase_receipt(po.name); pr.insert(); pr.submit()
	pi = make_purchase_invoice(pr.name); pi.insert(); pi.submit()
	pe = get_payment_entry("Purchase Invoice", pi.name); pe.reference_no = "VERIFY-NEFT"; pe.reference_date = nowdate()
	pe.insert(); pe.submit()
	pi.reload(); po.reload()
	sle = frappe.db.count("Stock Ledger Entry", {"voucher_no": pr.name, "is_cancelled": 0})
	gl = frappe.db.count("GL Entry", {"voucher_no": pi.name, "is_cancelled": 0})
	assert pi.outstanding_amount == 0 and sle and gl
	ctx["pi"] = pi.name
	return f"{po.name} ({po.status}) -> {pr.name} [SLE {sle}] -> {pi.name} [GL {gl}, outstanding {pi.outstanding_amount}] -> {pe.name}"


@check("Inventory: stock balance & valuation after receipt")
def _():
	qty, val = frappe.db.get_value("Bin", {"item_code": "VERIFY-RAW-CHICKEN", "warehouse": WH}, ["actual_qty", "stock_value"])
	assert flt(qty) >= 20
	return f"{WH}: qty {qty} Kg, stock value INR {val}"


@check("Inventory: stock transfer (Material Transfer Stock Entry)")
def _():
	se = frappe.get_doc({
		"doctype": "Stock Entry", "company": COMPANY, "stock_entry_type": "Material Transfer",
		"items": [{"item_code": "VERIFY-RAW-CHICKEN", "qty": 2, "s_warehouse": WH, "t_warehouse": f"Finished Goods - {ABBR}"}],
	}).insert()
	se.submit()
	return f"{se.name}: 2 Kg {WH} -> Finished Goods - {ABBR}"


@check("Selling: Sales Order -> Delivery Note -> Sales Invoice -> Payment")
def _():
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
	from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
	from erpnext.stock.doctype.delivery_note.delivery_note import make_sales_invoice

	so = frappe.get_doc({
		"doctype": "Sales Order", "company": COMPANY, "customer": "VERIFY Customer",
		"transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 1),
		"items": [{"item_code": "VERIFY-RAW-CHICKEN", "qty": 3, "rate": 400, "warehouse": WH}],
	}).insert()
	so.submit()
	dn = make_delivery_note(so.name); dn.insert(); dn.submit()
	si = make_sales_invoice(dn.name); si.insert(); si.submit()
	pe = get_payment_entry("Sales Invoice", si.name); pe.reference_no = "VERIFY-UPI"; pe.reference_date = nowdate()
	pe.insert(); pe.submit()
	si.reload()
	assert si.outstanding_amount == 0
	ctx["si"] = si.name
	cogs = frappe.db.get_value("GL Entry", {"voucher_no": dn.name, "is_cancelled": 0, "debit": [">", 0]}, "account")
	return f"{so.name} -> {dn.name} [COGS posted to {cogs}] -> {si.name} (grand total {si.grand_total}) -> {pe.name}"


@check("POS: profile -> opening -> POS sale (split payment) -> closing")
def _():
	from erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry import make_closing_entry_from_opening

	bank_parent = frappe.db.get_value("Account", {"company": COMPANY, "account_type": "Bank", "is_group": 1})
	bank = ensure("Account", f"VERIFY Bank - {ABBR}", account_name="VERIFY Bank", parent_account=bank_parent,
		company=COMPANY, account_type="Bank", is_group=0).name
	ensure("Mode of Payment", "UPI", mode_of_payment="UPI", type="Bank",
		accounts=[{"company": COMPANY, "default_account": bank}])
	inv_type = frappe.db.get_single_value("POS Settings", "invoice_type") or "POS Invoice"
	if not frappe.db.exists("POS Profile", "VERIFY Counter"):
		frappe.get_doc({
			"doctype": "POS Profile", "name": "VERIFY Counter", "__newname": "VERIFY Counter", "company": COMPANY,
			"warehouse": WH, "customer": "VERIFY Customer", "currency": "INR",
			"write_off_account": f"Write Off - {ABBR}", "write_off_cost_center": f"Main - {ABBR}",
			"cost_center": f"Main - {ABBR}",
			"payments": [{"mode_of_payment": "Cash", "default": 1}, {"mode_of_payment": "UPI"}],
			"applicable_for_users": [{"user": "Administrator", "default": 1}],
		}).insert()
	opening = frappe.get_doc({
		"doctype": "POS Opening Entry", "company": COMPANY, "pos_profile": "VERIFY Counter",
		"user": "Administrator", "period_start_date": frappe.utils.now_datetime(), "posting_date": nowdate(),
		"balance_details": [{"mode_of_payment": "Cash", "opening_amount": 1000}],
	}).insert()
	opening.submit()
	inv = frappe.get_doc({
		"doctype": inv_type, "company": COMPANY, "customer": "VERIFY Customer", "is_pos": 1,
		"pos_profile": "VERIFY Counter", "update_stock": 1, "posting_date": nowdate(),
		"items": [{"item_code": "VERIFY-RAW-CHICKEN", "qty": 1, "rate": 500, "warehouse": WH}],
	})
	if inv_type == "Sales Invoice":
		inv.pos_opening_entry = opening.name
	inv.set_missing_values()
	inv.set("payments", [])
	inv.append("payments", {"mode_of_payment": "Cash", "amount": 300})
	inv.append("payments", {"mode_of_payment": "UPI", "amount": inv.grand_total - 300 if inv.grand_total else 200})
	inv.insert(); inv.submit()
	closing = make_closing_entry_from_opening(opening)
	for p in closing.payment_reconciliation:
		p.closing_amount = p.expected_amount
	closing.insert(); closing.submit()
	closing.reload()
	return f"invoice_type={inv_type}; {opening.name} -> {inv.name} (Cash 300 + UPI {inv.grand_total - 300}) -> {closing.name} status={closing.status}"


@check("Accounting reports: Trial Balance / P&L / General Ledger run")
def _():
	from frappe.desk.query_report import run

	fy = frappe.get_all("Fiscal Year", pluck="name")[0]
	common = {"company": COMPANY, "from_fiscal_year": fy, "to_fiscal_year": fy, "period_start_date": "2026-04-01",
		"period_end_date": "2027-03-31", "periodicity": "Yearly", "filter_based_on": "Fiscal Year"}
	pl = run("Profit and Loss Statement", filters=common)
	tb = run("Trial Balance", filters={**common, "fiscal_year": fy, "from_date": "2026-04-01", "to_date": "2027-03-31"})
	gl = run("General Ledger", filters={"company": COMPANY, "from_date": "2026-04-01", "to_date": "2027-03-31", "group_by": "Group by Voucher (Consolidated)"})
	d = frappe.db.sql("select sum(debit), sum(credit) from `tabGL Entry` where is_cancelled=0 and company=%s", COMPANY)[0]
	assert flt(d[0], 2) == flt(d[1], 2)
	return f"P&L rows {len(pl['result'])}, TB rows {len(tb['result'])}, GL rows {len(gl['result'])}; ledger balanced Dr {d[0]} = Cr {d[1]}"


@check("Cancellation/reversal: cancel a submitted Stock Entry")
def _():
	se = frappe.get_doc({
		"doctype": "Stock Entry", "company": COMPANY, "stock_entry_type": "Material Issue",
		"items": [{"item_code": "VERIFY-RAW-CHICKEN", "qty": 1, "s_warehouse": WH}],
	}).insert()
	se.submit(); se.cancel()
	n = frappe.db.count("Stock Ledger Entry", {"voucher_no": se.name, "is_cancelled": 1})
	assert se.docstatus == 2 and n
	return f"{se.name} cancelled; {n} SLE marked cancelled (reversal recorded)"


@check("PDF / print generation (Sales Invoice)")
def _():
	pdf = frappe.get_print("Sales Invoice", ctx["si"], as_pdf=True)
	assert pdf[:4] == b"%PDF", pdf[:20]
	gen = frappe.db.get_single_value("Print Settings", "pdf_generator") if frappe.get_meta("Print Settings").has_field("pdf_generator") else "wkhtmltopdf"
	return f"{len(pdf)} bytes, starts with %PDF (generator: {gen or 'default'})"


@check("Background jobs: enqueue -> worker executes")
def _():
	job = frappe.enqueue("frappe.utils.now_datetime", queue="short", job_id="verify-bg-job", deduplicate=False)
	frappe.db.commit()
	for _ in range(30):
		time.sleep(1)
		st = job.get_status(refresh=True)
		if st in ("finished", "failed"):
			break
	assert st == "finished", st
	return f"RQ job {job.id} status={st}"


@check("Scheduler: enabled and ticking")
def _():
	from frappe.utils.scheduler import is_scheduler_disabled

	assert not is_scheduler_disabled()
	ran = frappe.get_all("Scheduled Job Type", {"last_execution": ["is", "set"]},
		["method", "last_execution"], order_by="last_execution desc", limit=3)
	assert ran, "no scheduled job has executed yet"
	n = frappe.db.count("Scheduled Job Type", {"last_execution": ["is", "set"]})
	return f"scheduler enabled; {n} job types executed; latest: {ran[0].method} at {ran[0].last_execution}"


for fn in CHECKS:
	fn()

print("\n=== VERIFICATION RESULTS ===")
for status, name, detail in results:
	print(f"[{status}] {name}\n        {detail}")
print(f"\n{sum(r[0] == 'PASS' for r in results)}/{len(results)} passed")
frappe.destroy()
