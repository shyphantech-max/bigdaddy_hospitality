"""Custom fields added to standard ERPNext DocTypes (version-controlled, applied on install/migrate).

Only fields ERPNext v16 does not already provide are added. Native fields reused instead:
Material Request Item rate/amount/actual_qty/ordered_qty/from_warehouse, Stock Entry Detail actual_qty,
Purchase Receipt supplier_delivery_note, POS Profile warehouse/cost_center/applicable_for_users.
"""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

INDENT = "eval:doc.bd_requisition_type=='Material Indent'"

CUSTOM_FIELDS = {
	"Material Request": [
		dict(fieldname="bd_requisition_type", label="Requisition Type", fieldtype="Select",
			options="Purchase Requisition\nMaterial Indent\nOther", insert_after="material_request_type",
			read_only=1, in_list_view=1, in_standard_filter=1, bold=1,
			description="Set automatically: Purchase = Purchase Requisition; Material Transfer / Issue = Material Indent"),
		dict(fieldname="bd_department", label="Requesting Department", fieldtype="Link", options="Department",
			insert_after="bd_requisition_type", in_standard_filter=1),
		dict(fieldname="bd_requested_by", label="Requested By", fieldtype="Link", options="User",
			insert_after="bd_department", default="__user", in_standard_filter=1),
		dict(fieldname="bd_indent_status", label="Indent Status", fieldtype="Select",
			options="\nPending\nPartially Issued\nFully Issued\nStopped\nCancelled", insert_after="bd_requested_by",
			read_only=1, allow_on_submit=1, no_copy=1, in_standard_filter=1, depends_on=INDENT),
	],
	"Material Request Item": [
		dict(fieldname="bd_is_stock_item", label="Stockable", fieldtype="Check", insert_after="item_name",
			fetch_from="item_code.is_stock_item", read_only=1, in_list_view=1, columns=1),
		dict(fieldname="bd_source_available_qty", label="Available in Source Store", fieldtype="Float",
			insert_after="qty", read_only=1, no_copy=1, in_list_view=1, columns=1,
			description="Stock in the issuing warehouse when the line was last updated"),
		dict(fieldname="bd_supplier", label="Preferred Supplier", fieldtype="Link", options="Supplier",
			insert_after="rate", depends_on="eval:parent.material_request_type=='Purchase'",
			description="Defaults to the item's default supplier; used when Purchase Orders are generated"),
		dict(fieldname="bd_pending_qty", label="Pending Qty", fieldtype="Float", insert_after="ordered_qty",
			read_only=1, no_copy=1, allow_on_submit=1),
	],
	"Stock Entry": [
		dict(fieldname="bd_indent", label="Against Indent", fieldtype="Link", options="Material Request",
			insert_after="stock_entry_type", no_copy=1, in_standard_filter=1,
			description="Pick a pending Material Indent to fetch its outstanding items"),
		dict(fieldname="bd_department", label="Department", fieldtype="Link", options="Department",
			insert_after="bd_indent", fetch_from="bd_indent.bd_department", fetch_if_empty=1, in_standard_filter=1),
		dict(fieldname="bd_requested_by", label="Requested By", fieldtype="Link", options="User",
			insert_after="bd_department", fetch_from="bd_indent.bd_requested_by", read_only=1),
		dict(fieldname="bd_issued_by", label="Issued By", fieldtype="Link", options="User",
			insert_after="bd_requested_by", default="__user"),
		dict(fieldname="bd_received_by", label="Received By", fieldtype="Data", insert_after="bd_issued_by"),
		dict(fieldname="bd_authorised_excess", label="Authorise issue above pending qty", fieldtype="Check",
			insert_after="bd_received_by", depends_on="eval:doc.bd_indent",
			description="Stock Manager only. Also requires Stock Settings > Over Transfer/Issue allowance"),
	],
	"Stock Entry Detail": [
		dict(fieldname="bd_requested_qty", label="Indent Qty", fieldtype="Float", insert_after="qty",
			read_only=1, no_copy=1, in_list_view=1, columns=1),
		dict(fieldname="bd_pending_qty", label="Pending Before Issue", fieldtype="Float",
			insert_after="bd_requested_qty", read_only=1, no_copy=1),
	],
	"Buying Settings": [
		dict(fieldname="bd_auto_create_po", label="Auto-create draft Purchase Orders when a Purchase Requisition is approved",
			fieldtype="Check", default="1", insert_after="po_required"),
	],
	"Purchase Receipt": [
		dict(fieldname="bd_received_by", label="Received By", fieldtype="Link", options="User",
			insert_after="supplier_delivery_note", default="__user"),
		dict(fieldname="bd_gate_entry_no", label="Gate Entry / Inward No", fieldtype="Data",
			insert_after="bd_received_by"),
	],
	"POS Profile": [
		dict(fieldname="bd_outlet", label="Outlet", fieldtype="Link", options="Outlet", insert_after="company",
			description="Billing location: sales and stock from this profile are reported under this outlet"),
	],
	"Sales Invoice": [
		dict(fieldname="bd_outlet", label="Outlet", fieldtype="Link", options="Outlet", insert_after="pos_profile",
			fetch_from="pos_profile.bd_outlet", fetch_if_empty=1, in_standard_filter=1),
	],
	"Customer": [
		dict(fieldname="bd_club_membership_no", label="Daddy's Club Membership No", fieldtype="Data",
			insert_after="customer_name", in_standard_filter=1),
	],
	"Item Tax Template": [
		dict(fieldname="bd_accountant_approved", label="Tax treatment approved by accountant", fieldtype="Check",
			insert_after="title",
			description="Invoices applying this template cannot be submitted until an accountant approves it"),
		dict(fieldname="bd_approved_by", label="Approved By", fieldtype="Link", options="User",
			insert_after="bd_accountant_approved", read_only=1),
	],
}


def make_custom_fields():
	create_custom_fields(CUSTOM_FIELDS, update=True)
