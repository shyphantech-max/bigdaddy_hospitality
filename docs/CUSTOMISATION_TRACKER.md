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
| Permissions | Requester / store / procurement / finance / POS roles | Role "BD Department Requester", "BD Cashier" (+ POS shift rights), role profiles | Implemented | Tested (all roles in scenario tests; 20/20 logins on customer site) |

## Needs a decision or setup outside this app

1. **VAT legality:** 22% is the client's historical figure. An accountant must confirm it, and also confirm whether purchase VAT on liquor is creditable. If it isn't, change the purchase template's category to *Valuation and Total*. Then tick the approval on the Item Tax Template.
2. **Email:** configure an outgoing Email Account so notifications also go by email. In-app notifications already work.
3. **Brand substitution and KOT:** see Blocked above.
