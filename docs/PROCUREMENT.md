# Big Daddy procurement customisation

ERPNext 16.55 / Frappe 16.56. Work done 27 Nov 2026. The app is `bigdaddy_hospitality`; ERPNext and Frappe core
files are untouched (`git status` clean in both).

**Status words used below.** Tested = implemented and covered by a passing automated test or a recorded check.

| Site | State |
|---|---|
| Dev (`bigdaddy.localhost`) | Applied and enabled. 24 procurement tests pass. |
| Rehearsal (`bigdaddy-rehearsal.localhost`) | Restored from the UAT backup of 27 Nov 19:22. Applied and enabled; end-to-end run verified. |
| UAT (`bigdaddy-uat.localhost`) | **Not applied.** The controls are OFF. The new hooks and code are present but do nothing there. |

## 1. How it is built

- **One switch.** Everything is controlled by *BD Procurement Settings > Enabled*. With the switch off a site behaves
  exactly as before: the single Purchase Manager approval, and draft POs on approval. The app folder is shared by every
  site, so every handler checks the switch first.
- **Material Request stays the underlying document.** It runs as two separate flows, *Purchase Requisition* (type
  Purchase) and *Material Indent* (Material Transfer / Material Issue). Each flow has its own title, number series,
  approval path and visibility. This keeps ERPNext's stock checks, issue vouchers and RFQ/PO mapping instead of
  duplicating them.
- **Segregation uses Frappe User Permissions** on Company and *BD Location*. They are enforced on the server for
  lists, reports, link searches, get/save and the REST API. The company / location selector in the sidebar only
  chooses among what those permissions allow, and remembers the choice.

## 2. New DocTypes (module Big Daddy Hospitality)

| DocType | Purpose |
|---|---|
| BD Location | GST registration / place of business: company, GSTIN (checksum-validated, PAN must match the company), billing and delivery address, location store, cost centre, client-verification stamp |
| BD Procurement Settings (+ BD Approval Level, BD Approval Threshold) | Approval levels and roles, value thresholds, approval basis, minimum quotations, stock-check mode, budget mode, PO rules, PO terms |
| BD Approval Log | Approval trail rows (level, action, user, time, remarks) on requisitions, comparisons and tenders |
| BD Purchase Team (+ Member, Category) | Purchasing groups and the item groups they buy |
| BD Procurement Task | An approved requisition line (or part of it) assigned to a purchaser or team; carries RFQ, comparison and PO links |
| BD Quotation Comparison (+ Item) | Techno-commercial comparison with landed cost and commercial approval; creates POs |
| BD Tender (+ Item, Supplier, Bid) | Recurring-category tender: consumption analysis, quoted rates, award approval, agreed rates |

Reports: *BD Procurement Aging* and *BD Procurement Team Performance*.

## 3. Changes to standard DocTypes (site layer: custom fields and property setters)

| DocType | Changes |
|---|---|
| Company | Document Code (GGHL, WRE, GAE, LEPL); Legal Name |
| Address | GSTIN |
| Department | Department Head (the L1 approver); Budget Cost Center |
| User | Department, Designation, Reporting Manager |
| Material Request | Location, Location GSTIN, Priority, Urgency Justification, Purpose (Department Requirement / Store Replenishment), Estimated Value, Approval Levels Required, Assignment status, Approval Log |
| Request for Quotation | Location, GSTIN, Quotation Deadline, Payment Terms, Commercial Terms |
| RFQ Item | Procurement Task |
| Supplier Quotation | Location, GSTIN, Payment Terms Offered, Credit Days |
| Supplier Quotation Item | Brand, model, capacity, specifications, warranty, free services, transport / installation / other charges, technical and commercial deviations |
| Supplier | Classification (Prospective / Registered / Blocked), rating, registered by / on |
| Purchase Order (+ Item) | Location, GSTIN, Quotation Comparison, Tender references |
| Purchase Receipt, Stock Entry | Location, GSTIN |

**Form layout (Purchase Requisition).**

