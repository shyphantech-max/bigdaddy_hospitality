import frappe
from frappe.tests import IntegrationTestCase

from bigdaddy_hospitality.api import _profiles, get_profile
from bigdaddy_hospitality.setup.dashboard import setup_home_profiles


class TestHomeProfiles(IntegrationTestCase):
	def setUp(self):
		setup_home_profiles()
		frappe.cache.delete_value("bd_home_profiles")

	def test_profiles_come_from_the_database(self):
		self.assertTrue(frappe.db.count("BD Home Profile") >= 8)
		self.assertEqual({p["key"] for p in _profiles()}, set(frappe.get_all("BD Home Profile", {"enabled": 1}, pluck="name")))

	def test_first_matching_profile_by_priority(self):
		self.assertEqual(get_profile("Administrator")["key"], "management")  # Administrator holds every role

	def test_edit_takes_effect_and_invalid_items_are_rejected(self):
		doc = frappe.get_doc("BD Home Profile", "finance")
		doc.items = [r for r in doc.items if not (r.item_type == "KPI" and r.item == "vat_month")]
		doc.save()
		finance = next(p for p in _profiles() if p["key"] == "finance")
		self.assertNotIn("vat_month", finance["kpis"])

		doc.append("items", {"item_type": "KPI", "item": "no_such_figure"})
		self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		doc.append("items", {"item_type": "Insight Chart", "item": "No Such Chart", "width": "6"})
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_outlet_profile_is_scoped(self):
		outlet = next(p for p in _profiles() if p["key"] == "outlet")
		self.assertTrue(outlet["outlet_scoped"])
		self.assertEqual(outlet["tabs"], ["overview"])  # no company-wide department tabs
		self.assertEqual(outlet["charts"], [])
