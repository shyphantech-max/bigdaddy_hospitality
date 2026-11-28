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
			fetch_from="item_code.is_stock_item", read_only=1, in_list_view=1, columns=1, print_hide=1),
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
		dict(fieldname="bd_issue_type", label="Issue Type", fieldtype="Select",
			options="\nDaily\nWeekly\nMonthly\nEvent\nEmergency", insert_after="bd_issued_by",
			in_standard_filter=1, description="Used by the Issue Register (blank prints as -N/A-)"),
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
		# superseded by Reference # (values were copied there); kept hidden so old data is not lost
		dict(fieldname="bd_gate_entry_no", label="Gate Entry / Inward No", fieldtype="Data",
			insert_after="bd_received_by", hidden=1, print_hide=1),
	],
	"POS Profile": [
		dict(fieldname="bd_outlet", label="Outlet", fieldtype="Link", options="Outlet", insert_after="company",
			description="Billing location: sales and stock from this profile are reported under this outlet"),
	],
	"Sales Invoice": [
		dict(fieldname="bd_outlet", label="Outlet", fieldtype="Link", options="Outlet", insert_after="pos_profile",
			fetch_from="pos_profile.bd_outlet", fetch_if_empty=1, in_standard_filter=1),
		dict(fieldname="bd_table_no", label="Table / Tab No", fieldtype="Data", insert_after="bd_outlet",
			in_standard_filter=1, description="Table or tab the order belongs to (set from the POS when holding an order or printing a KOT)"),
	],
	"Customer": [
		dict(fieldname="bd_club_membership_no", label="Daddy's Club Membership No", fieldtype="Data",
			insert_after="customer_name", in_standard_filter=1),
		# GSTIN: typing it fills state, PAN, category, supply type and Tax ID (overrides/gstin.py)
		dict(fieldname="bd_gstin", label="GSTIN / UIN", fieldtype="Data", insert_after="customer_type",
			allow_in_quick_entry=1, in_standard_filter=1, in_global_search=1, unique=0, length=15,
			description="15-character GST number. State, PAN, GST category and Tax ID fill in automatically"),
		dict(fieldname="bd_gst_category", label="GST Treatment", fieldtype="Select", insert_after="bd_gstin",
			options="Unregistered\nRegistered Regular\nRegistered Composition\nSEZ\nOverseas\nDeemed Export\nUIN Holders\nTax Deductor\nTax Collector",
			default="Unregistered", in_standard_filter=1),
		dict(fieldname="bd_pan", label="PAN", fieldtype="Data", insert_after="bd_gst_category", length=10,
			read_only_depends_on="eval:doc.bd_gstin", in_standard_filter=1,
			description="Filled from the GSTIN; type it for parties without a GSTIN"),
		dict(fieldname="bd_gst_section", label="GST Details", fieldtype="Section Break", insert_after="image",
			depends_on="eval:doc.bd_gstin"),
		dict(fieldname="bd_gst_state", label="GST State", fieldtype="Data", insert_after="bd_gst_section",
			read_only=1, in_standard_filter=1),
		dict(fieldname="bd_gst_state_code", label="State Code", fieldtype="Data", insert_after="bd_gst_state",
			read_only=1, length=2),
		dict(fieldname="bd_gst_col", fieldtype="Column Break", insert_after="bd_gst_state_code"),
		dict(fieldname="bd_gst_supply_type", label="Supply Type", fieldtype="Data", insert_after="bd_gst_col",
			read_only=1, description="Against our home state (Goa): intra-state = CGST + SGST, inter-state = IGST"),
	],
	"Item Tax Template": [
		dict(fieldname="bd_accountant_approved", label="Tax treatment approved by accountant", fieldtype="Check",
			insert_after="title",
			description="Invoices applying this template cannot be submitted until an accountant approves it"),
		dict(fieldname="bd_approved_by", label="Approved By", fieldtype="Link", options="User",
			insert_after="bd_accountant_approved", read_only=1),
	],
}


