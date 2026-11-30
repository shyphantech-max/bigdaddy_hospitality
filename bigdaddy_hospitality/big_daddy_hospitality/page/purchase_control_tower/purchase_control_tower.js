// The Purchase Control Tower is part of the Purchase Dashboard (client, 1 Dec 2026): this old route opens it there.
frappe.pages["purchase-control-tower"].on_page_load = function () {
	frappe.set_route(frappe.workspaces && frappe.workspaces["purchase-dashboard"] ? "purchase-dashboard" : "buying");
};
frappe.pages["purchase-control-tower"].on_page_show = function () {
	frappe.set_route(frappe.workspaces && frappe.workspaces["purchase-dashboard"] ? "purchase-dashboard" : "buying");
};
