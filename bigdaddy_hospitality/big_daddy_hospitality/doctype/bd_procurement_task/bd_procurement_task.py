"""One approved requisition line (or part of it) assigned to a purchaser or purchase team."""

from frappe.model.document import Document

from bigdaddy_hospitality.procurement.assignment import task_validate


class BDProcurementTask(Document):
	def validate(self):
		task_validate(self)
