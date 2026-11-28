import json

import frappe
from frappe.desk.doctype.dashboard_chart.dashboard_chart import get as get_chart
from frappe.desk.doctype.number_card.number_card import get_result
from frappe.tests import IntegrationTestCase

from bigdaddy_hospitality.setup.dashboard import DASHBOARDS, TABS_BLOCK, WORKSPACE, setup_management_dashboard


class TestManagementDashboard(IntegrationTestCase):
	def test_every_widget_is_live_and_computes(self):
		out = setup_management_dashboard()
		ws = frappe.get_doc("Workspace", WORKSPACE)
		self.assertEqual({r.role for r in ws.roles}, {"System Manager", "Analytics"})
		self.assertTrue(len(out["number_cards"]) >= 11 and len(out["charts"]) >= 10)

		for row in ws.number_cards:
			card = frappe.get_doc("Number Card", row.number_card_name)
			self.assertEqual(card.type, "Document Type")  # a query, not a stored figure
			self.assertIsInstance(get_result(card.as_dict(), card.filters_json), (int, float))
		for row in ws.charts:
			get_chart(chart_name=row.chart_name, refresh=1)  # must not raise

		# every widget referenced in the layout resolves to a table row by label
		import json

		labels = {r.label for r in ws.number_cards} | {r.label for r in ws.charts}
		for block in json.loads(ws.content):
			name = block["data"].get("number_card_name") or block["data"].get("chart_name")
			if name:
				self.assertIn(name, labels)

	def test_every_tab_is_a_dashboard_with_the_tab_bar(self):
		out = setup_management_dashboard()
		self.assertEqual(len(out["dashboards"]), len(DASHBOARDS))
		self.assertTrue(frappe.db.exists("Custom HTML Block", TABS_BLOCK))
		script = frappe.db.get_value("Custom HTML Block", TABS_BLOCK, "script")
		for name, tab, _section, _reports in DASHBOARDS:
			ws = frappe.get_doc("Workspace", name)
			self.assertIn(name, script)
			content = json.loads(ws.content)
			self.assertEqual(content[0]["type"], "custom_block")  # tab bar sits on top
			self.assertTrue(ws.number_cards and ws.charts, name)
			self.assertEqual({r.role for r in ws.roles}, {"System Manager", "Analytics"})

	def test_drill_targets(self):
		from bigdaddy_hospitality.api import card_drill, chart_drill

		setup_management_dashboard()
		card = card_drill("BD Sales This Month")
		self.assertEqual(card["doctype"], "Sales Invoice")
		self.assertEqual(card["route_options"]["posting_date"], [["Timespan", "this month"]])

		whole = chart_drill("BD Purchase Orders by Status")
		self.assertEqual(whole["doctype"], "Purchase Order")
		self.assertNotIn("status", whole["route_options"])
		if frappe.db.count("Purchase Order", {"docstatus": 1}):
			one = chart_drill("BD Purchase Orders by Status", 0)
			self.assertEqual(len(one["route_options"]["status"]), 1)  # narrowed to the clicked slice

	def test_sales_card_follows_new_data(self):
		setup_management_dashboard()
		card = frappe.get_doc("Number Card", "BD Sales This Month")
		before = get_result(card.as_dict(), card.filters_json)
		si = frappe.get_last_doc("Sales Invoice", {"docstatus": 1, "is_pos": 0}) if frappe.db.exists(
			"Sales Invoice", {"docstatus": 1, "is_pos": 0}) else None  # a POS sale is tied to its shift
		if not si:
			self.skipTest("no submitted Sales Invoice on this site")
		new = frappe.copy_doc(si)
		new.posting_date = frappe.utils.today()
		new.due_date = frappe.utils.today()  # the copied invoice's due date / schedule may be in the past
		new.payment_schedule = []
		new.set_posting_time = 1
		new.update_stock = 0
		new.payments = []
		new.is_pos = 0
		new.insert()
		new = frappe.get_doc("Sales Invoice", new.name)  # hooks touch it after insert
		new.submit()
		after = get_result(card.as_dict(), card.filters_json)
		self.assertAlmostEqual(after - before, new.grand_total, places=2)