# Tax per line on every buying/selling item table (filled by overrides/line_tax.py)
LINE_TAX_DOCTYPES = ("Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice",
	"Material Request", "Supplier Quotation", "Purchase Order", "Purchase Receipt", "Purchase Invoice")
for _dt in LINE_TAX_DOCTYPES:
	_cur = {} if _dt == "Material Request" else {"options": "currency"}
	CUSTOM_FIELDS.setdefault(f"{_dt} Item", []).extend([
		dict(fieldname="bd_tax_rate", label="Tax %", fieldtype="Percent", insert_after="amount", read_only=1,
			in_list_view=1, columns=1, precision="2",
			description="From the document's tax rows; when it has none, estimated from the item's tax template"),
		dict(fieldname="bd_tax_amount", label="Tax Amt", fieldtype="Currency", insert_after="bd_tax_rate",
			read_only=1, in_list_view=1, columns=2, **_cur),
		dict(fieldname="bd_total_with_tax", label="Total incl. Tax", fieldtype="Currency",
			insert_after="bd_tax_amount", read_only=1, **_cur),
	])


# ---- Customer & Supplier: GST, PAN and primary-contact designation/department -------------------
_GST_TREATMENTS = "Unregistered\nRegistered Regular\nRegistered Composition\nSEZ\nOverseas\nDeemed Export\nUIN Holders\nTax Deductor\nTax Collector"
CUSTOM_FIELDS["Supplier"] = CUSTOM_FIELDS.get("Supplier", []) + [
	dict(fieldname="bd_gstin", label="GSTIN / UIN", fieldtype="Data", insert_after="supplier_type",
		allow_in_quick_entry=1, in_standard_filter=1, in_global_search=1, length=15,
		description="15-character GST number. State, PAN, GST treatment and Tax ID fill in automatically"),
	dict(fieldname="bd_gst_category", label="GST Treatment", fieldtype="Select", insert_after="bd_gstin",
		options=_GST_TREATMENTS, default="Unregistered", in_standard_filter=1),
	dict(fieldname="bd_pan", label="PAN", fieldtype="Data", insert_after="bd_gst_category", length=10,
		read_only_depends_on="eval:doc.bd_gstin", in_standard_filter=1,
		description="Filled from the GSTIN; type it for parties without a GSTIN (needed for TDS)"),
	dict(fieldname="bd_gst_section", label="GST Details", fieldtype="Section Break", insert_after="image",
		depends_on="eval:doc.bd_gstin"),
	dict(fieldname="bd_gst_state", label="GST State", fieldtype="Data", insert_after="bd_gst_section",
		read_only=1, in_standard_filter=1),
	dict(fieldname="bd_gst_state_code", label="State Code", fieldtype="Data", insert_after="bd_gst_state",
		read_only=1, length=2),
	dict(fieldname="bd_gst_col", fieldtype="Column Break", insert_after="bd_gst_state_code"),
	dict(fieldname="bd_gst_supply_type", label="Supply Type", fieldtype="Data", insert_after="bd_gst_col",
		read_only=1, description="Against our home state (Goa): intra-state = CGST + SGST, inter-state = IGST"),
]
for _dt, _contact in (("Customer", "customer_primary_contact"), ("Supplier", "supplier_primary_contact")):
	CUSTOM_FIELDS[_dt] += [
		dict(fieldname="bd_contact_designation", label="Designation", fieldtype="Data", insert_after="email_id",
			allow_in_quick_entry=1, fetch_from=f"{_contact}.designation", fetch_if_empty=1,
			description="Saved on the primary contact"),
		dict(fieldname="bd_contact_department", label="Department", fieldtype="Data",
			insert_after="bd_contact_designation", allow_in_quick_entry=1,
			fetch_from=f"{_contact}.department", fetch_if_empty=1, description="Saved on the primary contact"),
	]

