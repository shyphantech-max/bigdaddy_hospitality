"""Purchase category and sub-department on the Purchase Requisition (client, 30 Nov 2026).

* Purchase Category: Routine / Bulk / Capex / Project. Each has its own timeline: Required By is at least N
  working days after the requisition date (BD Procurement Settings; Routine uses the regular 7-day rule).
  Urgent priority still allows earlier dates with a reason and evidence.
* Sub-Department: a BD Sub Department under the requesting (main) department, so each section's requirements
  and costs can be tracked; its cost centre (when set) is used on the requisition lines.
* BD Requisition Timeline report: category, department / sub-department, target vs actual, ordered value.
"""

import frappe
from frappe import _
from frappe.utils import cint

ROUTINE, BULK, CAPEX, PROJECT = "Routine Purchase", "Bulk Purchase", "Capex Purchase", "Project Purchase"
CATEGORIES = (ROUTINE, BULK, CAPEX, PROJECT)
# category -> (settings field, default working days)
DAYS = {ROUTINE: ("min_required_days", 7), BULK: ("bulk_required_days", 15), CAPEX: ("capex_required_days", 30),
	PROJECT: ("project_required_days", 45)}

FIELDS = {
	"Material Request": [
		dict(fieldname="bd_purchase_category", label="Purchase Category", fieldtype="Select",
			options="\n".join(CATEGORIES), default=ROUTINE, insert_after="bd_purpose", in_standard_filter=1,
			in_list_view=0, mandatory_depends_on="eval:doc.material_request_type=='Purchase'",
			depends_on="eval:['Purchase','Manufacture'].includes(doc.material_request_type)",
			description="Sets the timeline: Routine 7, Bulk 15, Capex 30, Project 45 working days to Required By (BD Procurement Settings)"),
		dict(fieldname="bd_sub_department", label="Sub-Department", fieldtype="Link", options="BD Sub Department",
			insert_after="bd_department", in_standard_filter=1,
			description="Section under the requesting department, to track its own requirements and costs"),
	],
}


def days_for(category) -> int:
	from bigdaddy_hospitality.procurement.enhancements import _setting

	field, default = DAYS.get(category or ROUTINE, DAYS[ROUTINE])
	return cint(_setting(field, default)) or default


def all_days() -> dict:
	return {c: days_for(c) for c in CATEGORIES}


def setup_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	if not frappe.db.exists("DocType", "BD Sub Department"):
		frappe.reload_doc("big_daddy_hospitality", "doctype", "bd_sub_department")
	meta = frappe.get_meta("Material Request")
	defs = []
	for f in FIELDS["Material Request"]:
		f = dict(f)
		if not meta.has_field(f["insert_after"]):
			f["insert_after"] = "bd_priority" if meta.has_field("bd_priority") else None
		defs.append(f)
	create_custom_fields({"Material Request": defs}, update=True)
	frappe.clear_cache(doctype="Material Request")


def after_migrate():
	setup_fields()


def mr_validate(doc, method=None):
	"""Category default and the sub-department's link to the main department; the per-category date rule
	itself runs in enhancements._check_required_dates (it asks min_days_for)."""
	if not doc.meta.has_field("bd_purchase_category"):
		return
	if doc.material_request_type in ("Purchase", "Manufacture"):
		doc.bd_purchase_category = doc.get("bd_purchase_category") or ROUTINE
	else:
		doc.bd_purchase_category = None
	sub = doc.get("bd_sub_department")
	if not sub:
		return
	sd = frappe.get_cached_value("BD Sub Department", sub, ["department", "cost_center", "is_active"], as_dict=True)
	if not sd:
		frappe.throw(_("Sub-Department {0} does not exist").format(sub))
	if doc.get("bd_department") and sd.department != doc.bd_department:
		frappe.throw(_("Sub-Department {0} belongs to {1}, not to the requesting department {2}").format(
			frappe.bold(sub), sd.department, doc.bd_department), title=_("Wrong sub-department"))
	if doc.is_new() and not sd.is_active:
		frappe.throw(_("Sub-Department {0} is inactive").format(sub))
	if sd.cost_center:
		dept_cc = frappe.get_cached_value("Department", doc.bd_department, "bd_cost_center") \
			if doc.get("bd_department") and frappe.get_meta("Department").has_field("bd_cost_center") else None
		default = frappe.get_cached_value("Company", doc.company, "cost_center")
		for row in doc.items:
			if not row.get("cost_center") or row.cost_center in (default, dept_cc):
				row.cost_center = sd.cost_center


def min_days_for(doc) -> int:
	return days_for(doc.get("bd_purchase_category"))
