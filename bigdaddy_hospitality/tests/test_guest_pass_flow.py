"""End-to-end business rules for Big Daddy guest packages.

Run: bench --site <site> run-tests --app bigdaddy_hospitality
Requires the site's company to be seeded with setup_big_daddy (done automatically below).
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from bigdaddy_hospitality import api
from bigdaddy_hospitality.setup.install import setup_big_daddy
from bigdaddy_hospitality.tasks import expire_guest_passes

AISH = "Aish-O-Rum Bar and Restaurant"


class TestGuestPassFlow(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company = frappe.get_all("Company", pluck="name", order_by="creation")[0]
		if not frappe.db.exists("Package Plan", "Signature Combo"):
			setup_big_daddy(cls.company)
		cls.plan_company = frappe.db.get_value("Package Plan", "Signature Combo", "company")

	# ---- helpers -------------------------------------------------------------------------------

	def make_pass(self, plan="Signature Combo", **kw):
		gp = frappe.get_doc(
			{
				"doctype": "Guest Pass",
				"guest_name": kw.pop("guest_name", "Test Guest"),
				"customer": "Walk-in Guest",
				"package_plan": plan,
				"company": self.plan_company,
				"visit_date": today(),
				"age_confirmed": 1,
				**kw,
			}
		)
		gp.insert()
		return gp

	def pay_invoice(self, si_name):
		from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

		si = frappe.get_doc("Sales Invoice", si_name)
		if si.docstatus == 0:
			si.submit()
		pe = get_payment_entry("Sales Invoice", si.name)
		pe.reference_no, pe.reference_date = "TEST", today()
		pe.insert()
		pe.submit()

	def issued_pass(self, plan="Signature Combo"):
		gp = self.make_pass(plan)
		si = api.make_sales_invoice(gp.name)
		self.pay_invoice(si)
		gp.reload()
		gp.submit()
		return gp

	# ---- tests -----------------------------------------------------------------------------------

	def test_seeded_plans_match_website_prices(self):
		prices = {p.name: p.rate for p in frappe.get_all("Package Plan", fields=["name", "rate"])}
		self.assertEqual(prices.get("Signature Combo"), 4000)
		self.assertEqual(prices.get("Premium Combo"), 5000)
		self.assertEqual(prices.get("VIP Combo"), 6000)
		self.assertEqual(prices.get("Poker Tournament (Couple)"), 10000)

	def test_entitlements_copied_from_plan(self):
		gp = self.make_pass()
		benefits = {e.benefit for e in gp.entitlements}
		self.assertIn("Buffet Dinner", benefits)
		self.assertIn("Promotional Voucher", benefits)
		self.assertEqual(gp.amount, 4000)
		self.assertTrue(gp.pass_code)

	def test_age_verification_required(self):
		with self.assertRaises(frappe.ValidationError):
			self.make_pass(age_confirmed=0)

	def test_cannot_issue_without_paid_invoice(self):
		gp = self.make_pass()
		with self.assertRaises(frappe.ValidationError):
			gp.submit()  # no invoice

		gp.reload()
		si = api.make_sales_invoice(gp.name)
		frappe.get_doc("Sales Invoice", si).submit()  # submitted but unpaid
		gp.reload()
		with self.assertRaises(frappe.ValidationError):
			gp.submit()

	def test_one_invoice_cannot_issue_two_passes(self):
		gp1 = self.issued_pass()
		self.assertEqual(gp1.status, "Issued")
		gp2 = self.make_pass(guest_name="Second Guest", sales_invoice=gp1.sales_invoice)
		with self.assertRaises(frappe.ValidationError):
			gp2.submit()

	def test_check_in_only_once(self):
		gp = self.issued_pass()
		res = api.check_in(gp.pass_code)
		self.assertEqual(res["status"], "Checked In")
		with self.assertRaises(frappe.ValidationError):
			api.check_in(gp.name)

	def test_redemption_rules(self):
		gp = self.issued_pass()

		with self.assertRaises(frappe.ValidationError):  # not checked in yet
			api.redeem(gp.name, "Buffet Dinner", AISH)

		api.check_in(gp.name)
		api.redeem(gp.name, "Buffet Dinner", AISH)  # allowance 1
		with self.assertRaises(frappe.ValidationError):
			api.redeem(gp.name, "Buffet Dinner", AISH)  # exhausted

		for _ in range(5):  # unlimited house drinks at any outlet
			api.redeem(gp.name, "House Brand Drinks", "Hazoor Sheesha Lounge")

		with self.assertRaises(frappe.ValidationError):  # Signature does not include imported drinks
			api.redeem(gp.name, "Imported Drinks", AISH)

		with self.assertRaises(frappe.ValidationError):  # voucher only redeemable on the gaming floor
			api.redeem(gp.name, "Promotional Voucher", AISH)

	def test_cancel_redemption_restores_balance_and_blocks_pass_cancel(self):
		gp = self.issued_pass()
		api.check_in(gp.name)
		res = api.redeem(gp.name, "Buffet Dinner", AISH)
		buffet = lambda: next(e for e in api.get_pass(gp.name)["entitlements"] if e["benefit"] == "Buffet Dinner")
		self.assertEqual(buffet()["balance"], 0)

		gp.reload()
		with self.assertRaises(frappe.ValidationError):
			gp.cancel()  # redemptions exist

		frappe.get_doc("Package Redemption", res["redemption"]).cancel()
		self.assertEqual(buffet()["balance"], 1)
		gp.reload()
		gp.cancel()
		self.assertEqual(frappe.db.get_value("Guest Pass", gp.name, "status"), "Cancelled")

	def test_expired_passes(self):
		gp = self.issued_pass()
		frappe.db.set_value("Guest Pass", gp.name, {"visit_date": add_days(today(), -3), "valid_till": add_days(today(), -3)})
		expire_guest_passes()
		self.assertEqual(frappe.db.get_value("Guest Pass", gp.name, "status"), "Expired")
		with self.assertRaises(frappe.ValidationError):
			api.check_in(gp.name)

	def test_entry_desk_cannot_issue_complimentary(self):
		user = "bd.entrydesk.test@example.com"
		if not frappe.db.exists("User", user):
			u = frappe.get_doc({"doctype": "User", "email": user, "first_name": "Desk", "send_welcome_email": 0}).insert()
			u.add_roles("Entry Desk")
		frappe.set_user(user)
		try:
			gp = self.make_pass(booking_channel="Complimentary")
			with self.assertRaises(frappe.PermissionError):
				gp.submit()
		finally:
			frappe.set_user("Administrator")
