"""Test (demo) data for trying every Big Daddy flow - and removing it again.

	bench --site <site> execute bigdaddy_hospitality.setup.demo_data.seed_demo
	bench --site <site> execute bigdaddy_hospitality.setup.demo_data.remove_demo

Everything is created through the normal ERPNext / Big Daddy flows (workflow approvals, indents, issue
vouchers, POS, guest passes) and every created document is written, in creation order, to a ledger file
in the site's private folder. `remove_demo` cancels and deletes exactly those documents in reverse order
(with their GL / stock / payment ledger rows), so nothing else in the site is touched.
Masters are prefixed "DEMO" and transaction remarks carry "[DEMO]" so test data is easy to recognise.
"""

import json
import os
import random

import frappe
from frappe.model.workflow import apply_workflow
from frappe.utils import add_days, add_to_date, flt, get_datetime, now_datetime, nowdate, today

TAG = "[DEMO]"
LEDGER_FILE = "bd_demo_data.json"

SUPPLIERS = {"bev": "DEMO Goa Beverages Pvt Ltd", "food": "DEMO Fresh Farm Foods", "hk": "DEMO Hotel Supplies Co"}
GUESTS = ["DEMO Rahul Sharma", "DEMO Priya Nair", "DEMO Arjun Mehta", "DEMO Sara D'Souza", "DEMO Kabir Khan"]
CORPORATE = ["DEMO Acme Events Pvt Ltd", "DEMO Sunrise Travels"]

SALE_GROUPS = [("Juice", 4), ("Water", 2), ("Energy Drink", 2), ("Non-Alcoholic Drinks - Others", 3),
	("Dry Fruits,Peanuts & Chips", 3), ("Bakery Patissierie & Indian Sweets", 3), ("CHAT ITEMS", 3)]
KITCHEN_GROUPS = [("Groceries (101)", 4), ("Dairy Prod (104)", 3)]
BAR_GROUPS = [("Beer & Breezer", 3), ("Whiskey", 2)]
EXPENSES = [("Office Rent", 120000, 12, "November rent"), ("Salary", 350000, 10, "Staff salaries (advance)"),
	("Utility Expenses", 48000, 7, "Electricity and water"), ("Marketing Expenses", 25000, 5, "Social media promotion"),
	("Telephone Expenses", 6500, 3, "Phones and internet"), ("Office Maintenance Expenses", 9800, 2, "AC servicing")]
LEADS = [("DEMO Neha Kapoor", "Tata Consultancy (offsite)", "Open"), ("DEMO Rohan Verma", "Wedding party, 80 guests", "Replied"),
	("DEMO Meera Iyer", "Corporate New Year booking", "Interested")]
ISSUES = [("Guest complaint: slow service at High Tide", "Open"), ("POS printer jam at Bar 2", "Resolved")]


# ---- ledger -------------------------------------------------------------------------------------


def _ledger_path():
	return frappe.get_site_path("private", LEDGER_FILE)


def _load():
	path = _ledger_path()
	if os.path.exists(path):
		with open(path) as f:
			return json.load(f)
	return {"docs": [], "bins_before": [], "settings": {}}


def _save(ledger):
	with open(_ledger_path(), "w") as f:
		json.dump(ledger, f, indent=1)


