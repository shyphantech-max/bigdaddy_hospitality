"""Migrate the "Purchase Control Tower" workbook into the ERP (client, 30 Nov 2026).

	bench --site <site> execute bigdaddy_hospitality.migration.control_tower.run --kwargs "{'path': '/path/file.xlsx'}"

* Company "Poker Daddy Pvt Ltd" is created when missing (code / abbreviation PDPL; GSTIN and address to follow).
* Vendors of the Master PO Register become Suppliers (approved, Registered), matched by name when they exist.
* Master PO Register -> BD Control Tower PO, one per row (booking, approval, delivery, invoice, payment, follow-up).
* PR Register -> BD Control Tower PR, one per item line; continuation rows take the PR No. / date of the row above.
* Re-runnable: rows are matched on the workbook row number, so a second run updates instead of duplicating.
  dry_run=1 reads and maps everything and reports, without saving.
"""

import datetime
import re
from collections import Counter

import frappe
from frappe.utils import flt, getdate

BATCH = "Purchase Control Tower.xlsx"
PO_SHEET, PR_SHEET = "Master PO Register", "PR Register"

POKER_DADDY = {"company": "Poker Daddy Pvt Ltd", "abbr": "PDPL", "code": "PDPL"}
# company names in the workbook -> ERP companies
COMPANY_NAMES = {
	"golden globe hotels pvt ltd": "Golden Globe Hotels Private Limited",
	"world wide resort & entertainment pvt ltd": "Worldwide Resorts and Entertainment Pvt. Ltd.",
	"lotto entertainment pvt ltd": "Lotto Entertainment Private Limited",
	"golden affairs & entertainment private limited": "Golden Affairs and Entertainment Pvt. Ltd.",
	"poker daddy pvt ltd": POKER_DADDY["company"],
}
# PO number prefix -> company (GG/... and GGHPL/... are Golden Globe)
PO_PREFIX = {"GG": "Golden Globe Hotels Private Limited", "GGHPL": "Golden Globe Hotels Private Limited",
	"GGHL": "Golden Globe Hotels Private Limited", "WWREPL": "Worldwide Resorts and Entertainment Pvt. Ltd.",
	"WWWREPL": "Worldwide Resorts and Entertainment Pvt. Ltd.", "WREPL": "Worldwide Resorts and Entertainment Pvt. Ltd.",
	"LEPL": "Lotto Entertainment Private Limited", "GAEPL": "Golden Affairs and Entertainment Pvt. Ltd.",
	"PDPL": POKER_DADDY["company"]}
BUYER_ALIASES = {"sameer tiwari": "samir tewari", "sameer": "samir tewari", "abhishek": "abhishek joshi", "neha": "neha pednekar"}


# ---------------------------------------------------------------------------------------------- reading
def _read(path):
	import openpyxl

	wb = openpyxl.load_workbook(path, read_only=True, data_only=True)

	def rows(sheet):
		ws = wb[sheet]
		it = ws.iter_rows(values_only=True)
		head = [str(h).strip() if h is not None else None for h in next(it)]
		out, blank = [], 0
		for i, r in enumerate(it, start=2):
			if not any(v not in (None, "") and str(v).strip() for v in r):
				blank += 1
				if blank > 50:
					break
				continue
			blank = 0
			out.append((i, dict(zip(head, r))))
		return out

	return rows(PO_SHEET), rows(PR_SHEET)


def _s(v):
	if v is None:
		return None
	v = re.sub(r"\s+", " ", str(v)).strip()
	return v or None


def _date(v, problems=None, where=""):
	if v in (None, "") or (isinstance(v, str) and not v.strip()):
		return None
	if isinstance(v, datetime.datetime):
		return v.date()
	if isinstance(v, datetime.date):
		return v
	if isinstance(v, (int, float)) and 30000 < v < 60000:  # Excel serial date
		return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v)))
	s = str(v).strip().splitlines()[0].strip()  # "12/1/2025\n3/11/2026" (two PRs in one cell): the first date
	for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d-%m-%y", "%d/%m/%y", "%d.%m.%y"):
		try:
			return datetime.datetime.strptime(s, fmt).date()
		except ValueError:
			pass
	if problems is not None and s not in ("-", "0", "NA", "N/A"):
		problems.append(f"{where}: date '{s}' not understood, left empty")
	return None


