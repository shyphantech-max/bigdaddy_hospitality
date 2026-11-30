"""Purchase Control Tower: one requisition line (migrated from the Purchase Control Tower workbook, 30 Nov 2026).
Pending = Ordered - Received; the line is Pending, Partially Received or Received."""

from frappe.model.document import Document
from frappe.utils import flt


class BDControlTowerPR(Document):
	def validate(self):
		self.pending_qty = max(0, flt(self.ordered_qty) - flt(self.received_qty))
		if not flt(self.ordered_qty):
			self.line_status = None
		elif self.pending_qty <= 1e-9:
			self.line_status = "Received"
		elif flt(self.received_qty) > 0:
			self.line_status = "Partially Received"
		else:
			self.line_status = "Pending"
