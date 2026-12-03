app_name = "bigdaddy_hospitality"
app_title = "Big Daddy"
app_publisher = "Vikas Saroj"
app_description = "Hospitality, F&B and guest-package extensions on ERPNext for Big Daddy Casino, Goa"
app_email = "fazalmahfooz@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "bigdaddy_hospitality",
# 		"logo": "/assets/bigdaddy_hospitality/logo.png",
# 		"title": "Big Daddy Hospitality",
# 		"route": "/bigdaddy_hospitality",
# 		"has_permission": "bigdaddy_hospitality.api.permission.has_app_permission",
# 	}
# ]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `bigdaddy_hospitality/dock/bigdaddy_hospitality/bigdaddy_hospitality.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/bigdaddy_hospitality/css/bigdaddy_hospitality.css"
# app_include_js = "/assets/bigdaddy_hospitality/js/bigdaddy_hospitality.js"

# include js, css files in header of web template
# web_include_css = "/assets/bigdaddy_hospitality/css/bigdaddy_hospitality.css"
# web_include_js = "/assets/bigdaddy_hospitality/js/bigdaddy_hospitality.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "bigdaddy_hospitality/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "bigdaddy_hospitality/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "bigdaddy_hospitality.utils.jinja_methods",
# 	"filters": "bigdaddy_hospitality.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "bigdaddy_hospitality.install.before_install"
# after_install = "bigdaddy_hospitality.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "bigdaddy_hospitality.uninstall.before_uninstall"
# after_uninstall = "bigdaddy_hospitality.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "bigdaddy_hospitality.utils.before_app_install"
# after_app_install = "bigdaddy_hospitality.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "bigdaddy_hospitality.utils.before_app_uninstall"
# after_app_uninstall = "bigdaddy_hospitality.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "bigdaddy_hospitality.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "bigdaddy_hospitality.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "bigdaddy_hospitality.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["bigdaddy_hospitality.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"bigdaddy_hospitality.tasks.all"
# 	],
# 	"daily": [
# 		"bigdaddy_hospitality.tasks.daily"
# 	],
# 	"hourly": [
# 		"bigdaddy_hospitality.tasks.hourly"
# 	],
# 	"weekly": [
# 		"bigdaddy_hospitality.tasks.weekly"
# 	],
# 	"monthly": [
# 		"bigdaddy_hospitality.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "bigdaddy_hospitality.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "bigdaddy_hospitality.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "bigdaddy_hospitality.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "bigdaddy_hospitality.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["bigdaddy_hospitality.utils.before_request"]
# after_request = ["bigdaddy_hospitality.utils.after_request"]

# Job Events
# ----------
# before_job = ["bigdaddy_hospitality.utils.before_job"]
# after_job = ["bigdaddy_hospitality.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"bigdaddy_hospitality.auth.validate"
# ]

# on_social_login = "bigdaddy_hospitality.auth.on_social_login"

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


# ---------------------------------------------------------------------------------------------
# Big Daddy configuration
# ---------------------------------------------------------------------------------------------

required_apps = ["erpnext"]

app_logo_url = "/assets/bigdaddy_hospitality/images/bd-emblem.png"
app_home = "/desk/guest-pass"

add_to_apps_screen = [
	{
		"name": app_name,
		"logo": "/assets/bigdaddy_hospitality/images/bd-emblem.png",
		"title": "Big Daddy",
		"route": app_home,
		"sequence_id": 0,
	}
]

# Brand theme (desk) and branded login / web pages
app_include_css = ["bigdaddy_theme.bundle.css"]
# plain static file (no build step); bump ?v= when it changes so browsers fetch the new copy
app_include_js = [
	"/assets/bigdaddy_hospitality/js/bd_home.js?v=86",
	"/assets/bigdaddy_hospitality/js/bd_item_tax.js?v=2",
	"/assets/bigdaddy_hospitality/js/bd_print_fix.js?v=3",
	"/assets/bigdaddy_hospitality/js/bd_composer.js?v=12",  # e-mail composer without Email Account access
	"/assets/bigdaddy_hospitality/js/bd_assign.js?v=4",  # Assign on procurement docs: Purchase Head / Manager
]
web_include_css = ["bigdaddy_login.bundle.css"]
web_include_js = ["bigdaddy_login.bundle.js"]

