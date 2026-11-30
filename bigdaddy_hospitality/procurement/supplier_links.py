"""Supplier form, Connections: the supplier's vendor contracts and Control Tower orders next to ERPNext's own (1 Dec 2026)."""

import frappe


def supplier_dashboard(data):
	data = frappe._dict(data or {})
	data.setdefault("transactions", [])
	data.setdefault("non_standard_fieldnames", {})
	data["transactions"].append({"label": "Contracts & Tracking", "items": ["BD Vendor Contract", "BD Control Tower PO"]})
	return data


@frappe.whitelist()
def contract_status(supplier: str) -> dict:
	"""For the Purchase Order form: the supplier's live vendor contract, if any."""
	if not supplier or not frappe.has_permission("BD Vendor Contract", "read"):
		return {}
	rows = frappe.get_all("BD Vendor Contract", filters={"supplier": supplier}, fields=["name", "contract_no", "status", "valid_till",
		"items_covered", "days_left"], order_by="valid_till desc")
	live = [r for r in rows if r.status in ("Active", "Expiring Soon")]
	return {"live": live[0] if live else None, "count": len(rows), "expired": [r for r in rows if r.status == "Expired"][:1]}
