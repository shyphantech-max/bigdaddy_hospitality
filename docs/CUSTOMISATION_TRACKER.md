# Big Daddy ERPNext Customisation Tracker

_ERPNext 16.55.0 / Frappe 16.56.0. Updated 14 Nov 2026. "Tested" means a passing automated test or a recorded check (cited); nothing below is marked tested without one._

**Evidence:**
- **Tests:** `bigdaddy_hospitality/tests/test_operations_flow.py`. Six scenario tests, each run as the real role (requester, purchase manager, store manager, accountant, outlet captain). The full app suite passes **24/24** on the dev site.
- **Browser checks:** made on the dev site:
  - an unsaved Material Request shows UOM, rate, line total, stockable flag and source-store stock on item select;
  - the Stock Entry indent picker fetches the pending lines.
- **Customer site:** customisations applied by migrate, with **no transactions**.
- **Customer-site permission dry-run:** requisition → send for approval → Purchase Head offered Approve/Reject. The draft was deleted afterwards.

| Existing ERPNext Area | Customisation | Implementation Approach | Status | Test Result |
|---|---|---|---|---|
| Buying | Item auto-fetch on requisition (UOM, rate, line total) | **Native** `get_item_details` + native amount calc | Already Available | Tested (S5 test + browser + HTTP as F&B Mgr / Captain / Purchase) |
| Buying | Item type + source-store stock + preferred supplier on line | Custom fields on Material Request Item + client script + `get_line_context` | Implemented | Tested (S5, browser: Stockable ✓, 48 in store, no save) |
| Buying | Requisition approval | Workflow "BD Requisition and Indent Approval" (Draft → Pending Approval → Approved/Rejected; no self-approval) | Implemented | Tested (requester cannot approve; Purchase Manager approves) |
| Buying | PR-to-PO automation | On approval, ERPNext's own `make_purchase_orders_by_supplier` → one draft PO per supplier; toggle in Buying Settings | Implemented | Tested (S6: item, qty, UOM, rate, supplier, requisition link carried) |
| Buying | Duplicate PO prevention | **Native** status-updater over-order check | Already Available | Tested (S6: duplicate PO refused at save) |
| Buying | Custom PO print (Printed By, supplier info, correct totals) | Print Format "Big Daddy Purchase Order" | Implemented | Tested (rendered; totals = document: 3,840 + 633.60 VAT = 4,473.60) |
| Stock | Material Indent workflow | Material Request types Transfer/Issue classified as "Material Indent"; department + requester fields; "Submit Indent" transition | Implemented | Tested (S1-S4) |
| Stock | Store manager notified of new indent / issues | Frappe Notification Log (in-app; email once an outgoing account exists) | Implemented | Tested (notification rows asserted). Email not configured |
| Stock | Partial Issue Voucher (6 + 4) | **Native** MR → Stock Entry (pending qty), plus indent picker on Stock Entry | Implemented | Tested (S2) |
| Stock | Editable issue qty without changing the indent | Native (voucher qty independent) | Already Available | Tested (S3: indent stays 10, pending 4) |
| Stock | Block over-issue unless authorised | Native cap + custom "Authorise issue above pending qty" (Stock Manager only, plus Stock Settings allowance) | Implemented | Tested (over-issue refused; non-manager authorisation refused; manager with allowance OK) |
| Stock | Indent auto-hide when fully issued | Picker filter on native status / per_ordered + "Indent Status" field | Implemented | Tested (S1: not offered once fully issued; kept in history) |
| Stock | Location-wise stock (source −, destination +) | **Native** Stock Ledger via Stock Entry | Already Available | Tested (S4: store −10, bar +10; reversal on cancel) |
| Stock | Issue Voucher print (dept, issued/received by, qty) | Print Format "Big Daddy Issue Voucher" | Implemented | Tested (rendered: indent 10 / pending 10 / issued 6 / balance 4) |
| Stock | Brand substitution during issue | ERPNext ties issued qty to the indent line's item | **Blocked** | Needs a decision: separate items per brand (recommended) or a core-logic override |
| Stock | GRN against PO | **Native** | Already Available | Tested (S6: VAT and requisition link carried to GRN) |
| Stock | GRN without PO | **Native** (Buying Settings: PO Required = No) | Already Available | Tested (direct receipts used in tests) |
| Stock | GRN fields + print + report | Custom fields (Received By, Gate Entry No) + "Big Daddy GRN" + "BD GRN Register" | Implemented | Tested (rendered; register links requisition → PO → GRN → invoice) |
| Stock | UOM conversions | **Native** Item UOM table (e.g. Crate = 12 Bottles) | Already Available | Not separately tested |
| Accounting | Special VAT (configurable, alcohol only) | Item Tax Template on "Alcoholic Beverages" + Sales/Purchase templates at 0% + Tax Rules; single "Goa State VAT" account (separate from GST) | Configuration Required → Implemented | Tested (S7: ₹10,000 → ₹2,200 → ₹12,200; GL to Goa State VAT; soda not taxed; carried PR→PO→GRN→PI) |
| Accounting | Accountant approval before VAT posts | Custom check on Item Tax Template; Sales/Purchase Invoice blocked until approved by an Accounts Manager | Implemented | Tested (S7: invoice blocked, then approved and posted). **Customer site: not yet approved** |
| POS | Billing locations (outlet warehouse, cost centre, users) | POS Profile per F&B outlet + "Outlet" field on POS Profile / Sales Invoice; captains limited to their outlet | Implemented | Tested (sale at bar: stock out of bar warehouse, outlet tagged) |
| POS | Custom receipt (customer, club no, cashier, printed by, tax, payments) | Print Format "Big Daddy POS Receipt" + Customer "Daddy's Club Membership No" | Implemented | Tested (rendered: VAT line, Cash 500 + UPI 232 = 732) |
| POS | Outlet / cashier / payment-mode reports | "BD Outlet Sales and Collection" (+ native Sales Payment Summary, POS Register) | Implemented | Tested (gross 732, VAT 132, Cash 500 / UPI 232) |
| POS | Night Audit | "BD Night Audit" from existing data (takings, modes, open shifts, drafts, cancellations, variance, pending indents) | Implemented | Tested (runs; flags open shift) |
| POS | Outstanding KOT report | ERPNext has no KOT | **Blocked** | Needs a KOT source: URY app evaluation or a minimal KOT record |
| Reporting | Detailed Indent report (all requested filters) | "BD Indent Register" | Implemented | Tested (10 / 10 / 0, Fully Issued, both vouchers; Open filter empty) |
| Reporting | Department consumption, transfers, indent vs issue | "BD Stock Movement" | Implemented | Tested (indent total moved = 10) |
| Reporting | Pending requisitions | **Native** "Requested Items To Order and Receive" | Already Available | Tested (approved-unordered requisition listed) |
| Reporting | PO vs received | **Native** "Purchase Order Analysis" | Already Available | Tested (PO listed with received / pending qty) |
| Reporting | Warehouse-wise stock | **Native** "Stock Balance" (prepared report) | Already Available | Ran as a background prepared report |
| Reporting | Management dashboard for Administrator / GM in 5 department sections (Sales & Outlets, Finance, Purchasing, Stores & Indents, Front Office & Guest Passes) + report shortcuts | **Native** Number Cards (28) + Dashboard Charts (29) + Workspace "Management Dashboard", created as DB records by `setup/dashboard.py` (create-if-missing, UI edits kept); every widget is a live query; visible to System Manager / Analytics roles only | Implemented | Tested (2 tests: every widget computes, a new invoice moves "Sales This Month"; browser on UAT as GM: 28 cards + 29 charts, 6 sections; captain refused) |
| Reporting | Role-based home screen (management, finance, audit, purchasing, stores, front office, outlet, IT): own figures, trend, insights, operations panels, tabs, modules/links, create actions; outlet staff limited to their own outlet | **Configurable** DocType "BD Home Profile" (roles, priority, outlet scope, ordered items, validated against the app's catalogue); seeded create-if-missing; all data live and permission-filtered | Implemented | Tested (24/24 app tests incl. profile matching, edit-takes-effect, invalid items rejected; all 20 staff logins evaluated on UAT with 0 errors; 10 logins checked in the browser for gaps and scope) |
| Reporting | Big Daddy header on ERPNext pages (Accounting, Selling, Buying, Stock, Manufacturing, Projects, Assets, Quality, Support + their dashboards): create buttons, report links, live cards/charts from the department dashboard, Financial position (cash & bank, FY income/expense/profit) on Accounts/Payments dashboards | Front-end only (`bd_home.js`), core untouched; data from DB Number Cards / Dashboard Charts and `api.finance_snapshot` (GL Entry read required); links gated by doctype and report permission | Implemented | Tested in browser per role (Admin, GM, Finance, Stores, Purchase, Auditor) |
| Navigation | ERPNext module rail only for Administrator and GM | Native Dock layers: site layer hides ERPNext modules, user layers for Administrator and GM show them; Admin dock mode Pinned | Implemented | Tested (10 logins: Admin/GM 11 modules, others none) |
| Migration | Zoho Inventory item import (re-runnable, Parts 1-10) | `migration/zoho_items.py`: Item, Item Group (from Zoho categories), UOM + pack conversions, Brand, buying prices, item defaults (Sales / COGS), VAT for alcohol, GST template per Zoho rate; existing items never overwritten; Zoho "selling price" = cost is skipped | Implemented | Parts 1-2 imported on UAT (673 items) after dev rehearsal and backup; re-run creates nothing |
| Accounting | GST (no India Compliance app) | `migration/gst.py`: Output/Input CGST, SGST, IGST accounts; Item Tax Templates GST 5/18/40%; GST In-State / Out-State sales and purchase templates at 0% (item rate applies) | Implemented | Tested (in-memory invoice: 40% + 5% split CGST/SGST, VAT only on alcohol; purchase input split). **Outlet POS template not yet switched to include GST; needs accountant sign-off** |
| Stock / POS | Zoho business locations (25) + 6 new POS counters + POS cashier login | `setup/zoho_locations.py`: a warehouse per Zoho location, Departments for indents, Outlet + cost centre + POS Profile (copied from Aish-O-Rum's) for Bar 1, Bar 2, Restaurant 1, VIP Services, Guest Kitchen, F&B Ship Store; `pos.cashier@bigdaddy.in` (BD Outlet Captain) on every outlet POS, default Bar 1; create-only | Implemented | Dev: cashier opened shift, sold 2 x beer (Rs 732 incl. VAT, stock out of Bar 1), closed shift; POS screen opened in browser with prices. UAT: applied after backup, cashier login + POS screen checked, re-run creates nothing. **Real sales need menu prices, opening stock and tax approval** |
| Permissions | Requester / store / procurement / finance / POS roles | Role "BD Department Requester", "BD Cashier" (+ POS shift rights), role profiles | Implemented | Tested (all roles in scenario tests; 20/20 logins on customer site) |

## Needs a decision or setup outside this app

1. **VAT legality:** 22% is the client's historical figure. An accountant must confirm it, and also confirm whether purchase VAT on liquor is creditable. If it isn't, change the purchase template's category to *Valuation and Total*. Then tick the approval on the Item Tax Template.
2. **Email:** configure an outgoing Email Account so notifications also go by email. In-app notifications already work.
3. **Brand substitution and KOT:** see Blocked above.
4. **GST on outlet bills:** the outlet POS template still carries only Goa VAT. Restaurant food and soft drinks are normally billed at 5% restaurant GST (no input credit), not at the goods rates Zoho holds per item. The accountant should confirm before GST rows are added to outlet billing.
5. **Item master gaps from Zoho:** no menu selling prices (Zoho's "selling price" is cost); opening stock not posted (needs warehouses "Taleigao Main Store" / "Karmali Main Store" and valuation); preferred vendors not yet suppliers; some Zoho categories misfiled (food under tobacco).

## Procurement customisation (27 Nov 2026)

Design, deployment and rollback are in [PROCUREMENT.md](PROCUREMENT.md).

| Site | State |
|---|---|
| Dev | Applied and enabled. 24 procurement tests pass; the whole suite is 47 of 48 (see the VAT note below). |
| Rehearsal (UAT clone) | Applied and verified. |
| UAT | **Not yet applied.** Awaiting the client's go-ahead. |

**Status words.**

- **Completed:** implemented and covered by a passing test or a recorded check.
- **Partial:** implemented, with the stated gap.
- **Pending:** not built.
- **Client:** needs a client decision or data first.

| Brief § | Requirement | Status | Evidence / gap |
|---|---|---|---|
| 2–3 | 4 companies, 7 GST registrations, addresses, location stores / cost centres, GSTIN + addresses on documents | Completed (dev + rehearsal) | GSTIN checksums valid; tests 02–04. **Client:** confirm legal names and addresses. GAE "Miramar" and LEPL "Candolim" have registered addresses at Kadamba Plateau. |
| 3 | Company / location selector, remembered, server-side segregation | Completed | Tests 02–03; screenshot 11 |
| 4 | 8 purchase users, no e-mails, activation links, department / designation / manager, company access | Completed (dev + rehearsal) | Test 01. **Client:** roles and access are provisional, including purchase@ (shared login) and Neha (WRE only). |
| 5 | Separate Material Indent and Purchase Requisition; stock routing; partial issue | Completed | Tests 05–06. Partial availability uses *Split by Stock*; *Store Replenishment* skips the guidance. |
| 6 | Requisition form changes | Partial | All done except two. "Create New Item" is a shortcut button on the form for authorised users; the link dropdown order is unchanged. The Work Order link was not built (**Client** to confirm the process). |
| 7 | Company / financial-year numbering for 9 documents (+ tasks) | Completed | Test 22 |
| 8 | 5-level value-based approvals, guards, reasons, trail, notifications, escalation | Completed | Tests 08, 09, 25, 27. L4 / L5 have no users yet (**Client**). Escalation runs on the hourly scheduler. |
| 9 | Budget controls | Partial | Built on ERPNext Budget, with the position panel and the L2 check (test 11). **Client:** budget amounts; a separate exception workflow if wanted. |
| 10 | Assignment: whole / line-wise / teams / reassign / overdue | Completed | Tests 12–14 |
| 11 | RFQ from approved + assigned lines, PDF, Excel template / import | Partial | Tests 15–17. The Excel template and import are built but not covered by automated tests. |
| 12 | Prospective vs registered suppliers, duplicate checks | Completed | Tests 16–17. Prospective suppliers are Supplier records flagged Prospective, so ERPNext's RFQ and quotation flow keeps working. |
| 13 | Techno-commercial comparison, landed cost, justifications, commercial approval | Completed | Tests 18–21; screenshots 07 and 13 |
| 14 | Tender management | Completed (core) | Test 29. **Client:** award and contract rules. |
| 15 | PO only after commercial approval; references; no rate / quantity overrun; no auto-PO | Completed | Tests 19–21 and 28. Approved transport / installation charges are noted on the PO for the purchaser to add (charge accounts are pending). |
| 16 | Item master standards | Partial / Pending | Creation is limited to the Item Manager role (Purchase Head, Stores Head); ERPNext blocks deleting linked items. **Pending:** category-based codes, naming rules and duplicate prevention, which need the client's numbering logic. |
| 17 | Role-based access | Completed | Section 7 of PROCUREMENT.md; tests 02, 10, 14 and 27 |
| 18 | Role dashboards with drill-down | Completed | Test 26; screenshots 03, 05, 08 and 09 |
| 19 | Print formats with watermarks | Completed (awaiting approval) | Test 23; screenshots 12 and 13. **Client:** approve the templates; logos for WRE, GAE and LEPL. |
| 20 | E-mail / WhatsApp communication | Partial | 11 templates; 7 e-mail notifications **disabled** until an outgoing account exists; WhatsApp click-to-chat; in-app notifications are live. E-mail sending is untested because no account is configured. |
| 21 | Audit trail, deletion control | Completed | Tests 24–25 |
| 22 | Protected configuration | Completed (guard) | Test 24. The change-authorisation process is documented, not enforced by software. |
| 23 | UI / UX | Partial | The existing purple and gold Big Daddy theme is kept; the brief's "corporate blue" does not match the current branding (**Client** to confirm). Approvals are mobile-friendly through a responsive workspace; there is no separate mobile app. |

**Regression note.** `test_s7_sales_vat_example` fails on dev: the invoice gets no tax rows since the uncommitted GST
work of 15 Nov changed the default sales template. It is not caused by this procurement work and needs the
accountant's GST decision.

## Client feedback, 27 Nov 2026 (PR / RFQ / Supplier Quotation)

Switch: **BD Procurement Settings → Requisition & RFQ Enhancements** (on for UAT, dev and the rehearsal clone; it does
not need the full approval controls). Code: `procurement/enhancements.py`, `public/js/bd_requisition.js`,
`public/js/bd_sourcing.js`, `public/js/bd_rfq_list.js`, the Quotation Comparison form, `print_formats.py`, `excel.py`.

| # | Requirement | Status | Evidence / notes |
|---|---|---|---|
| 1.1 | Regular PR: Required By ≥ 7 days (header and lines); Urgent: earlier dates with reason + evidence (image or notes) | Completed | Acceptance 1, 1b, 2, 3; procurement tests 07, 30 |
| 1.2 | Last purchase price / location / date per line; "No Purchase History Available" | Completed | Acceptance 4–6, 4b, 4c. Price shown to purchase / finance / management roles only |
| 1.3 | Rate / amount / tax / estimate hidden from requisitioners; estimate from history; Finance can set a value | Completed | Acceptance 7, 8; test 31. **Client:** confirm who counts as "authorised" (list in PROCUREMENT.md §15) |
| 1.4 | Specifications tab, one row per line, copied to the RFQ once the PR is approved | Completed | Acceptance 9, 10 |
| 2.1–2.2 | RFQ series hidden; mandatory RFQ Deadline (not before RFQ date) in list, PDF, e-mail, overdue highlight, filters, "n of m received" | Completed | Acceptance 11–14 |
| 2.3 | Warehouse shown as Delivery Location (RFQ, Supplier Quotation, PR, PDF, e-mail) | Partial | Done on forms, prints, e-mail and Excel. Standard ERPNext reports keep "Warehouse" |
| 2.4 | RFQ item specifications from the PR, locked on linked lines, in PDF and Excel template | Completed | Acceptance 10, 12b |
| 3.1 | No Create → Quotation on Supplier Quotation; one live quotation per supplier per RFQ | Completed | Acceptance 15 |
| 3.2 | Compare Supplier Quotations: side-by-side, landed cost, item-wise selection, justification, PDF, approval before PO | Completed | Acceptance 16, 17, 19. Without the full controls, Submit on the comparison is the commercial approval (Purchase Head) |
| extra | Item quick-create from the PR line (first option in the dropdown); WhatsApp click-to-chat with RFQ PDF link; personalised RFQ e-mail template; Procurement sidebar; Purchase Head home | Completed | Acceptance 21, 22 |

Results: acceptance 19 / 19 on UAT and dev (rolled back); UAT flow regression 16 / 16; procurement unit tests 26 / 26.

## Task assignments and the requisition Status tab (28 Nov 2026)
- `procurement/assignments.py`: assignment timeline shows a one-line summary (ToDo `validate` hook); full note stays in the ToDo/e-mail.
- Item-wise assignment: Assign dialog has *Assign for* (Whole document / Selected items) on requisitions, RFQs, supplier quotations and POs. ToDo fields `bd_items`, `bd_item_rows`. A person may hold a whole-document task and item tasks together; the same scope twice is refused.
- Requisition `connections_tab` relabelled **Status** (`bd_status_html`): task cards (total / pending / overdue / completed), purchase progress (requisition → RFQ → quotations → comparison → PO → receipt, which replaces the Connections links), item-wise status with ordered/received, by-person table, task list with filters.
- Task window (click a name in the sidebar or the Status tab): Mark completed, Reopen, **Transfer** (old task cancelled, new one keeps note/items/date/priority, transfer recorded on the document), Open ToDo.
- Who can update a task: the assignee, the person who assigned it, or anyone who can edit the document.
- Status tab only for BD Purchase Head / Purchase Manager / System Manager (`assignments.can_track`, boot `bd_features.track_tasks`); others see only their own tasks in the task window, and `task_status` filters server-side.
- Assignment note: no "Required by" (the ToDo's Complete by comes from Required By); item table is Item | Quantity and lists only the selected lines.
- Assignment bell / e-mail subject (Notification Log `before_insert`): "X assigned you <document> – N items: … – complete by …" instead of the document title (which lists every item); e-mail item table gets inline borders. Transfer re-greets the new person.
- Security (28 Nov): `task_status`, `set_task_status`, `transfer_task` and item-wise assignment are refused on the server unless the user has BD Purchase Head / Purchase Manager / System Manager. Executives get no task window (sidebar names are not clickable), no Status tab and no item-wise option; they close their own task with Frappe's standard tick in the sidebar.
- Lock while assigned (MR `before_validate`, `assignments.lock_while_assigned`): with an open task, purchase executives cannot change lines, quantities or header fields (workflow actions and fields set by workflow states still work; Purchase Head / managers can edit). Form is read-only for them with an orange note.
- One owner per item line: item-wise assignment refuses a line already held by an open task, and refuses several people at once; the dialog greys out taken lines ("with Angaraj"). Transfer moves the line.
- Executives with only item-wise open tasks see only those lines (MR `onload`, `assignments.mr_onload`; specs filtered too). Requesters, whole-document assignees and heads see all lines.
- Assignment Rules (Frappe automation) work with all of the above: rule tasks get the short timeline line, appear in Status, and lock the requisition for executives. Tested with a round-robin rule (rolled back; none configured on UAT).
- Home task board (`assignments.home_tasks`, Operations Panel "tasks" in the purchase_executive / purchase_head profiles; also on the Procurement workspace): executives see their tasks (open / overdue / today / week / done this month / on-time) with Done; the Purchase Head also sees team workload, overdue tasks with Transfer, approved requisitions not yet assigned, assigned-vs-completed for 6 weeks and open work by stage.
- Home board layout (28 Nov): team workload full width (idle people as one line), Team tasks + requisitions to assign side by side, chart + open work by stage; equal-height cards, no horizontal scroll at 1280px. Team tasks box: Overdue / This week / All open with Transfer on every task.
- Approvals (`procurement/approvals.py`, requisitions and purchase orders): approval bar at the top of the form (state, waiting with whom by name and position, sent by / when, "you created this, another approver must approve" for self-approval), Approval history window (every step with person, position, date-time and remarks). Every workflow action asks for a remark; Reject needs a reason (also enforced on the server). Remarks are stored on Frappe's workflow comment (Comment.subject). Approvers are notified when sent; the requester when approved or rejected. Activity timeline shows the exact date-time beside "x minutes ago".
- Approval bar: inset card aligned with the tabs (no coloured edge), approver chips, wraps on narrow screens. "Show all activity" switch: off hides the whole activity list (with a short note of what is hidden), on shows everything; always shown on every form and remembered per browser.
- RFQ (28 Nov): "Get Items From" hidden; Purchase Requisition field on top (approved requisitions only) fills items, delivery locations, specs and company; summary card beside it (requester, department, needed by, priority, delivery location, lines); auto-filled for RFQs made from a requisition; server refuses unapproved / other-company requisitions. Company dropdown also on RFQ, SQ and PO.
- RFQ Source (28 Nov): Purchase Requisition (default; requisition required, items from it) or Direct (no requisition; reason required). Lines from a requisition force Purchase Requisition; switching to Direct offers to remove requisition lines. Existing RFQs back-filled from their lines.
- RFQ suppliers (28 Nov): supplier dropdown offers "Create supplier …" (purchase roles; Prospective supplier with contact, e-mail, mobile, GSTIN; duplicates refused; `enhancements.quick_create_supplier`). "E-mail all suppliers / E-mail none" beside Add row with a count and missing-address note.
- RFQ lines locked when Source = Purchase Requisition (read-only grid; server `_lines_match_requisition`: new RFQ must equal the requisition's remaining lines, saved RFQ lines cannot be added, removed or changed). Requisition picker: Purchase requisitions only (ERPNext maps only those).
- RFQ submit no longer fails when the site has no outgoing e-mail account (`rfq_before_submit` skips the supplier mails with a clear note; ticks kept for "Send Emails to Suppliers" later). UAT has no outgoing Email Account yet.
- RFQ e-mail: readable preview only (template code fields and the variables help hidden; "Edit template" link for users who may edit Email Templates).
- Supplier approval (28 Nov, `procurement/suppliers.py`): full Supplier form = Approved + Registered at once; RFQ quick add by an executive = Pending Approval + Prospective (can quote, no purchase order), Purchase Head notified; Approve / Reject (reason) on the supplier and on the head's home board ("Suppliers to approve"); the adder is told. Purchase Orders refused for pending / rejected suppliers. RFQ supplier dropdown: "Add … on the full supplier form" (users who may create suppliers, returns to the RFQ) and "Quick add …" (needs approval for executives). Existing suppliers set Approved + Registered.
- RFQ Required Date (header and lines) cannot be before the RFQ date: calendar starts at the RFQ date, an earlier date is warned and cleared, server refuses.
- RFQ Email Template field hidden (28 Nov); default "BD RFQ to Supplier" still applied, preview and supplier e-mails unchanged.
- RFQ Deadline cannot be after the earliest Required Date (header or lines): calendar stops there, later dates warned and pulled back, a requisition needed sooner moves the deadline (with a note), Required Date before the deadline is warned; server refuses on drafts.
- RFQ (28 Nov, later): Terms = multi-select of Terms and Conditions templates (child "BD Selected Terms"; text rebuilt in Terms and Conditions in the order picked, confirms before replacing hand edits); five starter purchase templates created. Hidden on RFQ: Incoterm, Named Place, single Terms, Print Heading, Letter Head (default still applies), Opportunity, Title (More Information).
- Supplier quick add is inline (no dialog): the typed name is created as the supplier; an e-mail typed on the RFQ row is saved to a supplier that has none (`quick_supplier_email`).
- RFQ lines from a requisition: quantity can be lowered (not raised above what is still open, not zero); other line details, adding and removing stay locked (`_lines_match_requisition`, `rfq_line_limits`).
- RFQ supplier e-mail: "The items are required by …" in the text when the header Required Date is set or all lines share one date (field `bd_required_text`); the per-line column only when dates differ; polite closing ("feel free to reach out…"). A requisition's internal remarks are no longer carried into the RFQ terms.
- RFQ supplier cell: a typed name is used as-is when leaving the cell (existing supplier by name, else quick-added) instead of "did not match any results".
- Supplier links show the supplier name (show_title_field_in_link); quick add from the RFQ cell is silent (no pop-up message).
- RFQ supplier rows (28 Nov, later): a typed Contact the supplier does not have is created on it (`quick_supplier_contact`; reused when the name exists); an e-mail typed for a supplier without one is saved and the row gets the contact (`quick_supplier_email`). "E-mail selected (n) / No e-mail for selected" when rows are ticked, otherwise all / none.
- RFQ supplier e-mail: the table column is "RFQ Deadline" (the form's deadline) instead of "Required by"; the "required by" sentence removed.
- RFQ e-mail: outdated copies of the BD template (with the old Required by column) are replaced on save of a draft RFQ (`_current_template`); all existing RFQs updated.
- One line per item on requisitions and RFQs (`no_repeat_items`; the form warns and clears a repeated pick).
