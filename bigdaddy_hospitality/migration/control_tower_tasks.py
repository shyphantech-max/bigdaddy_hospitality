"""Tasks for the work still pending in the Purchase Control Tower workbook (client, 1 Dec 2026).

	bench --site <site> execute bigdaddy_hospitality.migration.control_tower_tasks.run --kwargs "{'dry_run': 0}"

- each requisition with lines not yet received and a buyer named in the sheet -> a task for that buyer;
  requisitions without a buyer are left for the Purchase Head's Unassigned list (home_tasks) to assign;
- each purchase order still awaiting delivery -> a delivery follow-up task for its buyer (the Purchase Head when the
  buyer has no user).
Tasks are set by the Purchase Head, created quietly (no notification per task), and never duplicated: an open task
for the same document and person is left as it is. Re-runnable.
"""

import frappe
from frappe.utils import flt, getdate, nowdate

TAG = "[Control Tower]"


def _open_task(dt, name, user):
	return frappe.db.exists("ToDo", {"reference_type": dt, "reference_name": name, "allocated_to": user, "status": "Open"})


def _make(dt, name, user, by, date, priority, text):
	t = frappe.new_doc("ToDo")
	t.update({"allocated_to": user, "assigned_by": by, "reference_type": dt, "reference_name": name, "date": date,
		"priority": priority, "description": text, "status": "Open"})
	t.flags.bd_system = True  # set by the Purchase Head's rule-free system path
	t.flags.ignore_permissions = True
	t.insert()
	return t.name


def run(dry_run: int = 1) -> dict:
	from bigdaddy_hospitality.migration.control_tower import _buyer, _users
	from bigdaddy_hospitality.procurement.ownership import purchase_heads

	frappe.set_user("Administrator")
	users = _users()
	heads = [u for u in purchase_heads() if u != "Administrator"]
	head = heads[0] if heads else "Administrator"
	today = getdate(nowdate())
	out = {"head": head, "requisition_tasks": 0, "delivery_tasks": 0, "skipped_existing": 0, "requisitions_unassigned": 0,
		"by_user": {}, "problems": []}

	# 1. requisitions with lines still pending
	lines = frappe.get_all("BD Control Tower PR", filters={"line_status": ["!=", "Received"], "material_request": ["is", "set"],
		"import_batch": ["not in", ["", "ERP"]]}, fields=["material_request", "buyer_manager", "priority", "due_date", "pr_date", "item_name"])
	mrs = {}
	for l in lines:
		mrs.setdefault(l.material_request, []).append(l)
	for mr, ls in sorted(mrs.items()):
		if not frappe.db.exists("Material Request", mr) or frappe.db.get_value("Material Request", mr, "docstatus") != 1:
			continue
		buyer = next((l.buyer_manager for l in ls if l.buyer_manager), None)
		user = _buyer(buyer, users) if buyer else None
		if not user:
			out["requisitions_unassigned"] += 1
			continue
		if _open_task("Material Request", mr, user):
			out["skipped_existing"] += 1
			continue
		urgent = sum(1 for l in ls if l.priority == "Urgent")
		dues = [getdate(l.due_date) for l in ls if l.due_date]
		date = min(dues) if dues else frappe.db.get_value("Material Request", mr, "schedule_date")
		items = ", ".join(sorted({l.item_name for l in ls if l.item_name})[:3])
		text = (f"{TAG} Requisition {mr}: {len(ls)} line(s) still to buy / receive"
			+ (f", {urgent} urgent" if urgent else "") + (f" - {items}" + ("…" if len({l.item_name for l in ls}) > 3 else "") if items else ""))
		if not int(dry_run):
			_make("Material Request", mr, user, head, date, "High" if urgent else "Medium", text)
		out["requisition_tasks"] += 1
		out["by_user"][user] = out["by_user"].get(user, 0) + 1

	# 2. purchase orders still awaiting delivery
	pos = frappe.get_all("BD Control Tower PO", filters={"delivery_status": ["in", ["Pending", "Partially Delivered"]],
		"purchase_order": ["is", "set"]}, fields=["po_no", "purchase_order", "vendor_name", "buyer_manager", "expected_delivery_date",
		"delivery_overdue_days", "delivery_status", "po_amount"])
	for p in pos:
		if not frappe.db.exists("Purchase Order", p.purchase_order):
			out["problems"].append(f"{p.po_no}: purchase order {p.purchase_order} not found")
			continue
		user = (_buyer(p.buyer_manager, users) if p.buyer_manager else None) or head
		if _open_task("Purchase Order", p.purchase_order, user):
			out["skipped_existing"] += 1
			continue
		late = (p.delivery_overdue_days or 0) > 0
		when = p.expected_delivery_date and getdate(p.expected_delivery_date).strftime("%d-%m-%Y")
		text = (f"{TAG} Follow up delivery: {p.po_no} - {p.vendor_name or ''}"
			+ (f" ({p.delivery_status.lower()})" if p.delivery_status == "Partially Delivered" else "")
			+ (f", {p.delivery_overdue_days} days late (due {when})" if late else f", due {when}" if when else ", no delivery date in the sheet")
			+ ("" if p.buyer_manager and user != head else f" - buyer in the sheet: {p.buyer_manager or 'not named'}"))
		if not int(dry_run):
			_make("Purchase Order", p.purchase_order, user, head, p.expected_delivery_date or today, "High" if late else "Medium", text)
		out["delivery_tasks"] += 1
		out["by_user"][user] = out["by_user"].get(user, 0) + 1

	if int(dry_run):
		frappe.db.rollback()
	else:
		frappe.db.commit()
	out["dry_run"] = int(dry_run)
	return out
