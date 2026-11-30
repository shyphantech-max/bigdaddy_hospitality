"""Idempotent setup of Big Daddy procurement on a site (create-if-missing; never deletes data).

	bench --site <site> execute bigdaddy_hospitality.procurement.setup.apply            # structure only
	bench --site <site> execute bigdaddy_hospitality.procurement.setup.apply --kwargs '{"companies": 1, "users": 1, "enable": 1}'

structure  custom fields, form layout, audit tracking, roles, role profiles, workflows, settings defaults
companies  4 legal entities, 7 GST registrations: addresses, location stores, cost centres  (client data,
		   marked unverified until the client confirms legal name / GSTIN / address)
users      8 purchase-team logins, no e-mails sent; activation links written to a 0600 file in the bench config
enable     switch the procurement controls on (BD Procurement Settings > Enabled; stops PO-on-approval)
"""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from bigdaddy_hospitality.procurement import SETTINGS, reset_cache
from bigdaddy_hospitality.procurement.approval import DEFAULT_LEVELS, DEFAULT_THRESHOLDS

# ---------------------------------------------------------------------------------------------- client data
# Provided by the client (brief of 27 Nov 2026). Validate legal names / addresses with the client before production.
COMPANIES = [
	{"code": "GGHL", "company": "Golden Globe Hotels Private Limited", "abbr": "BD",
		"locations": [
			{"code": "GGHL-HO", "name": "Head Office", "head_office": 1, "gstin": "30AADCG3017B1ZL",
				"line1": "3rd Floor, Kamala House, Opp. Starbucks Coffee Shop", "line2": "D. B. Marg, Campal",
				"city": "Panjim", "county": "North Goa", "pincode": "403001"},
			{"code": "GGHL-MRJ", "name": "Morjim", "gstin": "30AADCG3017B2ZK",
				"line1": "Ground Floor, House No. 116/18, New Wada Morgim, Kannaik Wada", "line2": "Pernem",
				"city": "Morjim", "county": "North Goa", "pincode": "403512"},
		]},
	{"code": "WRE", "company": "Worldwide Resorts and Entertainment Pvt. Ltd.", "abbr": "WRE",
		"locations": [
			{"code": "WRE-HO", "name": "Head Office", "head_office": 1, "gstin": "30AABCW8084A1ZO",
				"line1": "3rd Floor, Kamala House, Opp. Starbucks Coffee Shop", "line2": "D. B. Marg, Campal",
				"city": "Panjim", "county": "North Goa", "pincode": "403001"},
			{"code": "WRE-ORN", "name": "Orion Premiere Hotel", "gstin": "30AABCW8084A2ZN",
				"line1": "Orion Premiere Hotel, 9/190/A, Next to Yashoda Building", "line2": "St. Inez",
				"city": "Panaji", "county": "North Goa", "pincode": "403001"},
			{"code": "WRE-BMB", "name": "Bambolim", "gstin": "30AABCW8084A3ZM",
				"line1": "Ground Floor, House No. 15/1, Aldeia De Goa", "line2": "",
				"city": "Bambolim", "county": "North Goa", "pincode": "403201"},
		]},
	{"code": "GAE", "company": "Golden Affairs and Entertainment Pvt. Ltd.", "abbr": "GAE",
		"locations": [
			{"code": "GAE-MIR", "name": "Miramar", "head_office": 1, "gstin": "30AAJCG9921G1ZO",
				"line1": "5th Floor, House No. T3-504 KP-25/116, Kadamba Plateau", "line2": "Old Goa Street, Panelim",
				"city": "Corlim", "county": "North Goa", "pincode": "403402"},
		]},
	{"code": "LEPL", "company": "Lotto Entertainment Private Limited", "abbr": "LEPL",
		"locations": [
			{"code": "LEPL-CAN", "name": "Candolim", "head_office": 1, "gstin": "30AAFCL4128E1Z2",
				"line1": "House No. T3-505 KP-25/117, 5th Floor, Kadamba Plateau", "line2": "Panjim Velha, Tiswadi",
				"city": "Panjim Velha", "county": "North Goa", "pincode": "403402"},
		]},
]

# email, full name, designation, profile, company codes (None = all four). Provisional until client confirms.
PURCHASE_USERS = [
	("sarika@bigdaddy.in", "Sarika", "Purchase Executive", "BD Purchase Executive", None),
	("angaraj@bigdaddy.in", "Angaraj", "Purchase Executive", "BD Purchase Executive", None),
	("srinivas@bigdaddy.in", "Srinivas", "Purchase Executive", "BD Purchase Executive", None),
	("shubham@bigdaddy.in", "Shubham", "Purchase Executive", "BD Purchase Executive", None),
	("prathamesh@bigdaddy.in", "Prathamesh", "Purchase Executive", "BD Purchase Executive", None),
	("purchase@bigdaddy.in", "Purchase Team", "Purchase Executive", "BD Purchase Executive", None),  # role TBC
	("neha.pednekar@worldwiderealty.in", "Neha Pednekar", "Purchase Executive", "BD Purchase Executive", ["WRE"]),
	("abhishekjoshi@bigdaddy.in", "Abhishek Joshi", "Purchase Head", "BD Purchase Head", None),
	("sunil@bigdaddy.in", "Sunil", "Purchase Manager", "BD Purchase Head", None),  # second in command (28 Nov)
	("purchase@bigdaddystrike.com", "Samir Tewari", "Asst. Purchase Manager", "BD Purchase Executive", ["WRE"]),  # Worldwide operations
]
PURCHASE_HEAD = "abhishekjoshi@bigdaddy.in"

