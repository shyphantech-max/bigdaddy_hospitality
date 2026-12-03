"""Big Daddy reports in ERPNext's Inventory (Stock) sidebar, under Reports.

Added through the site's own sidebar layer (Custom Sidebar), the same thing "Customize sidebar" in
the desk saves, so ERPNext's shipped sidebar file is never edited. Create-only and idempotent.
    bench --site <site> execute bigdaddy_hospitality.setup.inventory_links.add_inventory_report_links
"""

import frappe

MODULE = "Stock"
LINKS = [("Issue Register", "BD Issue Register")]


def add_inventory_report_links():
	from frappe.desk.doctype.custom_sidebar.custom_sidebar import _save_customization, layer_arrangement

	if not frappe.db.exists("Sidebar", MODULE):
		return []
	rows = layer_arrangement(MODULE, None)
	have = {(r.get("link_type"), r.get("link_to")) for r in rows}
	added = []
	for label, report in LINKS:
		if ("Report", report) in have or not frappe.db.exists("Report", report):
			continue
		pos, in_reports = len(rows), False
		for n, r in enumerate(rows):
			if r.get("type") == "Section Break":
				if in_reports:
					pos = n
					break
				in_reports = r.get("label") == "Reports"
		rows.insert(pos, {"type": "Link", "label": label, "link_type": "Report", "link_to": report,
			"child": 1, "icon": "file-text", "added": 1, "hidden": 0})
		added.append(report)
	if added:
		_save_customization(MODULE, rows, user=None)
		frappe.db.commit()
	return added


SIDEBAR_LABELS = {"Material Request": "Purchase Requisition"}  # client request 27 Nov 2026


def rename_sidebar_links() -> list[str]:
	"""Relabel sidebar links (e.g. Material Request -> Purchase Requisition) in every sidebar, site layer only."""
	from frappe.desk.doctype.custom_sidebar.custom_sidebar import _save_customization, layer_arrangement

	changed = []
	for module in frappe.get_all("Sidebar", pluck="name"):
		if not frappe.db.exists("Module Def", module):
			continue  # the site layer works per module (e.g. the app's own "Big Daddy" sidebar is not one)
		rows = layer_arrangement(module, None)
		dirty = False
		for r in rows:
			new = SIDEBAR_LABELS.get(r.get("link_to")) if r.get("link_type") == "DocType" else None
			if new and r.get("label") != new:
				r["label"] = new
				dirty = True
		if dirty:
			_save_customization(module, rows, user=None)
			changed.append(module)
	if changed:
		frappe.clear_cache()
		frappe.db.commit()
	return changed


def add_location_link() -> bool:
	"""'Company Locations (GSTIN)' (BD Location) right after Company in the Setup sidebar, site layer only."""
	from frappe.desk.doctype.custom_sidebar.custom_sidebar import _save_customization, layer_arrangement

	module = "Setup"
	if not (frappe.db.exists("Sidebar", module) and frappe.db.exists("Module Def", module)
			and frappe.db.exists("DocType", "BD Location")):
		return False
	rows = layer_arrangement(module, None)
	if any(r.get("link_to") == "BD Location" for r in rows):
		return False
	at = next((i for i, r in enumerate(rows) if r.get("link_type") == "DocType" and r.get("link_to") == "Company"), None)
	if at is None:
		return False
	company = rows[at]
	rows.insert(at + 1, {"type": "Link", "label": "Company Locations (GSTIN)", "link_type": "DocType",
		"link_to": "BD Location", "child": company.get("child", 0), "icon": "map-pin", "added": 1, "hidden": 0})
	_save_customization(module, rows, user=None)
	frappe.clear_cache()
	frappe.db.commit()
	return True


# Modules whose sidebar "Home" (the Big Daddy home screen) already shows the dashboard figures and charts, so the
# separate "Dashboard" link is a duplicate. Client request 27 Nov 2026.
HIDE_DASHBOARD_LINK = ("Buying",)


def hide_duplicate_dashboard_links() -> list[str]:
	"""Hide the standard 'Dashboard' link in these sidebars (site layer only; the dashboard itself is untouched)."""
	from frappe.desk.doctype.custom_sidebar.custom_sidebar import _save_customization, layer_arrangement

	changed = []
	for module in HIDE_DASHBOARD_LINK:
		if not (frappe.db.exists("Sidebar", module) and frappe.db.exists("Module Def", module)):
			continue
		rows = layer_arrangement(module, None)
		dirty = False
		for r in rows:
			if r.get("link_type") == "Dashboard" and not r.get("hidden"):
				r["hidden"] = 1
				dirty = True
		if dirty:
			_save_customization(module, rows, user=None)
			changed.append(module)
	if changed:
		frappe.clear_cache()
		frappe.db.commit()
	return changed