website_context = {
	"favicon": "/assets/bigdaddy_hospitality/images/bd-favicon.png",
	"splash_image": "/assets/bigdaddy_hospitality/images/bd-emblem.png",
}

before_install = "bigdaddy_hospitality.setup.install.before_install"
after_install = "bigdaddy_hospitality.setup.install.after_install"
after_migrate = "bigdaddy_hospitality.setup.install.after_migrate"

doctype_js = {
	"Material Request": "public/js/material_request.js",
	"Stock Entry": "public/js/stock_entry.js",
	"Customer": "public/js/party_gst.js",
	"Supplier": "public/js/party_gst.js",
	"Purchase Order": "public/js/purchase_order.js",
	"Purchase Receipt": "public/js/purchase_receipt.js",
	"Purchase Invoice": "public/js/purchase_invoice.js",
}

doc_events = {
	"Material Request": {
		"validate": "bigdaddy_hospitality.overrides.material_request.validate",
		"on_submit": "bigdaddy_hospitality.overrides.material_request.on_submit",
		"on_cancel": "bigdaddy_hospitality.overrides.material_request.on_cancel",
		"on_update_after_submit": "bigdaddy_hospitality.overrides.material_request.on_update_after_submit",
	},
	"Stock Entry": {
		"validate": "bigdaddy_hospitality.overrides.stock_entry.validate",
		# runs after ERPNext's own on_submit/on_cancel hook has updated the indent's issued qty
		"on_submit": "bigdaddy_hospitality.overrides.stock_entry.on_submit",
		"on_cancel": "bigdaddy_hospitality.overrides.stock_entry.on_cancel",
	},
	"Item Tax Template": {
		"validate": "bigdaddy_hospitality.overrides.taxes.item_tax_template_validate",
	},
	"Customer": {
		"validate": "bigdaddy_hospitality.overrides.gstin.party_validate",
		"on_update": "bigdaddy_hospitality.overrides.gstin.party_on_update",
	},
	"Supplier": {
		"validate": "bigdaddy_hospitality.overrides.gstin.party_validate",
		"on_update": "bigdaddy_hospitality.overrides.gstin.party_on_update",
	},
	"Sales Invoice": {
		"before_submit": "bigdaddy_hospitality.overrides.taxes.block_unapproved_vat",
	},
	"Purchase Invoice": {
		"before_submit": "bigdaddy_hospitality.overrides.taxes.block_unapproved_vat",
	},
}

# Tax %, Tax Amt and Total incl. Tax on every item line (display only)
for _dt in ("Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice",
		"Material Request", "Supplier Quotation", "Purchase Order", "Purchase Receipt", "Purchase Invoice"):
	_ev = doc_events.setdefault(_dt, {})
	_prev = _ev.get("validate")
	_ev["validate"] = ([_prev] if isinstance(_prev, str) else (_prev or [])) + [
		"bigdaddy_hospitality.overrides.line_tax.set_line_tax"
	]

# Reference, department, TDS/TCS and receipt-supplier fallback on the buying documents
for _dt in ("Purchase Order", "Purchase Receipt", "Purchase Invoice"):
	_ev = doc_events.setdefault(_dt, {})
	for _event, _fn in (("before_validate", "before_validate"), ("validate", "validate")):
		_prev = _ev.get(_event)
		_ev[_event] = ([_prev] if isinstance(_prev, str) else (_prev or [])) + [
			f"bigdaddy_hospitality.overrides.purchase.{_fn}"
		]
doc_events["Purchase Receipt"]["validate"].append("bigdaddy_hospitality.overrides.receipt.validate")
doc_events["Purchase Receipt"]["on_submit"] = "bigdaddy_hospitality.overrides.receipt.on_submit"
doc_events["Purchase Receipt"]["on_cancel"] = "bigdaddy_hospitality.overrides.receipt.on_cancel"
doc_events["Purchase Order"]["on_update"] = "bigdaddy_hospitality.overrides.purchase.po_on_update"
doc_events["Purchase Order"]["on_submit"] = "bigdaddy_hospitality.overrides.purchase.po_on_submit"

# PDFs: route base get_pdf to Frappe's Chrome engine when wkhtmltopdf can't be used (see pdf.py)
before_request = ["bigdaddy_hospitality.pdf.apply"]
before_job = ["bigdaddy_hospitality.pdf.apply"]

