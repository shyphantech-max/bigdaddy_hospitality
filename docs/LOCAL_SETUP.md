# Local Setup: ERPNext v16 Development Bench

_Verified working 14 Nov 2026. Read ENVIRONMENT_ASSESSMENT.md first for the reasoning behind these choices._

## Stack

| Layer | Version | Where |
|---|---|---|
| Frappe | 16.56.0 (`version-16`) | `~/frappe-bench/apps/frappe` (shallow clone) |
| ERPNext | 16.55.0 (`version-16`) | `~/frappe-bench/apps/erpnext` (git worktree of `/Users/vikassaroj/erpnext`) |
| Python | 3.14.10 | `~/frappe-bench/env` |
| Node / Yarn | 26.13.1 / 1.22.22 | Homebrew / npm global |
| MariaDB | 11.8.9 | `127.0.0.1:3307`, datadir `~/frappe-bench/mariadb/data`, config `~/frappe-bench/config/mariadb.cnf` |
| Redis | 8.10 | cache `:13000`, queue `:11000` (bench-managed) |
| Customer site | `bigdaddy-uat.localhost` | **default site, served at http://localhost:8000**. Company *Golden Globe Hotels Private Limited* (abbr `BD`), Big Daddy app + branding, staff logins, no test data |
| Dev/test site | `bigdaddy.localhost` | developer mode, `allow_tests`, holds `VERIFY-*` test data. Use via CLI (`bench --site bigdaddy.localhost ...`) |
| Custom app | `bigdaddy_hospitality` | `~/frappe-bench/apps/bigdaddy_hospitality` (own git repo, branch `version-16`) |

> **The development server serves only the default site.** `bench serve` pins itself to
> `default_site`, so every hostname on :8000 shows that site. To switch which site the browser
> shows: `bench use <site>`, then restart `bench start`. (Production uses nginx, which routes by hostname.)

## Daily use

Add this to `~/.zshrc` once:

```bash
export PATH="$HOME/.local/bin:/opt/homebrew/opt/mariadb@11.8/bin:$PATH"
```

Then start everything:

```bash
cd ~/frappe-bench
bench start          # starts mariadb, redis x2, web :8000, socketio :9000, watch, scheduler, worker
```

- **URL:** http://localhost:8000 (the customer site). Desk is at `/desk` in v16; `/app` redirects there.
- **Administrator password:** `~/frappe-bench/config/.admin_password_uat` (customer site) and
  `~/frappe-bench/config/.admin_password` (dev site), both mode 600.
- **Staff logins:** `~/frappe-bench/config/bigdaddy_staff_logins.csv` (mode 600). See STAFF_ACCESS.md for
  what each department can do. Passwords are never committed to git.
- **MariaDB root password:** `~/frappe-bench/config/.mariadb_root_password` (mode 600).
- **Stop:** Ctrl-C in the `bench start` terminal. This also stops MariaDB.

## Rebuild from scratch (reproducible procedure)

```bash
# prerequisites
uv python install 3.14
uv tool install --python 3.14 frappe-bench
npm install -g yarn
HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_UPGRADE=1 brew install mariadb@11.8 pkgconf
export PATH="$HOME/.local/bin:/opt/homebrew/opt/mariadb@11.8/bin:$PATH"

# compile mysqlclient against MariaDB's client library, not MySQL 9's
export PKG_CONFIG_PATH=/opt/homebrew/opt/mariadb@11.8/lib/pkgconfig
export MYSQLCLIENT_CFLAGS="-I/opt/homebrew/opt/mariadb@11.8/include/mysql"
export MYSQLCLIENT_LDFLAGS="-L/opt/homebrew/opt/mariadb@11.8/lib -lmariadb"

cd ~ && bench init --frappe-branch version-16 --python ~/.local/bin/python3.14 frappe-bench
cd ~/frappe-bench

# isolated MariaDB (write config/mariadb.cnf as in this repo, then:)
mkdir -p mariadb/data mariadb/run
mariadb-install-db --defaults-file=config/mariadb.cnf --basedir=/opt/homebrew/opt/mariadb@11.8 --auth-root-authentication-method=normal
# prepend to Procfile:
#   mariadb: /opt/homebrew/opt/mariadb@11.8/bin/mariadbd --defaults-file=config/mariadb.cnf
bench set-config -g db_host 127.0.0.1
bench set-config -g db_port 3307
bench start &        # then set the root password with ALTER USER (store it in config/.mariadb_root_password, chmod 600)

# ERPNext version-16 as a worktree of the existing clone
git -C /Users/vikassaroj/erpnext worktree add -b version-16 ~/frappe-bench/apps/erpnext origin/version-16
echo erpnext >> sites/apps.txt
bench setup requirements --python erpnext && bench setup requirements --node erpnext && bench build --app erpnext

bench new-site bigdaddy.localhost --db-root-username root --db-root-password "$(cat config/.mariadb_root_password)" \
  --admin-password "$(cat config/.admin_password)" --install-app erpnext --set-default
bench --site bigdaddy.localhost set-config developer_mode 1
bench --site bigdaddy.localhost enable-scheduler
# restart bench start so the web server and workers load erpnext, then run the setup wizard
```