# role profile -> procurement roles added to it (existing roles in the profile are kept)
PROFILE_ROLES = {
	"BD Purchase Executive": ["BD Purchase Executive", "Purchase User"],
	"BD Purchase Head": ["BD Purchase Head", "BD Purchase Executive", "Purchase Manager", "Purchase User",
		"Purchase Master Manager", "Item Manager"],
	"BD Stores Head": ["BD Store Head", "Item Manager"],
	"BD Store Keeper": ["Stock User"],
	"BD Finance Head": ["BD Finance Approver"],
	"BD General Manager": ["BD Operations Head"],
	"BD Department User": ["BD Department Requester"],
	"BD Department Head": ["BD Department Head", "BD Department Requester"],
	"BD Corporate Management": ["BD Corporate Management"],
	"BD Ownership": ["BD Ownership"],
	"BD Implementation Team": ["BD Implementation Team", "System Manager"],
}

INDENT = "doc.material_request_type in ('Material Transfer', 'Material Issue')"
PURCHASE = "doc.material_request_type == 'Purchase'"

# ---------------------------------------------------------------------------------------------- custom fields
LOC = lambda after, **kw: dict(fieldname="bd_location", label="Location", fieldtype="Link", options="BD Location",
	insert_after=after, in_standard_filter=1, **kw)
GST = lambda after: dict(fieldname="bd_gstin", label="Location GSTIN", fieldtype="Data", insert_after=after,
	read_only=1, fetch_from="bd_location.gstin")

FIELDS = {
	"Company": [
		dict(fieldname="bd_company_code", label="Document Code", fieldtype="Data", insert_after="abbr", unique=1,
			description="Prefix of this company's document numbers, e.g. GGHL/PR/26-27/00001"),
		dict(fieldname="bd_legal_name", label="Legal Name (as registered)", fieldtype="Data", insert_after="company_name"),
	],
	"Address": [dict(fieldname="bd_gstin", label="GSTIN", fieldtype="Data", insert_after="address_type")],
	"Department": [
		dict(fieldname="bd_department_head", label="Department Head (L1 Approver)", fieldtype="Link", options="User",
			insert_after="department_name"),
		dict(fieldname="bd_cost_center", label="Budget Cost Center", fieldtype="Link", options="Cost Center",
			insert_after="bd_department_head"),
	],
	"User": [
		dict(fieldname="bd_work_section", label="Big Daddy", fieldtype="Section Break", insert_after="mobile_no"),
		dict(fieldname="bd_department", label="Department", fieldtype="Link", options="Department",
			insert_after="bd_work_section"),
		dict(fieldname="bd_designation", label="Designation", fieldtype="Link", options="Designation",
			insert_after="bd_department"),
		dict(fieldname="bd_reporting_manager", label="Reporting Manager", fieldtype="Link", options="User",
			insert_after="bd_designation"),
	],
	"Material Request": [
		LOC("company"),
		GST("bd_location"),
		dict(fieldname="bd_priority", label="Priority", fieldtype="Select", options="Regular\nUrgent", default="Regular",
			insert_after="bd_requested_by", in_list_view=1, in_standard_filter=1, bold=1),
		dict(fieldname="bd_urgency_justification", label="Urgency Justification", fieldtype="Small Text",
			insert_after="bd_priority", depends_on="eval:doc.bd_priority=='Urgent'",
			mandatory_depends_on="eval:doc.bd_priority=='Urgent'"),
		dict(fieldname="bd_purpose", label="Purpose", fieldtype="Select",
			options="Department Requirement\nStore Replenishment", default="Department Requirement",
			insert_after="bd_urgency_justification", depends_on="eval:doc.material_request_type=='Purchase'",
			description="Store Replenishment skips the stock-availability guidance"),
		dict(fieldname="bd_estimated_value", label="Estimated Value", fieldtype="Currency", insert_after="bd_purpose",
			read_only=1, options="Company:company:default_currency", in_list_view=1, no_copy=1),
		dict(fieldname="bd_required_levels", label="Approval Levels Required", fieldtype="Int", read_only=1,
			insert_after="bd_estimated_value", no_copy=1),
		dict(fieldname="bd_assignment_status", label="Assignment", fieldtype="Select",
			options="\nUnassigned\nPartially Assigned\nAssigned", read_only=1, allow_on_submit=1, no_copy=1,
			insert_after="bd_required_levels", in_standard_filter=1, depends_on="eval:doc.docstatus==1"),
		dict(fieldname="bd_approval_section", label="Approval Trail", fieldtype="Section Break", collapsible=1,
			insert_after="terms"),
		dict(fieldname="bd_approval_log", label="Approval Log", fieldtype="Table", options="BD Approval Log",
			insert_after="bd_approval_section", read_only=1, allow_on_submit=1, no_copy=1),
	],
	"Request for Quotation": [
		LOC("company"), GST("bd_location"),
		dict(fieldname="bd_submission_deadline", label="Quotation Deadline", fieldtype="Date", insert_after="transaction_date",
			in_list_view=1),
		dict(fieldname="bd_payment_terms", label="Payment Terms", fieldtype="Small Text", insert_after="message_for_supplier"),
		dict(fieldname="bd_commercial_terms", label="Commercial Terms", fieldtype="Small Text",
			insert_after="bd_payment_terms"),
	],
	"Request for Quotation Item": [
		dict(fieldname="bd_procurement_task", label="Procurement Task", fieldtype="Link", options="BD Procurement Task",
			insert_after="material_request_item", read_only=1),
	],
	"Supplier Quotation": [
		LOC("company"), GST("bd_location"),
		dict(fieldname="bd_payment_terms", label="Payment Terms Offered", fieldtype="Data", insert_after="supplier"),
		dict(fieldname="bd_credit_days", label="Credit Period (days)", fieldtype="Int", insert_after="bd_payment_terms"),
	],
	"Supplier Quotation Item": [
		dict(fieldname="bd_offer_section", label="Offer Details", fieldtype="Section Break", insert_after="lead_time_days",
			collapsible=1),
		dict(fieldname="bd_brand", label="Offered Brand", fieldtype="Data", insert_after="bd_offer_section"),
		dict(fieldname="bd_model", label="Model", fieldtype="Data", insert_after="bd_brand"),
		dict(fieldname="bd_capacity", label="Capacity", fieldtype="Data", insert_after="bd_model"),
		dict(fieldname="bd_specifications", label="Technical Specifications", fieldtype="Small Text", insert_after="bd_capacity"),
		dict(fieldname="bd_warranty", label="Warranty", fieldtype="Data", insert_after="bd_specifications"),
		dict(fieldname="bd_free_services", label="Free Services", fieldtype="Data", insert_after="bd_warranty"),
		dict(fieldname="bd_offer_cb", fieldtype="Column Break", insert_after="bd_free_services"),
		dict(fieldname="bd_transport_charges", label="Transportation (line)", fieldtype="Currency", insert_after="bd_offer_cb"),
		dict(fieldname="bd_installation_charges", label="Installation (line)", fieldtype="Currency",
			insert_after="bd_transport_charges"),
		dict(fieldname="bd_other_charges", label="Other Charges (line)", fieldtype="Currency",
			insert_after="bd_installation_charges"),
		dict(fieldname="bd_technical_deviation", label="Technical Deviations", fieldtype="Small Text",
			insert_after="bd_other_charges"),
		dict(fieldname="bd_commercial_deviation", label="Commercial Deviations", fieldtype="Small Text",
			insert_after="bd_technical_deviation"),
	],
	"Supplier": [
		dict(fieldname="bd_supplier_status", label="Supplier Classification", fieldtype="Select",
			options="Prospective\nRegistered\nBlocked", default="Prospective", insert_after="supplier_name",
			in_list_view=1, in_standard_filter=1, bold=1,
			description="Prospective suppliers may receive RFQs; Purchase Orders only to Registered suppliers"),
		dict(fieldname="bd_rating", label="Supplier Rating", fieldtype="Rating", insert_after="bd_supplier_status"),
		dict(fieldname="bd_registered_by", label="Registered By", fieldtype="Link", options="User", read_only=1,
			insert_after="bd_rating"),
		dict(fieldname="bd_registered_on", label="Registered On", fieldtype="Datetime", read_only=1,
			insert_after="bd_registered_by"),
	],
	"Purchase Order": [
		LOC("company"), GST("bd_location"),
		dict(fieldname="bd_quotation_comparison", label="Quotation Comparison", fieldtype="Link",
			options="BD Quotation Comparison", insert_after="bd_gstin", read_only=1, no_copy=1),
		dict(fieldname="bd_tender", label="Tender / Rate Contract", fieldtype="Link", options="BD Tender",
			insert_after="bd_quotation_comparison"),
	],
	"Purchase Order Item": [
		dict(fieldname="bd_quotation_comparison", label="Quotation Comparison", fieldtype="Link",
			options="BD Quotation Comparison", insert_after="supplier_quotation_item", read_only=1, no_copy=1),
		dict(fieldname="bd_quotation_comparison_item", label="Comparison Line", fieldtype="Data",
			insert_after="bd_quotation_comparison", read_only=1, hidden=1, no_copy=1),
		dict(fieldname="bd_tender", label="Tender", fieldtype="Link", options="BD Tender",
			insert_after="bd_quotation_comparison_item"),
	],
	"Purchase Receipt": [LOC("company"), GST("bd_location")],
	"Stock Entry": [LOC("company"), GST("bd_location")],
}