jinja = {"methods": ["bigdaddy_hospitality.utils.qr_data_uri", "bigdaddy_hospitality.utils.bd_address",
	"bigdaddy_hospitality.utils.bd_party_tax_ids"]}

scheduler_events = {"daily": ["bigdaddy_hospitality.tasks.expire_guest_passes"]}

# ---- Big Daddy procurement controls -------------------------------------------------------------------
# Every handler below is a no-op until "BD Procurement Settings > Enabled" is ticked on the site, so this
# block is safe on sites where the procurement setup has not been applied (the code is shared by all sites).
_P = "bigdaddy_hospitality.procurement"


def _bd_add(doctype, event, fn):
	ev = doc_events.setdefault(doctype, {})
	prev = ev.get(event)
	ev[event] = ([prev] if isinstance(prev, str) else list(prev or [])) + [fn]


for _dt in ("Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order", "Purchase Receipt",
		"Stock Entry", "BD Quotation Comparison", "BD Tender", "BD Procurement Task"):
	_bd_add(_dt, "before_naming", f"{_P}.naming.before_naming")
for _dt in ("Material Request", "Request for Quotation", "Supplier Quotation", "Purchase Order", "Purchase Receipt",
		"Stock Entry", "BD Quotation Comparison", "BD Tender"):
	_bd_add(_dt, "validate", f"{_P}.context.apply_location")
_bd_add("Material Request", "validate", f"{_P}.requisition.validate")
_bd_add("Material Request", "on_update", f"{_P}.requisition.on_update")
_bd_add("Material Request", "on_submit", f"{_P}.requisition.on_submit")
_bd_add("Request for Quotation", "validate", f"{_P}.sourcing.rfq_validate")
_bd_add("Request for Quotation", "on_submit", f"{_P}.sourcing.rfq_on_submit")
_bd_add("Supplier Quotation", "validate", f"{_P}.sourcing.sq_validate")
_bd_add("Supplier Quotation", "on_submit", f"{_P}.sourcing.sq_on_submit")
_bd_add("Supplier", "validate", f"{_P}.sourcing.supplier_validate")
_bd_add("Purchase Order", "validate", f"{_P}.sourcing.po_validate")
_bd_add("Purchase Order", "on_submit", f"{_P}.sourcing.po_on_submit")
_bd_add("Purchase Order", "on_cancel", f"{_P}.sourcing.po_on_cancel")
_bd_add("*", "on_trash", f"{_P}.audit.on_trash")
for _dt in ("Custom Field", "Property Setter", "Workflow", "Workflow State", "Workflow Action Master", "Print Format",
		"Client Script", "Server Script", "Custom DocPerm", "Role", "Role Profile", "Document Naming Rule",
		"BD Procurement Settings", "Letter Head", "Notification", "Email Template", "Number Card", "Dashboard Chart",
		"Workspace", "Report"):
	_bd_add(_dt, "validate", f"{_P}.audit.protect_config")
for _dt in ("Version", "Activity Log", "Access Log"):
	_bd_add(_dt, "validate", f"{_P}.audit.protect_logs")

naming_series_variables = {"BDCO": f"{_P}.naming.parse_bdco", "BDFY": f"{_P}.naming.parse_bdfy",
	"BDSF": f"{_P}.naming.parse_bdsf"}  # BDSF: company short form (Purchase Requisition numbers)
permission_query_conditions = {
	"Material Request": f"{_P}.requisition.mr_conditions",
	"BD Procurement Task": f"{_P}.assignment.task_conditions",
}
has_permission = {
	"Material Request": f"{_P}.requisition.mr_has_permission",
	"BD Procurement Task": f"{_P}.assignment.task_has_permission",
}
boot_session = f"{_P}.context.boot_session"
scheduler_events.setdefault("hourly", []).append(f"{_P}.approval.escalate_urgent")
scheduler_events.setdefault("daily", []).append(f"{_P}.assignment.mark_overdue")
after_migrate = [after_migrate, f"{_P}.setup.after_migrate"]
app_include_js.append("/assets/bigdaddy_hospitality/js/bd_procurement.js?v=65")
for _dt, _js in (("Material Request", "public/js/bd_requisition.js"), ("Request for Quotation", "public/js/bd_sourcing.js"),
		("Supplier Quotation", "public/js/bd_sourcing.js"), ("Supplier", "public/js/bd_sourcing.js"),
		("Purchase Order", "public/js/bd_sourcing.js")):
	_prev = doctype_js.get(_dt)
	doctype_js[_dt] = ([_prev] if isinstance(_prev, str) else list(_prev or [])) + [_js]
