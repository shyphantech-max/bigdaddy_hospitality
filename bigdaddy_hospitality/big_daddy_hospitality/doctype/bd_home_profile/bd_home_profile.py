"""BD Home Profile: which home-screen blocks a group of staff sees (data, editable in the UI)."""

import frappe
from frappe import _
from frappe.model.document import Document


class BDHomeProfile(Document):
	def validate(self):
		from bigdaddy_hospitality.api import home_item_options

		options = home_item_options()
		for row in self.items:
			if row.item_type == "Insight Chart":
				if not frappe.db.exists("Dashboard Chart", row.item):
					frappe.throw(_("Row {0}: Dashboard Chart {1} does not exist").format(row.idx, frappe.bold(row.item)))
				continue
			valid = options.get(row.item_type, [])
			if row.item not in valid:
				frappe.throw(_("Row {0}: {1} is not a valid {2}. Choose one of: {3}").format(
					row.idx, frappe.bold(row.item), row.item_type, ", ".join(valid)))
		if self.default_profile:
			frappe.db.sql("update `tabBD Home Profile` set default_profile = 0 where name != %s", self.name)

	def on_update(self):
		frappe.cache.delete_value("bd_home_profiles")

	def on_trash(self):
		frappe.cache.delete_value("bd_home_profiles")


@frappe.whitelist()
def get_item_options() -> dict:
	from bigdaddy_hospitality.api import home_item_options

	return home_item_options()