# ---------------------------------------------------------------------------------------------- form layout
MR_GRID = [("item_code", 2), ("item_name", 2), ("uom", 1), ("qty", 1), ("bd_source_available_qty", 1), ("rate", 1),
	("amount", 1), ("schedule_date", 1)]
MR_ITEM_HIDE = ("bom_no", "production_plan", "material_request_plan_item", "job_card_item", "sales_order",
	"sales_order_item", "project", "actual_qty", "projected_qty", "bd_supplier", "lead_time_date",
	"manufacturer", "manufacturer_part_no", "price_list_rate")
MR_HIDE = ("naming_series", "title", "scan_barcode", "letter_head", "tc_name", "select_print_heading", "customer",
	"job_card", "work_order", "set_from_warehouse", "buying_price_list", "price_list")
TRACK = ("Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order", "Purchase Receipt",
	"Stock Entry", "Supplier", "Item", "Company", "User", "User Permission", "Role Profile", "Workflow", "Print Format",
	"Custom Field", "Property Setter", "Budget", "Department", "Address", "Warehouse")


def ps(dt, field, prop, value, ptype="Check"):
	make_property_setter(dt, field, prop, value, ptype, validate_fields_for_doctype=False)


def apply_fields():
	create_custom_fields(FIELDS, update=True)


def _reorder(doctype, moves):
	"""moves: [(field, before_field)] applied to the current field order."""
	frappe.clear_cache(doctype=doctype)
	order = [f.fieldname for f in frappe.get_meta(doctype).fields]
	original = list(order)
	for field, before in moves:
		if field in order and before in order and field != before:
			order.remove(field)
			order.insert(order.index(before), field)
	if order != original:
		make_property_setter(doctype, None, "field_order", json.dumps(order), "Data", for_doctype=True,
			validate_fields_for_doctype=False)