- *Hidden:* naming series, title, barcode scanner, letterhead, price list, manufacturing fields, and supplier selection on requisition lines.
- *Relabelled:* "Set Warehouse" is now *Delivery Location (Store)* and sits in the header; "Item Code" is *Code*; "Terms" is *Voucher Remarks*.
- *Item grid:* UOM comes before Qty, and Required By is the last column. Excel upload is hidden on the form (Data Import still works for the implementation team).
- *Requisition For:* the type list offers Purchase / Material Transfer / Material Issue only.
- *Shortcuts removed:* ERPNext's Get Items From (BOM, Sales Order, Product Bundle) and Create (PO, RFQ, Supplier Quotation) shortcuts are removed. They would bypass assignment and commercial approval, and the server refuses them anyway.

## 4. Companies and GST locations (client data; verification still to be recorded)

| Company (code / abbreviation) | Location | GSTIN | Store / cost centre |
|---|---|---|---|
| Golden Globe Hotels Private Limited (GGHL / BD) | GGHL-HO Head Office (Kamala House, Panjim) | 30AADCG3017B1ZL | Head Office Store - BD |
| | GGHL-MRJ Morjim | 30AADCG3017B2ZK | Morjim Store - BD |
| Worldwide Resorts and Entertainment Pvt. Ltd. (WRE) | WRE-HO Head Office (Kamala House) | 30AABCW8084A1ZO | Head Office Store - WRE |
| | WRE-ORN Orion Premiere Hotel (St. Inez) | 30AABCW8084A2ZN | Orion Premiere Hotel Store - WRE |
| | WRE-BMB Bambolim (Aldeia De Goa) | 30AABCW8084A3ZM | Bambolim Store - WRE |
| Golden Affairs and Entertainment Pvt. Ltd. (GAE) | GAE-MIR Miramar | 30AAJCG9921G1ZO | Miramar Store - GAE |
| Lotto Entertainment Private Limited (LEPL) | LEPL-CAN Candolim | 30AAFCL4128E1Z2 | Candolim Store - LEPL |

- **GSTIN checks.** All seven GSTINs pass format and checksum. The PAN is consistent within each company, and the PAN's 5th letter matches the legal name.
- **Existing company.** The Golden Globe company keeps its existing abbreviation `BD`; renaming it would rename every account. Document numbers use the separate Document Code instead.
- **New companies.** The three new companies use ERPNext's *Standard* chart of accounts, plus the app's GST accounts and tax templates.

## 5. Numbering

| Document | Format |
|---|---|
| Material Indent | `{code}/MI/{FY}/#####` |
| Purchase Requisition | `{code}/PR/{FY}/#####` |
| RFQ | `{code}/RFQ/{FY}/#####` |
| Supplier Quotation | `{code}/SQ/{FY}/#####` |
| Quotation Comparison | `{code}/QC/{FY}/#####` |
| Tender | `{code}/TND/{FY}/#####` |
| Purchase Order | `{code}/PO/{FY}/#####` |
| Material Issue (Stock Entry issue / transfer) | `{code}/MIS/{FY}/#####` |
| Goods Receipt | `{code}/GRN/{FY}/#####` |
| Procurement Task | `{code}/TASK/{FY}/#####` |

- **Financial year.** Shown as `26-27` and taken from the fiscal year (1 April start). Numbering restarts at 00001 each year.
- **Series forced on the server.** Users cannot pick or type a series, and renaming is off.
- **Concurrency.** Frappe's series counter uses `SELECT ... FOR UPDATE`.
- **Cancelled documents.** They keep their number; amendments get `-1`. Existing documents keep their old numbers.

## 6. Approval workflow

**Levels.** Each level is approved by a role; level 1 must also be the head of the requesting department.

| Level | Authority | Role |
|---|---|---|
| L1 | Department head | `BD Department Head`, and the approver must be that department's *Department Head* (the department tree is walked upwards) |
| L2 | Finance | `BD Finance Approver` |
| L3 | Operations | `BD Operations Head` |
| L4 | Corporate Management | `BD Corporate Management` |
| L5 | Ownership | `BD Ownership` |

Levels and roles are configurable in *BD Procurement Settings*; the workflows are regenerated when they change.

**Value thresholds (configurable).**

| Value | Approval |
|---|---|
| Up to INR 5,00,000 | L1–L3 |
| Up to INR 10,00,000 | L1–L4 |
| Above INR 10,00,000 | L1–L5 |

The thresholds apply to the estimated requisition value, the final commercial value, or both (setting *Apply Thresholds On*; the default is Both, pending the client).

