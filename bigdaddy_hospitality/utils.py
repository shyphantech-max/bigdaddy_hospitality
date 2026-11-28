import pyqrcode


def qr_data_uri(text: str, scale: int = 5) -> str:
	"""PNG data URI for print formats: {{ qr_data_uri(doc.pass_code) }}"""
	code = pyqrcode.create(str(text or ""), error="M")
	return "data:image/png;base64," + code.png_as_base64_str(scale=scale, quiet_zone=2)


def bd_address(doctype: str, name: str | None, address: str | None = None) -> str:
	"""Full formatted address (HTML) for print formats: the given Address, else the party's / company's
	default address. Empty string when none is on file.  {{ bd_address("Company", doc.company) }}"""
	import frappe
	from frappe.contacts.doctype.address.address import get_address_display, get_company_address, get_default_address

	if not address and name:
		if doctype == "Company":
			address = get_company_address(name).get("company_address")
		else:
			address = get_default_address(doctype, name)
	if not address or not frappe.db.exists("Address", address):
		return ""
	return get_address_display(address) or ""


def bd_party_tax_ids(doctype: str, name: str | None) -> dict:
	"""GSTIN and PAN of a supplier / customer for print formats."""
	import frappe

	if not name or doctype not in ("Supplier", "Customer"):
		return {}
	return frappe.db.get_value(doctype, name, ["tax_id", "bd_gstin", "bd_pan"], as_dict=True) or {}
