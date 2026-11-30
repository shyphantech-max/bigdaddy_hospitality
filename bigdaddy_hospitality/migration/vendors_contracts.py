"""Migrate the vendor list and the MDLR Group contract list into Procurement (client, 1 Dec 2026).

	bench --site <site> execute bigdaddy_hospitality.migration.vendors_contracts.run --kwargs "{'vendors': '...xlsx', 'contracts': '...xlsx', 'dry_run': 0}"

Vendors ("VENDORS LIST 20-11-26.xlsx") -> Suppliers: matched by name with the existing suppliers (no duplicates), else
created (approved, Registered). Category -> Supplier Group; GSTIN (checked; an invalid or already used one is left
out and reported); MSME No.; address -> Address; contact person / phone / e-mail -> Contact (primary). Excel error
cells (#ERROR!) are read as empty. Notes in brackets such as "(Cheque Not Issued)" go to the supplier's details.
Contracts ("Contract List - MDLR Group.xlsx") -> BD Vendor Contract:
  Tracker sheet: the unit contracts (contract no., category, contract by, period, items covered);
  Group sheet: group / corporate contracts (item, type, scope, in use, vendor used instead).
Re-runnable: suppliers matched by name, contracts by workbook row.
"""

import datetime
import re

import frappe
from frappe.utils import getdate

from bigdaddy_hospitality.migration.control_tower import _key, _norm_name

V_BATCH, C_BATCH = "VENDORS LIST 20-11-26.xlsx", "Contract List - MDLR Group.xlsx"
GROUP_FIX = {"repairs and maintance": "Repairs and Maintenance", "f&b": "F&B", "it": "IT", "capital goods": "Capital Goods"}
NOTE_WORDS = re.compile(r"\b(cheque|not|pending|issued|blocked|old|new|use|check|stop)\b", re.I)
PIN_RE = re.compile(r"\b(\d{3})\s?(\d{3})\b")


def _v(v):
	if v is None:
		return None
	if isinstance(v, float) and v.is_integer():
		v = int(v)
	s = re.sub(r"\s+", " ", str(v)).strip()
	return None if not s or s.startswith("#") or s in ("-", "N/A", "NA", "nil", "Nil") else s


def _date(v):
	if isinstance(v, datetime.datetime):
		return v.date()
	if isinstance(v, datetime.date):
		return v
	s = _v(v)
	if not s:
		return None
	for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d"):
		try:
			return datetime.datetime.strptime(s, fmt).date()
		except ValueError:
			pass
	return None


def _rows(path, sheet=None, header_at=None):
	import openpyxl

	wb = openpyxl.load_workbook(path, read_only=False, data_only=True)
	ws = wb[sheet] if sheet else wb.worksheets[0]
	rows = [(i, r) for i, r in enumerate(ws.iter_rows(values_only=True), start=1) if any(_v(x) for x in r)]
	if header_at is None:
		return rows
	# the real header row (the one that names the vendor column) wins over the hint: data starts below it
	head = next((i for i, r in rows if any(_v(x) and str(_v(x)).strip().lower() == "vendor name" for x in r)), None)
	return [(i, r) for i, r in rows if i > (head or header_at)]


def _split_name(raw):
	"""'Ashakiran Agencies (Cheque Not Issued)' -> ('Ashakiran Agencies', 'Cheque Not Issued')."""
	name, note = _norm_name(raw), None
	m = re.search(r"\(([^)]*)\)\s*$", name)
	if m and NOTE_WORDS.search(m.group(1)):
		name, note = name[:m.start()].strip(), m.group(1).strip()
	return name, note


def _group(cat):
	if not cat:
		return None
	name = GROUP_FIX.get(cat.strip().lower(), cat.strip().title() if cat.islower() or cat.isupper() else cat.strip())
	if not frappe.db.exists("Supplier Group", name):
		frappe.get_doc({"doctype": "Supplier Group", "supplier_group_name": name, "parent_supplier_group": "All Supplier Groups"}
			).insert(ignore_permissions=True)
	return name