**The flows.**

| Document | Path |
|---|---|
| Material Indent | Draft → Pending Department Head → Sent to Store (submitted) → partial / full Issue Vouchers |
| Purchase Requisition | Draft → L1 → L2 → L3 [→ L4 → L5] → Approved (submitted) → Purchase Head assigns |
| Quotation Comparison | Draft → L2 Finance → L3 Operations [→ L4 → L5 by final value] → Approved → Purchase Orders |
| Tender | Draft → Open → Closed → L2 → L3 → Awarded |

At each pending level the actions are *Approve*, *Reject* and *Return for Correction*. Approval never creates a Purchase Order.

**Server-side guards.** These apply to the UI, the REST API, imports and direct saves.

- No self-approval: neither the owner nor the requester can approve.
- Level 1 can only be given by the head of the requesting department.
- Purchase roles cannot approve departmental requirements.
- Rejecting or returning requires a reason.
- Every action is logged with user, date-time and remarks.
- If items, quantities or rates change while a requisition is pending, it goes back to L1.
- The next approvers are notified.
- Urgent requisitions are escalated hourly after the configured number of hours.

## 7. Role and permission matrix

| Role | Material Request | Procurement Task | RFQ / Supplier Quotation | Comparison | Purchase Order | Supplier |
|---|---|---|---|---|---|---|
| BD Department Requester (Department User) | Create; see own + own department | – | – | – | – | – |
| BD Department Head | Create / approve L1; see headed departments | – | – | – | – | – |
| BD Finance Approver / Operations Head / Corporate / Ownership | Approve own level; see all | – | – | Approve own level | – | – |
| BD Purchase Executive | Read only requisitions with tasks assigned to them | Own tasks + unclaimed tasks of own team | Create / submit, only from own tasks | Prepare, send for approval | Create from approved comparison | Add prospective suppliers |
| BD Purchase Head | Read approved requisitions; assign, cancel | All; assign, reassign, cancel | Full | Full | Approve (existing PO workflow) | Register / block |
| BD Store Head | Full on indents and requisitions | – | – | – | – | – |
| Stock User (store keeper) | Approved indents only | – | – | – | – | – |
| BD Implementation Team | Protected configuration (fields, workflows, print formats, settings, permissions) | | | | | |

These rights are enforced by `permission_query_conditions` and `has_permission` hooks, plus role permissions; hiding a menu item is not relied on for security. The role profiles were extended and their existing roles kept:

| Role profile | Roles added |
|---|---|
| BD Purchase Executive | BD Purchase Executive |
| BD Purchase Head | BD Purchase Head, BD Purchase Executive, Item Manager |
| BD Stores Head | BD Store Head |
| BD Finance Head | BD Finance Approver |
| BD General Manager | BD Operations Head |

New profiles: BD Department User, BD Department Head, BD Corporate Management, BD Ownership and BD Implementation Team.

## 8. Users (provisional until the client confirms roles and access)

| Login | Profile | Company access |
|---|---|---|
| sarika@, angaraj@, srinivas@, shubham@, prathamesh@bigdaddy.in | BD Purchase Executive | all four |
| purchase@bigdaddy.in (exists on UAT, updated; role to be confirmed) | BD Purchase Executive | all four |
| neha.pednekar@worldwiderealty.in | BD Purchase Executive | WRE only |
| abhishekjoshi@bigdaddy.in | BD Purchase Head; reporting manager of the executives | all four |

- **No e-mail and no passwords.** No e-mail is sent and no common or temporary password is set.
- **Activation links.** One set-password link per new user is written to `~/frappe-bench/config/<site>.purchase_activation_links.csv` (mode 0600). The links expire per *System Settings*.
- **Issuing links after approval:** `bench --site <site> execute bigdaddy_hospitality.procurement.setup.issue_activation_links`.

## 9. Sourcing rules