def apply_form_layout():
	# --- Material Request as Purchase Requisition / Material Indent
	for f in MR_HIDE:
		if frappe.get_meta("Material Request").has_field(f):
			ps("Material Request", f, "hidden", 1)
	ps("Material Request", "material_request_type", "options", "Purchase\nMaterial Transfer\nMaterial Issue", "Text")
	ps("Material Request", "material_request_type", "label", "Requisition For", "Data")
	ps("Material Request", "set_warehouse", "label", "Delivery Location (Store)", "Data")
	ps("Material Request", "terms", "label", "Voucher Remarks", "Data")
	ps("Material Request", "items", "allow_bulk_edit", 0)  # Excel upload kept in Data Import, hidden on the form
	for sec in ("terms_section_break",):
		if frappe.get_meta("Material Request").has_field(sec):
			ps("Material Request", sec, "label", "Voucher Remarks", "Data")
	# header: Location + Delivery Location next to the type / dates
	_reorder("Material Request", [("bd_location", "transaction_date"), ("set_warehouse", "transaction_date"),
		("bd_gstin", "transaction_date")])
	meta = frappe.get_meta("Material Request Item")
	listed = {f for f, _c in MR_GRID}
	for df in meta.fields:
		if df.in_list_view and df.fieldname not in listed:
			ps("Material Request Item", df.fieldname, "in_list_view", 0)
	for f, cols in MR_GRID:
		if meta.has_field(f):
			ps("Material Request Item", f, "in_list_view", 1)
			ps("Material Request Item", f, "columns", cols, "Int")
	for f in MR_ITEM_HIDE:
		if meta.has_field(f):
			ps("Material Request Item", f, "hidden", 1)
	ps("Material Request Item", "item_code", "label", "Code", "Data")
	ps("Material Request Item", "schedule_date", "label", "Required By", "Data")
	_reorder("Material Request Item", [("item_name", "item_code"), ("uom", "qty")])
	order = [f.fieldname for f in frappe.get_meta("Material Request Item").fields]
	if "schedule_date" in order:  # Required By = last column
		order.remove("schedule_date")
		order.insert(order.index("amount") + 1 if "amount" in order else len(order), "schedule_date")
		make_property_setter("Material Request Item", None, "field_order", json.dumps(order), "Data", for_doctype=True,
			validate_fields_for_doctype=False)
	# --- numbers are generated: hide the series everywhere, no renaming
	for dt in ("Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order", "Purchase Receipt",
			"Stock Entry"):
		if frappe.get_meta(dt).has_field("naming_series"):
			ps(dt, "naming_series", "hidden", 1)
			ps(dt, "naming_series", "reqd", 0)
		make_property_setter(dt, None, "allow_rename", 0, "Check", for_doctype=True, validate_fields_for_doctype=False)
		if frappe.get_meta(dt).has_field("letter_head"):
			ps(dt, "letter_head", "hidden", 1)
	# --- item search by name and code
	make_property_setter("Item", None, "search_fields", "item_name,item_group", "Data", for_doctype=True,
		validate_fields_for_doctype=False)
	make_property_setter("Item", None, "show_title_field_in_link", 1, "Check", for_doctype=True,
		validate_fields_for_doctype=False)
	# --- audit trail
	for dt in TRACK:
		if frappe.db.exists("DocType", dt):
			make_property_setter(dt, None, "track_changes", 1, "Check", for_doctype=True, validate_fields_for_doctype=False)
	frappe.clear_cache()


# ---------------------------------------------------------------------------------------------- roles + workflows


def apply_roles():
	from bigdaddy_hospitality.setup.operations import _grant, ensure_requester_role

	ensure_requester_role()
	for profile, roles in PROFILE_ROLES.items():
		rp = frappe.get_doc("Role Profile", profile) if frappe.db.exists("Role Profile", profile) else frappe.new_doc("Role Profile")
		rp.role_profile = profile
		have = {r.role for r in rp.roles}
		for r in roles:
			if r not in have and frappe.db.exists("Role", r):
				rp.append("roles", {"role": r})
		rp.save(ignore_permissions=True)
	# approvers act through the workflow: they need write on the requisition (no create / delete)
	for role in ("BD Finance Approver", "BD Operations Head", "BD Corporate Management", "BD Ownership"):
		_grant("Material Request", role, ("read", "write", "submit", "print", "report"))
	_grant("Material Request", "BD Department Head", ("read", "write", "create", "submit", "print", "report"))
	_grant("Material Request", "BD Store Head", ("read", "write", "create", "submit", "cancel", "amend", "print", "report"))
	_grant("Material Request", "BD Purchase Head", ("read", "cancel", "print", "report"))
	_grant("Material Request", "BD Purchase Executive", ("read", "print"))
	_grant("Supplier", "BD Purchase Executive", ("read", "write", "create", "report"))
	_grant("Supplier", "BD Purchase Head", ("read", "write", "create", "report", "export"))
	# executives cannot cancel an RFQ: they ask the Purchase Head through Request Revoke (rfq_revoke.py)
	_grant("Request for Quotation", "BD Purchase Executive", ("read", "write", "create", "submit", "amend", "print", "email", "report"))
	_grant("Supplier Quotation", "BD Purchase Executive", ("read", "write", "create", "submit", "cancel", "amend", "print", "email",
		"report"))
	for dt in ("Request for Quotation", "Supplier Quotation"):
		_grant(dt, "BD Purchase Head", ("read", "write", "create", "submit", "cancel", "amend", "print", "email", "report",
			"export"))
	_grant("Purchase Order", "BD Purchase Executive", ("read", "write", "create", "print", "email", "report"))
	_grant("Purchase Order", "BD Purchase Head", ("read", "write", "create", "submit", "cancel", "amend", "print", "email",
		"report", "export"))
	for dt in ("Item", "Warehouse", "UOM", "Item Group", "Department", "Supplier Group", "Company", "Cost Center"):
		for role in ("BD Purchase Executive", "BD Purchase Head", "BD Department Head", "BD Finance Approver",
				"BD Operations Head", "BD Corporate Management", "BD Ownership", "BD Store Head", "BD Department Requester"):
			if not frappe.db.get_value("Custom DocPerm", {"parent": dt, "role": role, "permlevel": 0}, "read"):
				_grant(dt, role, ("read", "select"))
	frappe.clear_cache()


def _state(name, style=""):
	if not frappe.db.exists("Workflow State", name):
		frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": name, "style": style}).insert(ignore_permissions=True)


def _action(name):
	if not frappe.db.exists("Workflow Action Master", name):
		frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": name}).insert(ignore_permissions=True)


def _levels():
	from bigdaddy_hospitality.procurement.approval import levels

	return levels()