**Customer site build (what was run):**

```bash
bench new-site bigdaddy-uat.localhost ... --install-app erpnext --install-app bigdaddy_hospitality
# setup wizard: Golden Globe Hotels Private Limited / BD / India / INR / FY Apr-Mar
bench --site bigdaddy-uat.localhost execute bigdaddy_hospitality.setup.install.setup_big_daddy \
  --kwargs '{"company": "Golden Globe Hotels Private Limited"}'
bench --site bigdaddy-uat.localhost execute bigdaddy_hospitality.setup.staff.setup_staff \
  --kwargs '{"company": "Golden Globe Hotels Private Limited", "domain": "bigdaddy.in"}'
bench use bigdaddy-uat.localhost      # then restart bench start
```

**Gotchas we hit:**
- `bench new-app` / `install-app` while `bench start` runs crashes the scheduler (it cannot import the new
  app) and honcho stops everything. Restart `bench start` after adding an app.
- Theme CSS must be an asset **bundle** (`*.bundle.css`). Plain `/assets/...css` files are cached by browsers
  for 12 hours, so users keep seeing the old design; bundles get a new hashed name on every `bench build`.
- Updating a Role Profile re-syncs its users through a queued job; `setup_staff` re-saves users so roles
  apply immediately.
- `bench init` aborts without `pkg-config`.
- Workers started before an app is installed fail every job for that app with `ModuleNotFoundError`. Restart `bench start` after installing any app.
- Installing `mariadb@11.8` upgrades `simdjson`, which breaks Node bottles built against the older library. The fix is `brew upgrade node`.

## Setup wizard values used

- **Company:** `Big Daddy Hospitality Dev` (abbr `BDH`). This is a placeholder until the legal entity is confirmed.
- **Locale:** India, INR, Asia/Kolkata.
- **Chart of accounts:** Standard.
- **Fiscal year:** 2026-04-01 → 2027-03-31.

## Verification (14 Nov 2026): 14/14 functional checks passed

Script: `docs/scripts/verify_erp.py`. Run it from `~/frappe-bench/sites` with `../env/bin/python ../docs/scripts/verify_erp.py bigdaddy.localhost`.

| Check | Result |
|---|---|
| DB connection | MariaDB 11.8.9, setup complete |
| Company / CoA / FY / cost centres | 94 accounts, FY 2026-2027, 2 cost centres |
| Users & roles | Created user with Sales/Accounts/Stock User roles. Permission allowed creating a Sales Invoice and denied deleting a Company. |
| Purchasing | PO → Purchase Receipt (SLE posted) → Purchase Invoice (GL posted) → Payment Entry, outstanding 0 |
| Inventory | 20 Kg received, valued at INR 5,000; Material Transfer between warehouses |
| Selling | Sales Order → Delivery Note (COGS posted) → Sales Invoice → Payment Entry |
| POS | POS Profile → Opening Entry → POS sale with split payment (Cash 300 + UPI 200) → Closing Entry submitted. v16 default POS invoice type is **Sales Invoice**. |
| Accounting reports | P&L, Trial Balance and General Ledger ran; ledger balanced (Dr 19,400 = Cr 19,400) |
| Cancellation | Submitted Stock Entry cancelled; reversal SLEs recorded |
| PDF | Sales Invoice PDF rendered by the `chrome` generator, via Python and via HTTP `download_pdf` |
| Background jobs | Enqueued Frappe and ERPNext jobs both finished on the worker |
| Scheduler | Enabled; 15 scheduled job types executed |
| HTTP | `/login` 200; `/desk` loads with session and ERPNext assets; anonymous `/desk` redirects to login; anonymous REST on Sales Invoice returns 403 |

The site contains `VERIFY-*` / `VERIFY …` test documents from this run. Recreate the site before UAT if you want a clean one.
