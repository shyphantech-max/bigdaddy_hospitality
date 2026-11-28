"""A GST registration / place of business of a company (four companies, seven registrations at go-live)."""

import frappe
from frappe import _
from frappe.model.document import Document

from bigdaddy_hospitality.overrides.gstin import parse


class BDLocation(Document):
	def validate(self):
		info = parse(self.gstin)
		if not info.get("valid"):
			frappe.throw(info.get("error") or _("Invalid GSTIN"))
		self.gstin, self.gst_state, self.pan = info["gstin"], info.get("state"), info.get("pan")
		# every registration of one legal entity carries the same PAN
		other = frappe.get_all("BD Location", {"company": self.company, "name": ["!=", self.name or ""]}, ["name", "pan"])
		for o in other:
			if o.pan and o.pan != self.pan:
				frappe.throw(_("PAN {0} differs from {1} on {2}: all GST registrations of a company share one PAN").format(
					self.pan, o.pan, o.name))
		if self.is_head_office and frappe.db.exists("BD Location", {"company": self.company, "is_head_office": 1,
				"name": ["!=", self.name or ""]}):
			frappe.throw(_("{0} already has a head office location").format(self.company))
		for field in ("default_warehouse", "cost_center"):
			dt = "Warehouse" if field == "default_warehouse" else "Cost Center"
			if self.get(field) and frappe.db.get_value(dt, self.get(field), "company") != self.company:
				frappe.throw(_("{0} {1} belongs to another company").format(dt, self.get(field)))
		from frappe.contacts.doctype.address.address import get_address_display

		self.delivery_address = self.delivery_address or self.billing_address
		self.billing_address_display = get_address_display(self.billing_address) if self.billing_address else None
		self.delivery_address_display = get_address_display(self.delivery_address) if self.delivery_address else None
		before = self.get_doc_before_save()
		if before and before.verified and any(before.get(f) != self.get(f) for f in ("gstin", "company", "billing_address")):
			self.verified, self.verified_by, self.verified_on = 0, None, None  # changed after verification


@frappe.whitelist(methods=["POST"])
def mark_verified(name: str):
	if not (set(frappe.get_roles()) & {"BD Implementation Team", "System Manager"}):
		frappe.throw(_("Only the implementation team can record client verification"), frappe.PermissionError)
	frappe.db.set_value("BD Location", name, {"verified": 1, "verified_by": frappe.session.user,
		"verified_on": frappe.utils.now_datetime()})
