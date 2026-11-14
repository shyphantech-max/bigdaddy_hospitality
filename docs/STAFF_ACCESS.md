# Staff Access: Departments, Logins and Permissions

_Customer site `bigdaddy-uat.localhost` (http://localhost:8000). Verified 14 Nov 2026: all 19 logins work over HTTP and 38/38 permission checks pass (`docs/scripts/verify_staff.py`)._

The logins are **role mailboxes** on `bigdaddy.in`, not named people. Before go-live, Big Daddy should:
- rename each login to a real employee, or create personal logins with the same role profile;
- change every password.

No outgoing email account is configured, so creating users sent no emails. Passwords are in `~/frappe-bench/config/bigdaddy_staff_logins.csv` (mode 600), never in git.

| Department | Login | Role profile | Can do | Cannot do |
|---|---|---|---|---|
| Management | gm@bigdaddy.in | BD General Manager | Everything operational and financial, configure plans and outlets, issue complimentary passes, reverse redemptions | System setup and user admin |
| IT | it.admin@bigdaddy.in | BD IT Administrator | System Manager: users, roles, settings | — |
| Accounts | finance.head@bigdaddy.in | BD Finance Head | Full accounting, cancel invoices and payments, reports | Purchasing and stock masters |
| Accounts | accounts@bigdaddy.in | BD Accounts Executive | Invoices, payments, journals, bank reconciliation | Cancel / financial settings |
| Purchase | purchase.head@bigdaddy.in | BD Purchase Head | Suppliers, RFQ, PO approval, items | Accounts |
| Purchase | purchase@bigdaddy.in | BD Purchase Executive | Material requests, POs, receipts | Supplier masters, accounts |
| Stores | stores.head@bigdaddy.in | BD Stores Head | Warehouses, items, transfers, stock audits | Accounts |
| Stores | stores@bigdaddy.in | BD Store Keeper | Stock entries and transfers | Item masters, accounts |
| Front Office | frontoffice.head@bigdaddy.in | BD Front Office Head | Sell and issue passes, bill and collect payment, check-in, reports | Ledger, journals, cancelling invoices |
| Front Office | entrydesk1@, entrydesk2@bigdaddy.in | BD Entry Desk Executive | Sell and issue passes, bill and collect payment (**BD Cashier**), check-in | Ledger, journals, cancelling invoices, users |
| Food & Beverage | fnb.manager@bigdaddy.in | BD F&B Manager | Redeem, reverse redemptions, outlet stock | Accounts |
| Food & Beverage | aishorum.captain@, hightide.captain@, hazoor.captain@, daddysclub.captain@bigdaddy.in | BD Outlet Captain | Look up pass, redeem entitlements | Billing, purchasing, stock |
| Sales | sales.head@, bookings@bigdaddy.in | BD Sales & Bookings | Online, agent and corporate bookings, issue passes, collect payment | Ledger |
| Audit | auditor@bigdaddy.in | BD Auditor | Read the General Ledger and reports | Create or change anything |

## BD Cashier role (custom)

ERPNext only allows **Accounts User** to submit invoices, but that role also exposes the General Ledger and journals. **BD Cashier** grants only:
- create, submit and print on Sales Invoice and Payment Entry (no cancel);
- read on Mode of Payment.

It's applied by `bigdaddy_hospitality.setup.permissions.ensure_cashier_permissions` on install and every migrate.

## Not yet in scope

- **Per-outlet restriction for captains.** Today any captain can redeem at any outlet. Next step: User Permissions on Outlet.
- **HR / payroll.** The HRMS app isn't installed.
- **Password policy and 2FA.** Enable them in System Settings before go-live.
