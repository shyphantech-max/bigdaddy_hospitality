"""Remove procurement test / demo data, keeping the migrated Purchase Control Tower data (client, 1 Dec 2026).

	bench --site <site> execute bigdaddy_hospitality.migration.purge_procurement_test.run --kwargs "{'dry_run': 0}"

Removed (cancelled first where submitted, with their GL / stock / payment ledger rows):
  supplier payments of those bills / orders, purchase bills, goods receipts, purchase orders, quotation comparisons,
  supplier quotations, RFQs, tenders, rate contracts, purchase requisitions - every one NOT made from the workbook;
  test suppliers (not in the workbook, except the system's "Cash / Unregistered Supplier"); DEMO / Sample items
  nothing else uses; their tasks, Control Tower rows and notifications.
Kept: the migrated requisitions / orders and their Control Tower rows; material indents and stock entries (Stores);
  sales, guest passes, accounts and every other module's data; users, companies, settings.
"""

import frappe

BATCH = "Purchase Control Tower.xlsx"
KEEP_SUPPLIERS = {"Cash / Unregistered Supplier"}


def _targets():
	po_keep = set(frappe.get_all("BD Control Tower PO", filters={"import_batch": BATCH, "purchase_order": ["is", "set"]},
		pluck="purchase_order"))
	mr_keep = set(frappe.get_all("BD Control Tower PR", filters={"import_batch": BATCH, "material_request": ["is", "set"]},
		pluck="material_request"))
	sup_keep = set(frappe.get_all("BD Control Tower PO", filters={"import_batch": BATCH}, pluck="supplier"))
	pos = [p for p in frappe.get_all("Purchase Order", pluck="name") if p not in po_keep]
	pis = frappe.get_all("Purchase Invoice", pluck="name")
	prs = frappe.get_all("Purchase Receipt", pluck="name")
	test_sups = [s.name for s in frappe.get_all("Supplier", fields=["name", "supplier_name"])
		if s.name not in sup_keep and s.supplier_name not in KEEP_SUPPLIERS]
	pes = sorted(set(frappe.db.sql_list("""select distinct pe.name from `tabPayment Entry` pe
		left join `tabPayment Entry Reference` r on r.parent = pe.name
		where pe.party_type = 'Supplier' and (pe.party in %(s)s or r.reference_name in %(d)s)""",
		{"s": test_sups or [""], "d": (pos + pis) or [""]})))
	t = OrderedTargets()
	t.add("Payment Entry", pes)
	t.add("Purchase Invoice", pis)
	t.add("Purchase Receipt", prs)
	t.add("Purchase Order", pos)
	for dt in ("BD Quotation Comparison", "Supplier Quotation", "Request for Quotation", "BD Tender", "BD Rate Contract"):
		if frappe.db.exists("DocType", dt):
			t.add(dt, frappe.get_all(dt, pluck="name"))
	if frappe.db.exists("DocType", "BD Procurement Task"):
		t.add("BD Procurement Task", frappe.get_all("BD Procurement Task", pluck="name"))
	t.add("Material Request", [m for m in frappe.get_all("Material Request", filters={"material_request_type": ["in", ["Purchase",
		"Manufacture"]]}, pluck="name") if m not in mr_keep])
	return t, test_sups


class OrderedTargets(list):
	def add(self, dt, names):
		self.extend((dt, n) for n in names)


def _remove(dt, name, failed):
	try:
		doc = frappe.get_doc(dt, name)
		if doc.docstatus == 1:
			doc.flags.ignore_links = True
			doc.flags.ignore_permissions = True
			doc.cancel()
		frappe.delete_doc(dt, name, force=True, ignore_permissions=True)
		frappe.db.commit()
		return True
	except Exception as e:
		frappe.db.rollback()
		failed.append(f"{dt} {name}: {str(e)[:160]}")
		return False


def run(dry_run: int = 1) -> dict:
	frappe.set_user("Administrator")
	targets, test_sups = _targets()
	items = frappe.get_all("Item", filters={"item_code": ["like", "DEMO%"]}, pluck="name") + \
		frappe.get_all("Item", filters={"item_code": ["like", "SAMPLE%"]}, pluck="name")
	summary = {}
	for dt, _n in targets:
		summary[dt] = summary.get(dt, 0) + 1
	out = {"dry_run": int(dry_run), "documents": summary, "suppliers": test_sups, "items": items}
	if int(dry_run):
		return out
	from bigdaddy_hospitality.migration.control_tower_erp import _no_workflow, _quiet

	old = frappe.db.get_single_value("Accounts Settings", "delete_linked_ledger_entries")
	frappe.db.set_single_value("Accounts Settings", "delete_linked_ledger_entries", 1)
	frappe.db.commit()
	restore_wf, restore_quiet = _no_workflow(), _quiet()
	failed, removed = [], 0
	try:
		names = [n for _dt, n in targets]
		for dt, name in targets:
			if frappe.db.exists(dt, name) and _remove(dt, name, failed):
				removed += 1
		for dt, field in (("Notification Log", "document_name"), ("Workflow Action", "reference_name"), ("ToDo", "reference_name"),
				("Comment", "reference_name")):
			frappe.db.delete(dt, {field: ["in", names or [""]]})
		frappe.db.delete("BD Control Tower PO", {"import_batch": "ERP", "purchase_order": ["in", names or [""]]})
		frappe.db.delete("BD Control Tower PR", {"import_batch": "ERP", "material_request": ["in", names or [""]]})
		frappe.db.commit()
		gone_sup, gone_item = [], []
		for s in test_sups:
			frappe.db.delete("Item Price", {"supplier": s})
			if _remove("Supplier", s, failed):
				gone_sup.append(s)
		for i in items:
			frappe.db.delete("Item Price", {"item_code": i})
			if _remove("Item", i, failed):
				gone_item.append(i)
		frappe.db.commit()
	finally:
		frappe.db.set_single_value("Accounts Settings", "delete_linked_ledger_entries", old or 0)
		frappe.db.commit()
		restore_wf()
		restore_quiet()
	# the demo seeder's ledger: forget what is gone, so its own remove_demo still works for the rest
	try:
		from bigdaddy_hospitality.setup import demo_data as D

		led = D._load()
		led["docs"] = [[dt, n] for dt, n in led.get("docs") or [] if frappe.db.exists(dt, n)]
		D._save(led)
	except Exception:
		pass
	out.update(removed=removed, suppliers_removed=len(gone_sup), items_removed=len(gone_item), failed=failed)
	return out
