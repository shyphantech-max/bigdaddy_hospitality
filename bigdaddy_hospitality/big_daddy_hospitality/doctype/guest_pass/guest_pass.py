# Copyright (c) 2026, Vikas Saroj and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

ACTIVE_STATUSES = ("Issued", "Checked In")


class GuestPass(Document):
	def before_insert(self):
		self.pass_code = frappe.generate_hash(length=10).upper()

	def validate(self):
		plan = frappe.get_cached_doc("Package Plan", self.package_plan)
		if not plan.is_active:
			frappe.throw(_("Package Plan {0} is not active").format(frappe.bold(plan.name)))
		if self.company != plan.company:
			frappe.throw(_("Package Plan {0} belongs to company {1}").format(plan.name, plan.company))
		if cint(plan.minimum_age) and not self.age_confirmed:
			frappe.throw(
				_("Verify the guest's age (minimum {0}) and tick Age Verified before saving").format(plan.minimum_age)
			)

		self.amount = plan.rate
		self.persons = cint(plan.persons_per_pass) or 1
		self.valid_till = add_days(self.visit_date, max(cint(plan.valid_for_days), 1) - 1)
		if self.docstatus == 0:
			self.status = "Draft"
			self.set_entitlements(plan)

	def set_entitlements(self, plan):
		self.set("entitlements", [])
		for row in plan.inclusions:
			allowed = 0 if row.unlimited else flt(row.quantity)
			self.append(
				"entitlements",
				{
					"benefit": row.benefit,
					"outlet": row.outlet,
					"unlimited": row.unlimited,
					"allowed_qty": allowed,
					"redeemed_qty": 0,
					"balance_qty": allowed,
				},
			)

	def before_submit(self):
		if getdate(self.valid_till) < getdate(today()):
			frappe.throw(_("Cannot issue a pass whose validity ({0}) has already ended").format(self.valid_till))
		if self.booking_channel == "Complimentary":
			if not frappe.has_permission(self.doctype, "cancel"):
				frappe.throw(_("Only a Big Daddy Manager can issue complimentary passes"), frappe.PermissionError)
		else:
			self.validate_paid_invoice()
		self.status = "Issued"

	def validate_paid_invoice(self):
		if not self.sales_invoice:
			frappe.throw(_("Link a paid Sales Invoice before issuing the pass"))

		# Lock the invoice row so two desks cannot issue against the same seat concurrently.
		si = frappe.db.get_value(
			"Sales Invoice",
			self.sales_invoice,
			["docstatus", "company", "customer", "outstanding_amount", "is_return"],
			as_dict=True,
			for_update=True,
		)
		if not si or si.docstatus != 1 or si.is_return:
			frappe.throw(_("Sales Invoice {0} must be submitted (and not a return)").format(self.sales_invoice))
		if si.company != self.company or si.customer != self.customer:
			frappe.throw(_("Sales Invoice {0} is for a different company or customer").format(self.sales_invoice))
		if flt(si.outstanding_amount) > 0:
			frappe.throw(
				_("Sales Invoice {0} still has {1} outstanding. Collect payment first.").format(
					self.sales_invoice, frappe.format(si.outstanding_amount, {"fieldtype": "Currency"})
				)
			)

		item = frappe.db.get_value("Package Plan", self.package_plan, "item")
		seats = flt(
			frappe.db.sql(
				"select sum(qty) from `tabSales Invoice Item` where parent=%s and item_code=%s",
				(self.sales_invoice, item),
			)[0][0]
		)
		used = frappe.db.count(
			"Guest Pass",
			{
				"sales_invoice": self.sales_invoice,
				"package_plan": self.package_plan,
				"docstatus": 1,
				"name": ["!=", self.name],
			},
		)
		if used + 1 > seats:
			frappe.throw(
				_("Sales Invoice {0} pays for {1} x {2}; {3} pass(es) are already issued against it").format(
					self.sales_invoice, cint(seats), self.package_plan, used
				),
				title=_("Duplicate pass"),
			)

	def before_cancel(self):
		# Refuse before anything is written: a pass with live redemptions must stay valid.
		if frappe.db.exists("Package Redemption", {"guest_pass": self.name, "docstatus": 1}):
			frappe.throw(_("Cancel the redemptions against this pass first (Big Daddy Manager only)"))

	def on_cancel(self):
		self.db_set("status", "Cancelled")

	# ---- operations -------------------------------------------------------------------------

	def check_in(self):
		"""Mark the guest as entered. Row-locked so a double scan cannot check in twice."""
		row = frappe.db.get_value(
			"Guest Pass",
			self.name,
			["docstatus", "status", "visit_date", "valid_till", "checked_in_at", "checked_in_by"],
			as_dict=True,
			for_update=True,
		)
		if row.docstatus != 1:
			frappe.throw(_("Pass {0} has not been issued").format(self.name))
		if row.status == "Checked In":
			frappe.throw(
				_("Already checked in at {0} by {1}").format(row.checked_in_at, row.checked_in_by),
				title=_("Duplicate check-in"),
			)
		if row.status != "Issued":
			frappe.throw(_("Pass {0} is {1}").format(self.name, row.status))
		if not (getdate(row.visit_date) <= getdate(today()) <= getdate(row.valid_till)):
			frappe.throw(_("Pass is valid from {0} to {1}").format(row.visit_date, row.valid_till))

		self.db_set({"status": "Checked In", "checked_in_at": now_datetime(), "checked_in_by": frappe.session.user})
		self.add_comment("Info", _("Checked in by {0}").format(frappe.session.user))


def find_entitlement(pass_name, benefit, outlet):
	"""Prefer an outlet-specific entitlement, fall back to one redeemable anywhere."""
	rows = frappe.get_all(
		"Guest Pass Entitlement",
		filters={"parent": pass_name, "parenttype": "Guest Pass", "benefit": benefit},
		fields=["name", "outlet", "unlimited", "allowed_qty", "redeemed_qty"],
		order_by="idx asc",
	)
	for r in rows:
		if r.outlet == outlet:
			return r
	for r in rows:
		if not r.outlet:
			return r
	return None