# Requisition & RFQ enhancements (client feedback 27 Nov 2026): no-ops unless their own switch (or the controls) is on
_E = f"{_P}.enhancements"
_bd_add("Material Request", "validate", f"{_E}.mr_validate")
_bd_add("Request for Quotation", "validate", f"{_E}.rfq_validate")
_bd_add("Request for Quotation", "before_submit", f"{_E}.rfq_before_submit")  # submit even before e-mail is set up
_bd_add("Supplier", "before_insert", f"{_P}.suppliers.before_insert")  # full form: approved at once
_bd_add("Supplier", "validate", f"{_P}.suppliers.validate")  # approval only through approve_supplier
_bd_add("Supplier", "after_insert", f"{_P}.suppliers.after_insert")  # tell approvers about a supplier waiting
_bd_add("Supplier Quotation", "validate", f"{_E}.sq_validate")
_bd_add("Supplier Quotation", "on_submit", f"{_E}.sq_after_change")
_bd_add("Supplier Quotation", "on_cancel", f"{_E}.sq_after_change")
_bd_add("Purchase Order", "validate", f"{_E}.po_validate")
_bd_add("Purchase Order", "before_validate", f"{_P}.contracts.po_before_validate")
_bd_add("Purchase Order", "validate", f"{_P}.contracts.po_validate")
_bd_add("Purchase Order", "on_submit", f"{_P}.contracts.po_after_change")
_bd_add("Purchase Order", "on_cancel", f"{_P}.contracts.po_after_change")
_bd_add("BD Rate Contract", "before_naming", f"{_P}.naming.before_naming")
scheduler_events.setdefault("daily", []).append(f"{_P}.contracts.daily_contract_status")
_bd_add("ToDo", "validate", f"{_P}.assignments.todo_validate")  # short timeline line for assignments
_bd_add("Notification Log", "before_insert", f"{_P}.assignments.notification_before_insert")  # assignment bell / e-mail subject
_bd_add("Material Request", "before_validate", f"{_P}.assignments.lock_while_assigned")  # executives: no changes while assigned
_bd_add("Material Request", "onload", f"{_P}.assignments.mr_onload")  # executives see only the lines assigned to them
for _dt in ("Material Request", "Purchase Order"):  # approval trail: reason required to reject
	_bd_add(_dt, "validate", f"{_P}.approvals.validate_transition")
_bd_add("Comment", "before_insert", f"{_P}.approvals.comment_before_insert")  # remark onto the workflow step
_bd_add("Comment", "after_insert", f"{_P}.approvals.comment_after_insert")  # tell approvers / the requester
after_migrate.append(f"{_E}.after_migrate")
after_migrate.append("bigdaddy_hospitality.overrides.composer.scope_templates")  # templates per document type
# RFQ revoke (30 Nov 2026): executives ask, the Purchase Head approves; cancelling an RFQ is the Purchase Head's
_bd_add("Request for Quotation", "before_cancel", f"{_P}.rfq_revoke.before_cancel")
after_migrate.append(f"{_P}.rfq_revoke.after_migrate")
override_whitelisted_methods = {
	"erpnext.buying.doctype.supplier_quotation.supplier_quotation.make_quotation": f"{_E}.make_quotation",
	# "Use template" in New Email: BD templates use {{ doc.* }} (see overrides/composer.py)
	"frappe.email.doctype.email_template.email_template.get_email_template": "bigdaddy_hospitality.overrides.composer.get_email_template",
	# Assign / Assign To on procurement documents: Purchase Head and Purchase Manager only (overrides/assign.py)
	"frappe.desk.form.assign_to.add": "bigdaddy_hospitality.overrides.assign.add",
	"frappe.desk.form.assign_to.add_multiple": "bigdaddy_hospitality.overrides.assign.add_multiple",
	"frappe.desk.form.assign_to.remove_multiple": "bigdaddy_hospitality.overrides.assign.remove_multiple",
	"frappe.automation.doctype.assignment_rule.assignment_rule.bulk_apply": "bigdaddy_hospitality.overrides.assign.bulk_apply",
}
doctype_list_js = {"Request for Quotation": "public/js/bd_rfq_list.js"}
jinja["methods"].append(f"{_P}.print_formats.bd_doc_header")
jinja["methods"].append(f"{_P}.print_formats.bd_supplier_name")