def _num(v, problems=None, where=""):
	if v in (None, "") or (isinstance(v, str) and not v.strip()):
		return None
	if isinstance(v, (int, float)):
		return float(v)
	s = str(v).replace(",", "").replace("₹", "").strip()
	try:
		return float(s)
	except ValueError:
		if problems is not None and s not in ("-",):
			problems.append(f"{where}: amount '{v}' not understood, left empty")
		return None


def _canon(values):
	"""Case / spacing variants -> the most used spelling ('f&b service' -> 'F&B Service')."""
	by = {}
	for v in values:
		if v:
			by.setdefault(v.lower(), Counter())[v] += 1
	return {k: c.most_common(1)[0][0] for k, c in by.items()}


def _norm_name(s):
	s = re.sub(r"^\s*m\s*/\s*s\.?\s*", "", s or "", flags=re.I)
	return re.sub(r"\s+", " ", s).strip()


def _key(s):
	return re.sub(r"[^a-z0-9]", "", _norm_name(s).lower())


def _pick(options, value, problems, where, field):
	if not value:
		return None
	for o in options:
		if o.lower() == value.lower():
			return o
	problems.append(f"{where}: {field} '{value}' is not a known option, left empty")
	return None


# ---------------------------------------------------------------------------------------------- masters
def ensure_poker_daddy(dry_run=False):
	name = POKER_DADDY["company"]
	if frappe.db.exists("Company", name):
		return name, False
	if dry_run:
		return name, True
	if frappe.db.exists("Company", {"abbr": POKER_DADDY["abbr"]}):
		frappe.throw(f"Abbreviation {POKER_DADDY['abbr']} is already used by another company")
	doc = frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": POKER_DADDY["abbr"], "default_currency": "INR",
		"country": "India", "create_chart_of_accounts_based_on": "Standard Template", "chart_of_accounts": "Standard"})
	if doc.meta.has_field("bd_company_code"):
		doc.bd_company_code = POKER_DADDY["code"]
	if doc.meta.has_field("bd_legal_name"):
		doc.bd_legal_name = name
	doc.insert(ignore_permissions=True)
	from bigdaddy_hospitality.procurement.setup import _fiscal_year_for

	_fiscal_year_for(name)
	try:
		from bigdaddy_hospitality.migration.gst import setup_gst
		from bigdaddy_hospitality.setup.purchase_setup import fix_gst_tax_setup

		setup_gst(name)
		fix_gst_tax_setup(name)
	except Exception:
		frappe.log_error("Control Tower: GST setup for Poker Daddy")
	return name, True


def _users():
	out = {}
	for u in frappe.get_all("User", filters={"enabled": 1, "user_type": "System User"}, fields=["name", "full_name", "first_name"]):
		for k in {(u.full_name or "").strip().lower(), (u.first_name or "").strip().lower()}:
			if k:
				out.setdefault(k, u.name)
	return out


def _buyer(name, users):
	if not name:
		return None
	k = name.strip().lower()
	return users.get(BUYER_ALIASES.get(k, k)) or users.get(k.split(" ")[0])


def _supplier_group():
	return frappe.db.get_single_value("Buying Settings", "supplier_group") or \
		(frappe.db.exists("Supplier Group", "Local") and "Local") or "All Supplier Groups"


def ensure_suppliers(vendor_names, dry_run=False):
	existing = {}
	for s in frappe.get_all("Supplier", fields=["name", "supplier_name"]):
		existing.setdefault(_key(s.supplier_name), s.name)
	mapping, created = {}, []
	group = _supplier_group()
	for v in sorted({_norm_name(x) for x in vendor_names if x}):
		k = _key(v)
		if not k:
			continue
		if k in existing:
			mapping[k] = existing[k]
			continue
		if dry_run:
			mapping[k] = None
			created.append(v)
			continue
		doc = frappe.get_doc({"doctype": "Supplier", "supplier_name": v, "supplier_group": group, "supplier_type": "Company",
			"country": "India"})
		doc.insert(ignore_permissions=True)
		existing[k] = mapping[k] = doc.name
		created.append(v)
	return mapping, created