def _gst_ok(g, supplier, problems, where):
	from bigdaddy_hospitality.overrides.gstin import normalise, parse

	g = normalise(g)
	if not g:
		return None
	info = parse(g)
	if not info.get("valid"):
		problems.append(f"{where}: GSTIN {g} is not valid ({info.get('error')}), left out")
		return None
	dup = frappe.db.get_value("Supplier", {"bd_gstin": g, "name": ["!=", supplier or ""]}, "name")
	if dup:
		problems.append(f"{where}: GSTIN {g} is already on supplier {dup}, left out")
		return None
	return g


def _address(supplier, name, text, gstin, state):
	if not text or frappe.db.exists("Dynamic Link", {"parenttype": "Address", "link_doctype": "Supplier", "link_name": supplier}):
		return None
	pin = PIN_RE.search(text)
	pincode = (pin.group(1) + pin.group(2)) if pin else None
	before = text[:pin.start()].rstrip(" ,.-") if pin else text
	parts = [p.strip() for p in before.split(",") if p.strip()]
	city = re.sub(r"[^A-Za-z .-]", "", parts[-1]).strip() if parts else ""
	if not city or len(city) > 40:
		city = state or "Goa"
	line1, line2 = text[:140], text[140:280] or None
	a = frappe.get_doc({"doctype": "Address", "address_title": name[:100], "address_type": "Billing", "address_line1": line1,
		"address_line2": line2, "city": city[:60], "state": state, "pincode": pincode, "country": "India", "is_primary_address": 1,
		"links": [{"link_doctype": "Supplier", "link_name": supplier}]})
	if gstin and a.meta.has_field("bd_gstin"):
		a.bd_gstin = gstin
	a.flags.ignore_mandatory = True
	a.insert(ignore_permissions=True)
	return a.name


def _contact(supplier, name, person, phones, email):
	if not (person or phones or email):
		return None
	if frappe.db.exists("Dynamic Link", {"parenttype": "Contact", "link_doctype": "Supplier", "link_name": supplier}):
		return None
	first = (person or name)[:100]
	c = frappe.get_doc({"doctype": "Contact", "first_name": first, "is_primary_contact": 1,
		"links": [{"link_doctype": "Supplier", "link_name": supplier}]})
	for i, p in enumerate(phones):
		c.append("phone_nos", {"phone": p, "is_primary_mobile_no": 1 if i == 0 else 0, "is_primary_phone": 1 if i == 0 else 0})
	if email:
		c.append("email_ids", {"email_id": email, "is_primary": 1})
	c.insert(ignore_permissions=True)
	return c.name


def setup_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({"Supplier": [
		dict(fieldname="bd_msme_no", label="MSME / Udyam No.", fieldtype="Data", insert_after="bd_pan"),
		dict(fieldname="bd_under_contract", label="Under Contract", fieldtype="Check", insert_after="bd_msme_no", read_only=1,
			description="Has an active vendor contract (BD Vendor Contract) or is marked so in the vendor list"),
	]}, update=True)
	frappe.reload_doc("big_daddy_hospitality", "doctype", "bd_vendor_contract")
	frappe.clear_cache(doctype="Supplier")


