// Form "⋯" menu, every document (client, 1 Dec 2026): no Toggle Sidebar, Reload, Duplicate, Jump to field,
// Show Links, Undo, Redo or Documentation. Print, PDF, Email, New, Copy to Clipboard, Remind Me and the
// document's own items stay. The items are hidden (Frappe builds the menu from the visible ones).
(function () {
	const T = frappe.ui.form && frappe.ui.form.Toolbar;
	if (!T || T.prototype.__bd_menu) return;
	T.prototype.__bd_menu = true;
	const HIDE = ["Toggle Sidebar", "Reload", "Duplicate", "Jump to field", "Show Links", "Undo", "Redo", "Documentation"];
	const labels = () => new Set(HIDE.map((l) => __(l)));
	function tidy(toolbar) {
		const menu = toolbar.page && toolbar.page.menu;
		if (!menu) return;
		const hide = labels();
		menu.children("li").each((_i, li) => {
			const $li = $(li);
			const text = ($li.find(".menu-item-label").text() || $li.children("a").text()).trim();
			if (hide.has(text)) $li.hide();
		});
	}
	for (const m of ["make_menu", "refresh"]) {
		const orig = T.prototype[m];
		if (!orig) continue;
		T.prototype[m] = function () {
			const r = orig.apply(this, arguments);
			tidy(this);
			return r;
		};
	}
})();
