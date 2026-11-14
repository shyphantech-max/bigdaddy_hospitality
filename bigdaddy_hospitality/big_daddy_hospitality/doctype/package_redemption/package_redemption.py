# Copyright (c) 2026, Vikas Saroj and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from bigdaddy_hospitality.big_daddy_hospitality.doctype.guest_pass.guest_pass import find_entitlement


class PackageRedemption(Document):
	def validate(self):
		if flt(self.qty) <= 0:
			frappe.throw(_("Quantity must be greater than zero"))
		if not frappe.db.get_value("Outlet", self.outlet, "is_active"):
			frappe.throw(_("Outlet {0} is not active").format(self.outlet))
		if not find_entitlement(self.guest_pass, self.benefit, self.outlet):
			frappe.throw(
				_("{0} does not include {1} at {2}").format(self.guest_pass, frappe.bold(self.benefit), self.outlet),
				title=_("Not entitled"),
			)

	def before_submit(self):
		self.redeemed_at = now_datetime()
		self.redeemed_by = frappe.session.user

	def on_submit(self):
		status = self._lock_pass()
		if status != "Checked In":
			frappe.throw(_("Guest Pass {0} is {1}; the guest must be checked in first").format(self.guest_pass, status))
		row = find_entitlement(self.guest_pass, self.benefit, self.outlet)
		new_redeemed = flt(row.redeemed_qty) + flt(self.qty)
		if not row.unlimited and new_redeemed > flt(row.allowed_qty):
			frappe.throw(
				_("Only {0} {1} left on this pass").format(flt(row.allowed_qty) - flt(row.redeemed_qty), self.benefit),
				title=_("Entitlement exhausted"),
			)
		self._set_row(row, new_redeemed)

	def on_cancel(self):
		self._lock_pass()
		row = find_entitlement(self.guest_pass, self.benefit, self.outlet)
		self._set_row(row, max(flt(row.redeemed_qty) - flt(self.qty), 0))

	def _lock_pass(self):
		# SELECT ... FOR UPDATE serialises concurrent redemptions on the same pass.
		docstatus, status = frappe.db.get_value(
			"Guest Pass", self.guest_pass, ["docstatus", "status"], for_update=True
		)
		if docstatus != 1:
			frappe.throw(_("Guest Pass {0} is not issued").format(self.guest_pass))
		return status

	@staticmethod
	def _set_row(row, redeemed):
		balance = 0 if row.unlimited else flt(row.allowed_qty) - redeemed
		frappe.db.set_value(
			"Guest Pass Entitlement", row.name, {"redeemed_qty": redeemed, "balance_qty": balance}
		)
