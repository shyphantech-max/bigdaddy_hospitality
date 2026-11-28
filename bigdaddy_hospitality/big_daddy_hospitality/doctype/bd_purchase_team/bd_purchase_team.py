"""Purchasing group, e.g. F&B or Engineering, with the item groups it buys."""

import frappe
from frappe import _
from frappe.model.document import Document


class BDPurchaseTeam(Document):
	def validate(self):
		users = [m.user for m in self.members]
		if len(users) != len(set(users)):
			frappe.throw(_("A purchaser is listed twice"))
		for u in users + ([self.team_lead] if self.team_lead else []):
			if not set(frappe.get_roles(u)) & {"BD Purchase Executive", "BD Purchase Head"}:
				frappe.throw(_("{0} is not a purchaser").format(u))
		groups = [c.item_group for c in self.categories]
		for g in groups:
			other = frappe.db.get_value("BD Purchase Team Category", {"item_group": g, "parent": ["!=", self.name]}, "parent")
			if other and frappe.db.get_value("BD Purchase Team", other, "is_active"):
				frappe.throw(_("Item group {0} is already handled by team {1}").format(g, other))
