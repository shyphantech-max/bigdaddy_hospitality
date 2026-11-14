# Copyright (c) 2026, Vikas Saroj and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class Outlet(Document):
	def validate(self):
		for field, doctype in (("warehouse", "Warehouse"), ("cost_center", "Cost Center"), ("pos_profile", "POS Profile")):
			value = self.get(field)
			if value and frappe.db.get_value(doctype, value, "company") != self.company:
				frappe.throw(_("{0} {1} belongs to another company").format(_(doctype), value))