def _save_workflow(name, doctype, states, transitions):
	wf = frappe.get_doc("Workflow", name) if frappe.db.exists("Workflow", name) else frappe.new_doc("Workflow")
	wf.update({"workflow_name": name, "document_type": doctype, "is_active": 1, "override_status": 0,
		"send_email_alert": 0, "workflow_state_field": "workflow_state"})
	wf.set("states", states)
	wf.set("transitions", transitions)
	wf.save(ignore_permissions=True)
	return wf.name


def setup_workflows():
	lv = _levels()
	for l in lv:
		_state(l["workflow_state"], "Warning")
	for s, style in (("Draft", ""), ("Returned for Correction", "Warning"), ("Rejected", "Danger"), ("Approved", "Success"),
			("Sent to Store", "Success"), ("Cancelled", "Inverse"), ("Open", "Primary"), ("Closed", "Info"),
			("Awarded", "Success"), ("Pending Approval", "Warning"), ("Requested", "Primary"), ("Submitted", "Primary")):
		_state(s, style)
	for a in ("Send for Approval", "Approve", "Reject", "Return for Correction", "Resubmit", "Cancel", "Publish",
			"Close Bids", "Reopen", "Restart Approval"):
		_action(a)
	T = lambda s, a, n, role, cond="", self_ok=1: {"state": s, "action": a, "next_state": n, "allowed": role,
		"condition": cond, "allow_self_approval": self_ok}
	S = lambda s, ds, edit: {"state": s, "doc_status": ds, "allow_edit": edit}

	# ---- Material Request: PR (L1..Ln by value) and Indent (L1)
	first = lv[0]["workflow_state"]
	states = [S("Draft", "0", "All"), S("Returned for Correction", "0", "All"), S("Rejected", "0", "System Manager")]
	states += [S(l["workflow_state"], "0", l["role"]) for l in lv]
	states += [S("Approved", "1", "System Manager"), S("Sent to Store", "1", "BD Store Head"),
		S("Pending Approval", "0", "Purchase Manager"), S("Requested", "1", "Stock Manager"),  # legacy states kept
		S("Submitted", "1", "Stock Manager"), S("Cancelled", "2", "System Manager")]
	tr = [T("Draft", "Send for Approval", first, "All"), T("Returned for Correction", "Resubmit", first, "All"),
		T("Pending Approval", "Restart Approval", first, "All")]
	for i, l in enumerate(lv):
		st, role, n = l["workflow_state"], l["role"], l["level"]
		if n == 1:
			tr.append(T(st, "Approve", "Sent to Store", role, INDENT, 0))
		nxt = lv[i + 1]["workflow_state"] if i + 1 < len(lv) else None
		if n < 3 and nxt:
			tr.append(T(st, "Approve", nxt, role, PURCHASE, 0))
		else:
			tr.append(T(st, "Approve", "Approved", role, f"{PURCHASE} and (doc.bd_required_levels or 3) <= {n}", 0))
			if nxt:
				tr.append(T(st, "Approve", nxt, role, f"{PURCHASE} and (doc.bd_required_levels or 3) > {n}", 0))
		tr.append(T(st, "Reject", "Rejected", role))
		tr.append(T(st, "Return for Correction", "Returned for Correction", role))
		if n > 1:  # an approver who changes items / quantities sends the requisition back to L1
			tr.append(T(st, "Restart Approval", first, role))
	for role in ("BD Purchase Head", "System Manager"):
		tr.append(T("Approved", "Cancel", "Cancelled", role))
	for st in ("Sent to Store", "Requested", "Submitted"):
		tr.append(T(st, "Cancel", "Cancelled", "BD Store Head"))
		tr.append(T(st, "Cancel", "Cancelled", "Stock Manager"))
	mr = _save_workflow("BD Requisition and Indent Approval", "Material Request", states, tr)

	# ---- commercial approval (comparison) and tender award: L2..Ln by final value
	chain = [l for l in lv if l["level"] >= 2]
	cstates = [S("Draft", "0", "BD Purchase Executive"), S("Returned for Correction", "0", "BD Purchase Executive"),
		S("Rejected", "0", "System Manager")] + [S(l["workflow_state"], "0", l["role"]) for l in chain] + [
		S("Approved", "1", "BD Purchase Head"), S("Cancelled", "2", "BD Purchase Head")]
	ctr = []
	for role in ("BD Purchase Executive", "BD Purchase Head"):
		ctr.append(T("Draft", "Send for Approval", chain[0]["workflow_state"], role))
		ctr.append(T("Returned for Correction", "Resubmit", chain[0]["workflow_state"], role))
	ctr += _chain_transitions(chain, "Approved", "required_levels", T)
	ctr.append(T("Approved", "Cancel", "Cancelled", "BD Purchase Head"))
	comp = _save_workflow("BD Commercial Approval", "BD Quotation Comparison", cstates, ctr)

	tstates = [S("Draft", "0", "BD Purchase Head"), S("Open", "0", "BD Purchase Head"), S("Closed", "0", "BD Purchase Head"),
		S("Returned for Correction", "0", "BD Purchase Head"), S("Rejected", "0", "System Manager")] + [
		S(l["workflow_state"], "0", l["role"]) for l in chain[:2]] + [
		S("Awarded", "1", "BD Purchase Head"), S("Cancelled", "2", "BD Purchase Head")]
	ttr = [T("Draft", "Publish", "Open", "BD Purchase Head"), T("Open", "Close Bids", "Closed", "BD Purchase Head"),
		T("Closed", "Reopen", "Open", "BD Purchase Head"),
		T("Closed", "Send for Approval", chain[0]["workflow_state"], "BD Purchase Head"),
		T("Returned for Correction", "Resubmit", chain[0]["workflow_state"], "BD Purchase Head")]
	ttr += _chain_transitions(chain[:2], "Awarded", None, T)
	ttr.append(T("Awarded", "Cancel", "Cancelled", "BD Purchase Head"))
	tender = _save_workflow("BD Tender Approval", "BD Tender", tstates, ttr)
	frappe.clear_cache()
	return [mr, comp, tender]


