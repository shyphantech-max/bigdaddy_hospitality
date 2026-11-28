"""Big Daddy operational customisations - the 8 business scenarios, each run as the real role.

Run on the DEV site: bench --site bigdaddy.localhost run-tests --module bigdaddy_hospitality.tests.test_operations_flow
Requires setup_operations(company) to have been run on the site.
"""

import frappe
from frappe.model.workflow import apply_workflow
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, now_datetime, today

COMPANY = "Big Daddy Hospitality Dev"
STORE = "Stores - BDH"
BAR = "Aish-O-Rum Bar and Restaurant - BDH"
BEER, SODA = "BEER-KF-650", "SODA-300"
SUPPLIER = "Goa Beverage Distributors"

USERS = {
	"req": ("bd.t.requester@example.com", ["BD Department Requester"]),
	"pm": ("bd.t.pm@example.com", ["Purchase Manager", "Purchase User", "Stock User"]),
	"store": ("bd.t.store@example.com", ["Stock Manager", "Stock User"]),
	"acc": ("bd.t.accounts@example.com", ["Accounts Manager", "Accounts User"]),
	"cap": ("bd.t.captain@example.com", ["Outlet Captain", "Sales User", "BD Cashier"]),
}


def gl_sum(voucher, account, side):
	return flt(frappe.db.sql(
		f"select sum({side}) from `tabGL Entry` where voucher_no=%s and account=%s and is_cancelled=0",
		(voucher, account))[0][0])


def bin_qty(item, wh):
	return flt(frappe.db.get_value("Bin", {"item_code": item, "warehouse": wh}, "actual_qty"))


def _legacy_mode():
	"""These scenarios cover a site WITHOUT the procurement controls (single Purchase Manager approval and draft
	POs on approval, as on a site where the controls are not enabled). Switched for this class only: the class
	cleanup rolls the switch and the legacy workflow back."""
	from bigdaddy_hospitality.procurement import reset_cache
	from bigdaddy_hospitality.setup.operations import setup_requisition_workflow

	if frappe.db.exists("DocType", "BD Procurement Settings"):
		frappe.db.set_single_value("BD Procurement Settings", "enabled", 0)
	frappe.db.set_single_value("Buying Settings", "bd_auto_create_po", 1)
	reset_cache()
	setup_requisition_workflow()
	frappe.clear_cache(doctype="Material Request")