# ---------------------------------------------------------------------------------------------- rows
def _upsert(doctype, row_no, values, dry_run):
	name = frappe.db.get_value(doctype, {"import_batch": BATCH, "source_row": row_no}, "name")
	if dry_run:
		return "update" if name else "insert"
	doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)
	doc.update(values)
	doc.import_batch, doc.source_row = BATCH, row_no
	doc.flags.ignore_permissions = True
	doc.save() if name else doc.insert()
	return "update" if name else "insert"


def _po_values(r, row_no, canon, users, suppliers, problems):
	w = f"{PO_SHEET} row {row_no}"
	po_no = _s(r.get("PO No.")) or f"(no PO no., row {row_no})"
	prefix = po_no.split("/")[0].strip().upper()
	company = PO_PREFIX.get(prefix)
	dept = canon["dept"].get((_s(r.get("Department")) or "").lower())
	if not company and dept and dept.lower() == "poker daddy":
		company = POKER_DADDY["company"]
	vendor = _s(r.get("Vendor Name"))
	cur = (_s(r.get("Currency")) or _s(r.get("Currency (Calc)")) or "INR").upper()
	if not frappe.db.exists("Currency", cur):
		problems.append(f"{w}: currency '{cur}' unknown, INR used")
		cur = "INR"
	buyer = _s(r.get("Buyer Manager"))
	return {
		"po_no": po_no, "po_date": _date(r.get("PO Date"), problems, w), "company": company,
		"supplier": suppliers.get(_key(vendor)) if vendor else None, "vendor_name": vendor,
		"buyer_manager": canon["buyer"].get((buyer or "").lower(), buyer), "buyer": _buyer(buyer, users),
		"pr_no": _s(r.get("PR No.")), "pr_date": _date(r.get("PR Date"), problems, w), "department": dept,
		"purchase_category": canon["cat"].get((_s(r.get("Purchase Category")) or "").lower()),
		"payment_terms": _s(r.get("Payment Terms")), "currency": cur, "po_amount": _num(r.get("PO Amount"), problems, w),
		"approval_status": _pick(("Draft", "Pending Approval", "Approved", "Verbal Approval", "On Hold", "Rejected", "Cancelled"),
			_s(r.get("Approval Status")), problems, w, "Approval Status"),
		"po_release_date": _date(r.get("PO Release Date"), problems, w),
		"expected_delivery_date": _date(r.get("Expected Delivery Date"), problems, w),
		"actual_delivery_date": _date(r.get("Actual Delivery Date"), problems, w),
		"delivery_status": _pick(("Pending", "Partially Delivered", "Delivered", "Cancelled"), _s(r.get("Delivery Status")), problems, w,
			"Delivery Status"),
		"delivery_location": canon["loc"].get((_s(r.get("Delivery Location")) or "").lower()),
		"po_status": _pick(("Draft", "Pending Approval", "Pending", "Released", "Advance Paid", "Partially Delivered", "Fully Delivered",
			"Closed", "Cancelled"), _s(r.get("PO Status")), problems, w, "PO Status"),
		"advance_paid": _num(r.get("Advance Amount Paid (If Any)"), problems, w), "invoice_no": _s(r.get("Invoice No.")),
		"invoice_date": _date(r.get("Invoice Date"), problems, w), "invoice_value": _num(r.get("Invoice Value"), problems, w),
		"outstanding_amount": _num(r.get("Outstanding Amount"), problems, w),
		"payment_due_date": _date(r.get("Payment Due Date"), problems, w), "payment_remarks": _s(r.get("Payment Remarks")),
		"last_followup_date": _date(r.get("Last Follow-up Date"), problems, w),
		"next_followup_date": _date(r.get("Next Follow-up Date"), problems, w),
	}


