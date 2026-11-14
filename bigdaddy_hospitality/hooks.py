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
app_include_js = ["/assets/bigdaddy_hospitality/js/bd_home.js?v=13"]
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
	"Sales Invoice": {
		"before_submit": "bigdaddy_hospitality.overrides.taxes.block_unapproved_vat",
	},
	"Purchase Invoice": {
		"before_submit": "bigdaddy_hospitality.overrides.taxes.block_unapproved_vat",
	},
}

jinja = {"methods": ["bigdaddy_hospitality.utils.qr_data_uri"]}

scheduler_events = {"daily": ["bigdaddy_hospitality.tasks.expire_guest_passes"]}