class Seeder:
	def __init__(self, append=False, seed=42):
		self.ledger = _load()
		if self.ledger["docs"] and not append:
			frappe.throw("Demo data is already loaded. Run remove_demo first.")
		if not self.ledger["docs"]:
			self.ledger["bins_before"] = frappe.get_all("Bin", pluck="name")
		_save(self.ledger)
		self.company = frappe.defaults.get_global_default("company") or frappe.get_all("Company", pluck="name")[0]
		self.abbr = frappe.db.get_value("Company", self.company, "abbr")
		self.rng = random.Random(seed)
		self.stock = {}  # (warehouse, item) -> qty we know is there

	def log(self, doc):
		self.ledger["docs"].append([doc.doctype, doc.name])
		_save(self.ledger)
		frappe.db.commit()
		return doc

	def wh(self, name):
		return f"{name} - {self.abbr}"

	def as_user(self, user):
		frappe.set_user(user if frappe.db.exists("User", user) else "Administrator")

	# ---- masters ----

	def masters(self):
		sgroup = frappe.db.get_value("Supplier Group", {"is_group": 0}) or "All Supplier Groups"
		for name in SUPPLIERS.values():
			if not frappe.db.exists("Supplier", name):
				self.log(frappe.get_doc({"doctype": "Supplier", "supplier_name": name, "supplier_group": sgroup,
					"supplier_type": "Company"}).insert(set_name=name))
		cgroup_ind = frappe.db.get_value("Customer Group", {"name": "Individual", "is_group": 0}) or \
			frappe.db.get_value("Customer Group", {"is_group": 0})
		cgroup_co = frappe.db.get_value("Customer Group", {"name": "Commercial", "is_group": 0}) or cgroup_ind
		territory = frappe.db.get_value("Territory", {"name": "India", "is_group": 0}) or \
			frappe.db.get_value("Territory", {"is_group": 0})
		for name in GUESTS + CORPORATE:
			if not frappe.db.exists("Customer", name):
				corp = name in CORPORATE
				self.log(frappe.get_doc({"doctype": "Customer", "customer_name": name,
					"customer_type": "Company" if corp else "Individual",
					"customer_group": cgroup_co if corp else cgroup_ind, "territory": territory}).insert(set_name=name))

	def pick(self, groups, purchasable=False):
		out = []
		extra = {"is_purchase_item": 1} if purchasable else {"is_sales_item": 1}
		for group, n in groups:
			out += frappe.get_all("Item", filters={"item_group": group, "disabled": 0, "is_stock_item": 1,
				"has_variants": 0, "has_batch_no": 0, "has_serial_no": 0, **extra},
				fields=["name", "item_name", "stock_uom", "valuation_rate"], order_by="name", limit=n)
		for it in out:
			it.cost = flt(it.valuation_rate) or flt(frappe.db.get_value("Item Price",
				{"item_code": it.name, "buying": 1}, "price_list_rate")) or 50
		return out

	def prices(self, items):
		price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list") or "Standard Selling"
		for it in items:
			if frappe.db.exists("Item Price", {"item_code": it.name, "price_list": price_list}):
				it.price = flt(frappe.db.get_value("Item Price", {"item_code": it.name, "price_list": price_list},
					"price_list_rate"))
				continue
			it.price = max(30, round(it.cost * 2.5 / 10) * 10)
			self.log(frappe.get_doc({"doctype": "Item Price", "item_code": it.name, "price_list": price_list,
				"uom": it.stock_uom, "price_list_rate": it.price, "valid_from": add_days(today(), -30),
				"note": f"{TAG} test menu price"}).insert())

	# ---- stock ----

	def receipt(self, warehouse, rows, date):
		se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "company": self.company,
			"set_posting_time": 1, "posting_date": date, "posting_time": "09:00:00",
			"remarks": f"{TAG} Opening stock for testing",
			"items": [{"item_code": it.name, "qty": q, "uom": it.stock_uom, "conversion_factor": 1,
				"t_warehouse": warehouse, "basic_rate": it.cost} for it, q in rows]})
		se.insert(); se.submit(); self.log(se)
		for it, q in rows:
			self.stock[(warehouse, it.name)] = self.stock.get((warehouse, it.name), 0) + q

	def indent(self, dept, src, dst, rows, date, requester="Administrator"):
		self.as_user(requester)
		mr = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Material Transfer",
			"company": self.company, "transaction_date": date, "schedule_date": add_days(date, 1),
			"bd_department": f"{dept} - {self.abbr}", "set_from_warehouse": src, "set_warehouse": dst,
			"items": [{"item_code": it.name, "qty": q, "uom": it.stock_uom, "conversion_factor": 1,
				"from_warehouse": src, "warehouse": dst, "schedule_date": add_days(date, 1)} for it, q in rows]})
		mr.insert()
		frappe.set_user("Administrator")
		self.log(mr)
		mr = apply_workflow(frappe.get_doc("Material Request", mr.name), "Submit Indent")
		return mr.name

	def issue(self, indent, date, share=1.0, issuer="Administrator"):
		from bigdaddy_hospitality.overrides.stock_entry import get_indent_items

		self.as_user(issuer)
		data = get_indent_items(indent)
		items = []
		for d in data["items"]:
			d = dict(d)
			for k in ("name", "parent", "parenttype", "parentfield", "idx", "docstatus", "creation", "modified",
					"owner", "modified_by"):
				d.pop(k, None)
			d["qty"] = max(1, round(flt(d["qty"]) * share)) if share < 1 else d["qty"]
			d["transfer_qty"] = d["qty"] * flt(d.get("conversion_factor") or 1)
			items.append(d)
		se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": data["stock_entry_type"],
			"purpose": data["purpose"], "company": self.company, "from_warehouse": data["from_warehouse"],
			"to_warehouse": data["to_warehouse"], "bd_indent": indent, "bd_department": data["bd_department"],
			"set_posting_time": 1, "posting_date": date, "posting_time": "11:00:00",
			"remarks": f"{TAG} Issue voucher for {indent}", "items": items})
		se.insert(); se.submit()
		frappe.set_user("Administrator")
		self.log(se)
		for d in items:
			for w, sign in ((d.get("s_warehouse"), -1), (d.get("t_warehouse"), 1)):
				if w:
					self.stock[(w, d["item_code"])] = self.stock.get((w, d["item_code"]), 0) + sign * flt(d["transfer_qty"])

	# ---- purchasing ----

	def requisition(self, rows, date, final_state, approver="purchase.head@bigdaddy.in"):
		"""rows: [(item, qty, supplier)] -> Draft / Pending Approval / Rejected / Approved (+ POs)."""
		store = self.wh("Taleigao Main Store")
		mr = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase",
			"company": self.company, "transaction_date": date, "schedule_date": add_days(date, 3),
			"set_warehouse": store,
			"items": [{"item_code": it.name, "qty": q, "uom": it.stock_uom, "conversion_factor": 1,
				"warehouse": store, "schedule_date": add_days(date, 3), "bd_supplier": sup} for it, q, sup in rows]})
		mr.insert(); self.log(mr)
		if final_state == "Draft":
			return mr.name, []
		mr = apply_workflow(mr, "Send for Approval")
		if final_state == "Pending Approval":
			return mr.name, []
		self.as_user(approver)
		mr = apply_workflow(frappe.get_doc("Material Request", mr.name), "Reject" if final_state == "Rejected" else "Approve")
		frappe.set_user("Administrator")
		pos = []
		if final_state == "Approved":
			pos = frappe.get_all("Purchase Order Item", filters={"material_request": mr.name, "docstatus": 0},
				pluck="parent", distinct=True)
			for po in pos:
				self.ledger["docs"].append(["Purchase Order", po])
			_save(self.ledger)
		return mr.name, pos

	def submit_po(self, name, date):
		po = frappe.get_doc("Purchase Order", name)
		po.transaction_date = date
		for d in po.items:
			d.schedule_date = add_days(date, 2)
			if not flt(d.rate):  # no buying price on the item: use its cost
				d.rate = flt(frappe.db.get_value("Item", d.item_code, "valuation_rate")) or 50
		po.schedule_date = add_days(date, 2)
		po.save()
		if po.get("workflow_state") and frappe.db.exists("Workflow", {"document_type": "Purchase Order", "is_active": 1}):
			po = apply_workflow(po, "Send for Approval")
			po = apply_workflow(frappe.get_doc("Purchase Order", po.name), "Approve")
		else:
			po.submit()
		return po

	def grn(self, po_name, date):
		from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt

		pr = make_purchase_receipt(po_name)
		pr.update({"set_posting_time": 1, "posting_date": date, "posting_time": "10:30:00",
			"bd_received_by": "stores@bigdaddy.in" if frappe.db.exists("User", "stores@bigdaddy.in") else None,
			"bd_gate_entry_no": f"GE-{self.rng.randint(1000, 9999)}", "remarks": f"{TAG} Goods received"})
		pr.insert(); pr.submit(); self.log(pr)
		for d in pr.items:
			self.stock[(d.warehouse, d.item_code)] = self.stock.get((d.warehouse, d.item_code), 0) + flt(d.stock_qty)
		return pr.name

	def purchase_invoice(self, pr_name, date):
		from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

		pi = make_purchase_invoice(pr_name)
		pi.update({"set_posting_time": 1, "posting_date": date, "bill_no": f"INV-{self.rng.randint(10000, 99999)}",
			"bill_date": date, "remarks": f"{TAG} Supplier bill"})
		pi.insert(); pi.submit(); self.log(pi)
		return pi.name

	def pay(self, doctype, name, date, amount=None, mode="Cash"):
		from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

		pe = get_payment_entry(doctype, name, party_amount=amount)
		pe.update({"posting_date": date, "mode_of_payment": mode, "reference_no": f"DEMO-{self.rng.randint(100000, 999999)}",
			"reference_date": date, "remarks": f"{TAG} Payment for {name}"})
		account = frappe.db.get_value("Mode of Payment Account", {"parent": mode, "company": self.company},
			"default_account")
		if account:  # money goes to / comes from the account behind the chosen payment mode
			pe.set("paid_to" if pe.payment_type == "Receive" else "paid_from", account)
		pe.insert(); pe.submit(); self.log(pe)
		return pe.name

	# ---- sales ----

	def outlet_bill(self, outlet, items, date, hour):
		profile = frappe.db.get_value("Outlet", outlet, "pos_profile")
		wh = frappe.db.get_value("Outlet", outlet, "warehouse")
		lines = []
		for it in self.rng.sample(items, self.rng.randint(1, 3)):
			q = self.rng.randint(1, 3)
			if self.stock.get((wh, it.name), 0) >= q:
				lines.append({"item_code": it.name, "qty": q, "uom": it.stock_uom, "conversion_factor": 1})
				self.stock[(wh, it.name)] -= q
		if not lines:
			return None
		si = frappe.get_doc({"doctype": "Sales Invoice", "company": self.company, "customer": "Walk-in Guest",
			"is_pos": 1, "pos_profile": profile, "update_stock": 1, "set_posting_time": 1, "posting_date": date,
			"posting_time": f"{hour:02d}:{self.rng.randint(0, 59):02d}:00", "remarks": f"{TAG} Outlet bill",
			"items": lines})
		si.set_missing_values()
		si.posting_date = date
		si.save()
		self._pay_pos(si)
		si.submit(); self.log(si)
		return si.name

	def _pay_pos(self, si):
		total = flt(si.rounded_total or si.grand_total)
		mode = self.rng.choices(["Cash", "UPI", "Credit Card"], weights=[4, 4, 2])[0]
		si.set("payments", [])
		si.append("payments", {"mode_of_payment": mode, "amount": total})
		si.save()

	def credit_invoice(self, customer, item, qty, date):
		si = frappe.get_doc({"doctype": "Sales Invoice", "company": self.company, "customer": customer,
			"set_posting_time": 1, "posting_date": date, "due_date": add_days(date, 15),
			"remarks": f"{TAG} Group booking", "items": [{"item_code": item, "qty": qty,
				"rate": frappe.db.get_value("Package Plan", {"item": item}, "rate")}]})
		si.set_missing_values()
		si.posting_date, si.due_date = date, add_days(date, 15)
		si.items[0].rate = frappe.db.get_value("Package Plan", {"item": item}, "rate")
		si.insert(); si.submit(); self.log(si)
		return si.name

	def guest_pass(self, guest, plan, channel, pay_mode, check_in=False, redeem=()):
		from bigdaddy_hospitality.api import make_sales_invoice

		gp = frappe.get_doc({"doctype": "Guest Pass", "guest_name": guest.replace("DEMO ", ""), "customer": guest,
			"mobile_no": f"+91-98{self.rng.randint(10000000, 99999999)}", "id_type": "Aadhaar",
			"id_number": f"XXXX-XXXX-{self.rng.randint(1000, 9999)}", "age_confirmed": 1, "package_plan": plan,
			"company": self.company, "booking_channel": channel, "visit_date": today()})
		gp.insert()
		si_name = make_sales_invoice(gp.name)
		if not pay_mode:  # unpaid: pass and invoice stay draft
			self.log(frappe.get_doc("Sales Invoice", si_name)); self.log(gp)
			return gp.name
		si = frappe.get_doc("Sales Invoice", si_name)
		si.remarks = f"{TAG} {si.remarks or ''}"
		si.submit(); self.log(si)
		self.pay("Sales Invoice", si.name, today(), mode=pay_mode)
		gp = frappe.get_doc("Guest Pass", gp.name)
		gp.submit(); self.log(gp)
		if check_in:
			gp.check_in()
			for benefit, outlet in redeem:
				r = frappe.get_doc({"doctype": "Package Redemption", "guest_pass": gp.name, "benefit": benefit,
					"outlet": outlet, "qty": 1, "remarks": f"{TAG} test redemption"})
				r.insert(); r.submit(); self.log(r)
		return gp.name

	def pos_shift(self, user, outlet, items, bills, close):
		from erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry import make_closing_entry_from_opening

		profile = frappe.db.get_value("Outlet", outlet, "pos_profile")
		wh = frappe.db.get_value("Outlet", outlet, "warehouse")
		self.as_user(user)
		op = frappe.get_doc({"doctype": "POS Opening Entry", "pos_profile": profile, "user": frappe.session.user,
			"company": self.company, "period_start_date": max(get_datetime(nowdate()), add_to_date(now_datetime(), hours=-1)),
			"posting_date": nowdate(), "balance_details": [{"mode_of_payment": "Cash", "opening_amount": 2000}]})
		op.insert(); op.submit(); self.log(op)
		for _ in range(bills):
			lines = []
			for it in self.rng.sample(items, 2):
				if self.stock.get((wh, it.name), 0) >= 1:
					lines.append({"item_code": it.name, "qty": 1, "uom": it.stock_uom, "conversion_factor": 1})
					self.stock[(wh, it.name)] -= 1
			if not lines:
				continue
			si = frappe.get_doc({"doctype": "Sales Invoice", "company": self.company, "customer": "Walk-in Guest",
				"is_pos": 1, "is_created_using_pos": 1, "pos_profile": profile, "update_stock": 1,
				"remarks": f"{TAG} POS bill", "items": lines})
			si.set_missing_values(); si.save()
			self._pay_pos(si)
			si.submit(); self.log(si)
		if close:
			cl = make_closing_entry_from_opening(op)
			for p in cl.payment_reconciliation:
				p.closing_amount = flt(p.expected_amount)
			cl.insert(); cl.submit(); self.log(cl)
		frappe.set_user("Administrator")

	def night_audit_cases(self, items):
		"""One cancelled and one draft bill today, so the night audit has something to flag."""
		outlet = "Bar 2"
		profile = frappe.db.get_value("Outlet", outlet, "pos_profile")
		wh = frappe.db.get_value("Outlet", outlet, "warehouse")
		for cancel in (True, False):
			it = next(i for i in items if self.stock.get((wh, i.name), 0) >= 1)
			si = frappe.get_doc({"doctype": "Sales Invoice", "company": self.company, "customer": "Walk-in Guest",
				"is_pos": 1, "pos_profile": profile, "update_stock": 1,
				"remarks": f"{TAG} {'Cancelled (wrong item)' if cancel else 'Draft bill left open'}",
				"items": [{"item_code": it.name, "qty": 1, "uom": it.stock_uom, "conversion_factor": 1}]})
			si.set_missing_values(); si.save()
			if cancel:
				self._pay_pos(si)
				si.submit(); si.cancel()
			self.log(si)

	def expenses(self, d):
		cost_center = frappe.db.get_value("Company", self.company, "cost_center")
		bank = frappe.db.get_value("Account", {"company": self.company, "account_type": "Bank", "is_group": 0})
		for account, amount, back, title in EXPENSES:
			acc = f"{account} - {self.abbr}"
			if not frappe.db.exists("Account", acc):
				continue
			je = frappe.get_doc({"doctype": "Journal Entry", "voucher_type": "Bank Entry", "company": self.company,
				"posting_date": d(back), "cheque_no": f"DEMO-{self.rng.randint(1000, 9999)}", "cheque_date": d(back),
				"user_remark": f"{TAG} {title}", "accounts": [
					{"account": acc, "debit_in_account_currency": amount, "cost_center": cost_center},
					{"account": bank, "credit_in_account_currency": amount, "cost_center": cost_center}]})
			je.insert(); je.submit(); self.log(je)

	def crm_and_support(self, d):
		for name, note, status in LEADS:
			first, _, last = name.replace("DEMO ", "").partition(" ")
			self.log(frappe.get_doc({"doctype": "Lead", "first_name": f"DEMO {first}", "last_name": last,
				"company_name": note, "status": status, "company": self.company,
				"mobile_no": f"+91-97{self.rng.randint(10000000, 99999999)}"}).insert())
		project = frappe.get_doc({"doctype": "Project", "project_name": "DEMO New Year Eve Gala",
			"company": self.company, "expected_start_date": today(), "expected_end_date": add_days(today(), 45),
			"notes": f"{TAG} event planning"}).insert()
		self.log(project)
		for subject, days, status in (("Book live band", 10, "Working"), ("Print invitations", 20, "Open"),
				("Order decorations", 30, "Open")):
			self.log(frappe.get_doc({"doctype": "Task", "subject": f"DEMO {subject}", "project": project.name,
				"status": status, "exp_end_date": add_days(today(), days)}).insert())
		for subject, status in ISSUES:
			self.log(frappe.get_doc({"doctype": "Issue", "subject": f"DEMO {subject}", "status": status,
				"company": self.company, "description": f"{TAG} test ticket"}).insert())

	def customer(self, name, corporate=True):
		if frappe.db.exists("Customer", name):
			return name
		group = frappe.db.get_value("Customer Group", {"name": "Commercial" if corporate else "Individual", "is_group": 0}) \
			or frappe.db.get_value("Customer Group", {"is_group": 0})
		territory = frappe.db.get_value("Territory", {"name": "India", "is_group": 0}) or \
			frappe.db.get_value("Territory", {"is_group": 0})
		self.log(frappe.get_doc({"doctype": "Customer", "customer_name": name, "customer_group": group,
			"customer_type": "Company" if corporate else "Individual", "territory": territory}).insert(set_name=name))
		return name

	def package_invoice(self, customer, qtys, date, remarks, pay_mode=None, pay_share=1.0, pay_after=0):
		"""Entry-package sale (non-stock). qtys: {plan: qty}. Paid in full/part, now or later, or left on credit."""
		items = []
		for plan, qty in qtys.items():
			if qty > 0:
				item, rate = frappe.db.get_value("Package Plan", plan, ["item", "rate"])
				items.append({"item_code": item, "qty": qty, "rate": rate})
		if not items:
			return None
		si = frappe.get_doc({"doctype": "Sales Invoice", "company": self.company, "customer": customer,
			"set_posting_time": 1, "posting_date": date, "posting_time": f"{self.rng.randint(12, 23):02d}:{self.rng.randint(0, 59):02d}:00",
			"due_date": add_days(date, 15), "remarks": f"{TAG} {remarks}", "items": items})
		si.set_missing_values()
		si.posting_date, si.due_date = date, add_days(date, 15)
		for row, src in zip(si.items, items):
			row.rate = src["rate"]
		si.insert(); si.submit(); self.log(si)
		if pay_mode:
			pay_date = min(add_days(date, pay_after), today())
			amount = None if pay_share >= 1 else round(flt(si.grand_total) * pay_share)
			self.pay("Sales Invoice", si.name, pay_date, amount=amount, mode=pay_mode)
		return si