def run(path: str, dry_run: int = 0) -> dict:
	dry_run = int(dry_run)
	po_rows, pr_rows = _read(path)
	problems = []
	canon = {
		"dept": _canon([_s(r.get("Department")) for _i, r in po_rows] + [_s(r.get("Department")) for _i, r in pr_rows]),
		"cat": _canon([_s(r.get("Purchase Category")) for _i, r in po_rows]),
		"loc": _canon([_s(r.get("Delivery Location")) for _i, r in po_rows] + [_s(r.get("Location")) for _i, r in pr_rows]),
		"buyer": _canon([_s(r.get("Buyer Manager")) for _i, r in po_rows] + [_s(r.get("Remarks")) for _i, r in pr_rows]),
	}
	company, company_created = ensure_poker_daddy(dry_run)
	suppliers, new_suppliers = ensure_suppliers([_s(r.get("Vendor Name")) for _i, r in po_rows], dry_run)
	users = _users()
	out = {"dry_run": dry_run, "company_created": company_created, "suppliers_created": len(new_suppliers),
		"po": Counter(), "pr": Counter(), "po_without_company": [], "buyers_without_user": set()}
	for row_no, r in po_rows:
		v = _po_values(r, row_no, canon, users, suppliers, problems)
		if not v["company"]:
			out["po_without_company"].append(v["po_no"])
		if v["buyer_manager"] and not v["buyer"]:
			out["buyers_without_user"].add(v["buyer_manager"])
		out["po"][_upsert("BD Control Tower PO", row_no, v, dry_run)] += 1
	last = {"pr_no": None, "pr_date": None}
	for row_no, r in pr_rows:
		w = f"{PR_SHEET} row {row_no}"
		item = _s(r.get("Item's Name"))
		if not item:
			problems.append(f"{w}: no item name, skipped")
			continue
		pr_no, pr_date = _s(r.get("PR NO.")), _date(r.get("PR Date"), problems, w)
		if pr_no or pr_date:  # a new requisition starts; blank rows below belong to it
			last = {"pr_no": pr_no, "pr_date": pr_date}
		cname = COMPANY_NAMES.get((_s(r.get("Company Under")) or "").lower())
		if _s(r.get("Company Under")) and not cname:
			problems.append(f"{w}: company '{_s(r.get('Company Under'))}' not recognised, left empty")
		buyer = _s(r.get("Remarks"))
		v = {"pr_no": pr_no or last["pr_no"], "pr_date": pr_date or last["pr_date"], "due_date": _date(r.get("Due Date"), problems, w),
			"priority": "Urgent" if (_s(r.get("PR Status")) or "").lower() == "urgent" else "Regular", "company": cname,
			"department": canon["dept"].get((_s(r.get("Department")) or "").lower()),
			"location": canon["loc"].get((_s(r.get("Location")) or "").lower()),
			"buyer_manager": canon["buyer"].get((buyer or "").lower(), buyer), "buyer": _buyer(buyer, users),
			"item_name": item[:140], "uom": _s(r.get("UOM")), "ordered_qty": _num(r.get("Ordered QTY"), problems, w),
			"received_qty": _num(r.get("Received QTY"), problems, w)}
		if v["buyer_manager"] and not v["buyer"]:
			out["buyers_without_user"].add(v["buyer_manager"])
		out["pr"][_upsert("BD Control Tower PR", row_no, v, dry_run)] += 1
	if not dry_run:
		frappe.db.commit()
	out.update(po=dict(out["po"]), pr=dict(out["pr"]), buyers_without_user=sorted(out["buyers_without_user"]),
		problems=problems, new_suppliers_sample=new_suppliers[:8])
	return out


