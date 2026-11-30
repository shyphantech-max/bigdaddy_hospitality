"""Purchase Control Tower: one purchase order (migrated from the Purchase Control Tower workbook, 30 Nov 2026).

The workbook's formulas are worked out on every save (and every night for the "today" based ones):
	Outstanding        = Invoice Value - Advance Paid (not below 0), when there is an invoice (else as typed in)
	Payment overdue    = today - Payment Due Date, while something is outstanding
	Pending since      = the day after the due date; Ageing 0-30 / 31-60 / 61-90 / 90+ days from then
	PR to PO TAT       = PO Date - PR Date
	PO to Landing TAT  = Actual Delivery - PO Release
	Delivery overdue   = today - Expected Delivery, unless delivered / closed / cancelled
"""

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, date_diff, flt, getdate, nowdate


class BDControlTowerPO(Document):
	def validate(self):
		self.currency = self.currency or "INR"
		compute(self)


def compute(doc, today=None):
	today = getdate(today or nowdate())
	if flt(doc.invoice_value) > 0:  # an empty Currency field reads back as 0: that is "no invoice yet"
		doc.outstanding_amount = max(0, flt(doc.invoice_value) - flt(doc.advance_paid))
	# no invoice value yet: an amount typed in by hand (as in the workbook) is kept
	due = getdate(doc.payment_due_date) if doc.payment_due_date else None
	owing = flt(doc.outstanding_amount) > 0
	doc.payment_overdue_days = max(0, date_diff(today, due)) if owing and due else None
	doc.payment_pending_since = add_days(due, 1) if owing and due and today > due else None
	if doc.payment_pending_since:
		age = date_diff(today, doc.payment_pending_since)
		doc.payment_ageing = "0-30 Days" if age <= 30 else "31-60 Days" if age <= 60 else "61-90 Days" if age <= 90 else "90+ Days"
	else:
		doc.payment_ageing = None
	doc.pr_to_po_tat = date_diff(doc.po_date, doc.pr_date) if doc.po_date and doc.pr_date else None
	doc.po_to_landing_tat = date_diff(doc.actual_delivery_date, doc.po_release_date) \
		if doc.actual_delivery_date and doc.po_release_date else None
	done = doc.delivery_status in ("Delivered", "Cancelled") or doc.po_status in ("Closed", "Cancelled")
	doc.delivery_overdue_days = max(0, date_diff(today, doc.expected_delivery_date)) \
		if doc.expected_delivery_date and not done else None


def refresh_daily():
	"""Scheduler (daily): the "today" based figures move every day."""
	for name in frappe.get_all("BD Control Tower PO", filters={"po_status": ["not in", ["Closed", "Cancelled"]]}, pluck="name"):
		doc = frappe.get_doc("BD Control Tower PO", name)
		before = (doc.payment_overdue_days, doc.payment_pending_since, doc.payment_ageing, doc.delivery_overdue_days)
		compute(doc)
		after = (doc.payment_overdue_days, doc.payment_pending_since, doc.payment_ageing, doc.delivery_overdue_days)
		if before != after:
			doc.db_update()
	frappe.db.commit()