def import_vendors(path, problems, out):
	existing = {}
	for s in frappe.get_all("Supplier", fields=["name", "supplier_name"]):
		existing.setdefault(_key(s.supplier_name), s.name)
	for row_no, r in _rows(path, header_at=1):
		raw = _v(r[1])
		if not raw:
			continue
		w = f"Vendors row {row_no}"
		name, note = _split_name(raw)
		k = _key(name)
		cat, address, person = _v(r[2]), _v(r[3]), _v(r[4])
		phones = []
		for cell in (_v(r[5]), _v(r[6])):
			for ph in re.split(r"[/,;&]| or ", cell or ""):
				ph = re.sub(r"[^\d+]", "", ph)
				if not ph:
					continue
				if frappe.utils.validate_phone_number(ph) and 8 <= len(ph.lstrip("+")) <= 13:
					if ph not in phones:
						phones.append(ph)
				else:
					problems.append(f"{w}: phone {ph} is not valid, left out")
		email = None
		for e in re.split(r"[\s,;/]+", _v(r[7]) or ""):
			if e and frappe.utils.validate_email_address(e):
				email = e  # the first valid address of the cell
				break
		if _v(r[7]) and not email:
			problems.append(f"{w}: e-mail {_v(r[7])} is not valid, left out")
		gst_cell = _v(r[8])
		unregistered = bool(gst_cell and re.sub(r"[^A-Z]", "", gst_cell.upper()).startswith("UNREGISTERED"))
		if unregistered:
			gst_cell = None
		msme, contract = _v(r[9]), (_v(r[10]) or "").upper() == "YES"
		sup = existing.get(k)
		created = False
		if not sup:
			doc = frappe.get_doc({"doctype": "Supplier", "supplier_name": name, "supplier_type": "Company", "country": "India",
				"supplier_group": _group(cat) or "Local"})
			doc.insert(ignore_permissions=True)
			sup, created = doc.name, True
			existing[k] = sup
			out["suppliers_created"] += 1
		else:
			out["suppliers_matched"] += 1
		doc = frappe.get_doc("Supplier", sup)
		g = _gst_ok(gst_cell, sup, problems, w) if not doc.get("bd_gstin") else None
		changes = {}
		if cat and (created or doc.supplier_group in ("Local", "All Supplier Groups", None)):
			changes["supplier_group"] = _group(cat)
		if g:
			changes["bd_gstin"] = g
		elif unregistered and not doc.get("bd_gstin"):
			changes["bd_gst_category"] = "Unregistered"
		if msme and not doc.get("bd_msme_no"):
			changes["bd_msme_no"] = msme
		if contract:
			changes["bd_under_contract"] = 1
		if note and note not in (doc.supplier_details or ""):
			changes["supplier_details"] = ((doc.supplier_details or "") + f"\n{note} (vendor list)").strip()
		if changes:
			doc.update(changes)
			doc.flags.ignore_permissions = True
			doc.save()
		state = doc.get("bd_gst_state")
		if _address(sup, name, address, doc.get("bd_gstin"), state):
			out["addresses"] += 1
		if _contact(sup, name, person, phones, email):
			out["contacts"] += 1


def _supplier_for(raw, existing, out):
	name, _note = _split_name(raw)
	k = _key(name)
	if k in existing:
		return existing[k]
	doc = frappe.get_doc({"doctype": "Supplier", "supplier_name": name, "supplier_type": "Company", "country": "India",
		"supplier_group": "Local"}).insert(ignore_permissions=True)
	existing[k] = doc.name
	out["suppliers_created_for_contracts"] += 1
	return doc.name


def _upsert_contract(row_key, values):
	name = frappe.db.get_value("BD Vendor Contract", {"import_batch": C_BATCH, "source_row": row_key}, "name")
	doc = frappe.get_doc("BD Vendor Contract", name) if name else frappe.new_doc("BD Vendor Contract")
	doc.update(values)
	doc.import_batch, doc.source_row = C_BATCH, row_key
	doc.flags.ignore_permissions = True
	doc.save() if name else doc.insert()
	return doc