# Sidebar header titles shown to users (the module, workspace and its /desk/<route> stay the same).
SIDEBAR_TITLES = {"Buying": "Procurement", "Stock": "Stores"}


def rename_sidebar_titles() -> list[str]:
	"""Written straight to the record (no file export on developer-mode sites); re-applied after every migrate
	because the standard sidebars are synced from the apps."""
	changed = []
	for name, title in SIDEBAR_TITLES.items():
		if frappe.db.exists("Sidebar", name) and frappe.db.get_value("Sidebar", name, "title") != title:
			frappe.db.set_value("Sidebar", name, "title", title, update_modified=False)
			changed.append(name)
	if changed:
		frappe.clear_cache()
		frappe.db.commit()
	return changed


def add_comparison_link() -> bool:
	"""'Quotation Comparison' right after Supplier Quotation in the Buying (Procurement) sidebar, site layer only."""
	from frappe.desk.doctype.custom_sidebar.custom_sidebar import _save_customization, layer_arrangement

	module = "Buying"
	if not (frappe.db.exists("Sidebar", module) and frappe.db.exists("DocType", "BD Quotation Comparison")):
		return False
	rows = layer_arrangement(module, None)
	if any(r.get("link_to") == "BD Quotation Comparison" for r in rows):
		return False
	at = next((i for i, r in enumerate(rows) if r.get("link_type") == "DocType" and r.get("link_to") == "Supplier Quotation"), None)
	if at is None:
		return False
	rows.insert(at + 1, {"type": "Link", "label": "Quotation Comparison", "link_type": "DocType",
		"link_to": "BD Quotation Comparison", "child": rows[at].get("child", 0), "icon": "scale", "added": 1, "hidden": 0})
	_save_customization(module, rows, user=None)
	frappe.clear_cache()
	frappe.db.commit()
	return True


def arrange_procurement_sidebar() -> bool:
	"""Procurement (Buying) sidebar: Supplier under Setup; a "Tenders & Contracts" group (E-Tender, Rate Contract)
	before Reports. Site layer only; re-runnable."""
	from frappe.desk.doctype.custom_sidebar.custom_sidebar import _save_customization, layer_arrangement

	module = "Buying"
	if not frappe.db.exists("Sidebar", module):
		return False
	rows = layer_arrangement(module, None)
	before = [dict(r) for r in rows]

	def is_link(r, target):
		return r.get("type") == "Link" and r.get("link_type") == "DocType" and r.get("link_to") == target

	# Supplier: out of the top level, first entry under Setup
	sup = next((r for r in rows if is_link(r, "Supplier")), None)
	if sup and not sup.get("child"):
		rows.remove(sup)
		setup_at = next((i for i, r in enumerate(rows) if r.get("type") == "Section Break" and r.get("label") == "Setup"), None)
		if setup_at is not None:
			sup = dict(sup, child=1, icon=None)
			rows.insert(setup_at + 1, sup)
	# Tenders & Contracts group before Reports
	if not any(r.get("type") == "Section Break" and r.get("label") == "Tenders & Contracts" for r in rows):
		rep_at = next((i for i, r in enumerate(rows) if r.get("type") == "Section Break" and r.get("label") == "Reports"), len(rows))
		group = [{"type": "Section Break", "label": "Tenders & Contracts", "link_type": "DocType", "child": 0, "icon": "gavel",
				"collapsible": 1, "indent": 1, "added": 1, "hidden": 0},
			{"type": "Link", "label": "E-Tender", "link_type": "DocType", "link_to": "BD Tender", "child": 1, "collapsible": 1,
				"added": 1, "hidden": 0},
			{"type": "Link", "label": "Rate Contract", "link_type": "DocType", "link_to": "BD Rate Contract", "child": 1,
				"collapsible": 1, "added": 1, "hidden": 0}]
		rows[rep_at:rep_at] = group
	if rows == before:
		return False
	_save_customization(module, rows, user=None)
	frappe.clear_cache()
	frappe.db.commit()
	return True
