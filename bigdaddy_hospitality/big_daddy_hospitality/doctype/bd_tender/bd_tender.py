"""E-tender for recurring categories (vegetables, dairy, housekeeping, engineering consumables ...).

Stages (status): Draft (before the start date) -> Open (published: start date reached, bids accepted until the closing
date) -> Closed (sealed: no more bids) -> Bids Opened (by the Purchase Head, logged) -> [Pending Award Approval on sites
with the approval workflow] -> Awarded (submitted) -> Expired (contract validity over) / Cancelled.

Industry rules built in:
* Corrigenda: once published, dates / terms change only through "Issue Corrigendum" (reason + log); the closing date
  can only be extended, never brought forward; nothing changes after the bids are opened.
* Sealed bids: bids received after the closing date are refused; bids are shown and evaluated only after the Purchase
  Head opens them; after opening only a negotiated rate may be added.
* Evaluation: final rate = negotiated or quoted; landed = final x (1 + GST); ranks L1, L2 ... per item (equal landed =
  equal rank). Two-envelope tenders rank only technically qualified bidders.
* Award: one supplier per item, qualified (two-envelope) and with EMD received when an EMD is set; a non-L1 award needs
  the evaluation justification; contract validity required. Submitting the award (commercial approval) records the
  agreed rates and creates one Rate Contract per awarded supplier (procurement/contracts.py), which Purchase Orders
  are priced from and checked against.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, flt, get_datetime, getdate, now_datetime, nowdate

from bigdaddy_hospitality.procurement import approval, enabled

PENDING_FIRST = "Pending Finance Approval"
OPENER_ROLES = {"BD Purchase Head", "Purchase Manager", "System Manager"}
CORRIGENDUM_FIELDS = {"start_date": "Start Date", "closing_date": "Closing Date", "pre_bid_date": "Pre-bid Queries By",
	"valid_from": "Contract Valid From", "valid_to": "Contract Valid To", "emd_amount": "EMD",
	"technical_requirements": "Technical Requirements", "commercial_requirements": "Commercial Requirements",
	"payment_terms": "Payment Terms", "terms": "Terms and Conditions", "evaluation_method": "Evaluation"}
TWO_ENVELOPE = "Two-envelope (technical, then rate)"


def _has_workflow() -> bool:
	return bool(frappe.db.exists("Workflow", {"document_type": "BD Tender", "is_active": 1}))


def closing_end(doc):
	return get_datetime(f"{doc.closing_date} 23:59:59")


class BDTender(Document):
	def validate(self):
		if getdate(self.closing_date) < getdate(self.start_date):
			frappe.throw(_("Submission closing date cannot be before the start date"))
		if self.valid_from and self.valid_to and getdate(self.valid_to) < getdate(self.valid_from):
			frappe.throw(_("Contract end cannot be before its start"))
		seen = set()
		for r in self.items:
			if r.item_code in seen:
				frappe.throw(_("{0} is listed twice").format(r.item_code))
			seen.add(r.item_code)
			r.uom = r.uom or frappe.get_cached_value("Item", r.item_code, "stock_uom")
		self._guard_changes()
		self._stamp_bids()
		if self.get("workflow_state") == "Closed" and not self.get("bids_opened_on"):
			# approval-workflow sites: the "Close Bids" step is the bid opening
			self.bids_opened_on, self.bids_opened_by = now_datetime(), frappe.session.user
		self.evaluate()
		tr = approval.guard_transition(self, "commercial") if enabled() else None
		if tr and tr["to"] == PENDING_FIRST:
			self.check_award()
		self.status = self._status()

	# ---- stages -------------------------------------------------------------------------------------
	def published(self, before=None) -> bool:
		d = before or self
		return bool(d.get("start_date")) and getdate(d.start_date) <= getdate(nowdate())

	def _status(self) -> str:
		if self.docstatus == 2:
			return "Cancelled"
		if self.docstatus == 1:
			return "Expired" if self.valid_to and getdate(self.valid_to) < getdate(nowdate()) else "Awarded"
		ws = self.get("workflow_state")
		if ws and ws.startswith("Pending"):
			return "Pending Award Approval"
		if self.get("bids_opened_on"):
			return "Bids Opened"
		if not self.published():
			return "Draft"
		return "Open" if now_datetime() <= closing_end(self) else "Closed"

	def _guard_changes(self):
		before = self.get_doc_before_save()
		if not before or self.flags.corrigendum or not self.published(before):
			return
		changed = [f for f in CORRIGENDUM_FIELDS if str(self.get(f) or "") != str(before.get(f) or "")]
		if changed:
			frappe.throw(_("The tender is published: change {0} through Issue Corrigendum (with a reason)").format(
				", ".join(_(CORRIGENDUM_FIELDS[f]) for f in changed)), title=_("Corrigendum required"))
		if before.get("bids_opened_on") and self.docstatus == 0:
			if {r.item_code for r in self.items} != {r.item_code for r in before.items}:
				frappe.throw(_("Items cannot change after the bids are opened"))

	def _stamp_bids(self):
		before = self.get_doc_before_save()
		old = {b.name: b for b in (before.bids if before else [])}
		invited = {s.supplier for s in self.suppliers}
		items = {r.item_code for r in self.items}
		now = now_datetime()
		for b in self.bids:
			if b.supplier not in invited:
				frappe.throw(_("Bid row {0}: {1} is not invited on this tender").format(b.idx, b.supplier))
			if b.item_code not in items:
				frappe.throw(_("Bid row {0}: {1} is not a tender item").format(b.idx, b.item_code))
			prev = old.get(b.name)
			if prev is None:  # a new bid
				if self.published() and now > closing_end(self) and not self.flags.allow_late:
					frappe.throw(_("The tender closed on {0}: late bids are not accepted ({1})").format(
						frappe.format(self.closing_date, "Date"), b.supplier), title=_("Late bid"))
				if self.get("bids_opened_on"):
					frappe.throw(_("Bids are already opened: no new bids"))
				b.received_on = b.received_on or now
			elif self.get("bids_opened_on") and (flt(prev.rate) != flt(b.rate) or flt(prev.gst_rate) != flt(b.gst_rate)
					or prev.supplier != b.supplier or prev.item_code != b.item_code):
				frappe.throw(_("Bid row {0}: quoted rates are sealed once opened; record a negotiated rate instead").format(b.idx))
		got = {}
		for b in self.bids:
			got[b.supplier] = min(got.get(b.supplier) or b.received_on, b.received_on) if b.received_on else got.get(b.supplier)
		for s in self.suppliers:
			if s.supplier in got:
				s.response_status = "Submitted"
				s.bid_received_on = s.bid_received_on or got[s.supplier]

	def eligible(self, supplier) -> bool:
		if self.get("evaluation_method") == TWO_ENVELOPE:
			row = next((s for s in self.suppliers if s.supplier == supplier), None)
			return bool(row and row.get("technical_status") == "Qualified")
		return True

	def evaluate(self):
		by_item = {}
		for b in self.bids:
			b.final_rate = flt(b.negotiated_rate) or flt(b.rate)
			b.landed_rate = b.final_rate * (1 + flt(b.gst_rate) / 100)
			by_item.setdefault(b.item_code, []).append(b)
		for rows in by_item.values():
			ok = [x for x in rows if self.eligible(x.supplier)]
			for x in rows:
				if x in ok:
					x.rank = 1 + sum(1 for y in ok if flt(y.landed_rate) < flt(x.landed_rate) - 0.005)
				else:
					x.rank = 0
				x.is_lowest = 1 if x.rank == 1 else 0

	def check_award(self):
		if not self.get("bids_opened_on"):
			frappe.throw(_("Open the bids before the award"))
		awarded = {}
		for b in self.bids:
			if b.awarded:
				if b.item_code in awarded:
					frappe.throw(_("{0}: award one supplier per item").format(b.item_code))
				awarded[b.item_code] = b
		if not awarded:
			frappe.throw(_("Award at least one item"))
		for b in awarded.values():
			if not self.eligible(b.supplier):
				frappe.throw(_("{0}: {1} is not technically qualified").format(b.item_code, b.supplier))
			if flt(self.get("emd_amount")):
				row = next((s for s in self.suppliers if s.supplier == b.supplier), None)
				if not (row and row.get("emd_received")):
					frappe.throw(_("{0}: EMD from {1} is not received").format(b.item_code, b.supplier))
		if any(not b.is_lowest for b in awarded.values()) and not (self.evaluation_notes or "").strip():
			frappe.throw(_("A non-L1 award needs the evaluation and award justification"), title=_("Justification required"))
		if not (self.valid_from and self.valid_to):
			frappe.throw(_("Set the contract validity before the award"))

	def before_submit(self):
		# with an approval workflow the award goes through it; without one, submitting is the award approval
		if _has_workflow() and self.get("workflow_state") != "Awarded":
			frappe.throw(_("Submit through the approval workflow"))
		self.check_award()

	def on_submit(self):
		for b in self.bids:
			if b.awarded:
				row = next(r for r in self.items if r.item_code == b.item_code)
				row.db_set({"awarded_supplier": b.supplier, "awarded_rate": b.final_rate or b.rate})
		self.db_set("status", "Awarded")
		from bigdaddy_hospitality.procurement.contracts import contracts_from_tender

		made = contracts_from_tender(self)
		if made:
			frappe.msgprint(_("Rate contracts created: {0}").format(", ".join(made)), alert=True, indicator="green")
		approval.notify_after_transition(self, _("Tender"))

	def on_update(self):
		if enabled():
			approval.notify_after_transition(self, _("Tender"))

	def on_cancel(self):
		from bigdaddy_hospitality.procurement.contracts import cancel_contracts_of_tender

		cancel_contracts_of_tender(self.name)
		self.db_set("status", "Cancelled")

	@frappe.whitelist()
	def refresh_consumption(self):
		"""Average monthly quantity over the last 12 months: stock issued out of this company's stores
		(consumption) where available, otherwise purchased (receipts)."""
		since = add_months(getdate(nowdate()), -12)
		for r in self.items:
			issued = flt(frappe.db.sql("""select -sum(actual_qty) from `tabStock Ledger Entry`
				where is_cancelled = 0 and company = %s and item_code = %s and actual_qty < 0
				and posting_date >= %s and voucher_type in ('Stock Entry', 'Sales Invoice', 'POS Invoice', 'Delivery Note')""",
				(self.company, r.item_code, since))[0][0])
			if not issued:
				issued = flt(frappe.db.sql("""select sum(i.stock_qty) from `tabPurchase Receipt Item` i
					join `tabPurchase Receipt` p on p.name = i.parent where p.docstatus = 1 and p.company = %s
					and i.item_code = %s and p.posting_date >= %s""", (self.company, r.item_code, since))[0][0])
			r.avg_monthly_consumption = round(issued / 12, 3)
			factor = {"Monthly": 1, "Quarterly": 3, "Annual": 12}.get(self.tender_period, 1)
			if not flt(r.estimated_qty) and r.avg_monthly_consumption:
				r.estimated_qty = round(r.avg_monthly_consumption * factor, 3)
		return self


# ---- actions ----------------------------------------------------------------------------------------


def _opener():
	if frappe.session.user != "Administrator" and not (set(frappe.get_roles()) & OPENER_ROLES):
		frappe.throw(_("Only the Purchase Head opens bids and issues corrigenda"), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def open_bids(name: str) -> dict:
	"""Bid opening after the closing date: unseals the bids, logged with who and when."""
	_opener()
	doc = frappe.get_doc("BD Tender", name)
	doc.check_permission("write")
	if doc.docstatus != 0 or doc.get("bids_opened_on"):
		frappe.throw(_("The bids are already opened"))
	if now_datetime() <= closing_end(doc):
		frappe.throw(_("Bids can be opened only after the closing date ({0})").format(frappe.format(doc.closing_date, "Date")),
			title=_("Tender still open"))
	if not doc.bids:
		frappe.throw(_("No bids were received"))
	doc.bids_opened_on, doc.bids_opened_by = now_datetime(), frappe.session.user
	doc.save()
	n_sup = len({b.supplier for b in doc.bids})
	doc.add_comment("Info", _("Bids opened by {0}: {1} bid lines from {2} supplier(s)").format(
		frappe.utils.get_fullname(), len(doc.bids), n_sup))
	return {"opened_on": str(doc.bids_opened_on), "suppliers": n_sup}


@frappe.whitelist(methods=["POST"])
def issue_corrigendum(name: str, fieldname: str, value: str, reason: str) -> str:
	"""Change a date / term of a published tender, with the reason, logged on the tender."""
	_opener()
	if fieldname not in CORRIGENDUM_FIELDS:
		frappe.throw(_("{0} is not changed by corrigendum").format(fieldname))
	if not (reason or "").strip():
		frappe.throw(_("Give the reason for the corrigendum"))
	doc = frappe.get_doc("BD Tender", name)
	doc.check_permission("write")
	if doc.docstatus != 0 or doc.get("bids_opened_on"):
		frappe.throw(_("No corrigendum after the bids are opened"))
	old = doc.get(fieldname)
	if fieldname == "closing_date" and value and getdate(value) < getdate(old):
		frappe.throw(_("The closing date can only be extended"))
	if fieldname == "closing_date" and value and getdate(value) < getdate(nowdate()):
		frappe.throw(_("The new closing date is in the past"))
	doc.set(fieldname, value)
	doc.append("corrigenda", {"changed_on": now_datetime(), "changed_by": frappe.session.user,
		"field_label": CORRIGENDUM_FIELDS[fieldname], "old_value": str(old or "")[:140], "new_value": str(value or "")[:140],
		"reason": reason})
	doc.flags.corrigendum = True
	doc.save()
	return doc.name


@frappe.whitelist()
def tender_evaluation(name: str) -> dict:
	"""Evaluation data for the form (only after the bids are opened)."""
	doc = frappe.get_doc("BD Tender", name)
	doc.check_permission("read")
	if not doc.get("bids_opened_on"):
		return {"sealed": True, "bids": len(doc.bids), "suppliers": len({b.supplier for b in doc.bids})}
	names = {s.supplier: frappe.db.get_value("Supplier", s.supplier, "supplier_name") or s.supplier for s in doc.suppliers}
	sup = {s.supplier: {"emd": s.get("emd_received"), "technical": s.get("technical_status") or "Pending",
		"tech_remarks": s.get("technical_remarks")} for s in doc.suppliers}
	items = []
	for r in doc.items:
		bids = sorted([b for b in doc.bids if b.item_code == r.item_code], key=lambda b: (b.rank or 99, flt(b.landed_rate)))
		low = min([flt(b.landed_rate) for b in bids if b.rank] or [0])
		items.append({"item_code": r.item_code, "item_name": r.item_name, "uom": r.uom, "qty": r.estimated_qty,
			"specifications": r.specifications, "bids": [{"name": b.name, "supplier": b.supplier, "supplier_name": names.get(b.supplier),
			"rate": b.rate, "negotiated_rate": b.negotiated_rate, "final_rate": b.final_rate, "gst_rate": b.gst_rate,
			"landed_rate": b.landed_rate, "brand": b.brand, "remarks": b.remarks, "rank": b.rank, "awarded": b.awarded,
			"above": ((flt(b.landed_rate) - low) / low * 100) if low and b.rank else None,
			"value": flt(b.landed_rate) * flt(r.estimated_qty), **sup.get(b.supplier, {})} for b in bids]})
	return {"sealed": False, "items": items, "method": doc.get("evaluation_method"), "emd": flt(doc.get("emd_amount")),
		"opened_on": str(doc.bids_opened_on), "opened_by": frappe.utils.get_fullname(doc.bids_opened_by)}


def active_rate(item_code: str, company: str, supplier: str | None = None, on_date=None) -> dict | None:
	"""Agreed tender rate in force for an item (for POs / reports)."""
	on_date = getdate(on_date or nowdate())
	rows = frappe.db.sql("""select t.name tender, i.awarded_supplier supplier, i.awarded_rate rate, t.valid_to
		from `tabBD Tender Item` i join `tabBD Tender` t on t.name = i.parent
		where t.docstatus = 1 and t.status in ('Awarded', 'Expired') and t.company = %(c)s and i.item_code = %(i)s
		and t.valid_from <= %(d)s and t.valid_to >= %(d)s {sup} order by t.valid_from desc limit 1""".format(
		sup="and i.awarded_supplier = %(s)s" if supplier else ""),
		{"c": company, "i": item_code, "d": on_date, "s": supplier}, as_dict=True)
	return rows[0] if rows else None
