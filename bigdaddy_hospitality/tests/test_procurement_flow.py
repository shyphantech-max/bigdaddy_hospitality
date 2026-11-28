"""Big Daddy procurement: acceptance scenarios (brief section 25), each run as the real role.

Run on the DEV site with the controls enabled:
	bench --site bigdaddy.localhost run-tests --module bigdaddy_hospitality.tests.test_procurement_flow
Requires bigdaddy_hospitality.procurement.setup.apply(companies=1, users=1, enable=1) on the site.
Everything a test creates is rolled back.
"""

import re

import frappe
from frappe.model.workflow import apply_workflow
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, getdate, today

from bigdaddy_hospitality.procurement import approval, enabled, reset_cache
from bigdaddy_hospitality.procurement.setup import COMPANIES, PURCHASE_USERS

GGHL = "Golden Globe Hotels Private Limited"
WRE = "Worldwide Resorts and Entertainment Pvt. Ltd."
LOC, LOC2 = "GGHL-HO", "GGHL-MRJ"
STORE = "Head Office Store - BD"
FB, ENG = "BDTT F&B Supplies", "BDTT Engineering"  # test-only groups (independent of demo data)
ITEMS = {"BDTT-FB-01": FB, "BDTT-FB-02": FB, "BDTT-ENG-01": ENG, "BDTT-ENG-02": ENG}
D = "@bdtest.example.com"
USERS = {
	"req": ["BD Department Requester"], "req2": ["BD Department Requester"], "dhead": ["BD Department Head"],
	"fin": ["BD Finance Approver"], "ops": ["BD Operations Head"], "corp": ["BD Corporate Management"],
	"own": ["BD Ownership"], "ph": ["BD Purchase Head", "BD Purchase Executive", "Purchase Manager", "Purchase User"],
	"pe1": ["BD Purchase Executive", "Purchase User"], "pe2": ["BD Purchase Executive", "Purchase User"],
	"pewre": ["BD Purchase Executive", "Purchase User"], "store": ["BD Store Head", "Stock Manager", "Stock User"],
	"plain": ["Purchase User"],
}