ALCOHOL_GROUPS = ("Beer & Breezer", "Whiskey", "Gin & Fenny", "Liquer & Cognac - Others",
	"Alcoholic Drinks / Liquor - Others", "Alcoholic Beverages")


def seed_pos(mapping_file: str | None = None):
	"""POS counters ready to demo: a test price for every sellable item, stock at every counter and product photos.

	mapping_file: JSON {item_code: {"file": local image path, "title", "license", "artist", "source"}} (Wikimedia Commons).
	"""
	frappe.set_user("Administrator")
	s = Seeder(append=True, seed=11)
	price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list") or "Standard Selling"
	items = frappe.get_all("Item", filters={"disabled": 0, "is_sales_item": 1, "has_variants": 0},
		fields=["name", "item_name", "item_group", "stock_uom", "valuation_rate", "is_stock_item", "has_batch_no",
			"has_serial_no", "image"], order_by="name")
	priced = set(frappe.get_all("Item Price", filters={"price_list": price_list}, pluck="item_code"))
	buying = {r.item_code: r.price_list_rate for r in frappe.get_all("Item Price", filters={"buying": 1},
		fields=["item_code", "price_list_rate"])}
	made_prices = 0
	for it in items:
		it.cost = flt(it.valuation_rate) or flt(buying.get(it.name)) or 50
		if it.name in priced:
			continue
		markup = 3 if it.item_group in ALCOHOL_GROUPS else 2.5
		s.log(frappe.get_doc({"doctype": "Item Price", "item_code": it.name, "price_list": price_list,
			"uom": it.stock_uom, "price_list_rate": max(30, round(it.cost * markup / 10) * 10),
			"valid_from": add_days(today(), -30), "note": f"{TAG} test menu price"}).insert())
		made_prices += 1

	# stock at every POS counter (and the warehouse of any other POS profile, e.g. "GOA")
	warehouses = sorted(set(frappe.get_all("POS Profile", filters={"disabled": 0}, pluck="warehouse")) - {None, ""})
	stock_items = [it for it in items if it.is_stock_item and not it.has_batch_no and not it.has_serial_no]
	for wh in warehouses:
		se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "company": s.company,
			"set_posting_time": 1, "posting_date": add_days(today(), -3), "posting_time": "08:00:00",
			"remarks": f"{TAG} Counter stock for POS demo",
			"items": [{"item_code": it.name, "qty": s.rng.choice([12, 24, 36, 48, 60]), "uom": it.stock_uom,
				"conversion_factor": 1, "t_warehouse": wh, "basic_rate": it.cost} for it in stock_items]})
		se.insert(); se.submit(); s.log(se)

	# product photos
	images = 0
	if mapping_file:
		with open(mapping_file) as f:
			mapping = json.load(f)
		files, credits = {}, []
		before = s.ledger.setdefault("item_images", {})
		for it in items:
			m = mapping.get(it.name)
			if not m or not os.path.exists(m["file"]):
				continue
			path = m["file"]
			if path not in files:
				with open(path, "rb") as fh:
					fdoc = frappe.get_doc({"doctype": "File", "file_name": "demo_" + os.path.basename(path),
						"is_private": 0, "content": fh.read()})
					fdoc.save(ignore_permissions=True)
				s.log(fdoc)
				files[path] = fdoc.file_url
				credits.append(f"{fdoc.file_url} | {m.get('title')} | {m.get('license')} | {m.get('artist')} | {m.get('source')}")
			if it.name not in before:
				before[it.name] = it.image or ""
			frappe.db.set_value("Item", it.name, "image", files[path], update_modified=False)
			images += 1
		_save(s.ledger)
		with open(frappe.get_site_path("private", "bd_demo_image_credits.txt"), "w") as f:
			f.write("Demo product photos from Wikimedia Commons (file | title | licence | author | source)\n" + "\n".join(credits))
		frappe.clear_cache(doctype="Item")
	frappe.db.commit()
	print(f"POS demo: {made_prices} prices, stock at {len(warehouses)} counters ({len(stock_items)} items each), {images} item photos")