# ---- Purchase Order / Receipt / Invoice: reference, department, TDS/TCS -------------------------
# Same fieldnames on all three, so ERPNext's own PO -> Receipt -> Bill mapping carries the values.
_TDS_TCS_HELP = ("TDS: estimated here, deducted on the Purchase Bill by ERPNext. "
	"TCS: added to the order total as a tax row (supplier collects it)")
for _dt, _after_ref, _after_tax in (("Purchase Order", "transaction_date", "taxes_and_charges"),
		("Purchase Receipt", "posting_date", "taxes_and_charges"), ("Purchase Invoice", "bill_no", "taxes_and_charges")):
	_ro = _dt != "Purchase Order"
	CUSTOM_FIELDS[_dt] = CUSTOM_FIELDS.get(_dt, []) + [
		dict(fieldname="bd_reference", label="Reference #", fieldtype="Data", insert_after=_after_ref,
			in_standard_filter=1, in_global_search=1, description="Quotation / supplier / internal reference"),
		dict(fieldname="bd_department", label="Department", fieldtype="Link", options="Department",
			insert_after="bd_reference", in_standard_filter=1),
		dict(fieldname="bd_withholding_section", label="Tax Summary (VAT / GST / TDS / TCS)", fieldtype="Section Break",
			insert_after=_after_tax, collapsible=0,
			depends_on="eval:doc.docstatus==0 || doc.bd_tds_tcs || doc.total_taxes_and_charges"),
		dict(fieldname="bd_tds_tcs", label="TDS / TCS", fieldtype="Select", options="\nTDS\nTCS",
			insert_after="bd_withholding_section", description=_TDS_TCS_HELP),
		dict(fieldname="bd_tds_category", label="TDS Section", fieldtype="Link", options="Tax Withholding Category",
			insert_after="bd_tds_tcs", depends_on="eval:doc.bd_tds_tcs=='TDS'"),
		dict(fieldname="bd_tcs_rate", label="TCS Rate %", fieldtype="Percent", insert_after="bd_tds_category",
			depends_on="eval:doc.bd_tds_tcs=='TCS'"),
		dict(fieldname="bd_withholding_col", fieldtype="Column Break", insert_after="bd_tcs_rate"),
		dict(fieldname="bd_total_vat", label="VAT", fieldtype="Currency", options="currency",
			insert_after="bd_withholding_col", read_only=1, depends_on="eval:doc.docstatus==0 || doc.bd_total_vat"),
		dict(fieldname="bd_total_cgst", label="CGST", fieldtype="Currency", options="currency",
			insert_after="bd_total_vat", read_only=1, depends_on="eval:doc.docstatus==0 || doc.bd_total_cgst"),
		dict(fieldname="bd_total_sgst", label="SGST", fieldtype="Currency", options="currency",
			insert_after="bd_total_cgst", read_only=1, depends_on="eval:doc.docstatus==0 || doc.bd_total_sgst"),
		dict(fieldname="bd_total_igst", label="IGST", fieldtype="Currency", options="currency",
			insert_after="bd_total_sgst", read_only=1, depends_on="eval:doc.docstatus==0 || doc.bd_total_igst"),
		dict(fieldname="bd_tds_tcs_amount", label="TDS / TCS Amount", fieldtype="Currency", options="currency",
			insert_after="bd_total_igst", read_only=1, no_copy=0, depends_on="eval:doc.bd_tds_tcs",
			description="TDS is an estimate before thresholds; the Purchase Bill shows the final deduction"),
		dict(fieldname="bd_net_payable", label="Net Payable to Supplier", fieldtype="Currency", options="currency",
			insert_after="bd_tds_tcs_amount", read_only=1, depends_on="eval:doc.bd_tds_tcs"),
	]
	if _dt != "Purchase Receipt":  # receipt gets these in its own block below
		CUSTOM_FIELDS[_dt] += [
			dict(fieldname="bd_prepared_by", label="Prepared By", fieldtype="Link", options="User",
				insert_after="bd_department", default="__user", no_copy=1, in_standard_filter=1),
			dict(fieldname="bd_prepared_by_name", label="Prepared By Name", fieldtype="Data",
				insert_after="bd_prepared_by", read_only=1, fetch_from="bd_prepared_by.full_name", no_copy=1),
		]
	_tax_line = lambda fn, label, after: dict(fieldname=fn, label=label, fieldtype="Currency", options="currency",
		insert_after=after, read_only=1, no_copy=1)
	CUSTOM_FIELDS[f"{_dt} Item"] = CUSTOM_FIELDS.get(f"{_dt} Item", []) + [
		_tax_line("bd_vat_amount", "VAT", "bd_tds_category"),
		_tax_line("bd_cgst_amount", "CGST", "bd_vat_amount"),
		_tax_line("bd_sgst_amount", "SGST", "bd_cgst_amount"),
		_tax_line("bd_igst_amount", "IGST", "bd_sgst_amount"),
		_tax_line("bd_tds_amount", "TDS", "bd_igst_amount"),
		_tax_line("bd_tcs_amount", "TCS", "bd_tds_amount"),
	]
	CUSTOM_FIELDS[f"{_dt} Item"] = CUSTOM_FIELDS.get(f"{_dt} Item", []) + [
		dict(fieldname="bd_apply_tds", label="TDS / TCS", fieldtype="Check", default="1",
			insert_after="bd_total_with_tax", description="Include this line in TDS / TCS"),
		dict(fieldname="bd_tds_category", label="TDS Section", fieldtype="Link", options="Tax Withholding Category",
			insert_after="bd_apply_tds", description="Leave blank to use the order's TDS section"),
	]

