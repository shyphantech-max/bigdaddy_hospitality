"""Vendor contract / agreement (client, 1 Dec 2026): who supplies what, for which period, and whether it is in use.
Status from the dates (refreshed daily): Upcoming before Valid From, Expiring Soon in the last 30 days, Expired after
Valid Till, else Active; "Not in use" when the contract is marked not in use."""

import frappe
from frappe.model.document import Document
from frappe.utils import date_diff, getdate, nowdate

SOON = 30


class BDVendorContract(Document):
	def validate(self):
		if self.valid_from and self.valid_till and getdate(self.valid_till) < getdate(self.valid_from):
			frappe.throw("Valid Till cannot be before Valid From")
		set_status(self)


def set_status(doc, today=None):
	today = getdate(today or nowdate())
	doc.days_left = date_diff(doc.valid_till, today) if doc.valid_till else None
	if doc.in_use == "No":
		doc.status = "Not in use"
	elif doc.valid_from and getdate(doc.valid_from) > today:
		doc.status = "Upcoming"
	elif doc.valid_till and getdate(doc.valid_till) < today:
		doc.status = "Expired"
	elif doc.valid_till and doc.days_left is not None and doc.days_left <= SOON:
		doc.status = "Expiring Soon"
	else:
		doc.status = "Active"


def refresh_daily():
	for name in frappe.get_all("BD Vendor Contract", pluck="name"):
		doc = frappe.get_doc("BD Vendor Contract", name)
		before = (doc.status, doc.days_left)
		set_status(doc)
		if (doc.status, doc.days_left) != before:
			doc.db_update()
	frappe.db.commit()
