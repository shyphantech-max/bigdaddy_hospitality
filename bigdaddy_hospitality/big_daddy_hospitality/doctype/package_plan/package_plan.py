# Copyright (c) 2026, Vikas Saroj and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class PackagePlan(Document):
	def validate(self):
		if flt(self.rate) <= 0:
			frappe.throw(_("Price per Pass must be greater than zero"))
		if cint(self.persons_per_pass) < 1:
			self.persons_per_pass = 1
		if cint(self.valid_for_days) < 1:
			self.valid_for_days = 1

		item = frappe.db.get_value("Item", self.item, ["is_stock_item", "is_sales_item", "disabled"], as_dict=True)
		if item.disabled or not item.is_sales_item or item.is_stock_item:
			frappe.throw(_("Billing Item {0} must be an enabled, non-stock sales item").format(self.item))

		seen = set()
		for row in self.inclusions:
			key = (row.benefit, row.outlet or "")
			if key in seen:
				frappe.throw(_("Row {0}: {1} is listed twice for the same outlet").format(row.idx, row.benefit))
			seen.add(key)
			if not row.unlimited and flt(row.quantity) <= 0:
				frappe.throw(_("Row {0}: set a quantity or tick Unlimited").format(row.idx))
			if row.outlet and frappe.db.get_value("Outlet", row.outlet, "company") != self.company:
				frappe.throw(_("Row {0}: outlet {1} belongs to another company").format(row.idx, row.outlet))
