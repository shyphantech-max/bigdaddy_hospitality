"""GSTIN on Customer: validate it and fill what the number itself tells us. No outside service.

A GSTIN is 2-digit state code + PAN (10) + entity no. + 'Z' + check character. From it we fill:
GST state and state code, PAN, GST category, customer type (from the PAN's 4th letter), supply type
(intra-state CGST+SGST vs inter-state IGST, against the casino's home state, Goa) and Tax ID, which
the invoice prints already use. Legal name and address are not in the number and stay manual.
"""

import re

import frappe
from frappe import _

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
HOME_STATE_CODE = "30"  # Goa; override with site config key bd_home_state_code

STATES = {
	"01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
	"05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh",
	"10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur",
	"15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
	"20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
	"25": "Daman and Diu", "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra",
	"28": "Andhra Pradesh (Old)", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala",
	"33": "Tamil Nadu", "34": "Puducherry", "35": "Andaman and Nicobar Islands", "36": "Telangana",
	"37": "Andhra Pradesh", "38": "Ladakh", "97": "Other Territory", "99": "Centre Jurisdiction",
}
PAN_HOLDER = {  # 4th letter of the PAN -> (holder type, ERPNext customer_type)
	"P": ("Individual", "Individual"), "C": ("Company", "Company"), "F": ("Firm / LLP", "Partnership"),
	"H": ("Hindu Undivided Family", "Individual"), "A": ("Association of Persons", "Company"),
	"B": ("Body of Individuals", "Company"), "T": ("Trust", "Company"), "L": ("Local Authority", "Company"),
	"J": ("Artificial Juridical Person", "Company"), "G": ("Government", "Company"),
}
FORMATS = [  # pattern, GST category, has PAN
	(re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"), "Registered Regular", True),
	(re.compile(r"^[0-9]{4}[A-Z]{3}[0-9]{5}[UO]N[0-9A-Z]$"), "UIN Holders", False),
	(re.compile(r"^9917[A-Z]{3}[0-9]{5}OS[0-9A-Z]$"), "Overseas", False),
	(re.compile(r"^[0-9]{2}[A-Z]{4}[0-9]{5}[A-Z][0-9A-Z]Z[0-9A-Z]$"), "Tax Deductor", False),
]
KEEP_CATEGORIES = {"Registered Composition", "SEZ", "Deemed Export", "Tax Collector"}  # set by hand


def normalise(gstin: str | None) -> str:
	return re.sub(r"[^0-9A-Za-z]", "", gstin or "").upper()


def check_char(first14: str) -> str:
	total = 0
	for i, ch in enumerate(first14):
		v = CHARS.index(ch) * (2 if i % 2 else 1)
		total += v // 36 + v % 36
	return CHARS[(36 - total % 36) % 36]


def home_state_code() -> str:
	return str(frappe.conf.get("bd_home_state_code") or HOME_STATE_CODE).zfill(2)


@frappe.whitelist()
def parse(gstin: str) -> dict:
	"""What a GSTIN says about its holder, or why it is not valid."""
	g = normalise(gstin)
	out = {"gstin": g, "valid": False}
	if len(g) != 15:
		out["error"] = _("A GSTIN has 15 characters; this one has {0}.").format(len(g))
		return out
	fmt = next((f for f in FORMATS if f[0].match(g)), None)
	if not fmt:
		out["error"] = _("{0} is not in GSTIN format (2-digit state code, 10-character PAN, entity number, Z, check character).").format(g)
		return out
	expected = check_char(g[:14])
	if g[14] != expected:
		out["error"] = _("{0} is not a valid GSTIN: the last character should be {1}. Please re-check the number for a typo.").format(g, expected)
		return out
	code = g[:2]
	state = STATES.get(code)
	if fmt[1] == "Registered Regular" and not state:
		out["error"] = _("{0} starts with {1}, which is not a GST state code.").format(g, code)
		return out
	out.update(valid=True, category=fmt[1], state_code=code if state else "", state=state or "")
	if fmt[2]:
		pan = g[2:12]
		holder, ctype = PAN_HOLDER.get(pan[3], ("Other", None))
		out.update(pan=pan, holder=holder, customer_type=ctype)
	if state:
		intra = code == home_state_code()
		out["supply_type"] = _("Intra-State (CGST + SGST)") if intra else _("Inter-State (IGST)")
	return out


PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
TYPE_FIELD = {"Customer": "customer_type", "Supplier": "supplier_type"}
CONTACT_FIELD = {"Customer": "customer_primary_contact", "Supplier": "supplier_primary_contact"}
ADDRESS_FIELD = {"Customer": "customer_primary_address", "Supplier": "supplier_primary_address"}


def party_validate(doc, method=None):
	"""Customer / Supplier: validate GSTIN or PAN and fill what the GSTIN encodes."""
	g = normalise(doc.get("bd_gstin"))
	old = doc.get_doc_before_save()
	old_g = normalise(old.get("bd_gstin")) if old else ""
	doc.bd_gstin = g or None
	if not g:
		for f in ("bd_gst_state", "bd_gst_state_code", "bd_gst_supply_type"):
			doc.set(f, None)
		if old_g and normalise(doc.get("bd_pan")) == old_g[2:12]:
			doc.bd_pan = None  # PAN came from the removed GSTIN
		if old_g and normalise(doc.tax_id) == old_g:
			doc.tax_id = None
		if doc.get("bd_gst_category") not in ("Overseas", "Unregistered"):
			doc.bd_gst_category = "Unregistered"
		pan = normalise(doc.get("bd_pan"))
		doc.bd_pan = pan or None
		if pan and not PAN_RE.match(pan):
			frappe.throw(_("{0} is not a valid PAN (5 letters, 4 digits, 1 letter).").format(pan), title=_("Invalid PAN"))
		return

	info = parse(g)
	if not info["valid"]:
		frappe.throw(info["error"], title=_("Invalid GSTIN"))
	dup = frappe.db.get_value(doc.doctype, {"bd_gstin": g, "name": ["!=", doc.name]}, "name")
	if dup:
		frappe.throw(_("GSTIN {0} is already on {1} {2}. Open that record instead of creating a duplicate.").format(
			g, _(doc.doctype).lower(), frappe.utils.get_link_to_form(doc.doctype, dup)), title=_("Duplicate GSTIN"))

	changed = g != old_g
	doc.bd_gst_state = info.get("state") or None
	doc.bd_gst_state_code = info.get("state_code") or None
	if info.get("pan"):
		doc.bd_pan = info["pan"]
	doc.bd_gst_supply_type = info.get("supply_type") or None
	if changed or not doc.get("bd_gst_category") or doc.bd_gst_category == "Unregistered":
		if doc.get("bd_gst_category") not in KEEP_CATEGORIES:
			doc.bd_gst_category = info["category"]
	if changed or not doc.tax_id:
		doc.tax_id = g
	if changed and info.get("customer_type"):
		doc.set(TYPE_FIELD[doc.doctype], info["customer_type"])



def party_on_update(doc, method=None):
	"""Push designation/department to the primary contact and the GST state to the primary address."""
	contact = doc.get(CONTACT_FIELD[doc.doctype])
	if contact and (doc.get("bd_contact_designation") or doc.get("bd_contact_department")):
		cur = frappe.db.get_value("Contact", contact, ["designation", "department"], as_dict=True) or {}
		vals = {f: doc.get(src) for f, src in (("designation", "bd_contact_designation"),
			("department", "bd_contact_department")) if doc.get(src) and doc.get(src) != cur.get(f)}
		if vals:
			frappe.db.set_value("Contact", contact, vals)
	address = doc.get(ADDRESS_FIELD[doc.doctype])
	if address and doc.get("bd_gst_state"):
		a = frappe.db.get_value("Address", address, ["state", "country"], as_dict=True) or {}
		vals = {}
		if not a.get("state"):
			vals["state"] = doc.bd_gst_state
		if not a.get("country") and doc.get("bd_gst_state_code") not in (None, "", "97", "99"):
			vals["country"] = "India"
		if vals:
			frappe.db.set_value("Address", address, vals)


# kept for any existing hook path
customer_validate = party_validate