def import_contracts(path, problems, out):
	from bigdaddy_hospitality.migration.control_tower import _buyer, _users
	from bigdaddy_hospitality.procurement.naming import SHORT_FORMS

	by_code = {v: k for k, v in SHORT_FORMS.items()}
	existing = {}
	for s in frappe.get_all("Supplier", fields=["name", "supplier_name"]):
		existing.setdefault(_key(s.supplier_name), s.name)
	users = _users()
	for row_no, r in _rows(path, "Tracker", header_at=6):
		raw = _v(r[2])
		if not raw:
			continue
		no = _v(r[4])
		company = by_code.get((no or "").split("/")[0].upper())
		by = _v(r[5])
		_upsert_contract(f"Tracker {row_no}", {"supplier": _supplier_for(raw, existing, out), "contract_no": no, "company": company,
			"scope": "Unit", "category": _v(r[3]), "contract_by": by, "contract_by_user": _buyer(by, users) if by else None,
			"in_use": {"YES": "Yes", "NO": "No"}.get((_v(r[7]) or "").upper()), "valid_from": _date(r[8]), "valid_till": _date(r[9]),
			"items_covered": _v(r[11])})
		out["contracts_unit"] += 1
	for row_no, r in _rows(path, "Contract List - Group", header_at=2):
		raw = _v(r[2])
		if not raw:
			continue
		scope = (_v(r[5]) or "Group")
		in_use = {"YES": "Yes", "NO": "No"}.get((_v(r[6]) or "").upper())
		other = _v(r[7])
		_upsert_contract(f"Group {row_no}", {"supplier": _supplier_for(raw, existing, out), "contract_no": None, "company": None,
			"scope": "Group" if scope.lower() == "group" else "Corporate", "items_covered": _v(r[3]), "contract_type": _v(r[4]),
			"category": _v(r[4]), "in_use": in_use, "alternate_vendor": other if in_use == "No" else None,
			"remarks": None if in_use == "No" else other, "valid_from": None, "valid_till": None})
		out["contracts_group"] += 1
	# suppliers with a live contract
	for s in frappe.get_all("BD Vendor Contract", filters={"status": ["in", ["Active", "Expiring Soon"]]}, pluck="supplier", distinct=True):
		frappe.db.set_value("Supplier", s, "bd_under_contract", 1, update_modified=False)


def run(vendors: str, contracts: str, dry_run: int = 1) -> dict:
	frappe.set_user("Administrator")
	setup_fields()
	frappe.db.commit()
	import bigdaddy_hospitality.procurement.suppliers as SP

	saved_notify, SP.notify_new = SP.notify_new, (lambda *a, **k: None)
	saved_enqueue, frappe.enqueue = frappe.enqueue, (lambda *a, **k: None)
	out = {"suppliers_created": 0, "suppliers_matched": 0, "addresses": 0, "contacts": 0, "contracts_unit": 0, "contracts_group": 0,
		"suppliers_created_for_contracts": 0, "suppliers_before": frappe.db.count("Supplier")}
	problems = []
	try:
		import_vendors(vendors, problems, out)
		import_contracts(contracts, problems, out)
		if int(dry_run):
			frappe.db.rollback()
		else:
			frappe.db.commit()
	except Exception:
		frappe.db.rollback()
		raise
	finally:
		SP.notify_new, frappe.enqueue = saved_notify, saved_enqueue
	out["dry_run"] = int(dry_run)
	out["problems"] = problems
	return out


def setup_sidebar() -> bool:
	"""Procurement sidebar: "Vendor Contract" in Tenders & Contracts, after Rate Contract."""
	from frappe.desk.doctype.custom_sidebar.custom_sidebar import _save_customization, layer_arrangement

	if not frappe.db.exists("Sidebar", "Buying") or not frappe.db.exists("DocType", "BD Vendor Contract"):
		return False
	rows = layer_arrangement("Buying", None)
	if any(r.get("link_to") == "BD Vendor Contract" for r in rows):
		return False
	at = next((i for i, r in enumerate(rows) if r.get("link_to") == "BD Rate Contract"), None)
	if at is None:
		return False
	rows.insert(at + 1, {"type": "Link", "label": "Vendor Contract", "link_type": "DocType", "link_to": "BD Vendor Contract", "child": 1,
		"collapsible": 1, "added": 1, "hidden": 0})
	_save_customization("Buying", rows, user=None)
	frappe.clear_cache()
	frappe.db.commit()
	return True