class TestProcurementFlow(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		reset_cache()
		assert enabled(), "Enable the procurement controls on the dev site first"
		cls.u = {}
		for key, roles in USERS.items():
			email = f"{key}{D}"
			if not frappe.db.exists("User", email):
				frappe.get_doc({"doctype": "User", "email": email, "first_name": key, "send_welcome_email": 0}).insert()
			frappe.get_doc("User", email).add_roles(*roles)
			cls.u[key] = email
		frappe.permissions.add_user_permission("Company", WRE, cls.u["pewre"], ignore_permissions=True)
		cls.dept = cls._dept("BDT Food and Beverage", cls.u["dhead"])
		cls.dept2 = cls._dept("BDT Housekeeping", None)
		for k in ("req", "dhead"):
			frappe.db.set_value("User", cls.u[k], "bd_department", cls.dept)
		frappe.db.set_value("User", cls.u["req2"], "bd_department", cls.dept2)
		for g in (FB, ENG):
			if not frappe.db.exists("Item Group", g):
				frappe.get_doc({"doctype": "Item Group", "item_group_name": g, "parent_item_group": "All Item Groups"}).insert()
		for code, group in ITEMS.items():
			if not frappe.db.exists("Item", code):
				frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": f"Test {code}", "item_group": group,
					"stock_uom": "Nos", "is_stock_item": 1}).insert()
		cls.team_fb = cls._team("BDTT F&B Team", [cls.u["pe1"]], [FB])
		cls.team_eng = cls._team("BDTT Engineering Team", [cls.u["pe2"]], [ENG])
		from bigdaddy_hospitality.overrides.gstin import check_char

		cls.sup_a = cls._supplier("BDT Alpha Traders", "Registered", "30AAACA1234A1Z" + check_char("30AAACA1234A1Z"))
		cls.sup_b = cls._supplier("BDT Beta Supplies", "Registered", None)
		cls.sup_c = cls._supplier("BDT Gamma Prospect", "Prospective", None)
		frappe.db.set_single_value("BD Procurement Settings", {"stock_check": "Warn", "budget_check": "Warn",
			"min_quotations": 3, "approval_basis": "Both"})
		reset_cache()
		frappe.clear_document_cache("BD Procurement Settings", "BD Procurement Settings")

	@classmethod
	def _dept(cls, name, head):
		full = f"{name} - BD"
		if not frappe.db.exists("Department", full):
			frappe.get_doc({"doctype": "Department", "department_name": name, "company": GGHL,
				"parent_department": "All Departments"}).insert()
		frappe.db.set_value("Department", full, "bd_department_head", head)
		return full

	@classmethod
	def _team(cls, name, members, groups):
		if frappe.db.exists("BD Purchase Team", name):
			return name
		frappe.get_doc({"doctype": "BD Purchase Team", "team_name": name, "members": [{"user": m} for m in members],
			"categories": [{"item_group": g} for g in groups]}).insert()
		return name

	@classmethod
	def _supplier(cls, name, status, gstin):
		existing = frappe.db.get_value("Supplier", {"supplier_name": name})
		if existing:
			return existing
		group = frappe.db.get_value("Supplier Group", {"is_group": 0}) or "All Supplier Groups"
		doc = frappe.get_doc({"doctype": "Supplier", "supplier_name": name, "supplier_group": group,
			"bd_supplier_status": status, "bd_gstin": gstin, "bd_gst_category": None if gstin else "Unregistered"})
		doc.insert()
		return doc.name

	def tearDown(self):
		frappe.set_user("Administrator")

	def as_(self, key):
		frappe.set_user(self.u[key])

	# ---- helpers ------------------------------------------------------------------------------------

	def pr(self, rows=None, rate=1000, qty=10, priority="Regular", user="req", **kw):
		self.as_(user)
		rows = rows or [("BDTT-FB-01", qty, rate)]
		doc = frappe.get_doc({"doctype": "Material Request", "material_request_type": kw.pop("mr_type", "Purchase"),
			"company": GGHL, "bd_location": LOC, "transaction_date": today(), "schedule_date": add_days(today(), 9),
			"bd_priority": priority, "set_warehouse": STORE, **kw,
			"items": [{"item_code": c, "qty": q, "rate": r, "uom": "Nos", "warehouse": STORE,
				"schedule_date": add_days(today(), 9)} for c, q, r in rows]})
		doc.insert()
		# requisitioners do not enter values (client feedback 27 Nov): Finance sets the estimate behind the value levels
		if any(r for _c, _q, r in rows) and [flt(i.rate) for i in doc.items] != [flt(r) for _c, _q, r in rows]:
			frappe.set_user("Administrator")
			for i, (_c, _q, r) in zip(doc.items, rows):
				i.rate = r
			doc.save(ignore_permissions=True)
			self.as_(user)
		return doc

	def act(self, doc, user, action, remarks=None):
		self.as_(user)
		if remarks is not None:
			approval.set_action_remarks(doc.doctype, doc.name, remarks)
		return apply_workflow(frappe.get_doc(doc.doctype, doc.name), action)

	def approve_pr(self, doc, levels=3):
		doc = self.act(doc, "req", "Send for Approval")
		for key in ["dhead", "fin", "ops", "corp", "own"][:levels]:
			doc = self.act(doc, key, "Approve")
		return frappe.get_doc("Material Request", doc.name)

	def approved_pr(self, rows=None):
		return self.approve_pr(self.pr(rows=rows))

	def receive_stock(self, item, qty):
		frappe.set_user("Administrator")
		se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "company": GGHL,
			"items": [{"item_code": item, "qty": qty, "t_warehouse": STORE, "basic_rate": 50,
				"conversion_factor": 1, "uom": "Nos"}]})
		se.insert()
		se.submit()

	def sourcing(self, pr, quotes):
		"""Assign the PR's single line to pe1, RFQ to suppliers, submit quotations {supplier: (rate, extras)}."""
		from erpnext.buying.doctype.request_for_quotation.request_for_quotation import make_supplier_quotation_from_rfq

		from bigdaddy_hospitality.procurement.assignment import assign
		from bigdaddy_hospitality.procurement.sourcing import make_rfq

		self.as_("ph")
		tasks = assign(pr.name, [{"name": r.name} for r in pr.items], assigned_to=self.u["pe1"])
		self.as_("pe1")
		rfq = frappe.get_doc("Request for Quotation", make_rfq(tasks))
		for s in quotes:
			rfq.append("suppliers", {"supplier": s, "send_email": 0})
		rfq.save()
		rfq.submit()
		for s, (rate, extra) in quotes.items():
			sq = make_supplier_quotation_from_rfq(rfq.name, for_supplier=s)
			for i in sq.items:
				i.rate = rate
				i.update(extra or {})
			sq.insert()
			sq.submit()
		return rfq, tasks

	def comparison(self, rfq, recommend, justification=None):
		self.as_("pe1")
		comp = frappe.get_doc({"doctype": "BD Quotation Comparison", "company": GGHL, "bd_location": LOC,
			"request_for_quotation": rfq.name, "transaction_date": today()})
		comp.get_quotations()
		for r in comp.items:
			r.recommended = 1 if r.supplier == recommend else 0
			r.justification = justification
			r.gst_rate = 18
		comp.insert()
		return comp

	def approve_comparison(self, comp, levels=3):
		comp = self.act(comp, "pe1", "Send for Approval")
		for key in ["fin", "ops", "corp", "own"][: levels - 1]:
			comp = self.act(comp, key, "Approve")
		return frappe.get_doc("BD Quotation Comparison", comp.name)

	# ---- 1-4 users, segregation, context, GSTIN ------------------------------------------------------

	def test_01_purchase_users_can_log_in(self):
		from frappe.utils.password import check_password, update_password

		for email, _n, _d, profile, _c in PURCHASE_USERS:
			user = frappe.get_doc("User", email)
			self.assertTrue(user.enabled and user.user_type == "System User", email)
			self.assertEqual(user.role_profile_name, profile)
			self.assertIn("BD Purchase Executive", frappe.get_roles(email))
			update_password(email, "Bd-Test-Login-9x!")  # rolled back with the test
			self.assertEqual(check_password(email, "Bd-Test-Login-9x!"), email)
		self.assertIn("BD Purchase Head", frappe.get_roles("abhishekjoshi@bigdaddy.in"))
		self.assertNotIn("BD Purchase Head", frappe.get_roles("sarika@bigdaddy.in"))

	def test_02_restricted_company_is_invisible_and_unwritable(self):
		from bigdaddy_hospitality.procurement.context import allowed_companies, set_context

		gghl_pr = self.pr()
		self.as_("pewre")
		self.assertEqual(allowed_companies(), [WRE])
		self.assertFalse(frappe.get_list("Material Request", {"name": gghl_pr.name}))
		self.assertFalse(frappe.has_permission("Material Request", "read", gghl_pr.name))
		with self.assertRaises(frappe.PermissionError):
			set_context(GGHL)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc("Material Request", gghl_pr.name).check_permission("read")
		self.assertEqual(frappe.db.get_value("User", "neha.pednekar@worldwiderealty.in", "name"),
			"neha.pednekar@worldwiderealty.in")
		self.assertEqual([p.for_value for p in frappe.get_all("User Permission",
			{"user": "neha.pednekar@worldwiderealty.in", "allow": "Company"}, ["for_value"])], [WRE])

	def test_03_context_switch_drives_defaults(self):
		from bigdaddy_hospitality.procurement.context import get_context, set_context

		self.as_("req")
		set_context(GGHL, LOC2)
		ctx = get_context()
		self.assertEqual((ctx["company"], ctx["location"]), (GGHL, LOC2))
		doc = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase", "company": GGHL,
			"transaction_date": today(), "schedule_date": add_days(today(), 9),
			"items": [{"item_code": "BDTT-FB-01", "qty": 1, "rate": 10, "schedule_date": add_days(today(), 9)}]}).insert()
		self.assertEqual(doc.bd_location, LOC2)
		self.assertEqual(doc.bd_gstin, "30AADCG3017B2ZK")
		with self.assertRaises(frappe.PermissionError):
			set_context(GGHL, "WRE-HO")
		set_context(GGHL, LOC)

	def test_04_gstin_and_addresses_on_documents(self):
		pr = self.pr()
		self.assertEqual(pr.bd_gstin, "30AADCG3017B1ZL")
		html = frappe.get_print("Material Request", pr.name, "BD Requisition")
		self.assertIn("30AADCG3017B1ZL", html)
		self.assertIn("Kamala House", html)
		self.assertIn("PURCHASE REQUISITION", html)
		with self.assertRaises(frappe.ValidationError):
			frappe.set_user("Administrator")
			frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase", "company": GGHL,
				"bd_location": "WRE-HO", "bd_department": self.dept, "transaction_date": today(),
				"items": [{"item_code": "BDTT-FB-01", "qty": 1, "schedule_date": today()}]}).insert()

	# ---- 5-11 requisition rules + approvals ----------------------------------------------------------

	def test_05_available_stock_goes_to_material_indent(self):
		from bigdaddy_hospitality.procurement.requisition import split_by_stock

		self.receive_stock("BDTT-FB-02", 30)
		pr = self.pr(rows=[("BDTT-FB-02", 50, 100)])
		self.assertEqual({a["status"] for a in __import__("bigdaddy_hospitality.procurement.requisition",
			fromlist=["x"]).availability(pr)}, {"partial"})
		res = split_by_stock(pr.name)
		indent = frappe.get_doc("Material Request", res["indent"])
		self.assertEqual(indent.material_request_type, "Material Issue")
		self.assertEqual(flt(indent.items[0].qty), 30)
		self.assertEqual(flt(frappe.get_doc("Material Request", pr.name).items[0].qty), 20)
		self.assertTrue(indent.name.startswith("GGHL/MI/"))
		# fully available + Block -> the requisition cannot be sent
		frappe.set_user("Administrator")
		frappe.db.set_single_value("BD Procurement Settings", "stock_check", "Block")
		frappe.clear_document_cache("BD Procurement Settings", "BD Procurement Settings")
		full = self.pr(rows=[("BDTT-FB-02", 5, 100)])
		with self.assertRaises(frappe.ValidationError):
			self.act(full, "req", "Send for Approval")
		frappe.set_user("Administrator")
		frappe.db.set_single_value("BD Procurement Settings", "stock_check", "Warn")
		frappe.clear_document_cache("BD Procurement Settings", "BD Procurement Settings")
		# indent: department head approval sends it to the store
		ind = self.act(indent, "req", "Send for Approval")
		ind = self.act(ind, "dhead", "Approve")
		self.assertEqual((ind.workflow_state, ind.docstatus), ("Sent to Store", 1))

	def test_06_external_requirement_runs_the_requisition_chain(self):
		pr = self.approve_pr(self.pr())
		self.assertEqual((pr.workflow_state, pr.docstatus, pr.bd_required_levels), ("Approved", 1, 3))
		self.assertTrue(re.fullmatch(r"GGHL/PR/\d\d-\d\d/\d{5}", pr.name), pr.name)

	def test_07_urgent_needs_justification(self):
		with self.assertRaises(frappe.ValidationError):
			self.pr(priority="Urgent")
		with self.assertRaises(frappe.ValidationError):  # a reason without evidence (image or notes)
			self.pr(priority="Urgent", bd_urgency_justification="Kitchen gas regulator failed")
		pr = self.pr(priority="Urgent", bd_urgency_justification="Kitchen gas regulator failed",
			bd_urgency_notes="Technician report attached to the indent register")
		self.act(pr, "req", "Send for Approval")
		logs = frappe.get_all("Notification Log", {"document_name": pr.name, "for_user": self.u["dhead"]}, pluck="subject")
		self.assertTrue(any("URGENT" in s for s in logs), logs)

	def test_08_self_approval_blocked_even_by_direct_save(self):
		pr = self.pr(user="dhead")  # the department head raises their own requisition
		self.act(pr, "dhead", "Send for Approval")
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			self.act(pr, "dhead", "Approve")
		self.as_("dhead")
		doc = frappe.get_doc("Material Request", pr.name)
		doc.workflow_state = "Pending Finance Approval"
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			doc.save()
		# a different department's head cannot give L1 either
		other = self.pr(user="req2")
		self.act(other, "req2", "Send for Approval")
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			self.act(other, "dhead", "Approve")

	def test_09_three_four_five_levels_by_value(self):
		cases = [(100000, 3), (600000, 4), (1200000, 5)]
		for value, levels in cases:
			pr = self.pr(rate=value / 10, qty=10)
			self.assertEqual(pr.bd_required_levels, levels, value)
			pr = self.act(pr, "req", "Send for Approval")
			keys = ["dhead", "fin", "ops", "corp", "own"]
			for i, key in enumerate(keys[:levels]):
				self.assertEqual(frappe.db.get_value("Material Request", pr.name, "docstatus"), 0)
				pr = self.act(pr, key, "Approve")
			pr = frappe.get_doc("Material Request", pr.name)
			self.assertEqual((pr.workflow_state, pr.docstatus), ("Approved", 1), value)
			approvals = [r for r in pr.bd_approval_log if r.action == "Approve"]
			self.assertEqual([r.level for r in approvals], list(range(1, levels + 1)))
		# purchase roles cannot approve, and approvers cannot skip a level
		pr = self.act(self.pr(), "req", "Send for Approval")
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			self.act(pr, "ph", "Approve")
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			self.act(pr, "fin", "Approve")

	def test_10_unapproved_requisitions_do_not_reach_purchase(self):
		from bigdaddy_hospitality.procurement.assignment import assign

		pending = self.act(self.pr(), "req", "Send for Approval")
		for key in ("ph", "pe1"):
			self.as_(key)
			self.assertFalse(frappe.get_list("Material Request", {"name": pending.name}), key)
		self.as_("ph")
		with self.assertRaises(frappe.ValidationError):
			assign(pending.name, [{"name": pending.items[0].name}], assigned_to=self.u["pe1"])
		approved = self.approved_pr()
		self.as_("ph")
		self.assertTrue(frappe.get_list("Material Request", {"name": approved.name}))
		self.assertEqual(frappe.db.get_value("Material Request", approved.name, "bd_assignment_status"), "Unassigned")

	def test_11_budget_validation_at_finance(self):
		account = frappe.db.get_value("Company", GGHL, "default_expense_account")
		cc = frappe.db.get_value("BD Location", LOC, "cost_center")
		frappe.set_user("Administrator")
		frappe.db.set_value("Item", "BDTT-ENG-01", "is_stock_item", 0)
		from erpnext.accounts.utils import get_fiscal_year

		fy = get_fiscal_year(today(), company=GGHL)[0]
		budget = frappe.get_doc({"doctype": "Budget", "company": GGHL, "budget_against": "Cost Center",
			"cost_center": cc, "account": account, "budget_amount": 5000, "from_fiscal_year": fy, "to_fiscal_year": fy,
			"applicable_on_material_request": 0, "applicable_on_purchase_order": 0,
			"applicable_on_booking_actual_expenses": 0})
		budget.insert()
		budget.submit()
		frappe.db.set_single_value("BD Procurement Settings", "budget_check", "Stop")
		frappe.clear_document_cache("BD Procurement Settings", "BD Procurement Settings")
		pr = self.pr(rows=[("BDTT-ENG-01", 10, 900)])
		from bigdaddy_hospitality.procurement.budget import budget_position

		pos = budget_position(pr)
		self.assertTrue(pos[0]["has_budget"] and pos[0]["exceeds"], pos)
		self.assertEqual(flt(pos[0]["allocated"]), 5000)
		pr = self.act(pr, "req", "Send for Approval")
		pr = self.act(pr, "dhead", "Approve")
		with self.assertRaises(frappe.ValidationError):
			self.act(pr, "fin", "Approve")
		frappe.set_user("Administrator")
		frappe.db.set_single_value("BD Procurement Settings", "budget_check", "Warn")
		frappe.clear_document_cache("BD Procurement Settings", "BD Procurement Settings")
		pr = self.act(pr, "fin", "Approve")
		self.assertEqual(pr.workflow_state, "Pending Operations Approval")

	# ---- 12-17 assignment, RFQ, suppliers -------------------------------------------------------------

	def test_12_13_14_whole_and_item_wise_assignment_with_visibility(self):
		from bigdaddy_hospitality.procurement.assignment import assign, claim, get_assignable_lines

		pr = self.approved_pr(rows=[("BDTT-FB-01", 5, 100), ("BDTT-FB-02", 5, 100), ("BDTT-ENG-01", 2, 500), ("BDTT-ENG-02", 2, 500)])
		self.as_("ph")
		lines = get_assignable_lines(pr.name)
		self.assertEqual({l["item_code"]: l["suggested_team"] for l in lines},
			{"BDTT-FB-01": self.team_fb, "BDTT-FB-02": self.team_fb, "BDTT-ENG-01": self.team_eng, "BDTT-ENG-02": self.team_eng})
		fb = [l for l in lines if l["suggested_team"] == self.team_fb]
		eng = [l for l in lines if l["suggested_team"] == self.team_eng]
		t_fb = assign(pr.name, [{"name": l["name"]} for l in fb], assigned_to=self.u["pe1"], purchase_team=self.team_fb)
		self.assertEqual(frappe.db.get_value("Material Request", pr.name, "bd_assignment_status"), "Partially Assigned")
		t_eng = assign(pr.name, [{"name": l["name"]} for l in eng], purchase_team=self.team_eng)  # team, unclaimed
		self.assertEqual(frappe.db.get_value("Material Request", pr.name, "bd_assignment_status"), "Assigned")
		with self.assertRaises(frappe.ValidationError):  # no duplicate sourcing of assigned quantity
			assign(pr.name, [{"name": fb[0]["name"]}], assigned_to=self.u["pe2"])
		self.as_("pe1")
		self.assertEqual(sorted(frappe.get_list("BD Procurement Task", {"material_request": pr.name}, pluck="name")), sorted(t_fb))
		self.assertFalse(frappe.has_permission("BD Procurement Task", "read", t_eng[0]))
		self.as_("pe2")
		self.assertEqual(sorted(frappe.get_list("BD Procurement Task", {"material_request": pr.name}, pluck="name")), sorted(t_eng))
		claim(t_eng[0])
		self.assertEqual(frappe.db.get_value("BD Procurement Task", t_eng[0], "assigned_to"), self.u["pe2"])
		with self.assertRaises(frappe.PermissionError):
			assign(pr.name, [], assigned_to=self.u["pe2"])  # executives cannot assign
		self.as_("ph")
		self.assertEqual(len(frappe.get_list("BD Procurement Task", {"material_request": pr.name})), 4)

	def test_15_rfq_only_from_approved_assigned_lines(self):
		from bigdaddy_hospitality.procurement.sourcing import make_rfq

		pr = self.approved_pr()
		self.as_("pe1")
		rfq = frappe.new_doc("Request for Quotation")  # a hand-made RFQ without tasks is refused
		rfq.update({"company": GGHL, "transaction_date": today(), "message_for_supplier": "x", "subject": "x",
			"suppliers": [{"supplier": self.sup_a}],
			"items": [{"item_code": "BDTT-FB-01", "qty": 10, "uom": "Nos", "stock_uom": "Nos", "conversion_factor": 1,
				"schedule_date": add_days(today(), 3), "material_request": pr.name, "material_request_item": pr.items[0].name}]})
		with self.assertRaises(frappe.ValidationError):
			rfq.insert()
		rfq_doc, tasks = self.sourcing(pr, {self.sup_a: (100, None)})
		self.assertTrue(rfq_doc.name.startswith("GGHL/RFQ/"))
		self.assertEqual(frappe.db.get_value("BD Procurement Task", tasks[0], "status"), "Quotations Received")
		self.as_("pe1")
		with self.assertRaises(frappe.ValidationError):  # task fully covered already
			make_rfq(tasks)
		self.as_("pe2")
		with self.assertRaises(frappe.PermissionError):  # not pe2's task
			frappe.get_doc("BD Procurement Task", tasks[0]).check_permission("read")

	def test_16_17_prospective_supplier_gets_rfq_not_po(self):
		from bigdaddy_hospitality.big_daddy_hospitality.doctype.bd_quotation_comparison.bd_quotation_comparison import make_purchase_orders
		from bigdaddy_hospitality.procurement.sourcing import quick_prospect, register_supplier

		self.as_("pe1")
		prospect = quick_prospect("BDT Delta New Vendor", email="delta@vendor.example.com", mobile="9822000001")
		self.assertEqual(frappe.db.get_value("Supplier", prospect, "bd_supplier_status"), "Prospective")
		with self.assertRaises(frappe.DuplicateEntryError):
			quick_prospect("BDT Delta New Vendor Pvt Ltd", email="x@vendor.example.com")
		with self.assertRaises(frappe.DuplicateEntryError):
			quick_prospect("Other Name", email="delta@vendor.example.com")
		pr = self.approved_pr()
		rfq, _t = self.sourcing(pr, {prospect: (90, None), self.sup_a: (100, None), self.sup_b: (110, None)})
		comp = self.approve_comparison(self.comparison(rfq, prospect))
		self.as_("pe1")
		with self.assertRaises(frappe.ValidationError):
			make_purchase_orders(comp.name)
		with self.assertRaises(frappe.PermissionError):
			register_supplier(prospect)  # executives cannot register
		self.as_("ph")
		register_supplier(prospect, "PAN and cancelled cheque verified")
		self.as_("pe1")
		self.assertEqual(len(make_purchase_orders(comp.name)), 1)

	# ---- 18-21 comparison, commercial approval, PO guards ---------------------------------------------

	def test_18_landed_cost_and_lowest(self):
		pr = self.approved_pr(rows=[("BDTT-ENG-02", 4, 1000)])
		rfq, _t = self.sourcing(pr, {
			self.sup_a: (1000, {"discount_percentage": 0, "bd_transport_charges": 200, "bd_installation_charges": 300}),
			self.sup_b: (950, {"bd_transport_charges": 600}), self.sup_c: (990, None)})
		comp = self.comparison(rfq, self.sup_b)
		rows = {r.supplier: r for r in comp.items}
		a = rows[self.sup_a]  # 4 x 1000 = 4000, GST 18% = 720, + 200 + 300 = 5220
		self.assertEqual((flt(a.net_amount), flt(a.gst_amount), flt(a.landed_cost)), (4000, 720, 5220))
		b = rows[self.sup_b]  # 3800 + 684 + 600 = 5084
		self.assertEqual(flt(b.landed_cost), 5084)
		c = rows[self.sup_c]  # 3960 + 712.8 = 4672.8 -> lowest
		self.assertEqual(flt(c.landed_cost, 2), 4672.8)
		self.assertEqual([r.supplier for r in comp.items if r.is_lowest], [self.sup_c])
		self.assertFalse(c.recommended)  # lowest is highlighted, never auto-selected
		with self.assertRaises(frappe.ValidationError):  # higher-priced pick needs a justification
			self.act(comp, "pe1", "Send for Approval")
		self.as_("pe1")
		comp = frappe.get_doc("BD Quotation Comparison", comp.name)
		for r in comp.items:
			if r.recommended:
				r.justification = "Better warranty and local service"
		comp.save()
		comp = self.act(comp, "pe1", "Send for Approval")
		self.assertEqual(comp.workflow_state, "Pending Finance Approval")

	def test_19_20_21_commercial_approval_and_po_guards(self):
		from bigdaddy_hospitality.big_daddy_hospitality.doctype.bd_quotation_comparison.bd_quotation_comparison import make_purchase_orders

		pr = self.approved_pr()
		self.assertFalse(frappe.get_all("Purchase Order Item", {"material_request": pr.name}))  # 20: none on approval
		rfq, tasks = self.sourcing(pr, {self.sup_a: (100, None), self.sup_b: (120, None), self.sup_c: (130, None)})
		comp = self.comparison(rfq, self.sup_a)
		self.as_("pe1")
		with self.assertRaises(frappe.ValidationError):  # 19: not approved yet
			make_purchase_orders(comp.name)
		comp = self.approve_comparison(comp)
		self.assertEqual((comp.docstatus, comp.workflow_state), (1, "Approved"))
		self.assertEqual(frappe.db.get_value("BD Procurement Task", tasks[0], "status"), "Commercially Approved")
		# a PO typed by hand (no comparison) is refused
		self.as_("pe1")
		manual = frappe.get_doc({"doctype": "Purchase Order", "company": GGHL, "supplier": self.sup_a,
			"transaction_date": today(), "schedule_date": add_days(today(), 3),
			"items": [{"item_code": "BDTT-FB-01", "qty": 10, "rate": 100, "warehouse": STORE,
				"schedule_date": add_days(today(), 3)}]})
		with self.assertRaises(frappe.ValidationError):
			manual.insert()
		po = frappe.get_doc("Purchase Order", make_purchase_orders(comp.name)[0])
		self.assertTrue(po.name.startswith("GGHL/PO/"))
		self.assertEqual((po.bd_location, po.bd_gstin), (LOC, "30AADCG3017B1ZL"))
		self.assertTrue(po.billing_address)
		self.assertEqual(po.items[0].material_request, pr.name)
		po.items[0].rate = 105  # 21: rate above the approved rate
		with self.assertRaises(frappe.ValidationError):
			po.save()
		po.reload()
		po.items[0].qty = 11  # 21: excess quantity
		with self.assertRaises(frappe.ValidationError):
			po.save()
		po.reload()
		with self.assertRaises(frappe.ValidationError):  # 21: nothing left to order
			frappe.get_doc(frappe.copy_doc(po)).insert()
		with self.assertRaises(frappe.ValidationError):
			make_purchase_orders(comp.name)
		# PO approval (existing PO workflow) and the task trail
		po = self.act(po, "pe1", "Send for Approval")
		po = self.act(po, "ph", "Approve")
		self.assertEqual(po.docstatus, 1)
		self.assertEqual(frappe.db.get_value("BD Procurement Task", tasks[0], "status"), "Ordered")
		self.assertEqual(frappe.db.get_value("BD Procurement Task", tasks[0], "purchase_order"), po.name)

	# ---- 22-28 numbering, prints, deletion, audit, dashboards, API ------------------------------------

	def test_22_numbering_unique_company_and_year_based(self):
		from bigdaddy_hospitality.procurement.naming import financial_year_label

		a, b = self.pr(), self.pr()
		fy = financial_year_label(today(), GGHL)
		self.assertTrue(a.name.startswith(f"GGHL/PR/{fy}/") and b.name.startswith(f"GGHL/PR/{fy}/"))
		self.assertEqual(int(b.name.rsplit("/", 1)[1]), int(a.name.rsplit("/", 1)[1]) + 1)
		self.assertEqual(financial_year_label("2027-03-31", GGHL), "26-27")
		self.assertEqual(financial_year_label("2027-04-01", GGHL), "27-28") if frappe.db.exists(
			"Fiscal Year", {"year_start_date": "2027-04-01"}) else None
		self.as_("req")
		doc = frappe.get_doc("Material Request", a.name)
		doc.naming_series = "MAT-MR-.YYYY.-"
		c = frappe.copy_doc(doc)
		c.naming_series = "ANY-.#####"
		c.insert()
		self.assertTrue(c.name.startswith("GGHL/PR/"), c.name)  # series is forced by the server

	def test_23_watermarks(self):
		pr = self.pr()
		self.assertIn(">DRAFT<", frappe.get_print("Material Request", pr.name, "BD Requisition"))
		self.act(pr, "req", "Send for Approval")
		frappe.set_user("Administrator")
		self.assertIn(">APPROVAL PENDING<", frappe.get_print("Material Request", pr.name, "BD Requisition"))
		approved = self.approved_pr()
		frappe.set_user("Administrator")
		html = frappe.get_print("Material Request", approved.name, "BD Requisition")
		self.assertNotIn('<div class="bdp-wm">', html)  # approved: no watermark element
		self.assertIn("Approvals", html)
		self.act(approved, "ph", "Cancel")
		frappe.set_user("Administrator")
		self.assertIn(">CANCELLED<", frappe.get_print("Material Request", approved.name, "BD Requisition"))

	def test_24_deletion_and_configuration_are_protected(self):
		pr = self.pr()
		self.act(pr, "req", "Send for Approval")
		self.as_("req")
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc("Material Request", pr.name)
		own_draft = self.pr()
		self.as_("req")
		with self.assertRaises(frappe.PermissionError):  # requesters have no delete right at all
			frappe.delete_doc("Material Request", own_draft.name)
		frappe.set_user("Administrator")  # implementation / emergency account may remove an untouched draft
		frappe.delete_doc("Material Request", own_draft.name)
		self.assertFalse(frappe.db.exists("Material Request", own_draft.name))
		approved = self.approved_pr()
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):  # approved: never deleted, even by Administrator
			frappe.delete_doc("Material Request", approved.name)
		self.as_("ph")
		wf = frappe.get_doc("Workflow", "BD Requisition and Indent Approval")
		wf.is_active = 0
		with self.assertRaises(frappe.PermissionError):
			wf.save(ignore_permissions=True)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc("BD Procurement Settings").save(ignore_permissions=True)
		version = frappe.get_all("Version", {"ref_doctype": "Material Request"}, pluck="name", limit=1)
		if version:
			with self.assertRaises(frappe.PermissionError):
				frappe.delete_doc("Version", version[0], ignore_permissions=True)

	def test_25_audit_trail(self):
		pr = self.pr()
		self.as_("req")
		doc = frappe.get_doc("Material Request", pr.name)
		doc.items[0].qty = 12
		doc.save(ignore_version=False)  # Frappe skips versions under the test runner unless asked
		self.assertTrue(frappe.db.exists("Version", {"ref_doctype": "Material Request", "docname": pr.name}))
		pr = self.act(pr, "req", "Send for Approval")
		pr = self.act(pr, "dhead", "Return for Correction", "Quantity too high for one week")
		log = pr.bd_approval_log[-1]
		self.assertEqual((log.action, log.user, log.remarks), ("Return for Correction", self.u["dhead"],
			"Quantity too high for one week"))
		self.assertTrue(log.at)
		with self.assertRaises(frappe.ValidationError):  # reasons are mandatory
			pr = self.act(pr, "req", "Resubmit")
			self.act(pr, "dhead", "Reject", "")
		pr = self.act(frappe.get_doc("Material Request", pr.name), "dhead", "Approve")  # material change resets
		self.as_("fin")
		doc = frappe.get_doc("Material Request", pr.name)
		doc.items[0].qty = 50
		doc.save()
		self.assertEqual(frappe.db.get_value("Material Request", pr.name, "workflow_state"), "Pending Department Head")

	def test_26_dashboard_counts_match_records(self):
		from frappe.desk.doctype.number_card.number_card import get_result

		self.approved_pr()
		frappe.set_user("Administrator")
		for card in ("BDP Approved Requisitions", "BDP Unassigned Requisitions", "BDP Pending Procurement",
				"BDP Awaiting Department Head"):
			doc = frappe.get_doc("Number Card", card)
			filters = frappe.parse_json(doc.filters_json)
			self.assertEqual(flt(get_result(doc.as_dict(), doc.filters_json)),
				flt(frappe.db.count(doc.document_type, [f[1:4] for f in filters])), card)
		pr = self.approved_pr()
		from bigdaddy_hospitality.procurement.assignment import assign

		self.as_("ph")
		assign(pr.name, [{"name": pr.items[0].name}], assigned_to=self.u["pe1"])
		self.as_("pe2")
		card = frappe.get_doc("Number Card", "BDP Pending Procurement")
		mine = flt(get_result(card.as_dict(), card.filters_json))
		self.assertEqual(mine, len(frappe.get_list("BD Procurement Task", [f[1:4] for f in frappe.parse_json(card.filters_json)])))

	def test_27_api_enforces_ui_rules(self):
		from frappe.client import get_list, set_value

		pr = self.act(self.pr(), "req", "Send for Approval")
		self.as_("req")
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			set_value("Material Request", pr.name, "workflow_state", "Approved")
		self.as_("pe1")
		self.assertFalse(get_list("Material Request", filters={"name": pr.name}))
		self.as_("req2")  # other department's requester
		self.assertFalse(get_list("Material Request", filters={"name": pr.name}))
		self.as_("plain")  # legacy role outside the procurement scopes keeps ERPNext's own rules
		self.assertIsInstance(get_list("Material Request", limit_page_length=1), list)

	def test_28_documents_and_notifications(self):
		approved = self.approved_pr()
		frappe.set_user("Administrator")
		for dt, name, fmt in (("Material Request", approved.name, "BD Requisition"),):
			pdf = frappe.get_print(dt, name, fmt, as_pdf=True)
			self.assertTrue(pdf[:4] == b"%PDF")
		self.assertTrue(frappe.get_all("Notification Log", {"document_name": approved.name, "for_user": self.u["req"]}))
		heads = frappe.get_all("Notification Log", {"document_name": approved.name, "for_user": self.u["ph"]}, pluck="subject")
		self.assertTrue(any("assignment" in s for s in heads), heads)
		self.assertEqual(frappe.db.get_single_value("Buying Settings", "bd_auto_create_po"), 0)

	def test_29_tender_award_and_rate(self):
		self.as_("ph")
		t = frappe.get_doc({"doctype": "BD Tender", "tender_title": "Vegetables Q1", "company": GGHL, "bd_location": LOC,
			"tender_category": "Vegetables", "tender_period": "Quarterly", "start_date": today(),
			"closing_date": add_days(today(), 7), "valid_from": today(), "valid_to": add_days(today(), 90),
			"items": [{"item_code": "BDTT-FB-01", "estimated_qty": 300}, {"item_code": "BDTT-FB-02", "estimated_qty": 120}],
			"suppliers": [{"supplier": self.sup_a}, {"supplier": self.sup_b}]})
		t.insert()
		self.assertTrue(t.name.startswith("GGHL/TND/"))
		t.refresh_consumption()
		t = self.act(t, "ph", "Publish")
		self.as_("ph")
		t = frappe.get_doc("BD Tender", t.name)
		t.extend("bids", [{"supplier": self.sup_a, "item_code": "BDTT-FB-01", "rate": 40, "gst_rate": 5},
			{"supplier": self.sup_b, "item_code": "BDTT-FB-01", "rate": 38, "gst_rate": 5},
			{"supplier": self.sup_a, "item_code": "BDTT-FB-02", "rate": 60, "gst_rate": 5, "awarded": 1}])
		t.bids[1].awarded = 1
		t.save()
		self.assertEqual([b.supplier for b in t.bids if b.item_code == "BDTT-FB-01" and b.is_lowest], [self.sup_b])
		t = self.act(t, "ph", "Close Bids")
		t = self.act(t, "ph", "Send for Approval")
		t = self.act(t, "fin", "Approve")
		t = self.act(t, "ops", "Approve")
		t = frappe.get_doc("BD Tender", t.name)
		self.assertEqual((t.docstatus, t.status), (1, "Awarded"))
		self.assertEqual({(i.item_code, i.awarded_supplier, flt(i.awarded_rate)) for i in t.items},
			{("BDTT-FB-01", self.sup_b, 38), ("BDTT-FB-02", self.sup_a, 60)})
		from bigdaddy_hospitality.big_daddy_hospitality.doctype.bd_tender.bd_tender import active_rate

		self.assertEqual(flt(active_rate("BDTT-FB-01", GGHL)["rate"]), 38)
		self.as_("pe1")
		po = frappe.get_doc({"doctype": "Purchase Order", "company": GGHL, "supplier": self.sup_b, "bd_tender": t.name,
			"transaction_date": today(), "schedule_date": add_days(today(), 3),
			"items": [{"item_code": "BDTT-FB-01", "qty": 50, "rate": 39, "warehouse": STORE, "bd_tender": t.name,
				"schedule_date": add_days(today(), 3)}]})
		po.insert()  # the award created a rate contract: a line above the agreed rate is re-priced to it
		self.assertTrue(po.name.startswith("GGHL/PO/"))
		self.assertEqual(flt(po.items[0].rate), 38)
		self.assertTrue(po.items[0].get("bd_rate_contract"))

	# ---- client feedback 27 Nov 2026 (procurement/enhancements.py) --------------------------------------

	def test_30_regular_needs_seven_days_urgent_may_be_earlier(self):
		self.as_("req")
		short = lambda days, **kw: frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase",
			"company": GGHL, "bd_location": LOC, "transaction_date": today(), "schedule_date": add_days(today(), days),
			"set_warehouse": STORE, **kw, "items": [{"item_code": "BDTT-FB-01", "qty": 1, "uom": "Nos", "warehouse": STORE,
				"schedule_date": add_days(today(), days)}]})
		with self.assertRaises(frappe.ValidationError):  # a regular line 3 days out
			short(3).insert()
		short(9).insert()
		early = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase", "company": GGHL,
			"bd_location": LOC, "transaction_date": today(), "schedule_date": add_days(today(), 2), "bd_priority": "Urgent",
			"bd_urgency_justification": "Guest event moved forward", "bd_urgency_notes": "GM e-mail of 27 Nov",
			"set_warehouse": STORE, "items": [{"item_code": "BDTT-FB-01", "qty": 1, "uom": "Nos", "warehouse": STORE,
				"schedule_date": add_days(today(), 2)}]}).insert()
		self.assertEqual(str(early.schedule_date), str(add_days(today(), 2)))

	def test_31_values_hidden_from_requisitioner_and_specs_follow_lines(self):
		from frappe.client import get as client_get

		doc = self.pr(rows=[("BDTT-FB-01", 2, 0), ("BDTT-FB-02", 1, 0)] if frappe.db.exists("Item", "BDTT-FB-02")
			else [("BDTT-FB-01", 2, 0)])
		self.assertEqual([s.spec_key for s in doc.bd_specifications], [r.bd_spec_key for r in doc.items])
		self.as_("req")
		seen = client_get("Material Request", doc.name)
		self.assertFalse(any(r.get("rate") or r.get("amount") for r in seen["items"]))
		self.assertTrue(all(r.get("bd_purchase_history_note") for r in seen["items"]))

