"""Site-wide procurement configuration (approval levels, thresholds, sourcing rules). Implementation team only."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class BDProcurementSettings(Document):
	def validate(self):
		levels = sorted(int(r.level) for r in self.approval_levels)
		if levels and levels != list(range(1, len(levels) + 1)):
			frappe.throw(_("Approval levels must be numbered 1, 2, 3 ... without gaps"))
		seen_states = set()
		for r in self.approval_levels:
			r.workflow_state = r.workflow_state or f"Pending {r.level_label} Approval"
			if r.workflow_state in seen_states:
				frappe.throw(_("Two levels use the state {0}").format(r.workflow_state))
			seen_states.add(r.workflow_state)
		unlimited = [r for r in self.thresholds if not flt(r.up_to_amount)]
		if self.thresholds and len(unlimited) != 1:
			frappe.throw(_("Exactly one threshold row must have no upper limit (0)"))
		for r in self.thresholds:
			if not (1 <= int(r.required_levels) <= max(len(levels), 1)):
				frappe.throw(_("Threshold row {0}: levels must be between 1 and {1}").format(r.idx, len(levels)))
		if int(self.min_quotations or 0) < 1:
			frappe.throw(_("Minimum quotations must be at least 1"))

	def on_update(self):
		from bigdaddy_hospitality.procurement import reset_cache

		reset_cache()
		frappe.clear_cache()
		before = self.get_doc_before_save()
		if before and [(r.level, r.role, r.workflow_state) for r in before.approval_levels] != [
				(r.level, r.role, r.workflow_state) for r in self.approval_levels]:
			from bigdaddy_hospitality.procurement.setup import setup_workflows

			setup_workflows()  # roles / states of the levels drive the workflows
