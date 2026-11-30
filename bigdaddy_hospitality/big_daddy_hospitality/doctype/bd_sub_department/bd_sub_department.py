"""Sub-department under a main department (client, 30 Nov 2026): requisitions name it so each section's
requirements and purchase costs can be tracked on their own (BD Requisition Timeline report)."""

import frappe
from frappe import _
from frappe.model.document import Document


class BDSubDepartment(Document):
	def validate(self):
		self.sub_department_name = (self.sub_department_name or "").strip()
		if frappe.db.get_value("Department", self.department, "is_group"):
			frappe.throw(_("Choose a main department that requisitions use, not the group {0}").format(self.department))
		if self.cost_center and self.company:
			cc_company = frappe.db.get_value("Cost Center", self.cost_center, "company")
			if cc_company and cc_company != self.company:
				frappe.throw(_("Cost Centre {0} belongs to {1}, not {2}").format(self.cost_center, cc_company, self.company))
