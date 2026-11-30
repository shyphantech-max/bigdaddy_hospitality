"""Live updates without a page refresh (client, 30 Nov 2026).

Frappe pushes new notifications and document changes over socket.io. Where that connection is not available
(e.g. the site opened through a tunnel that only forwards the web port), bd_live.js asks here every ~20 seconds:
new notifications for the signed-in user (shown as a large pop-up and on the bell), the unread count, and whether
the open document was changed by someone else.
"""

import frappe
from frappe.utils import cint, get_datetime, now_datetime, strip_html


@frappe.whitelist()
def poll(since: str | None = None, doctype: str | None = None, name: str | None = None, modified: str | None = None) -> dict:
	user = frappe.session.user
	if user == "Guest":
		return {}
	now = now_datetime()
	out = {"now": str(now), "unread": frappe.db.count("Notification Log", {"for_user": user, "read": 0}), "new": []}
	if since:
		rows = frappe.get_all("Notification Log", filters={"for_user": user, "creation": [">", get_datetime(since)]},
			fields=["name", "title", "subject", "type", "document_type", "document_name", "from_user", "creation", "read", "link"],
			order_by="creation desc", limit=5)
		for r in rows:
			out["new"].append({"name": r.name, "subject": strip_html(r.title or r.subject or "")[:300], "type": r.type,
				"doctype": r.document_type, "docname": r.document_name, "from_user": r.from_user,
				"creation": str(r.creation), "link": r.link})
	if doctype and name and modified and frappe.db.exists(doctype, name):
		row = frappe.db.get_value(doctype, name, ["modified", "modified_by"], as_dict=True)
		if row and get_datetime(row.modified) > get_datetime(modified) and row.modified_by != user:
			out["doc_changed"] = {"modified": str(row.modified), "by": frappe.utils.get_fullname(row.modified_by)}
	return out


@frappe.whitelist(methods=["POST"])
def mark_read(name: str) -> int:
	if frappe.db.get_value("Notification Log", name, "for_user") != frappe.session.user:
		raise frappe.PermissionError
	frappe.db.set_value("Notification Log", name, "read", 1, update_modified=False)
	return cint(frappe.db.count("Notification Log", {"for_user": frappe.session.user, "read": 0}))