# ---- client meeting, 30 Nov 2026 (procurement) ---------------------------------------------------------
# purchase category (timelines) and sub-department on requisitions
_bd_add("Material Request", "validate", f"{_P}.categories.mr_validate")
after_migrate.append(f"{_P}.categories.after_migrate")
# an assigned requisition is processed only by its assignee(s) (or the Purchase Head)
for _dt in ("Request for Quotation", "Supplier Quotation", "Purchase Order", "BD Quotation Comparison"):
	_bd_add(_dt, "validate", f"{_P}.ownership.guard")
	_bd_add(_dt, "before_cancel", f"{_P}.ownership.guard")
# Stop / Re-open a requisition: Purchase Head only, with a reason on the timeline
override_whitelisted_methods["erpnext.stock.doctype.material_request.material_request.update_status"] = \
	f"{_P}.ownership.update_status"
# Purchase Order straight from a requisition: flagged "Comparison Bypassed", reason required to submit
_bd_add("Purchase Order", "validate", f"{_P}.direct_po.po_validate")
_bd_add("Purchase Order", "before_submit", f"{_P}.direct_po.po_before_submit")
_bd_add("Purchase Order", "after_insert", f"{_P}.direct_po.po_after_insert")
after_migrate.append(f"{_P}.direct_po.after_migrate")
# department heads open their own dashboard (the Purchase Head could not open the Purchase Dashboard)
after_migrate.append("bigdaddy_hospitality.setup.dashboard.open_dashboards")
# live notifications without a page refresh, and a large pop-up for new ones
app_include_js.append("/assets/bigdaddy_hospitality/js/bd_live.js?v=4")
# tasks: only the Purchase Head assigns or changes them; the assignee can only mark theirs complete (30 Nov 2026)
_bd_add("ToDo", "validate", f"{_P}.assignments.todo_guard")
_bd_add("ToDo", "on_trash", f"{_P}.assignments.todo_on_trash")
# requisition list: "Purchase Requisition" / "Material Indent" instead of "Material Request"
doctype_list_js["Material Request"] = "public/js/bd_mr_list.js"
# Purchase Control Tower (migrated from the client's workbook): the "today" based figures move every night
scheduler_events.setdefault("daily", []).append(
	"bigdaddy_hospitality.big_daddy_hospitality.doctype.bd_control_tower_po.bd_control_tower_po.refresh_daily")
after_migrate.append("bigdaddy_hospitality.migration.control_tower.add_sidebar_links")
# Task (ToDo) form: no Color; the assignee can only mark a procurement task complete (1 Dec 2026)
doctype_js["ToDo"] = "public/js/bd_todo.js"
after_migrate.append("bigdaddy_hospitality.procurement.assignments.hide_todo_color")
# Purchase Control Tower <-> ERP kept in step (1 Dec 2026): POs, requisitions, receipts, bills and payments
_CTS = "bigdaddy_hospitality.procurement.control_tower_sync"
_bd_add("Purchase Order", "on_change", f"{_CTS}.po_event")
_bd_add("Material Request", "on_change", f"{_CTS}.mr_event")
for _dt in ("Purchase Receipt", "Purchase Invoice", "Payment Entry"):
	_bd_add(_dt, "on_submit", f"{_CTS}.linked_event")
	_bd_add(_dt, "on_cancel", f"{_CTS}.linked_event")
scheduler_events.setdefault("daily", []).append(f"{_CTS}.resync_all")
# form "⋯" menu: no Toggle Sidebar / Reload / Duplicate / Jump to field / Show Links / Undo / Redo / Documentation
app_include_js.append("/assets/bigdaddy_hospitality/js/bd_form_menu.js?v=14")
# Purchase Order print in the client's own layout (sample GG/26-27/PO-0537): default for Purchase Orders
jinja["methods"].append(f"{_P}.po_print.bd_po_print")
after_migrate.append(f"{_P}.po_print.setup")
# Purchase Requisition numbers: company short form, e.g. GGHPL-PR-00001 (1 Dec 2026)
after_migrate.append(f"{_P}.naming.setup_short_forms")
# no one deletes procurement records: cancel only (1 Dec 2026)
after_migrate.append(f"{_P}.no_delete.after_migrate")
# Purchase Control Tower block, mounted inside the Procurement home and the Purchase Dashboard (1 Dec 2026)
app_include_js.append("/assets/bigdaddy_hospitality/js/bd_control_tower.js?v=23")
# Vendor contracts (MDLR Group contract list, 1 Dec 2026): daily status, supplier connections, PO indicator
scheduler_events.setdefault("daily", []).append(
	"bigdaddy_hospitality.big_daddy_hospitality.doctype.bd_vendor_contract.bd_vendor_contract.refresh_daily")
