# Development Roadmap: Big Daddy Hospitality ERP (DRAFT for review)

_Status: **proposal, awaiting client review.** No custom development has started. Base platform: Frappe 16.56 / ERPNext 16.55, verified locally (see LOCAL_SETUP.md)._

## 1. Business understanding: unconfirmed

**Research limits:**
- `bigdaddy.in` refused connections from our research tool, so its content couldn't be reviewed.
- The public sources found were low-quality aggregators. What follows is a **hypothesis to confirm**, not a fact base.

**Working hypothesis:**
- An offshore casino and entertainment venue in Goa.
- Guests buy a **tiered entry package**. Reported inclusions are a buffet dinner, unlimited snacks, and drinks by tier, possibly plus play credit.
- **There is no evidence of hotel room inventory.** A related "Strike" venue operates inside a third-party hotel.

**Scope assumption:**
- Gaming operations are **out of scope**: tables, chips, cage, player rating and surveillance are regulated, specialist systems.
- The ERP integrates with the gaming system only for financial postings.
- **Hotel PMS (module F) is excluded** unless room operations are confirmed.

## 2. Fit-gap headline (verified against v16 source)

| Need | v16 standard? | Approach |
|---|---|---|
| Procurement, PO approval, RFQ / supplier quotation, GRN, 3-way match, payments, returns | Yes (Material Request, RFQ, Supplier Quotation, PO, PR, PI, Payment Entry, Workflow) | Configure |
| Central + outlet warehouses, transfers, batch / expiry, reorder, stock audit, valuation | Yes (Warehouse tree, Stock Entry, Batch, Stock Reconciliation, Reorder) | Configure |
| Multi-outlet accounting, cost centres, budgets, bank reconciliation, P&L / BS | Yes (Accounting Dimensions, Cost Centre, Budget, Bank Reconciliation Tool) | Configure |
| GST invoices, e-invoice, GSTR | No; not in core | India Compliance app (`version-16` branch exists, **untested**) |
| Cashier shifts, opening float, closing reconciliation, split payment | Yes (POS Opening / Closing Entry; split payment verified) | Configure + extend (denomination count, variance approval) |
| Discounts, combos, happy hours | Partly (Pricing Rule, Promotional Scheme, Product Bundle, Coupon) | Configure + approval guard |
| **Tables, KOT, KDS, captain ordering** | **No.** The Restaurant module is absent in v16. | Evaluate **URY** (`version-16` branch, active, AGPL-3.0; README warns of no back-compat guarantee) **or** build in the custom app |
| **Recipe costing & recipe-based consumption** | Partly (BOM exists, but is manufacturing-oriented) | Custom: menu-item recipe → backflush ingredients on POS sale |
| Wastage / spoilage | Partly (Material Issue + reason) | Custom reason codes + approval + report |
| **Entry packages, entitlements, wristband / QR validation, redemption** | **No** | Custom DocTypes in `bigdaddy_hospitality` |
| Package revenue split (F&B vs entry vs gaming credit) for GST / accounting | No | Custom, posting via standard Journal Entry / Sales Invoice items |
| Payment gateway reconciliation | Partly (Payment Request, Bank Reconciliation) | Integration per gateway |
| Expense claims | Separate HRMS app (`version-16`) | Install only if needed |

## 3. Proposed custom app: `bigdaddy_hospitality`

All changes go through hooks, DocTypes, custom fields (fixtures), workflows and server-side validation. **There are no ERPNext core edits.**

| Module | Key DocTypes (proposed) | Builds on |
|---|---|---|
| Outlet | Outlet (links Warehouse, Cost Centre, POS Profile, Kitchen Stations) | Warehouse, Cost Center, POS Profile |
| Menu & Recipe | Menu Item Recipe, Recipe Ingredient, Recipe Cost Snapshot | Item, UOM Conversion, Item Price |
| Restaurant Ops (*only if URY is rejected*) | Dining Table, Order Ticket, KOT, Kitchen Station | Sales Invoice (POS) |
| Guest Packages | Package Plan, Package Inclusion, Package Booking, Guest Pass (QR), Redemption Log | Customer, Sales Invoice, Payment Entry |
| Controls | Discount Approval, Void / Comp Log, Shift Variance Approval | Workflow, POS Closing Entry |
| Wastage | Wastage Entry → Stock Entry (Material Issue) | Stock Entry |
| Integrations | Gateway settlement import, gaming-system GL feed (TBD) | Bank Transaction, Journal Entry |

## 4. Sprints

Each sprint ends with a demo and acceptance sign-off.

| Sprint | Scope | Depends on | Definition of done |
|---|---|---|---|
| **0: Foundation** ✅ mostly done | Local bench, verification, env docs | — | Done: 14/14 checks pass. **Open:** scaffold app repo, CI, move docs into repo, free disk space |
| **1: Core ERP config** | Legal entities, CoA (Indian hospitality), cost centres per outlet, warehouses, item master and UOMs, procurement workflow with approval limits, India Compliance install and test | Company / GST details, outlet list, approval matrix | P2P and stock transfer journeys run end-to-end on a fresh site with client masters; GST invoice validated by client accountant |
| **2: Restaurant POS** | URY evaluation spike (2–3 days) → adopt or build; tables, KOT / KDS, menu and pricing, shift open / close with denomination count, variance approval, recipe backflush | Sprint 1; URY decision | Order → KOT → bill → split payment → ingredient consumption → GL, verified per outlet; shift close variance requires approval |
| **3: Guest packages** | Package plans and inclusions, booking and payment, QR pass, entry validation, F&B redemption against entitlement, refunds / cancellation rules, revenue split | Confirmed package rules and tax treatment | Package lifecycle demo, including duplicate-scan prevention, partial redemption, cancellation and reversal postings |
| **4: Reporting** | Outlet P&L, food-cost %, consumption vs theoretical, wastage, procurement analytics, shift / cashier reports, dashboards | Sprints 1–3 data | Reports reconcile to GL and stock ledger for a test month |
| **5: QA & go-live readiness** | Automated tests (Frappe test runner), role / permission matrix tests, E2E journeys, migration rehearsal, backup / restore drill, security review, UAT, deployment guide | All | UAT sign-off; restore drill timed; zero open P1 / P2 defects |

## 5. Key risks

1. **Scope:** the business model isn't confirmed (rooms? gaming integration? number of outlets / vessels?).
2. **URY maturity:** it states it has no stable release. The evaluation must cover upgrade path, licence (AGPL-3.0 per the repo; `hooks.py` says MIT, so this needs clarifying), and offline behaviour.
3. **Package taxation:** splitting bundled entry + F&B + liquor for GST and state excise needs the client's CA to sign off before design.
4. **Offline POS:** ERPNext POS needs connectivity. Venue network reliability must be assessed.
5. **Dev workstation disk:** about 4 GB free.

## 6. Questions for the client (needed before Sprint 1)

1. Legal entities and GSTINs. Is it one company with several outlets, or multiple companies?
2. List of outlets / counters / kitchens. Are any on vessels with intermittent connectivity?
3. Are there hotel rooms or stays (owned / operated) in scope? If not, module F is dropped.
4. Exact package tiers, inclusions, validity, refund rules, and how play credit is accounted.
5. Gaming / casino management system in use, and what (if anything) must post to the ERP.
6. Payment methods and gateways (cards, UPI, wallets) and current reconciliation pain points.
7. Is liquor inventory subject to state excise reporting?
8. Approval matrix: discounts, voids, comps, purchase limits, shift variances.