def _chain_transitions(chain, final_state, levels_field, T):
	out = []
	for i, l in enumerate(chain):
		st, role, n = l["workflow_state"], l["role"], l["level"]
		nxt = chain[i + 1]["workflow_state"] if i + 1 < len(chain) else None
		if not levels_field:
			out.append(T(st, "Approve", nxt or final_state, role, "", 0))
		elif n < 3 and nxt:
			out.append(T(st, "Approve", nxt, role, "", 0))
		else:
			out.append(T(st, "Approve", final_state, role, f"(doc.{levels_field} or 3) <= {n}", 0))
			if nxt:
				out.append(T(st, "Approve", nxt, role, f"(doc.{levels_field} or 3) > {n}", 0))
		out.append(T(st, "Reject", "Rejected", role))
		out.append(T(st, "Return for Correction", "Returned for Correction", role))
	return out


def apply_settings_defaults():
	s = frappe.get_single(SETTINGS)
	if not s.approval_levels:
		for lvl, label, role, state in DEFAULT_LEVELS:
			s.append("approval_levels", {"level": lvl, "level_label": label, "role": role, "workflow_state": state})
	if not s.thresholds:
		for amt, req, desc in DEFAULT_THRESHOLDS:
			s.append("thresholds", {"up_to_amount": amt, "required_levels": req, "description": desc})
	for f, v in (("approval_basis", "Both"), ("min_quotations", 3), ("stock_check", "Warn"), ("budget_check", "Warn"),
			("urgent_escalation_hours", 4), ("default_rfq_days", 7)):
		if not s.get(f):
			s.set(f, v)
	if s.is_new() or s.get("block_purchase_roles_from_approving") is None:
		s.block_purchase_roles_from_approving = 1
	s.flags.ignore_permissions = True
	s.save()
	# cancelled documents print with a CANCELLED watermark (Frappe refuses to print them otherwise)
	frappe.db.set_single_value("Print Settings", {"allow_print_for_cancelled": 1, "allow_print_for_draft": 1})
	return s


# ---------------------------------------------------------------------------------------------- companies


def _root(doctype, company):
	return frappe.db.get_value(doctype, {"company": company, "is_group": 1,
		"parent_" + frappe.scrub(doctype): ["in", ["", None]]}, "name") or frappe.db.get_value(
		doctype, {"company": company, "is_group": 1}, "name")


def ensure_company(c) -> dict:
	out = {"company": c["company"], "created": False}
	name = c["company"]
	if not frappe.db.exists("Company", name):
		existing = frappe.db.get_value("Company", {"abbr": c["abbr"]}, "name")
		if existing:
			frappe.throw(f"Abbreviation {c['abbr']} is already used by {existing}")
		doc = frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": c["abbr"], "default_currency": "INR",
			"country": "India", "create_chart_of_accounts_based_on": "Standard Template", "chart_of_accounts": "Standard",
			"bd_company_code": c["code"], "bd_legal_name": name})
		doc.insert(ignore_permissions=True)
		out["created"] = True
	values = {"bd_company_code": c["code"]}
	if not frappe.db.get_value("Company", name, "bd_legal_name"):
		values["bd_legal_name"] = name
	pan = c["locations"][0]["gstin"][2:12]
	if not frappe.db.get_value("Company", name, "tax_id"):
		values["tax_id"] = pan
	frappe.db.set_value("Company", name, values)
	_fiscal_year_for(name)
	abbr = frappe.db.get_value("Company", name, "abbr")
	out["locations"] = [ensure_location(name, abbr, loc) for loc in c["locations"]]
	return out


def _fiscal_year_for(company):
	for fy in frappe.get_all("Fiscal Year", {"disabled": 0}, pluck="name"):
		doc = frappe.get_doc("Fiscal Year", fy)
		if doc.companies and not any(r.company == company for r in doc.companies):
			doc.append("companies", {"company": company})
			doc.save(ignore_permissions=True)


def ensure_location(company, abbr, loc) -> str:
	addr_title = f"{company} - {loc['name']}"
	addr = frappe.db.get_value("Address", {"address_title": addr_title, "bd_gstin": loc["gstin"]}, "name")
	if not addr:
		a = frappe.get_doc({"doctype": "Address", "address_title": addr_title, "address_type": "Billing",
			"address_line1": loc["line1"], "address_line2": loc.get("line2") or None, "city": loc["city"],
			"county": loc.get("county"), "state": "Goa", "pincode": loc["pincode"], "country": "India",
			"is_your_company_address": 1, "bd_gstin": loc["gstin"],
			"links": [{"link_doctype": "Company", "link_name": company}]})
		a.insert(ignore_permissions=True)
		addr = a.name
	wh_name = f"{loc['name']} Store"
	wh = f"{wh_name} - {abbr}"
	if not frappe.db.exists("Warehouse", wh):
		frappe.get_doc({"doctype": "Warehouse", "warehouse_name": wh_name, "company": company,
			"parent_warehouse": _root("Warehouse", company)}).insert(ignore_permissions=True)
	cc = f"{loc['name']} - {abbr}"
	if not frappe.db.exists("Cost Center", cc):
		frappe.get_doc({"doctype": "Cost Center", "cost_center_name": loc["name"], "company": company,
			"parent_cost_center": _root("Cost Center", company), "is_group": 0}).insert(ignore_permissions=True)
	if not frappe.db.exists("BD Location", loc["code"]):
		frappe.get_doc({"doctype": "BD Location", "location_code": loc["code"], "location_name": loc["name"],
			"company": company, "is_head_office": loc.get("head_office", 0), "gstin": loc["gstin"],
			"billing_address": addr, "delivery_address": addr, "default_warehouse": wh, "cost_center": cc,
			"is_active": 1}).insert(ignore_permissions=True)
	return loc["code"]


