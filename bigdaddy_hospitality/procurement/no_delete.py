"""No one deletes procurement records (client, 1 Dec 2026): requisitions, RFQs, quotations, comparisons, orders,
receipts, bills, tenders, contracts, suppliers, tasks and the Control Tower are cancelled, never deleted.

The Delete right is taken off every role on these doctypes (site permissions: Custom DocPerm, copied from the
standard rights first so nothing else changes). Only the Administrator account, which bypasses permissions, can
still delete, e.g. for a supervised clean-up. Re-runnable (after_migrate).
"""

import frappe

DOCTYPES = ("Material Request", "Request for Quotation", "Supplier Quotation", "BD Quotation Comparison", "Purchase Order",
	"Purchase Receipt", "Purchase Invoice", "BD Tender", "BD Rate Contract", "BD Procurement Task", "BD Control Tower PO",
	"BD Control Tower PR", "BD Sub Department", "Supplier", "BD Vendor Contract")


def apply() -> dict:
	from frappe.permissions import setup_custom_perms

	out = {}
	for dt in DOCTYPES:
		if not frappe.db.exists("DocType", dt):
			continue
		setup_custom_perms(dt)  # the standard rights become site rights first (no-op when already customised)
		n = frappe.db.sql("update `tabCustom DocPerm` set `delete` = 0 where parent = %s and `delete` = 1", dt)
		out[dt] = frappe.db.sql("select count(*) from `tabCustom DocPerm` where parent = %s and `delete` = 1", dt)[0][0] == 0
		frappe.clear_cache(doctype=dt)
	frappe.db.commit()
	return out


def after_migrate():
	apply()