- **Assignment.** The Purchase Head assigns a whole requisition, or chosen lines, to purchasers or teams. The item group suggests a team. Each line's quantity can be assigned only once; target date, priority, instructions and reassignment with a reason are supported.
- **RFQ.** Created only from tasks (Create RFQ on a task, or from the task list), and only for approved requisitions. RFQ quantity cannot exceed the assigned quantity. Prospective suppliers can be invited and can quote. Each RFQ has an RFQ print, an Excel quotation template and Excel import (which creates a draft Supplier Quotation), plus WhatsApp click-to-chat.
- **Suppliers.**
  - New suppliers start as *Prospective*; only the Purchase Head can register or block them.
  - Registering requires a GSTIN, or GST category Unregistered.
  - Duplicates are refused by GSTIN, PAN, normalised legal name, email and mobile.
  - Suppliers that existed before go-live are set to *Registered*.
- **Comparison.**
  - Landed cost = qty × basic − discount + GST + transport + installation + other charges.
  - The lowest comparable landed cost is highlighted but never selected automatically. Item-wise recommendations are allowed.
  - A justification is required for fewer than the minimum quotations, a non-lowest choice, or deviations.
- **Purchase Order.** Only from an approved comparison or awarded tender, and only to a Registered supplier. It cannot exceed the approved quantity (across all POs) or the approved rate, and the tender's validity is checked. Company, GSTIN, billing and delivery addresses, rates, references and the standard PO terms are filled automatically.

## 10. Budget

ERPNext's own Budget is the source: one budget per company, cost centre and account, with annual or distributed (monthly / quarterly) amounts.

- **Budget Position.** The requisition form shows allocated, actual, committed, available, this requisition and utilisation %, to finance and approver roles only.
- **No double counting.** A requisition stops counting as committed once it is ordered.
- **At L2.** The setting *Budget Validation* (Off / Warn / Stop) applies; Stop can be overridden only by the configured exception role, and that override is logged.
- **ERPNext's own check.** ERPNext's budget check still runs on submit if *Applicable on Material Request / PO* is ticked in a Budget.
- **Lines.** Requisition lines take the department's budget cost centre, else the location's.
- **No amounts loaded.** Budget amounts are client input; none are created.

## 11. Dashboards, prints, communication, audit

- **Workspaces.** *Purchase Head Dashboard* (13 cards, 4 charts), *My Procurement* (10 cards, each filtered to the logged-in purchaser) and *Approvals* (7 cards; it stacks on phones). Every card is a live count under the viewer's own permissions and opens the filtered list.
- **Print formats.** BD Requisition (title PR or MI by type), BD Request for Quotation, BD Supplier Quotation, BD Quotation Comparison, BD Tender, BD Purchase Order, BD Material Issue and BD Goods Receipt.
  - *Header:* the company's legal name and logo, plus the location's GSTIN and registered address.
  - *Content:* approval trail, voucher remarks, signature lines and page numbers.
  - *Watermarks:* DRAFT, APPROVAL PENDING or CANCELLED; none once approved. Printing cancelled documents is enabled for this.
  - *Default:* each is the default format for its document, and non-implementation users do not get the format, letterhead or style selectors.
- **Communication.**
  - 11 e-mail templates: PR submission, approval request, approval confirmation, rejection, urgent, assignment, RFQ invitation, quotation reminder, commercial approval, PO and tender invitation.
  - 7 e-mail Notifications created **disabled**. Enable them once an outgoing e-mail account is approved.
  - In-app notifications are active now.
  - WhatsApp is click-to-chat with predefined text and no public document links.
- **Audit.**
  - Track changes is on for the procurement, master and configuration doctypes.
  - Version, Activity Log and Access Log cannot be changed or deleted except by Administrator.
  - Live transactions cannot be deleted once they leave their first draft.
  - Configuration doctypes can be changed only by the BD Implementation Team or Administrator (the emergency account). Changes are versioned, and the code is the source of truth for rollback.

## 12. Tests

`bench --site bigdaddy.localhost run-tests --app bigdaddy_hospitality`: **47 of 48 pass**.

- **New tests.** `tests/test_procurement_flow.py` has 24 tests covering the 30 acceptance cases of the brief; all pass.
- **The one failure.** `test_s7_sales_vat_example` expects 22% alcohol VAT on a sales invoice and fails on dev.
  - *Why:* the invoice gets no tax rows since the uncommitted GST work of 15 Nov changed the default sales template to *In-State VAT and GST*.
  - *Not caused by this work:* it fails with the procurement controls off, and no procurement code touches Sales Invoice.
  - *Action:* needs the accountant's GST/VAT decision; it was not changed here.