def apply_companies() -> list[dict]:
	out = [ensure_company(c) for c in COMPANIES]
	for c in COMPANIES:
		if not frappe.db.get_value("Account", {"company": c["company"], "account_name": "Output Tax CGST"}):
			from bigdaddy_hospitality.migration.gst import setup_gst

			setup_gst(c["company"])
		from bigdaddy_hospitality.setup.purchase_setup import fix_gst_tax_setup

		fix_gst_tax_setup(c["company"])
	return out


# ---------------------------------------------------------------------------------------------- users


def _designation(name):
	if not frappe.db.exists("Designation", name):
		frappe.get_doc({"doctype": "Designation", "designation_name": name}).insert(ignore_permissions=True)
	return name


def _purchase_department():
	abbr = frappe.db.get_value("Company", COMPANIES[0]["company"], "abbr")
	name = f"Purchase - {abbr}"
	if not frappe.db.exists("Department", name):
		frappe.get_doc({"doctype": "Department", "department_name": "Purchase", "company": COMPANIES[0]["company"],
			"parent_department": "All Departments"}).insert(ignore_permissions=True)
	return name


def apply_users(links_file: str | None = None, emails: str | list | None = None) -> list[dict]:
	"""Create / update the purchase team (or only `emails`: re-saving a user re-applies its role profile).
	No e-mail is sent. Activation links go to a 0600 file, not to output."""
	from frappe.permissions import add_user_permission

	dept = _purchase_department()
	codes = {c["code"]: c["company"] for c in COMPANIES}
	report, links = [], []
	only = set(frappe.parse_json(emails) if isinstance(emails, str) and emails.startswith("[") else
		[emails] if isinstance(emails, str) else emails or [])
	for email, full_name, designation, profile, company_codes in PURCHASE_USERS:
		if only and email not in only:
			continue
		first, _sp, last = full_name.partition(" ")
		created = False
		if frappe.db.exists("User", email):
			user = frappe.get_doc("User", email)
		else:
			user = frappe.new_doc("User")
			user.update({"email": email, "first_name": first, "last_name": last or None, "send_welcome_email": 0,
				"user_type": "System User", "enabled": 1})
			created = True
		user.role_profile_name = profile
		user.bd_department = dept
		user.bd_designation = _designation(designation)
		user.bd_reporting_manager = None if email == PURCHASE_HEAD else PURCHASE_HEAD if frappe.db.exists(
			"User", PURCHASE_HEAD) else None
		user.flags.ignore_permissions = True
		user.flags.no_welcome_mail = True
		user.save() if not created else user.insert()
		if email != PURCHASE_HEAD and not user.bd_reporting_manager and frappe.db.exists("User", PURCHASE_HEAD):
			frappe.db.set_value("User", email, "bd_reporting_manager", PURCHASE_HEAD)
		companies = [codes[c] for c in company_codes] if company_codes else [c["company"] for c in COMPANIES]
		for comp in companies:
			if not frappe.db.exists("User Permission", {"user": email, "allow": "Company", "for_value": comp}):
				add_user_permission("Company", comp, email, is_default=1 if comp == companies[0] else 0,
					ignore_permissions=True)
		frappe.defaults.set_user_default("company", companies[0], user=email)
		if created:  # existing logins keep their password; no link, no e-mail
			links.append((email, user._reset_password(send_email=False)))
		report.append({"email": email, "created": created, "profile": profile, "companies": companies})
	if frappe.db.exists("User", PURCHASE_HEAD):  # the head may be created after the executives in the same run
		for email, *_rest in PURCHASE_USERS:
			if email != PURCHASE_HEAD and (not only or email in only) and frappe.db.exists("User", email):
				frappe.db.set_value("User", email, "bd_reporting_manager", PURCHASE_HEAD)
	_write_links(links, links_file)
	frappe.db.commit()
	return report


def issue_activation_links(emails: str | list | None = None, links_file: str | None = None) -> int:
	"""Fresh activation (set-password) links, e.g. after the client approves the accounts. Nothing is e-mailed;
	links expire per System Settings > Reset Password Link Expiry Duration."""
	emails = frappe.parse_json(emails) if isinstance(emails, str) and emails.startswith("[") else (
		[emails] if isinstance(emails, str) else emails) or [u[0] for u in PURCHASE_USERS]
	links = [(e, frappe.get_doc("User", e)._reset_password(send_email=False)) for e in emails if frappe.db.exists("User", e)]
	_write_links(links, links_file)
	frappe.db.commit()
	return len(links)


def _write_links(links, links_file=None):
	if links:
		path = links_file or os.path.join(frappe.utils.get_bench_path(), "config",
			f"{frappe.local.site}.purchase_activation_links.csv")
		new = not os.path.exists(path)
		with open(path, "a") as fh:
			if new:
				fh.write("email,activation_link,generated_on\n")
			for email, link in links:
				fh.write(f"{email},{link},{frappe.utils.now()}\n")
		os.chmod(path, 0o600)


# ---------------------------------------------------------------------------------------------- entry point


DOCTYPES = ("bd_approval_level", "bd_approval_threshold", "bd_approval_log", "bd_purchase_team_member",
	"bd_purchase_team_category", "bd_quotation_comparison_item", "bd_tender_item", "bd_tender_supplier", "bd_tender_bid",
	"bd_location", "bd_procurement_settings", "bd_purchase_team", "bd_procurement_task", "bd_quotation_comparison",
	"bd_tender")
REPORTS = ("bd_procurement_aging", "bd_procurement_team_performance")


def sync_doctypes():
	"""Create / update the app's procurement DocTypes and reports on this site without a full migrate."""
	from bigdaddy_hospitality.procurement.roles import ensure_roles

	ensure_roles()
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields as ccf

	ccf({"Supplier": [f for f in FIELDS["Supplier"] if f["fieldname"] == "bd_supplier_status"]}, update=True)
	for name in DOCTYPES:
		frappe.reload_doc("big_daddy_hospitality", "doctype", name, force=True)
	for name in REPORTS:
		frappe.reload_doc("big_daddy_hospitality", "report", name, force=True)
	frappe.clear_cache()


