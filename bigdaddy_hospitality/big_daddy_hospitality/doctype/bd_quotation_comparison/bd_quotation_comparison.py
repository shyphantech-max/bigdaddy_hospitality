"""Techno-commercial (apple-to-apple) comparison of supplier quotations, with commercial approval.

Landed cost per offer = qty x basic price - discount + GST + transportation + installation + other charges.
The lowest comparable landed cost per item is highlighted but never selected automatically. A justification
is required when an item has fewer than the minimum quotations, when the recommended offer is not the
lowest, when it carries technical / commercial deviations, or for a commercial exception.
Approval: L2 Finance -> L3 Operations [-> L4 -> L5] by the final commercial value (thresholds configurable).
Only an approved comparison can create Purchase Orders, one per recommended supplier.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, nowdate

from bigdaddy_hospitality.procurement import approval, enabled, settings
from bigdaddy_hospitality.procurement.assignment import set_task_status

PENDING_FIRST = "Pending Finance Approval"


class BDQuotationComparison(Document):
	def validate(self):
		self.title = self.request_for_quotation or self.tender or _("Quotation Comparison")
		self.min_quotations = cint(settings().min_quotations or 3)
		self.calculate()
		self.required_levels = max(3, approval.required_levels_for(self.recommended_value)
			if approval.basis_includes("final") else 3)
		tr = approval.guard_transition(self, "commercial")
		if tr and tr["to"] == PENDING_FIRST:
			self.check_recommendations()
		self.status = {"Draft": "Draft", "Approved": "Approved", "Rejected": "Rejected",
			"Returned for Correction": "Draft", "Cancelled": "Cancelled"}.get(self.workflow_state,
			"Pending Approval" if self.workflow_state else "Draft")

	def calculate(self):
		groups = {}
		for r in self.items:
			if r.item_code and not r.item_name:
				r.item_name = frappe.get_cached_value("Item", r.item_code, "item_name")
			r.net_amount = flt(r.qty) * flt(r.basic_rate) * (1 - flt(r.discount_percent) / 100)
			r.gst_amount = r.net_amount * flt(r.gst_rate) / 100
			r.landed_cost = r.net_amount + r.gst_amount + flt(r.transport_charges) + flt(r.installation_charges) + flt(r.other_charges)
			r.landed_unit_cost = r.landed_cost / flt(r.qty) if flt(r.qty) else 0
			groups.setdefault(r.material_request_item or r.item_code, []).append(r)
		lowest_total = 0
		for rows in groups.values():
			low = min(rows, key=lambda x: x.landed_unit_cost)
			for r in rows:
				r.is_lowest = 1 if abs(r.landed_unit_cost - low.landed_unit_cost) < 0.005 else 0
			lowest_total += low.landed_cost
		self.quotation_count = len({r.supplier for r in self.items})
		self.lowest_value = lowest_total
		self.recommended_value = sum(flt(r.landed_cost) for r in self.items if r.recommended)
		self._groups = groups
		self._estimate(groups)

	def _estimate(self, groups):
		"""Requisition estimate (historical prices) of the compared lines, against the recommended value."""
		if not self.meta.has_field("estimated_value"):
			return
		picked = [rows for rows in groups.values() if any(r.recommended for r in rows)] or list(groups.values())
		total = quoted = 0  # variance only over lines that have an estimate (history or a Finance value)
		for rows in picked:
			r = rows[0]
			per_unit = flt(frappe.db.get_value("Material Request Item", r.material_request_item, "rate")) \
				if r.material_request_item else 0
			if not per_unit:
				continue
			total += per_unit * flt(r.qty)
			rec = [x for x in rows if x.recommended]
			quoted += flt(rec[0].landed_cost) if rec else 0
		self.estimated_value = total
		self.variance_percent = ((quoted - total) / total * 100) if total and quoted else 0

	def check_recommendations(self):
		problems = []
		recommended_any = False
		for key, rows in self._groups.items():
			rec = [r for r in rows if r.recommended]
			if len(rec) > 1:
				frappe.throw(_("{0}: recommend only one supplier per item").format(rows[0].item_code))
			if not rec:
				continue
			recommended_any = True
			r = rec[0]
			reasons = []
			if len({x.supplier for x in rows}) < self.min_quotations:
				reasons.append(_("fewer than {0} quotations").format(self.min_quotations))
			if not r.is_lowest:
				reasons.append(_("not the lowest landed cost"))
			if (r.technical_deviation or "").strip() or (r.commercial_deviation or "").strip():
				reasons.append(_("deviations"))
			if reasons and not (r.justification or "").strip():
				problems.append(_("{0} ({1}): justify - {2}").format(r.item_code, r.supplier, ", ".join(reasons)))
		if not recommended_any:
			frappe.throw(_("Recommend a supplier for at least one item"))
		if problems:
			frappe.throw("<br>".join(problems), title=_("Selection justification required"))

	@frappe.whitelist()
	def get_quotations(self):
		"""Fill offers from the submitted supplier quotations of the RFQ (replaces the table)."""
		if not self.request_for_quotation:
			frappe.throw(_("Select the RFQ first"))
		sq_items = frappe.db.sql("""select i.name, i.parent, i.item_code, i.item_name, i.qty, i.uom, i.price_list_rate,
				i.rate, i.discount_percentage, i.lead_time_days, i.material_request, i.material_request_item,
				i.request_for_quotation_item, i.description, q.supplier
			from `tabSupplier Quotation Item` i join `tabSupplier Quotation` q on q.name = i.parent
			where q.docstatus = 1 and i.request_for_quotation = %s order by i.item_code, q.supplier""",
			self.request_for_quotation, as_dict=True)
		if not sq_items:
			frappe.throw(_("No submitted supplier quotations for {0} yet").format(self.request_for_quotation))
		meta = frappe.get_meta("Supplier Quotation Item")
		extra = [f for f in ("bd_brand", "bd_model", "bd_capacity", "bd_specifications", "bd_warranty", "bd_free_services",
			"bd_transport_charges", "bd_installation_charges", "bd_other_charges", "bd_technical_deviation",
			"bd_commercial_deviation", "bd_tax_rate") if meta.has_field(f)]
		self.set("items", [])
		has_task = frappe.get_meta("Request for Quotation Item").has_field("bd_procurement_task")  # full controls only
		for i in sq_items:
			x = frappe.db.get_value("Supplier Quotation Item", i.name, extra, as_dict=True) if extra else {}
			head = frappe.db.get_value("Supplier Quotation", i.parent, ["bd_payment_terms", "bd_credit_days"], as_dict=True) or {}
			task = frappe.db.get_value("Request for Quotation Item", i.request_for_quotation_item, "bd_procurement_task") \
				if i.request_for_quotation_item and has_task else None
			basic = flt(i.price_list_rate) or flt(i.rate)
			disc = flt(i.discount_percentage) if flt(i.price_list_rate) else 0
			self.append("items", {"item_code": i.item_code, "item_name": i.item_name, "supplier": i.supplier,
				"supplier_quotation": i.parent, "supplier_quotation_item": i.name, "material_request": i.material_request,
				"material_request_item": i.material_request_item, "procurement_task": task, "qty": i.qty, "uom": i.uom,
				"basic_rate": basic, "discount_percent": disc, "gst_rate": x.get("bd_tax_rate"),
				"lead_time_days": i.lead_time_days, "brand": x.get("bd_brand"), "model": x.get("bd_model"),
				"capacity": x.get("bd_capacity"), "specifications": x.get("bd_specifications") or i.description,
				"warranty": x.get("bd_warranty"), "free_services": x.get("bd_free_services"),
				"transport_charges": x.get("bd_transport_charges"), "installation_charges": x.get("bd_installation_charges"),
				"other_charges": x.get("bd_other_charges"), "technical_deviation": x.get("bd_technical_deviation"),
				"commercial_deviation": x.get("bd_commercial_deviation"), "payment_terms": head.get("bd_payment_terms"),
				"credit_days": head.get("bd_credit_days"),
				"supplier_rating": frappe.db.get_value("Supplier", i.supplier, "bd_rating")})
		if not self.company:
			self.company = frappe.db.get_value("Request for Quotation", self.request_for_quotation, "company")
		if frappe.get_meta("Request for Quotation").has_field("bd_location"):
			self.bd_location = self.bd_location or frappe.db.get_value("Request for Quotation", self.request_for_quotation,
				"bd_location")
		self.calculate()
		return self

	def before_submit(self):
		# no approval workflow on this site: submitting is the commercial approval, with the same checks
		if not self.workflow_state:
			self.check_recommendations()

	def on_update(self):
		if enabled():
			approval.notify_after_transition(self, _("Quotation Comparison"))
			if self.workflow_state and self.workflow_state not in ("Draft",):
				set_task_status([r.procurement_task for r in self.items], "In Comparison", quotation_comparison=self.name)

	def on_submit(self):
		if self.workflow_state and self.workflow_state != "Approved":
			frappe.throw(_("Submit through the approval workflow"))
		self.db_set("status", "Approved")
		approval.notify_after_transition(self, _("Quotation Comparison"))
		set_task_status([r.procurement_task for r in self.items if r.recommended], "Commercially Approved",
			quotation_comparison=self.name)

	def on_cancel(self):
		if frappe.db.exists("Purchase Order Item", {"bd_quotation_comparison": self.name, "docstatus": ["<", 2]}):
			frappe.throw(_("Cancel the Purchase Orders raised from this comparison first"))
		self.db_set("status", "Cancelled")


@frappe.whitelist(methods=["POST"])
def make_purchase_orders(name: str) -> list[str]:
	comp = frappe.get_doc("BD Quotation Comparison", name)
	comp.check_permission("read")
	from bigdaddy_hospitality.procurement.enhancements import approved_comparison

	if not approved_comparison(comp):
		frappe.throw(_("Purchase Orders can be raised only after commercial approval"))
	if not frappe.has_permission("Purchase Order", "create"):
		frappe.throw(_("Not permitted to create Purchase Orders"), frappe.PermissionError)
	from bigdaddy_hospitality.procurement.sourcing import ordered_against

	by_supplier = {}
	for r in comp.items:
		if not r.recommended:
			continue
		left = flt(r.qty) - ordered_against(r.name, None)
		if left > 1e-9:
			by_supplier.setdefault(r.supplier, []).append((r, left))
	if not by_supplier:
		frappe.throw(_("Everything approved here has already been ordered"))
	unregistered = [s for s in by_supplier if frappe.get_meta("Supplier").has_field("bd_supplier_status")
		and frappe.db.get_value("Supplier", s, "bd_supplier_status") != "Registered"]
	if unregistered and settings().require_registered_supplier_for_po:
		frappe.throw(_("Register these suppliers before ordering: {0}").format(", ".join(unregistered)),
			title=_("Supplier not registered"))
	terms = settings().po_terms
	made = []
	for supplier, rows in by_supplier.items():
		po = frappe.new_doc("Purchase Order")
		po.update({"company": comp.company, "bd_location": comp.bd_location, "supplier": supplier,
			"transaction_date": nowdate(), "bd_quotation_comparison": comp.name, "terms": terms})
		sched = None
		for r, qty in rows:
			mr_row = frappe.db.get_value("Material Request Item", r.material_request_item,
				["schedule_date", "warehouse", "conversion_factor", "cost_center", "expense_account"], as_dict=True) \
				if r.material_request_item else {}
			mr_row = mr_row or {}
			rate = flt(r.basic_rate) * (1 - flt(r.discount_percent) / 100)
			sched = max(getdate(mr_row.get("schedule_date") or nowdate()), getdate(sched or nowdate()), getdate())
			po.append("items", {"item_code": r.item_code, "qty": qty, "uom": r.uom, "rate": rate,
				"price_list_rate": r.basic_rate, "discount_percentage": r.discount_percent,
				"schedule_date": max(getdate(mr_row.get("schedule_date") or nowdate()), getdate()),
				"warehouse": mr_row.get("warehouse"), "material_request": r.material_request,
				"material_request_item": r.material_request_item, "supplier_quotation": r.supplier_quotation,
				"supplier_quotation_item": r.supplier_quotation_item, "bd_quotation_comparison": comp.name,
				"bd_quotation_comparison_item": r.name, "cost_center": mr_row.get("cost_center"),
				"expense_account": mr_row.get("expense_account"),
				"description": "\n".join(x for x in (r.specifications, r.brand and _("Brand: {0}").format(r.brand),
					r.model and _("Model: {0}").format(r.model), r.warranty and _("Warranty: {0}").format(r.warranty)) if x)
					or r.item_name})
		po.schedule_date = sched or getdate()
		charges = sum(flt(r.transport_charges) + flt(r.installation_charges) + flt(r.other_charges) for r, _q in rows)
		po.set_missing_values()
		po.insert()
		if charges:
			po.add_comment("Info", _("Approved transport / installation / other charges: {0} - add them as charges before submitting").format(
				frappe.format(charges, "Currency")))
		made.append(po.name)
	return made
