"""In-app (and email, when an outgoing account exists) notifications via Frappe's Notification Log."""

import frappe
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification


def users_with_roles(*roles: str) -> list[str]:
	users = frappe.get_all("Has Role", {"role": ["in", roles], "parenttype": "User"}, pluck="parent", distinct=True)
	return [u for u in users if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]


def notify(users, subject: str, doc, message: str = ""):
	users = sorted({u for u in users or [] if u and u not in ("Administrator", "Guest")})
	if not users:
		return
	enqueue_create_notification(
		users,
		{
			"type": "Alert",
			"document_type": doc.doctype,
			"document_name": doc.name,
			"subject": subject,
			"email_content": message or subject,
			"from_user": frappe.session.user,
		},
	)