def apply(companies: int = 0, users: int = 0, enable: int = 0) -> dict:
	out = {}
	sync_doctypes()
	apply_fields()
	apply_form_layout()
	apply_roles()
	apply_settings_defaults()
	out["workflows"] = setup_workflows()
	from bigdaddy_hospitality.procurement.dashboard import setup_dashboard
	from bigdaddy_hospitality.procurement.print_formats import setup_print_formats

	out["dashboard"] = setup_dashboard()
	out["print_formats"] = setup_print_formats()
	from bigdaddy_hospitality.procurement.communication import setup_communication

	out["communication"] = setup_communication()
	if int(companies):
		out["companies"] = apply_companies()
	if int(users):
		out["users"] = apply_users()
	if int(enable):
		_enable(1)
		out["enabled"] = 1
	frappe.db.commit()
	return out


def classify_existing_suppliers() -> int:
	"""Suppliers that existed before the controls are the client's approved supplier master: Registered.
	Only rows never classified are touched; new suppliers start as Prospective."""
	since = frappe.db.get_value("Custom Field", {"dt": "Supplier", "fieldname": "bd_supplier_status"}, "creation")
	if not since:
		return 0
	# the new column gave every existing row its default (Prospective); suppliers created before the field
	# existed and never classified by hand are the existing approved master
	rows = frappe.get_all("Supplier", {"creation": ["<", since], "bd_supplier_status": ["in", ["", None, "Prospective"]],
		"bd_registered_by": ["in", ["", None]]}, pluck="name")
	for name in rows:
		frappe.db.set_value("Supplier", name, {"bd_supplier_status": "Registered", "bd_registered_by": "Administrator",
			"bd_registered_on": frappe.utils.now_datetime()}, update_modified=False)
		frappe.get_doc("Supplier", name).add_comment("Info", "Registered at procurement go-live (existing supplier master)")
	return len(rows)


def _enable(on=1):
	if int(on):
		classify_existing_suppliers()
	frappe.db.set_single_value(SETTINGS, "enabled", 1 if int(on) else 0)
	frappe.db.set_single_value("Buying Settings", "bd_auto_create_po", 0 if int(on) else 1)
	reset_cache()
	frappe.clear_cache()


def after_migrate():
	"""Sites with the controls ON: re-apply structure (fields, layout, workflows) from code. Sites with them OFF
	are left exactly as they are (data and the switch are never touched by migrate)."""
	from bigdaddy_hospitality.procurement import enabled

	if not enabled():
		return
	apply_fields()
	apply_form_layout()
	apply_roles()
	apply_settings_defaults()
	setup_workflows()
	from bigdaddy_hospitality.procurement.print_formats import setup_print_formats

	setup_print_formats()


NUMBERED = ("Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order", "Purchase Receipt",
	"Stock Entry")


def apply_numbering(on: int = 1) -> dict:
	"""Company-wise numbering ONLY (no approval workflow, no other form changes): settings DocType, company codes,
	Series hidden and not required, renaming off. Safe on a live site; existing documents keep their numbers."""
	for name in ("bd_approval_level", "bd_approval_threshold", "bd_procurement_settings"):
		frappe.reload_doc("big_daddy_hospitality", "doctype", name, force=True)
	create_custom_fields({"Company": FIELDS["Company"]}, update=True)
	codes = {}
	for c in COMPANIES:
		if frappe.db.exists("Company", c["company"]):
			if not frappe.db.get_value("Company", c["company"], "bd_company_code"):
				frappe.db.set_value("Company", c["company"], "bd_company_code", c["code"])
			codes[c["company"]] = frappe.db.get_value("Company", c["company"], "bd_company_code")
	for dt in NUMBERED:
		if frappe.get_meta(dt).has_field("naming_series"):
			ps(dt, "naming_series", "hidden", 1 if int(on) else 0)
			ps(dt, "naming_series", "reqd", 0 if int(on) else 1)
		make_property_setter(dt, None, "allow_rename", 0, "Check", for_doctype=True, validate_fields_for_doctype=False)
	frappe.db.set_single_value(SETTINGS, "company_numbering", 1 if int(on) else 0)
	reset_cache()
	frappe.clear_cache()
	frappe.db.commit()
	from bigdaddy_hospitality.procurement.naming import preview

	out = {"company_codes": codes, "next_numbers": {}}
	for company in codes:
		for dt, extra in (("Material Request", {"material_request_type": "Purchase"}),
				("Material Request", {"material_request_type": "Material Issue"}), ("Request for Quotation", {}),
				("Purchase Order", {}), ("Purchase Receipt", {}), ("Stock Entry", {"purpose": "Material Issue"})):
			d = frappe.new_doc(dt)
			d.update({"company": company, "transaction_date": frappe.utils.nowdate(),
				"posting_date": frappe.utils.nowdate(), **extra})
			out["next_numbers"][f"{dt} {extra.get('material_request_type', '')}".strip()] = preview(d)
	return out


def apply_companies_only() -> list[dict]:
	"""The 4 companies + 7 GST locations ONLY (no workflow, roles or form changes). GST accounts / templates are
	set up for newly created companies; existing companies' tax setup is left as it is."""
	sync_doctypes()
	create_custom_fields({k: FIELDS[k] for k in ("Company", "Address")}, update=True)
	before = set(frappe.get_all("Company", pluck="name"))
	out = [ensure_company(c) for c in COMPANIES]
	from bigdaddy_hospitality.migration.gst import setup_gst
	from bigdaddy_hospitality.setup.purchase_setup import fix_gst_tax_setup

	for c in COMPANIES:
		if c["company"] not in before:
			setup_gst(c["company"])
			fix_gst_tax_setup(c["company"])
	frappe.clear_cache()
	frappe.db.commit()
	return out
