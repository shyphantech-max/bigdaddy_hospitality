"""Rate contract: agreed rates with one supplier for a validity period (usually from an awarded BD Tender).
Purchase Orders inside the validity are priced from it and checked against it (procurement/contracts.py)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from bigdaddy_hospitality.procurement import contracts


class BDRateContract(Document):
	def validate(self):
		if getdate(self.valid_to) < getdate(self.valid_from):
			frappe.throw(_("Valid To cannot be before Valid From"))
		seen = set()
		for r in self.items:
			if r.item_code in seen:
				frappe.throw(_("{0} is listed twice").format(r.item_code))
			seen.add(r.item_code)
			if flt(r.rate) <= 0:
				frappe.throw(_("Row {0}: enter the agreed rate").format(r.idx))
			r.uom = r.uom or frappe.get_cached_value("Item", r.item_code, "stock_uom")
			r.balance_qty = max(flt(r.contracted_qty) - flt(r.ordered_qty), 0) if flt(r.contracted_qty) else 0
		self.supplier_name = self.supplier_name or frappe.db.get_value("Supplier", self.supplier, "supplier_name")
		self.title = f"{self.supplier_name or self.supplier} · {frappe.format(self.valid_from, 'Date')} to {frappe.format(self.valid_to, 'Date')}"
		self.contract_value = sum(flt(r.rate) * flt(r.contracted_qty) for r in self.items)
		contracts.check_overlap(self)
		contracts.set_status(self)

	def on_submit(self):
		contracts.set_status(self, save=True)

	def on_update_after_submit(self):
		before = self.get_doc_before_save()
		if before and getdate(self.valid_to) < getdate(before.valid_to) and not self.flags.from_extension:
			frappe.throw(_("Use Extend Validity to change the contract period"))
		contracts.set_status(self, save=True)

	def before_cancel(self):
		used = frappe.db.sql("""select distinct p.name from `tabPurchase Order Item` i join `tabPurchase Order` p on p.name = i.parent
			where i.bd_rate_contract = %s and p.docstatus < 2 limit 5""", self.name) if frappe.get_meta(
			"Purchase Order Item").has_field("bd_rate_contract") else []
		if used and not self.flags.from_tender_cancel:
			frappe.throw(_("Purchase Orders use this contract: {0}. Cancel them first.").format(", ".join(u[0] for u in used)))

	def on_cancel(self):
		self.db_set("status", "Cancelled")
