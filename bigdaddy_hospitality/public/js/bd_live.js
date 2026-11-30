// Big Daddy: live notifications and updates without a page refresh (client, 30 Nov 2026).
// * New notifications pop up in a large card (top right) and update the bell's count straight away.
// * When Frappe's live connection (socket.io) is not available, e.g. through a tunnel that only forwards the web
//   port, this asks the server every 20 seconds instead: new notifications, list views refreshed, and the open
//   form says when someone else changed it.
(function () {
	if (window.__bd_live || frappe.session.user === "Guest") return;
	window.__bd_live = true;

	const POLL_MS = 20000;
	const SHOW_MS = 15000;
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	let since = null;
	let busy = false;
	const shown = new Set();

	const STYLE = `
	.bd-live-stack{position:fixed;top:64px;right:20px;z-index:1060;display:flex;flex-direction:column;gap:12px;width:min(420px,calc(100vw - 32px));pointer-events:none}
	.bd-live-card{pointer-events:auto;background:var(--card-bg,#fff);color:var(--text-color);border:1px solid var(--border-color);border-left:6px solid #452f78;
		border-radius:12px;box-shadow:0 12px 32px rgba(31,26,46,.22);padding:16px 18px 14px;animation:bdLiveIn .25s ease-out}
	.bd-live-card .h{display:flex;align-items:center;gap:8px;font-size:12px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:#452f78;margin-bottom:6px}
	.bd-live-card .h .x{margin-left:auto;border:0;background:transparent;color:var(--text-muted);font-size:18px;line-height:1;padding:0 4px;cursor:pointer}
	.bd-live-card .m{font-size:15px;line-height:1.45;font-weight:500;margin-bottom:10px;word-break:break-word}
	.bd-live-card .f{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--text-muted)}
	.bd-live-card .f .sp{flex:1}
	.bd-live-card .btn{font-size:13px;padding:5px 12px;white-space:nowrap}
	.bd-live-card .h>svg,.bd-live-card .h>.icon{flex:none;width:16px;height:16px;margin:0}
	.bd-live-card .h>span{flex:none}
	.bd-live-ring{animation:bdLiveRing 1s ease-in-out 3}
	.bd-live-banner{position:sticky;top:0;z-index:5;margin:0 0 10px;padding:10px 14px;border-radius:8px;background:#fff4e5;color:#7a4a00;
		border:1px solid #f5c98b;display:flex;align-items:center;gap:10px;font-size:14px}
	.bd-live-banner .sp{flex:1}
	@keyframes bdLiveIn{from{opacity:0;transform:translateY(-8px)}to{opacity:1;transform:none}}
	@keyframes bdLiveRing{0%,100%{transform:scale(1)}50%{transform:scale(1.25)}}
	@media (max-width:600px){.bd-live-stack{top:56px;right:16px;left:16px;width:auto}}
	[data-theme="dark"] .bd-live-banner{background:#3a2a10;color:#ffd9a0;border-color:#6b4b1a}`;

	function stack() {
		let $s = $(".bd-live-stack");
		if (!$s.length) {
			frappe.dom.set_style(STYLE, "bd-live-style");
			$s = $(`<div class="bd-live-stack" role="region" aria-live="polite" aria-label="${esc(__("New notifications"))}"></div>`).appendTo(document.body);
		}
		return $s;
	}

	function view() {
		const n = frappe.app && frappe.app.sidebar && frappe.app.sidebar.notifications;
		return n && n.tabs && n.tabs.notifications;
	}

	function set_count(unread) {
		const v = view();
		if (v && typeof v.update_count_badge === "function") v.update_count_badge(unread);
		else $(".notification-count").text(unread > 99 ? "99+" : unread).toggleClass("hidden", !unread);
	}

	function refresh_dropdown() {
		const v = view();
		if (!v) return;
		v.notifications_fetched = false; // the panel fetches the latest list the next time it opens
		if (v.container && v.get_notifications_list) {
			v.get_notifications_list(v.max_length).then((r) => {
				if (!r.message) return;
				v.dropdown_items = r.message.notification_logs || [];
				frappe.update_user_info && frappe.update_user_info(r.message.user_info);
				v.render_notifications_dropdown && v.render_notifications_dropdown();
				v.notifications_fetched = true;
			});
		}
	}

	function link_of(n) {
		if (n.link) return n.link;
		if (n.doctype && n.docname) return `/desk/${frappe.router.slug(n.doctype)}/${encodeURIComponent(n.docname)}`;
		return "/desk/notification-log";
	}

	function card(n) {
		if (shown.has(n.name)) return;
		shown.add(n.name);
		const $s = stack();
		while ($s.children().length >= 3) $s.children().last().remove();
		const who = n.from_user ? frappe.user.full_name(n.from_user) : "";
		const label = { Assignment: __("New task for you"), Mention: __("You were mentioned"), Alert: __("New update") }[n.type] || __("Notification");
		const $c = $(`<div class="bd-live-card" role="alert">
			<div class="h">${frappe.utils.icon("notification", "sm")}<span>${esc(label)}</span>
				<button type="button" class="x" aria-label="${esc(__("Dismiss"))}">&times;</button></div>
			<div class="m">${esc(n.subject)}</div>
			<div class="f"><span>${esc(who)}${who ? " · " : ""}${frappe.datetime.comment_when(n.creation)}</span><span class="sp"></span>
				<button type="button" class="btn btn-default btn-xs bd-read">${esc(__("Mark as read"))}</button>
				<button type="button" class="btn btn-primary btn-xs bd-open">${esc(__("Open"))}</button></div>
		</div>`).prependTo($s);
		let t = setTimeout(() => $c.remove(), SHOW_MS);
		$c.on("mouseenter", () => clearTimeout(t)).on("mouseleave", () => (t = setTimeout(() => $c.remove(), SHOW_MS / 2)));
		$c.find(".x").on("click", () => $c.remove());
		const read = () => frappe.xcall("bigdaddy_hospitality.procurement.live.mark_read", { name: n.name }).then(set_count).catch(() => {});
		$c.find(".bd-read").on("click", () => { read(); $c.remove(); });
		$c.find(".bd-open").on("click", () => {
			read();
			$c.remove();
			if (n.doctype && n.docname) frappe.set_route("Form", n.doctype, n.docname);
			else window.location.href = link_of(n);
		});
		$(".notifications-icon, .sidebar-notification").addClass("bd-live-ring");
		setTimeout(() => $(".notifications-icon, .sidebar-notification").removeClass("bd-live-ring"), 3200);
	}

	function socket_ok() {
		const s = frappe.realtime && frappe.realtime.socket;
		return !!(s && s.connected);
	}

	function open_form() {
		const f = window.cur_frm;
		const r = frappe.get_route() || [];
		if (!f || f.is_new() || !f.doc || r[0] !== "Form" || r[1] !== f.doctype) return null;
		return f;
	}

	function doc_changed(frm, info) {
		const $w = $(frm.wrapper).find(".form-layout, .form-page").first();
		if (!$w.length || $w.find(".bd-live-banner").length) return;
		const $b = $(`<div class="bd-live-banner">${frappe.utils.icon("refresh", "sm")}
			<span class="sp">${esc(__("{0} changed this document just now.", [info.by]))}</span>
			<button type="button" class="btn btn-xs btn-default">${esc(frm.is_dirty() ? __("Reload (discard my changes)") : __("Reload"))}</button></div>`).prependTo($w);
		$b.find("button").on("click", () => { $b.remove(); frm.reload_doc(); });
	}

	function poll() {
		if (busy || document.hidden) return;
		busy = true;
		const frm = !socket_ok() ? open_form() : null;
		frappe.xcall("bigdaddy_hospitality.procurement.live.poll", {
			since, doctype: frm ? frm.doctype : null, name: frm ? frm.doc.name : null, modified: frm ? frm.doc.modified : null,
		}, "GET").then((r) => {
			if (!r || !r.now) return;
			const first = since === null;
			since = r.now;
			set_count(r.unread || 0);
			const fresh = (r.new || []).filter((n) => !shown.has(n.name));
			if (!first && fresh.length) {
				fresh.slice().reverse().forEach(card);
				if (!socket_ok()) refresh_dropdown();
				$(document).trigger("bd-live-notification", [fresh]);
				// home screen task board, if open
				if (window.bd_home_refresh_tasks) window.bd_home_refresh_tasks();
			}
			if (frm && r.doc_changed && frm === open_form()) doc_changed(frm, r.doc_changed);
			if (!socket_ok()) refresh_list();
		}).catch(() => {}).finally(() => { busy = false; });
	}

	let last_list = 0;
	function refresh_list() {
		const r = frappe.get_route() || [];
		const lv = window.cur_list;
		if (r[0] !== "List" || !lv || !lv.refresh || Date.now() - last_list < 40000) return;
		if ((lv.get_checked_items && lv.get_checked_items().length) || $(document.activeElement).is("input, textarea, select")) return;
		last_list = Date.now();
		lv.refresh();
	}

	// socket pushes (when the live connection works): show the large card at once
	frappe.realtime.on("notification", () => setTimeout(poll, 400));

	$(document).on("visibilitychange", () => { if (!document.hidden) poll(); });
	$(document).on("page-change", () => setTimeout(poll, 1500));
	setTimeout(poll, 2500);
	setInterval(poll, POLL_MS);
})();