def seed_more():
	"""Second batch (about Rs 1 crore of sales over 30 days). Adds to the same removal ledger."""
	frappe.set_user("Administrator")
	s = Seeder(append=True, seed=7)
	d = lambda n: add_days(today(), -n)  # noqa: E731
	modes = ["Cash", "UPI", "Credit Card"]
	walkin = "Walk-in Guest"
	web = s.customer("DEMO Website Bookings")
	agents = [s.customer(n) for n in ("DEMO Goa Holidays Travel", "DEMO Sunrise Travels", "DEMO Coastline Tours")]
	corporates = [s.customer(n) for n in ("DEMO Coastal Pharma Ltd", "DEMO Bluewave Tech Pvt Ltd",
		"DEMO Mandovi Weddings & Events", "DEMO Western Ghats Realty", "DEMO Acme Events Pvt Ltd")]

	# entry desk takings, every day for 30 days
	for back in range(30, 0, -1):
		date = d(back)
		weekend = frappe.utils.getdate(date).weekday() >= 4
		boost = 1.4 if weekend else 1.0
		for mode in modes:
			s.package_invoice(walkin, {
				"Signature Combo": round(s.rng.randint(5, 10) * boost), "Premium Combo": round(s.rng.randint(3, 6) * boost),
				"VIP Combo": round(s.rng.randint(1, 4) * boost), "Poker Tournament (Couple)": s.rng.randint(0, 1)},
				date, f"Entry desk takings ({mode})", pay_mode=mode)
		s.package_invoice(web, {"Signature Combo": s.rng.randint(4, 9), "Premium Combo": s.rng.randint(2, 5)},
			date, "Website bookings", pay_mode="UPI")
		if back % 3 == 0:  # travel agent group, on credit, paid a week later (recent ones still owed)
			s.package_invoice(s.rng.choice(agents), {"Premium Combo": s.rng.randint(8, 16), "VIP Combo": s.rng.randint(3, 8)},
				date, "Travel agent group", pay_mode="Wire Transfer" if back > 7 else None, pay_share=0.8, pay_after=7)

	# corporate events
	for back, cust, guests in ((27, corporates[0], 60), (21, corporates[1], 45), (16, corporates[2], 80),
			(9, corporates[3], 40), (5, corporates[4], 55), (2, corporates[2], 70)):
		s.package_invoice(cust, {"Signature Combo": guests, "Premium Combo": guests // 4}, d(back),
			"Corporate event booking", pay_mode="Wire Transfer" if back > 6 else None, pay_share=0.6, pay_after=3)

	# more guests today, and bookings for tomorrow
	names = ["Aditi Rao", "Vivek Menon", "Farhan Ali", "Ishita Sen", "Karan Malhotra", "Lina Fernandes",
		"Manish Gupta", "Nisha Pillai", "Omkar Naik", "Pooja Shetty"]
	plans = ["Signature Combo", "Premium Combo", "VIP Combo", "Signature Combo", "Premium Combo"]
	for i, n in enumerate(names):
		cust = s.customer(f"DEMO {n}", corporate=False)
		plan = plans[i % len(plans)]
		redeem = {"Signature Combo": [("Buffet Dinner", "Aish-O-Rum Bar and Restaurant")],
			"Premium Combo": [("Lounge Access", "High Tide Rooftop Restaurant")], "VIP Combo": []}[plan]
		s.guest_pass(cust, plan, s.rng.choice(["Walk-in", "Online", "Travel Agent"]), s.rng.choice(modes),
			check_in=i < 7, redeem=redeem if i < 5 else ())

	# bigger purchases: liquor and kitchen
	bar = s.pick([("Whiskey", 6), ("Beer & Breezer", 6), ("Gin & Fenny", 3)], True)
	kitchen = s.pick([("Groceries (101)", 8), ("Dairy Prod (104)", 6), ("FROZEN VEG & NON VEG STATER", 4)], True)
	for back, rows in ((25, [(it, 120, SUPPLIERS["bev"]) for it in bar]),
			(18, [(it, 60, SUPPLIERS["food"]) for it in kitchen]),
			(8, [(it, 96, SUPPLIERS["bev"]) for it in bar[:8]] + [(it, 40, SUPPLIERS["food"]) for it in kitchen[:6]])):
		_, pos = s.requisition(rows, d(back), "Approved")
		for po_name in pos:
			po = s.submit_po(po_name, d(back - 1))
			pr = s.grn(po.name, d(back - 2))
			if po.supplier == SUPPLIERS["food"]:
				pi = s.purchase_invoice(pr, d(back - 3))
				if back > 10:
					s.pay("Purchase Invoice", pi, d(back - 6))

	# last month's running costs
	cost_center = frappe.db.get_value("Company", s.company, "cost_center")
	bank = frappe.db.get_value("Account", {"company": s.company, "account_type": "Bank", "is_group": 0})
	for account, amount, back, title in (("Office Rent", 120000, 28, "October rent"), ("Salary", 1650000, 16, "October salaries"),
			("Utility Expenses", 185000, 20, "October electricity and water"), ("Marketing Expenses", 240000, 24,
			"Diwali campaign"), ("Telephone Expenses", 18000, 19, "October phones and internet"),
			("Miscellaneous Expenses", 42000, 11, "Licences and permits")):
		acc = f"{account} - {s.abbr}"
		if not frappe.db.exists("Account", acc):
			continue
		je = frappe.get_doc({"doctype": "Journal Entry", "voucher_type": "Bank Entry", "company": s.company,
			"posting_date": d(back), "cheque_no": f"DEMO-{s.rng.randint(1000, 9999)}", "cheque_date": d(back),
			"user_remark": f"{TAG} {title}", "accounts": [
				{"account": acc, "debit_in_account_currency": amount, "cost_center": cost_center},
				{"account": bank, "credit_in_account_currency": amount, "cost_center": cost_center}]})
		je.insert(); je.submit(); s.log(je)

	# more CRM and support
	for name, note, status in (("DEMO Arvind Shah", "Pharma conference, 120 pax", "Open"), ("DEMO Sneha Kulkarni",
			"Birthday party, 30 guests", "Interested"), ("DEMO Tushar Desai", "Poker league sponsorship", "Replied"),
			("DEMO Ritu Bhatia", "Bachelor party", "Opportunity"), ("DEMO Gaurav Sinha", "Bank annual day", "Open")):
		first, _, last = name.replace("DEMO ", "").partition(" ")
		s.log(frappe.get_doc({"doctype": "Lead", "first_name": f"DEMO {first}", "last_name": last, "company_name": note,
			"status": status, "company": s.company, "mobile_no": f"+91-96{s.rng.randint(10000000, 99999999)}"}).insert())
	for subject, status in (("Guest lost jacket at Daddy's Club", "Open"), ("AC not cooling in Hazoor lounge", "Replied"),
			("Refund request: double charge on card", "Open")):
		s.log(frappe.get_doc({"doctype": "Issue", "subject": f"DEMO {subject}", "status": status, "company": s.company,
			"description": f"{TAG} test ticket"}).insert())

	frappe.db.commit()
	total = frappe.db.sql("select sum(base_grand_total) from `tabSales Invoice` where docstatus=1")[0][0]
	print("batch 2 loaded; ledger now", len(s.ledger["docs"]), "documents; total sales", round(flt(total)))


def seed_demo():
	frappe.set_user("Administrator")
	s = Seeder()
	d = lambda n: add_days(today(), -n)  # noqa: E731
	s.masters()
	sale, kitchen, bar = s.pick(SALE_GROUPS), s.pick(KITCHEN_GROUPS, True), s.pick(BAR_GROUPS, True)
	s.prices(sale)

	# opening stock in the two main stores
	taleigao, karmali = s.wh("Taleigao Main Store"), s.wh("Karmali Main Store")
	outlets = frappe.get_all("Outlet", {"is_active": 1, "warehouse": ["is", "set"], "pos_profile": ["is", "set"]},
		pluck="name", order_by="name")
	s.receipt(taleigao, [(it, 25 * len(outlets) + 20) for it in sale] + [(it, 40) for it in kitchen], d(14))
	s.receipt(karmali, [(it, 30) for it in sale[:5]] + [(it, 25) for it in kitchen], d(14))

	# indents from the outlets, issued by stores
	for outlet in outlets:
		ind = s.indent("Food & Beverage", taleigao, frappe.db.get_value("Outlet", outlet, "warehouse"),
			[(it, 20) for it in sale], d(13), requester="fnb.manager@bigdaddy.in")
		s.issue(ind, d(13), issuer="stores@bigdaddy.in")
	part = s.indent("Food & Beverage", taleigao, s.wh("Guest Kitchen"), [(it, 10) for it in kitchen], d(2),
		requester="fnb.manager@bigdaddy.in")
	s.issue(part, d(1), share=0.5, issuer="stores@bigdaddy.in")  # partly issued
	s.indent("Staff Kitchen", karmali, s.wh("Staff Kitchen"), [(it, 8) for it in kitchen], d(1),
		requester="fnb.manager@bigdaddy.in")  # waiting to be issued
	s.indent("Housekeeping", karmali, s.wh("Housekeeping"), [(kitchen[0], 5)], d(0))

	# purchasing: approved -> PO -> GRN -> bill -> payment; and the other workflow states
	_, pos = s.requisition([(it, 48, SUPPLIERS["bev"]) for it in bar] + [(it, 20, SUPPLIERS["food"]) for it in kitchen],
		d(13), "Approved")
	for po_name in pos:
		po = s.submit_po(po_name, d(12))
		pr = s.grn(po.name, d(11))
		if po.supplier == SUPPLIERS["food"]:  # alcohol bills wait for the accountant's VAT approval
			pi = s.purchase_invoice(pr, d(10))
			s.pay("Purchase Invoice", pi, d(5))
	_, pos = s.requisition([(it, 15, SUPPLIERS["food"]) for it in kitchen[:3]], d(6), "Approved")
	for po_name in pos:
		s.submit_po(po_name, d(5))  # ordered, not yet received
	s.requisition([(it, 24, SUPPLIERS["bev"]) for it in bar[:2]], d(2), "Pending Approval")
	s.requisition([(kitchen[-1], 50, SUPPLIERS["food"])], d(3), "Rejected")
	s.requisition([(kitchen[0], 10, SUPPLIERS["food"])], d(0), "Draft")

	# outlet sales for the last 11 days
	for back in range(11, 0, -1):
		for outlet in outlets:
			for _ in range(s.rng.randint(1, 3)):
				s.outlet_bill(outlet, sale, d(back), s.rng.randint(18, 23))

	# corporate / agent bookings on credit (receivables)
	acme = s.credit_invoice(CORPORATE[0], "PKG-SIGNATURE-COMBO", 10, d(8))
	s.pay("Sales Invoice", acme, d(6), amount=25000, mode="Wire Transfer" if frappe.db.get_value(
		"Mode of Payment Account", {"parent": "Wire Transfer", "company": s.company}, "default_account") else "Cash")
	s.credit_invoice(CORPORATE[1], "PKG-PREMIUM-COMBO", 6, d(4))

	# today: guest passes, check-ins, redemptions
	s.guest_pass(GUESTS[0], "Signature Combo", "Walk-in", "Cash", True,
		[("Buffet Dinner", "Aish-O-Rum Bar and Restaurant"), ("Promotional Voucher", "Gaming Floor")])
	s.guest_pass(GUESTS[1], "Premium Combo", "Online", "UPI", True,
		[("Lounge Access", "High Tide Rooftop Restaurant"), ("Snacks", "Daddy's Club")])
	s.guest_pass(GUESTS[2], "VIP Combo", "Travel Agent", "Credit Card", False)
	s.guest_pass(GUESTS[3], "Poker Tournament (Couple)", "Walk-in", "UPI", True, [("Tournament Entry", "Gaming Floor")])
	s.guest_pass(GUESTS[4], "Signature Combo", "Walk-in", None)  # unpaid draft

	# today: POS shifts (one closed, one still open)
	s.pos_shift("pos.cashier@bigdaddy.in", "Bar 1", sale, bills=4, close=True)
	s.pos_shift("aishorum.captain@bigdaddy.in", "Aish-O-Rum Bar and Restaurant", sale, bills=3, close=False)

	s.night_audit_cases(sale)
	s.expenses(d)
	s.crm_and_support(d)

	frappe.db.commit()
	summary = {}
	for dt, _ in s.ledger["docs"]:
		summary[dt] = summary.get(dt, 0) + 1
	print("demo data loaded:", summary)
	return summary


# ---- removal ------------------------------------------------------------------------------------


def remove_demo():
	frappe.set_user("Administrator")
	ledger = _load()
	docs = ledger["docs"]
	if not docs:
		print("no demo data recorded")
		return
	if frappe.db.get_single_value("Accounts Settings", "enable_immutable_ledger"):
		frappe.throw("Immutable Ledger is enabled; cancelled demo transactions cannot be deleted.")
	old = frappe.db.get_single_value("Accounts Settings", "delete_linked_ledger_entries")
	frappe.db.set_single_value("Accounts Settings", "delete_linked_ledger_entries", 1)
	frappe.db.commit()
	names = [n for _, n in docs]
	removed, failed = 0, []
	for item, image in (ledger.get("item_images") or {}).items():  # put item photos back as they were
		if frappe.db.exists("Item", item):
			frappe.db.set_value("Item", item, "image", image or None, update_modified=False)
	frappe.db.commit()
	try:
		for dt, name in reversed(docs):
			if not frappe.db.exists(dt, name):
				continue
			try:
				doc = frappe.get_doc(dt, name)
				if doc.docstatus == 1:
					if doc.meta.get_field("workflow_state") and frappe.get_all("Workflow",
							{"document_type": dt, "is_active": 1}):
						apply_workflow(doc, "Cancel")
					else:
						doc.flags.ignore_links = True
						doc.cancel()
				frappe.delete_doc(dt, name, force=True, ignore_permissions=True)
				frappe.db.commit()
				removed += 1
			except Exception as e:
				frappe.db.rollback()
				failed.append((dt, name, str(e)[:200]))
		for dt, field in (("Notification Log", "document_name"), ("Workflow Action", "reference_name"),
				("ToDo", "reference_name"), ("Repost Item Valuation", "voucher_no"), ("Comment", "reference_name")):
			frappe.db.delete(dt, {field: ["in", names]})
		before = set(ledger.get("bins_before") or [])
		for b in frappe.get_all("Bin", fields=["name", "actual_qty", "reserved_qty", "ordered_qty", "indented_qty",
				"projected_qty"]):
			if b.name not in before and not any(flt(b[k]) for k in ("actual_qty", "reserved_qty", "ordered_qty",
					"indented_qty", "projected_qty")):
				frappe.db.delete("Bin", {"name": b.name})
	finally:
		frappe.db.set_single_value("Accounts Settings", "delete_linked_ledger_entries", old or 0)
		frappe.db.commit()
	if failed:
		ledger["docs"] = [[dt, n] for dt, n in docs if frappe.db.exists(dt, n)]
		_save(ledger)
		print("removed", removed, "- could not remove:", failed)
	else:
		os.remove(_ledger_path())
		print("removed", removed, "demo documents; nothing left")
	return {"removed": removed, "failed": failed}
