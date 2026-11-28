// Report PDF fix (Frappe v16): QueryReport.pdf_report builds the file name with
// `applied_filters[key].toString()`, which throws when a filter has no value (e.g. Accounts Payable),
// so "PDF" silently fails. While the PDF is being made, empty filter values are left out.
// Running the report itself is untouched. Patched once, after the report bundle loads.
(() => {
	function patch() {
		const QR = frappe.views && frappe.views.QueryReport;
		if (!QR || QR.prototype.__bd_pdf_fix) return !!QR;
		const original = QR.prototype.pdf_report;
		QR.prototype.pdf_report = async function (print_settings) {
			if (!this.datatable) {
				// e.g. a prepared report (Stock Balance) that has not been generated yet
				frappe.msgprint(__("There is nothing to print yet. Run or generate the report first, then make the PDF."));
				return;
			}
			const own = this.get_filter_values;
			this.get_filter_values = (...args) => {
				const values = own.apply(this, args) || {};
				Object.keys(values).forEach((k) => {
					if (values[k] === undefined || values[k] === null) delete values[k];
				});
				return values;
			};
			try {
				return await original.call(this, print_settings);
			} finally {
				delete this.get_filter_values; // back to the prototype method
			}
		};
		QR.prototype.__bd_pdf_fix = true;
		return true;
	}
	if (!patch()) {
		const timer = setInterval(() => patch() && clearInterval(timer), 1000);
		frappe.router && frappe.router.on && frappe.router.on("change", patch);
	}
})();

// Form "⋯" menu: Frappe hides "Print" there on wide screens (class hidden-xl: use the printer icon)
// and never offers a PDF entry. Show Print at every width and add "PDF" (direct download with the
// document's default print format and letterhead, through the site's PDF engine).
(() => {
	function download_pdf(frm) {
		if (frm.is_new() || frm.is_dirty()) {
			frappe.msgprint(__("Please save the document first, then download the PDF."));
			return;
		}
		const params = new URLSearchParams({
			doctype: frm.doctype,
			name: frm.doc.name,
			format: frm.meta.default_print_format || "Standard",
			no_letterhead: 0,
			_lang: frappe.boot.lang || "en",
		});
		window.open(`/api/method/frappe.utils.print_format.download_pdf?${params.toString()}`);
	}
	function add_items(toolbar) {
		const page = toolbar.page;
		page.add_menu_item(__("Print"), () => toolbar.frm.print_doc(), true);
		page.add_menu_item(__("PDF"), () => download_pdf(toolbar.frm), true);
	}
	const TB = frappe.ui.form && frappe.ui.form.Toolbar;
	if (TB && !TB.prototype.__bd_print_menu) {
		TB.prototype.add_print = function () {
			if (frappe.model.can_print_doc(this.frm)) add_items(this);
		};
		TB.prototype.__bd_print_menu = true;
	}
})();