override_doctype_dashboards = globals().get("override_doctype_dashboards") or {}
override_doctype_dashboards["Supplier"] = f"{_P}.supplier_links.supplier_dashboard"
after_migrate.append("bigdaddy_hospitality.migration.vendors_contracts.setup_sidebar")
# Dashboards: the Purchase Head and above see every figure; a purchase team member sees only their own work
# (Control Tower rows where they are the buyer; ERP documents they created, prepared or were assigned) - 1 Dec 2026
_V = f"{_P}.visibility"
for _dt, _fn in (("BD Control Tower PO", "ct_po_conditions"), ("BD Control Tower PR", "ct_pr_conditions")):
	permission_query_conditions[_dt] = f"{_V}.{_fn}"
	has_permission[_dt] = f"{_V}.ct_has_permission"
override_whitelisted_methods.update({
	"frappe.desk.doctype.number_card.number_card.get_result": f"{_V}.number_card_result",
	"frappe.desk.doctype.number_card.number_card.get_percentage_difference": f"{_V}.number_card_percentage",
	"frappe.desk.doctype.dashboard_chart.dashboard_chart.get": f"{_V}.dashboard_chart_get",
	"frappe.desk.query_report.run": f"{_V}.query_report_run",
})
# requisition list: no "Purpose" quick filter / column (1 Dec 2026)
after_migrate.append(f"{_E}.requisition_list_tidy")
# purchase users keep the shared procurement rail: no personal rail arrangement (1 Dec 2026)
_bd_add("Dock", "validate", f"{_P}.purchase_view.dock_guard")
# Lists, forms and link searches (2 Dec 2026): a purchase team member sees only their own procurement documents and the
# chain made from them (requisition -> RFQ -> quotations -> comparison -> PO -> receipt -> bill -> payment); the Purchase
# Head and above see everything. Added alongside any rule already on the doctype (Frappe applies all of them).
for _dt in ("Material Request", "Request for Quotation", "Supplier Quotation", "BD Quotation Comparison", "BD Tender",
		"Purchase Order", "Purchase Receipt", "Purchase Invoice", "Payment Entry"):
	for _hook, _fn in ((permission_query_conditions, "erp_conditions"), (has_permission, "erp_has_permission")):
		_prev = _hook.get(_dt)
		_hook[_dt] = ([_prev] if isinstance(_prev, str) else list(_prev or [])) + [f"{_V}.{_fn}"]
# report downloads follow the same rule as running the report (procurement/visibility.py)
override_whitelisted_methods["frappe.desk.query_report.export_query"] = f"{_V}.query_report_export"
# Supplier Quotations come only from the vendor's filled RFQ Excel; the vendor's figures are locked (2 Dec 2026)
_bd_add("Supplier Quotation", "before_insert", f"{_P}.vendor_quotes.before_insert")
_bd_add("Supplier Quotation", "validate", f"{_P}.vendor_quotes.validate")
after_migrate.append(f"{_P}.vendor_quotes.after_migrate")
doctype_list_js["Supplier Quotation"] = "public/js/bd_sq_list.js"
# Routine Purchase: lines matched to rate / vendor contracts, contract rate and supplier filled in (2 Dec 2026)
_bd_add("Material Request", "validate", f"{_P}.contract_lookup.mr_validate")
after_migrate.append(f"{_P}.contract_lookup.after_migrate")
_bd_add("Supplier Quotation", "on_update", f"{_P}.vendor_quotes.on_update")  # manual changes after the vendor's file
for _dt in ("Material Request", "Request for Quotation", "Supplier Quotation", "BD Quotation Comparison", "BD Tender",
		"Purchase Order", "Purchase Receipt", "Purchase Invoice", "Payment Entry"):
	_bd_add(_dt, "after_insert", f"{_V}.reset_cache")  # new documents count as the user's own within the same request