CUSTOM_FIELDS["Purchase Invoice"] += [
	dict(fieldname="bd_invoice_no", label="Invoice No.", fieldtype="Data", insert_after="bd_reference",
		read_only=1, no_copy=1, in_global_search=1, description="Our purchase invoice number (automatic series)"),
]

CUSTOM_FIELDS["Buying Settings"] = CUSTOM_FIELDS.get("Buying Settings", []) + [
	dict(fieldname="bd_pr_supplier_optional", label="Supplier optional on Purchase Receipt", fieldtype="Check",
		default="1", insert_after="bd_auto_create_po",
		description="Receipts saved without a supplier are booked against the supplier below (e.g. cash purchases)"),
	dict(fieldname="bd_receipt_supplier", label="Supplier for receipts without a supplier", fieldtype="Link",
		options="Supplier", insert_after="bd_pr_supplier_optional", depends_on="eval:doc.bd_pr_supplier_optional"),
]


# ---- Purchase Receipt: receipt no., prepared by, receiving status ---------------------------------
CUSTOM_FIELDS["Purchase Receipt"] += [
	dict(fieldname="bd_receipt_no", label="Receipt No.", fieldtype="Data", insert_after="bd_reference",
		read_only=1, no_copy=1, in_global_search=1, description="This Purchase Receipt's number"),
	dict(fieldname="bd_receipt_status", label="Receipt Status", fieldtype="Select",
		options="\nIn Transit\nPartially Received\nReceived", insert_after="bd_receipt_no", read_only=1,
		no_copy=1, allow_on_submit=1, in_list_view=1, in_standard_filter=1, bold=1,
		description="Set by Mark as In Transit / Mark as Received"),
	dict(fieldname="bd_prepared_by", label="Prepared By", fieldtype="Link", options="User",
		insert_after="bd_department", default="__user", no_copy=1, in_standard_filter=1),
	dict(fieldname="bd_prepared_by_name", label="Prepared By Name", fieldtype="Data", insert_after="bd_prepared_by",
		read_only=1, fetch_from="bd_prepared_by.full_name", no_copy=1),
]


def make_custom_fields():
	create_custom_fields(CUSTOM_FIELDS, update=True)