class TestOperationsFlow(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.u = {}
		for key, (email, roles) in USERS.items():
			if not frappe.db.exists("User", email):
				frappe.get_doc({"doctype": "User", "email": email, "first_name": key, "send_welcome_email": 0}).insert()
			user = frappe.get_doc("User", email)
			user.add_roles(*roles)
			cls.u[key] = email
		if not frappe.db.exists("Department", "Food & Beverage - BDH"):
			frappe.get_doc({"doctype": "Department", "department_name": "Food & Beverage", "company": COMPANY,
				"parent_department": "All Departments"}).insert()
		cls.dept = "Food & Beverage - BDH"
		# test-only billing location for the bar (rolled back with the test), so a real open shift on the
		# outlet's own profile cannot interfere
		cls.pos = "BD Test POS - Aish-O-Rum"
		if not frappe.db.exists("POS Profile", cls.pos):
			p = frappe.copy_doc(frappe.get_doc("POS Profile", "POS - Aish-O-Rum Bar and Restaurant"))
			p.set("applicable_for_users", [{"user": cls.u["cap"], "default": 0}])
			p.update({"__newname": cls.pos})  # attribute form would be name-mangled inside the class
			p.insert()
		cls.itt = frappe.db.get_value("Item Tax Template", {"title": "Goa State VAT - Alcohol", "company": COMPANY})
		_legacy_mode()


	def tearDown(self):
		frappe.set_user("Administrator")

	def as_(self, key):
		frappe.set_user(self.u[key])

	# ---- helpers ---------------------------------------------------------------------------------

	def requisition(self):
		self.as_("req")
		mr = frappe.get_doc({
			"doctype": "Material Request", "material_request_type": "Purchase", "company": COMPANY,
			"transaction_date": today(), "schedule_date": add_days(today(), 9), "bd_department": self.dept,
			"items": [
				{"item_code": BEER, "qty": 24, "warehouse": STORE, "schedule_date": add_days(today(), 9)},
				{"item_code": SODA, "qty": 48, "warehouse": STORE, "schedule_date": add_days(today(), 9)},
			],
		}).insert()
		return mr

	def receive_stock(self, item, qty, rate):
		frappe.set_user("Administrator")
		pr = frappe.get_doc({"doctype": "Purchase Receipt", "company": COMPANY, "supplier": SUPPLIER,
			"posting_date": today(), "set_warehouse": STORE, "taxes_and_charges": "",
			"items": [{"item_code": item, "qty": qty, "rate": rate, "warehouse": STORE}]})
		pr.insert()
		pr.set("taxes", [])
		pr.calculate_taxes_and_totals()
		pr.save()
		pr.submit()
		return pr

	def indent(self, qty=10):
		self.as_("req")
		mr = frappe.get_doc({
			"doctype": "Material Request", "material_request_type": "Material Transfer", "company": COMPANY,
			"transaction_date": today(), "schedule_date": today(), "bd_department": self.dept,
			"set_from_warehouse": STORE, "set_warehouse": BAR,
			"items": [{"item_code": BEER, "qty": qty, "from_warehouse": STORE, "warehouse": BAR, "schedule_date": today()}],
		}).insert()
		return apply_workflow(mr, "Submit Indent")

	def issue(self, indent, qty, authorise=False):
		from bigdaddy_hospitality.overrides.stock_entry import get_indent_items

		self.as_("store")
		m = get_indent_items(indent)
		se = frappe.new_doc("Stock Entry")
		se.update({"company": COMPANY, "stock_entry_type": m["stock_entry_type"], "bd_indent": indent,
			"from_warehouse": m["from_warehouse"], "to_warehouse": m["to_warehouse"], "bd_received_by": "Bar Supervisor",
			"bd_authorised_excess": 1 if authorise else 0})
		for it in m["items"]:
			row = {k: it.get(k) for k in ("item_code", "uom", "stock_uom", "conversion_factor", "s_warehouse",
				"t_warehouse", "material_request", "material_request_item", "bd_requested_qty", "bd_pending_qty")}
			row["qty"] = qty
			se.append("items", row)
		se.insert()
		se.submit()
		return se

	# ---- scenario 5: item auto-fetch ---------------------------------------------------------------

	def test_s5_item_auto_fetch(self):
		from erpnext.stock.get_item_details import get_item_details

		from bigdaddy_hospitality.overrides.material_request import get_line_context

		self.receive_stock(BEER, 30, 120)
		self.as_("req")
		ctx = get_line_context(BEER, STORE, COMPANY)
		self.assertEqual(ctx["is_stock_item"], 1)
		self.assertGreaterEqual(ctx["available_qty"], 30)
		self.assertEqual(ctx["default_supplier"], SUPPLIER)
		self.assertEqual(get_line_context("SVC-GLASS-CLEAN", STORE, COMPANY)["is_stock_item"], 0)
		d = get_item_details({"item_code": BEER, "company": COMPANY, "doctype": "Material Request",
			"warehouse": STORE, "buying_price_list": "Standard Buying", "price_list": "Standard Buying",
			"currency": "INR", "conversion_rate": 1, "plc_conversion_rate": 1, "qty": 2,
			"material_request_type": "Purchase", "transaction_date": today()})
		self.assertEqual((d["uom"], flt(d["rate"])), ("Bottle", 120.0))

	# ---- scenario 6 + 7: requisition -> approval -> PO (VAT) -> GRN -> invoice -------------------------

	def test_s6_s7_requisition_to_po_with_vat(self):
		mr = self.requisition()
		self.assertEqual(mr.bd_requisition_type, "Purchase Requisition")
		self.assertEqual(mr.bd_requested_by, self.u["req"])
		self.assertEqual(mr.items[0].bd_supplier, SUPPLIER)
		self.assertEqual(flt(mr.items[0].amount), 24 * 120)  # line total = qty x rate

		mr = apply_workflow(mr, "Send for Approval")
		from frappe.model.workflow import WorkflowTransitionError

		with self.assertRaises((frappe.PermissionError, WorkflowTransitionError)):  # requester cannot approve
			apply_workflow(mr, "Approve")
		self.as_("pm")
		mr = apply_workflow(frappe.get_doc("Material Request", mr.name), "Approve")
		self.assertEqual(mr.docstatus, 1)

		pos = frappe.get_all("Purchase Order Item", {"material_request": mr.name}, pluck="parent", distinct=True)
		self.assertEqual(len(pos), 1, "one draft PO per supplier")
		po = frappe.get_doc("Purchase Order", pos[0])
		self.assertEqual(po.supplier, SUPPLIER)
		lines = {i.item_code: i for i in po.items}
		self.assertEqual((lines[BEER].qty, lines[BEER].uom, flt(lines[BEER].rate)), (24, "Bottle", 120))
		self.assertEqual(lines[BEER].material_request_item, mr.items[0].name)
		# Scenario 7: 22% item-wise VAT only on the alcohol line, included in the document total
		self.assertEqual(flt(po.total_taxes_and_charges, 2), flt(24 * 120 * 0.22, 2))
		self.assertEqual(flt(po.grand_total, 2), flt(24 * 120 * 1.22 + 48 * 20, 2))
		po.submit()

		# duplicate prevention: nothing left to order, and an extra PO for the same line is refused
		from erpnext.stock.doctype.material_request.material_request import make_purchase_order

		self.assertEqual(flt(frappe.db.get_value("Material Request", mr.name, "per_ordered")), 100)
		from bigdaddy_hospitality.overrides.material_request import auto_create_purchase_orders

		self.assertEqual(auto_create_purchase_orders(frappe.get_doc("Material Request", mr.name)), [])
		dup = frappe.copy_doc(po)
		dup.items = dup.items[:1]
		dup.items[0].material_request, dup.items[0].material_request_item = mr.name, mr.items[0].name
		with self.assertRaises(frappe.ValidationError):  # ERPNext refuses the duplicate already at save
			dup.insert()
			dup.submit()

		# GRN against PO, then supplier invoice: VAT approval gate, then GL
		from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt
		from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

		self.as_("store")
		pr = make_purchase_receipt(po.name)
		pr.bd_gate_entry_no = "GE-001"
		pr.insert()
		pr.submit()
		self.assertEqual(pr.items[0].material_request, mr.name)  # traceability PR <- PO <- requisition
		self.assertEqual(flt(pr.total_taxes_and_charges, 2), flt(po.total_taxes_and_charges, 2))

		self.as_("acc")
		frappe.db.set_value("Item Tax Template", self.itt, {"bd_accountant_approved": 0, "bd_approved_by": None})
		pi = make_purchase_invoice(pr.name)
		pi.bill_no, pi.bill_date = "SUP-INV-1", today()
		pi.insert()
		with self.assertRaises(frappe.ValidationError):
			pi.submit()  # VAT treatment not approved yet
		itt = frappe.get_doc("Item Tax Template", self.itt)
		itt.bd_accountant_approved = 1
		itt.save()
		self.assertEqual(itt.bd_approved_by, self.u["acc"])
		pi.reload()
		pi.submit()
		vat_gl = gl_sum(pi.name, "Goa State VAT - BDH", "debit")
		self.assertEqual(flt(vat_gl, 2), flt(24 * 120 * 0.22, 2))

	def test_s7_sales_vat_example(self):
		frappe.db.set_value("Item Tax Template", self.itt, "bd_accountant_approved", 1)
		frappe.set_user("Administrator")
		si = frappe.get_doc({"doctype": "Sales Invoice", "company": COMPANY, "customer": "Walk-in Guest",
			"posting_date": today(), "due_date": today(), "update_stock": 0,
			"items": [{"item_code": BEER, "qty": 1, "rate": 10000}]})
		si.insert()
		# applied by Tax Rule: since the GST setup of 15 Nov 2026 the default in-state template carries VAT + CGST + SGST
		self.assertIn(si.taxes_and_charges, ("In-State VAT and GST - BDH", "Goa State VAT - BDH"))
		self.assertEqual((flt(si.net_total), flt(si.total_taxes_and_charges), flt(si.grand_total)), (10000, 2200, 12200))
		si.submit()
		credit = gl_sum(si.name, "Goa State VAT - BDH", "credit")
		self.assertEqual(flt(credit), 2200)  # posted to state VAT, not any GST account
		self.assertFalse(frappe.db.exists("GL Entry", {"voucher_no": si.name, "account": ["like", "%GST%"]}))

		non_alcohol = frappe.get_doc({"doctype": "Sales Invoice", "company": COMPANY, "customer": "Walk-in Guest",
			"posting_date": today(), "due_date": today(), "items": [{"item_code": SODA, "qty": 1, "rate": 100}]}).insert()
		self.assertEqual(flt(non_alcohol.total_taxes_and_charges), 0)

	# ---- scenarios 1-4: indent, partial issues, auto-hide, stock transfer --------------------------------

	def test_s1_to_s4_indent_lifecycle(self):
		from bigdaddy_hospitality.overrides.stock_entry import PENDING_FILTERS

		self.receive_stock(BEER, 100, 120)
		store0, bar0 = bin_qty(BEER, STORE), bin_qty(BEER, BAR)
		mr = self.indent(10)
		self.assertEqual((mr.workflow_state, mr.bd_requisition_type), ("Requested", "Material Indent"))
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "bd_indent_status"), "Pending")
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.u["store"], "document_name": mr.name}),
			"store manager notified of new indent")

		with self.assertRaises(frappe.ValidationError):  # cannot issue more than pending
			self.issue(mr.name, 11)

		se1 = self.issue(mr.name, 6)  # scenario 2 + 3: partial, voucher qty differs from indent qty
		self.assertEqual((bin_qty(BEER, STORE), bin_qty(BEER, BAR)), (store0 - 6, bar0 + 6))  # scenario 4
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "bd_indent_status"), "Partially Issued")
		self.assertEqual(frappe.db.get_value("Material Request Item", mr.items[0].name, ["qty", "bd_pending_qty"]), (10, 4))
		self.assertTrue(frappe.db.exists("Material Request", {"name": mr.name, **PENDING_FILTERS}), "still pending")
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.u["req"], "document_name": mr.name,
			"subject": ["like", "%partially issued%"]}))

		with self.assertRaises(frappe.ValidationError):
			self.issue(mr.name, 5)  # only 4 pending
		self.issue(mr.name, 4)
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "bd_indent_status"), "Fully Issued")
		self.assertFalse(frappe.db.exists("Material Request", {"name": mr.name, **PENDING_FILTERS}),
			"scenario 1: fully issued indent no longer offered")
		self.assertTrue(frappe.db.exists("Material Request", mr.name), "kept in history")
		self.assertEqual((bin_qty(BEER, STORE), bin_qty(BEER, BAR)), (store0 - 10, bar0 + 10))

		# reversal: cancelling an issue reopens the balance
		self.as_("store")
		frappe.get_doc("Stock Entry", se1.name).cancel()
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "bd_indent_status"), "Partially Issued")
		self.assertEqual((bin_qty(BEER, STORE), bin_qty(BEER, BAR)), (store0 - 4, bar0 + 4))

	def test_authorised_excess_issue(self):
		self.receive_stock(BEER, 50, 120)
		mr = self.indent(10)
		from bigdaddy_hospitality.overrides.stock_entry import validate_pending_qty

		draft = frappe.get_doc({"doctype": "Stock Entry", "company": COMPANY, "stock_entry_type": "Material Transfer",
			"bd_indent": mr.name, "bd_authorised_excess": 1, "items": [{"item_code": BEER, "qty": 11, "transfer_qty": 11,
			"conversion_factor": 1, "material_request": mr.name, "material_request_item": mr.items[0].name}]})
		self.as_("req")
		with self.assertRaises(frappe.PermissionError):  # only a Stock Manager can authorise
			validate_pending_qty(draft)
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Stock Settings", "mr_qty_allowance", 20)
		try:
			se = self.issue(mr.name, 11, authorise=True)
			self.assertEqual(se.docstatus, 1)
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_single_value("Stock Settings", "mr_qty_allowance", 0)

	# ---- POS billing location + scenario 8 reporting --------------------------------------------------

	def test_pos_location_and_reports(self):
		from bigdaddy_hospitality.big_daddy_hospitality.report.bd_indent_register.bd_indent_register import execute as indent_rep
		from bigdaddy_hospitality.big_daddy_hospitality.report.bd_night_audit.bd_night_audit import execute as night
		from bigdaddy_hospitality.big_daddy_hospitality.report.bd_outlet_sales_and_collection.bd_outlet_sales_and_collection import (
			execute as outlet_rep,
		)
		from bigdaddy_hospitality.big_daddy_hospitality.report.bd_stock_movement.bd_stock_movement import execute as moves

		frappe.db.set_value("Item Tax Template", self.itt, "bd_accountant_approved", 1)
		self.receive_stock(BEER, 40, 120)
		mr = self.indent(10)
		self.issue(mr.name, 6)
		self.issue(mr.name, 4)

		# POS sale at the bar, by the bar captain, from the bar's own stock
		self.as_("cap")
		opening = frappe.get_doc({"doctype": "POS Opening Entry", "company": COMPANY, "user": self.u["cap"],
			"pos_profile": self.pos, "period_start_date": now_datetime(),
			"posting_date": today(), "balance_details": [{"mode_of_payment": "Cash", "opening_amount": 500}]}).insert()
		opening.submit()
		bar_before = bin_qty(BEER, BAR)
		si = frappe.get_doc({"doctype": "Sales Invoice", "company": COMPANY, "customer": "Walk-in Guest", "is_pos": 1,
			"pos_profile": self.pos, "pos_opening_entry": opening.name, "update_stock": 1,
			"posting_date": today(), "items": [{"item_code": BEER, "qty": 2, "rate": 300}]})
		si.set_missing_values()
		si.set("payments", [])
		si.append("payments", {"mode_of_payment": "Cash", "amount": 500})
		si.append("payments", {"mode_of_payment": "UPI", "amount": 232})
		si.insert()
		si.submit()
		self.assertEqual(si.bd_outlet, "Aish-O-Rum Bar and Restaurant")
		self.assertEqual(si.set_warehouse or si.items[0].warehouse, BAR)
		self.assertEqual(flt(si.grand_total), 732)  # 600 + 22% VAT
		self.assertEqual(bin_qty(BEER, BAR), bar_before - 2)

		frappe.set_user("Administrator")
		row = next(r for r in indent_rep({"indent": mr.name})[1])
		self.assertEqual((row.requested_qty, row.issued_qty, row.pending_qty, row.indent_status), (10, 10, 0, "Fully Issued"))
		self.assertEqual(len(row.issue_vouchers.split(", ")), 2)
		self.assertEqual(indent_rep({"indent": mr.name, "status": "Open (Pending + Partial)"})[1], [])
		self.assertEqual(sum(r.qty for r in moves({"indent": mr.name})[1]), 10)

		mine = {"company": COMPANY, "from_date": today(), "to_date": today(), "outlet": "Aish-O-Rum Bar and Restaurant",
			"cashier": self.u["cap"]}  # isolate this test's sale from any other sales today
		out = outlet_rep({**mine, "group_by": "Outlet"})[1]
		self.assertEqual((flt(out[0]["gross_sales"]), flt(out[0]["tax"]), flt(out[0]["collected"])), (732, 132, 732))
		modes = {r["mode"]: r["collected"] for r in outlet_rep({**mine, "group_by": "Mode of Payment"})[1]}
		self.assertEqual((flt(modes["Cash"]), flt(modes["UPI"])), (500, 232))
		audit = night({"company": COMPANY, "date": today()})
		self.assertTrue(any(r["particular"] == "POS shifts still open" and r["count"] >= 1 for r in audit[1]))