- **Existing tests adjusted.** They now run the legacy flow explicitly (controls off, rolled back after the class). The date-dependent dashboard test now uses a non-POS invoice.
- **Rehearsal on the UAT clone.** All 20 staff logins work, existing document counts are unchanged, the GL is balanced, existing requisition states are valid, and a real end-to-end run (requisition → three approvals → assignment → RFQ → quotation → comparison → two approvals → PO) passed and was rolled back.

## 13. Deploy to UAT (needs the client's go-ahead)

```bash
cd ~/frappe-bench
export PATH="/opt/homebrew/opt/mariadb@11.8/bin:$HOME/.local/bin:$PATH"   # MariaDB client for backups
bench --site bigdaddy-uat.localhost backup --with-files
bench --site bigdaddy-uat.localhost execute bigdaddy_hospitality.procurement.setup.apply \
  --kwargs '{"companies": 1, "users": 1, "enable": 1}'
```

Then set *Department > Department Head* for each department, give the L4 / L5 roles to real people, and verify that the
staff logins work. After that, clear the site cache and reload the web process; see the CSS note in LOCAL_SETUP.

## 14. Rollback

1. **Instant (no data change):** `bench --site <site> execute bigdaddy_hospitality.procurement.setup._enable --kwargs '{"on": 0}'`,
   then `bench --site <site> execute bigdaddy_hospitality.setup.operations.setup_requisition_workflow`. This restores the
   previous workflow and PO-on-approval behaviour; documents and numbers created meanwhile stay valid.
2. **Full:** restore the backup taken before deployment (`bench --site <site> restore <file> --with-private-files ...`).

## 15. Requisition & RFQ enhancements (client feedback, 27 Nov 2026)

Own switch: *BD Procurement Settings → Requisition & RFQ Enhancements*, plus *Regular Requisition: Minimum Days to
Required By* (default 7). Applied with `bench --site <site> execute bigdaddy_hospitality.procurement.enhancements.apply_enhancements`
(re-runnable; also re-applied after every migrate on sites where the switch is on).

* **Dates.** Regular PR lines and header must be at least N days after the requisition date (form default + date
  picker minimum + server check). Urgent PRs may be earlier with a *Reason for Urgency* and evidence (image or notes).
* **Purchase history.** Latest submitted Purchase Receipt / Purchase Invoice / Purchase Order of the same company
  (no drafts, cancellations or returns; BD Location user permissions respected). Price per stock UOM, location, date.
* **Values.** `rate`, `amount`, line tax and *Estimated Value* are permission level 1 on Material Request.
  Read: System Manager, Purchase Manager / User, BD Purchase Head / Executive, Accounts Manager / User,
  BD Finance Approver, BD Operations Head, BD Corporate Management, BD Ownership, Auditor, BD Implementation Team.
  Write: System Manager, Accounts Manager / User, BD Finance Approver, Purchase Manager, BD Purchase Head.
  Rates sent by anyone else are replaced by the historical estimate (budgets keep working).
* **Specifications.** Child table *BD Requisition Specification* linked to each line by `bd_spec_key`; copied to
  RFQ lines (`bd_technical_specifications`, `bd_brand`, … ) from approved PRs and re-copied on every save.
* **RFQ.** *RFQ Deadline* (`bd_submission_deadline`) mandatory; the deadline line is kept in the supplier message;
  *Quotations* "n of m received"; list shows Overdue and has *Overdue RFQs* / *Due in 3 days* filters.
* **Supplier Quotation.** *Create → Quotation* removed and refused on the server; a second live quotation from the same
  supplier for the same RFQ is refused (cancel + amend to revise). *Compare Supplier Quotations* opens (or creates)
  the RFQ's Quotation Comparison.
* **Purchase Orders** against a supplier quotation need its approved comparison (supplier and rate checked). Sites
  with the full controls keep their stricter guard.
* **Communication.** E-mail template *BD RFQ to Supplier* (default on RFQs, PDF attached) is rendered per supplier.
  WhatsApp buttons open wa.me with the items, deadline and a share-key link to the RFQ PDF (valid until 30 days
  after the deadline; the link uses the address the user is browsing on, so it works for suppliers only on a public URL).
* **Item quick-create** on the PR line for purchase / stores / item-master roles; duplicates by name refused; each
  new item carries a review note for the item master team.
