"""Budget position of a requisition, built on ERPNext's native Budget (per company, cost centre, account).

Allocated   = submitted Budget for the cost centre + expense account covering the requisition date
Actual      = GL expense booked (ERPNext get_actual_expense)
Committed   = approved requisitions not yet ordered + purchase orders not yet billed
			  (ERPNext get_requested_amount / get_ordered_amount: a requisition stops counting once it is
			  ordered, so nothing is counted twice)
Available   = Allocated - Actual - Committed

The figures are shown only to finance / approver roles. At the Finance (L2) approval the setting
"Budget Validation" decides: Off, Warn, or Stop (Stop can be overridden only by the Budget Exception role,
and the override is written to the approval trail). ERPNext's own budget check still runs on submit.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from bigdaddy_hospitality.procurement import settings

FINANCE_ROLES = {"BD Finance Approver", "Accounts Manager", "BD Operations Head", "BD Corporate Management",
	"BD Ownership", "System Manager", "BD Department Head"}


def _line_accounts(doc, row):
	from erpnext.accounts.doctype.budget.budget import get_item_details

	cost_center, account = row.get("cost_center"), row.get("expense_account")
	if not (cost_center and account) and row.item_code:
		cc2, acc2 = get_item_details(frappe._dict(item_code=row.item_code, company=doc.company))
		cost_center, account = cost_center or cc2, account or acc2
	if not cost_center and doc.get("bd_location"):
		cost_center = frappe.get_cached_value("BD Location", doc.bd_location, "cost_center")
	if not cost_center and doc.get("bd_department"):
		cost_center = frappe.get_cached_value("Department", doc.bd_department, "bd_cost_center")
	cost_center = cost_center or frappe.get_cached_value("Company", doc.company, "cost_center")
	account = account or frappe.get_cached_value("Company", doc.company, "default_expense_account")
	return cost_center, account


def _budget(company, cost_center, account, date):
	from erpnext.accounts.utils import get_fiscal_year

	fy = get_fiscal_year(date, company=company)[0]
	rows = frappe.db.sql("""
		select b.name, b.budget_amount, b.from_fiscal_year, b.to_fiscal_year, b.budget_start_date, b.budget_end_date
		from `tabBudget` b
		where b.docstatus = 1 and b.company = %s and b.budget_against = 'Cost Center' and b.cost_center = %s
			and b.account = %s
			and (select year_start_date from `tabFiscal Year` where name = b.from_fiscal_year) <= %s
			and (select year_end_date from `tabFiscal Year` where name = b.to_fiscal_year) >= %s
		order by b.creation desc limit 1""", (company, cost_center, account, getdate(date), getdate(date)), as_dict=True)
	return rows[0] if rows else None, fy


def budget_position(doc) -> list[dict]:
	from erpnext.accounts.doctype.budget.budget import get_actual_expense, get_ordered_amount, get_requested_amount

	groups = {}
	for row in doc.get("items", []):
		cc, acc = _line_accounts(doc, row)
		key = (cc, acc)
		groups.setdefault(key, 0)
		groups[key] += flt(row.get("amount")) or flt(row.qty) * flt(row.rate)
	out = []
	date = doc.get("transaction_date") or getdate()
	for (cc, acc), this_amount in groups.items():
		budget, fy = _budget(doc.company, cc, acc, date)
		line = {"cost_center": cc, "account": acc, "this_document": this_amount, "has_budget": bool(budget)}
		if budget:
			params = frappe._dict(company=doc.company, cost_center=cc, account=acc, expense_account=acc,
				budget_against_field="cost_center", budget_against_doctype="Cost Center", is_tree=False,
				from_fiscal_year=budget.from_fiscal_year, to_fiscal_year=budget.to_fiscal_year,
				budget_start_date=budget.budget_start_date, budget_end_date=budget.budget_end_date)
			actual = flt(get_actual_expense(params))
			committed = flt(get_requested_amount(params)) + flt(get_ordered_amount(params))
			allocated = flt(budget.budget_amount)
			available = allocated - actual - committed
			line.update(budget=budget.name, allocated=allocated, actual=actual, committed=committed,
				available=available, utilisation=round((actual + committed + this_amount) * 100 / allocated, 1)
				if allocated else 0, exceeds=this_amount > available)
		out.append(line)
	return out


@frappe.whitelist()
def get_budget_position(name: str) -> list[dict]:
	doc = frappe.get_doc("Material Request", name)
	doc.check_permission("read")
	if not (set(frappe.get_roles()) & FINANCE_ROLES):
		frappe.throw(_("Budget figures are restricted to finance and approving authorities"), frappe.PermissionError)
	return budget_position(doc)


def check_budget_at_finance(doc):
	mode = settings().budget_check or "Off"
	if mode == "Off" or doc.material_request_type != "Purchase":
		return
	over = [l for l in budget_position(doc) if l.get("exceeds")]
	if not over:
		return
	msg = "<br>".join(_("{0} / {1}: available {2}, this requisition {3}").format(
		l["cost_center"], l["account"], frappe.format(l["available"], "Currency"),
		frappe.format(l["this_document"], "Currency")) for l in over)
	exception_role = settings().budget_exception_role
	if mode == "Stop" and not (exception_role and exception_role in frappe.get_roles()):
		frappe.throw(_("Over budget - approval stopped:") + "<br>" + msg, title=_("Budget exceeded"))
	frappe.msgprint(_("Over budget:") + "<br>" + msg, indicator="orange", title=_("Budget warning"))
	doc.flags.bd_budget_exception = True