# ---------------------------------------------------------------------------------------------- sidebar
def add_sidebar_links() -> bool:
	"""Procurement (Buying) sidebar: the Control Tower is part of Procurement, not a group of its own (client,
	1 Dec 2026). Its registers and report sit in the Reports group; the dashboard is the Purchase Dashboard.
	Groups open in their own panel (the › arrow), like Reports / Items / Setup. Site layer only; re-runnable."""
	from frappe.desk.doctype.custom_sidebar.custom_sidebar import _save_customization, layer_arrangement

	if not frappe.db.exists("Sidebar", "Buying"):
		return False
	rows = layer_arrangement("Buying", None)
	before = [dict(r) for r in rows]
	# 1. drop the separate "Control Tower" group and its links
	out, skipping = [], False
	for r in rows:
		if r.get("type") == "Section Break":
			skipping = r.get("label") == "Control Tower"
			if skipping:
				continue
		elif skipping and r.get("child"):
			continue
		else:
			skipping = False
		out.append(r)
	rows = out
	for r in rows:
		if r.get("type") == "Section Break" and r.get("label") == "Tenders & Contracts":
			r.update(keep_closed=1, open_in_new_tab=0)
	# 2. the Purchase Dashboard (with the Control Tower in it) right under Home
	if not any(r.get("link_type") == "Workspace" and r.get("link_to") == "Purchase Dashboard" for r in rows) and \
			frappe.db.exists("Workspace", "Purchase Dashboard"):
		home = next((i for i, r in enumerate(rows) if r.get("type") == "Link" and r.get("link_type") == "Workspace" and r.get("link_to") == "Buying"), 0)
		rows.insert(home + 1, {"type": "Link", "label": "Dashboard", "link_type": "Workspace", "link_to": "Purchase Dashboard", "child": 0,
			"icon": "layout-dashboard", "collapsible": 1, "added": 1, "hidden": 0})
	# 3. the registers and the report inside Reports, first
	at = next((i for i, r in enumerate(rows) if r.get("type") == "Section Break" and r.get("label") == "Reports"), None)
	if at is not None:
		have = {(r.get("link_type"), r.get("link_to")) for r in rows}
		link = lambda label, lt, to: {"type": "Link", "label": label, "link_type": lt, "link_to": to, "child": 1, "collapsible": 1,
			"added": 1, "hidden": 0}
		add = [x for x in (link("PO Tracker (Control Tower)", "DocType", "BD Control Tower PO"),
			link("PR Register", "DocType", "BD Control Tower PR"), link("Control Tower Report", "Report", "BD Purchase Control Tower"))
			if (x["link_type"], x["link_to"]) not in have]
		rows[at + 1:at + 1] = add
	if rows == before:
		return False
	_save_customization("Buying", rows, user=None)
	frappe.clear_cache()
	frappe.db.commit()
	return True


def setup() -> dict:
	"""Doctypes, report and sidebar (no data): safe to run on any site."""
	for dt in ("bd_control_tower_po", "bd_control_tower_pr"):
		frappe.reload_doc("big_daddy_hospitality", "doctype", dt)
	frappe.reload_doc("big_daddy_hospitality", "report", "bd_purchase_control_tower")
	frappe.reload_doc("big_daddy_hospitality", "page", "purchase_control_tower")
	return {"sidebar": add_sidebar_links()}


def grant_company_access(company=POKER_DADDY["company"]) -> list[str]:
	"""Users limited to companies by User Permission who hold every other company get the new one too
	(purchase users set up for "all companies"). Approved by the client, 30 Nov 2026."""
	others = set(frappe.get_all("Company", filters={"name": ["!=", company]}, pluck="name"))
	by = {}
	for p in frappe.get_all("User Permission", filters={"allow": "Company"}, fields=["user", "for_value", "apply_to_all_doctypes"]):
		by.setdefault(p.user, {"companies": set(), "all": p.apply_to_all_doctypes})["companies"].add(p.for_value)
	done = []
	for user, v in by.items():
		if company in v["companies"] or not others <= v["companies"]:
			continue
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": company,
			"apply_to_all_doctypes": v["all"], "is_default": 0}).insert(ignore_permissions=True)
		done.append(user)
	frappe.db.commit()
	return done
