import frappe
from frappe.utils import today


def expire_guest_passes():
	"""Daily: passes whose validity has ended can no longer be checked in or redeemed."""
	for name in frappe.get_all(
		"Guest Pass",
		filters={"docstatus": 1, "status": ["in", ["Issued", "Checked In"]], "valid_till": ["<", today()]},
		pluck="name",
	):
		frappe.db.set_value("Guest Pass", name, "status", "Expired", update_modified=False)
