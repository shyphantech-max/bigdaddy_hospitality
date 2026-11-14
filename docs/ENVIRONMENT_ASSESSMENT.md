# Environment Assessment

_Assessed 14 Nov 2026 on the developer workstation. Everything here was observed by running commands, not assumed._

## 1. What was downloaded

| Item | Finding |
|---|---|
| `/Users/vikassaroj/erpnext` | The **ERPNext app repository only**: no Frappe framework, no bench, no Docker setup. |
| Branch / version | `develop`, `erpnext.__version__ = 17.0.0-dev`; full clone (2.2 GB, not shallow); clean working tree; remote `frappe/erpnext`. |
| Requirements (develop) | Python ≥ 3.14, Frappe `>=17.0.0-dev,<18`. |
| Stable alternative | `origin/version-16` → v16.55.0 (12 Nov 2026), Frappe `>=16.55.0,<17`. |
| Existing site / bench | None found. |

## 2. Workstation

| Component | Before setup | Notes |
|---|---|---|
| OS / CPU | macOS 26.6.2 (Darwin 25.6.0), Apple Silicon arm64, 10 cores, 16 GB RAM | |
| Disk | **9.7 GB free (96 % used)** at start → **~4 GB free after setup** | Main operational risk; see §5. |
| Python | System 3.9.6; uv-managed 3.13 | Frappe v16 needs 3.14 → installed 3.14.10 via `uv`. |
| Node / npm | Node 26.3.0, npm 11 | Frappe v16 needs Node ≥ 24. |
| Yarn | Missing | Installed Yarn 1.22.22 (`npm i -g yarn`); Node 26 ships without corepack. |
| Redis | 8.10 installed, not running | Bench runs its own instances on 11000/13000. |
| Database | **MySQL 9.5 running on :3306 with 9 schemas belonging to other projects** | Frappe does not support MySQL; it needs MariaDB. MySQL was left untouched. |
| PostgreSQL 16, MongoDB | Running | Not used. |
| Docker | Not installed | Docker Desktop not viable at this disk level. |
| wkhtmltopdf | Missing | Not needed: Frappe v16 ships `wkhtmltopdf-bin` and a Chrome PDF generator (verified working). |
| pkg-config | Missing | Installed `pkgconf` (needed to compile the `mysqlclient` driver). |

## 3. Decision: deployment approach

**Native Frappe bench, ERPNext `version-16`, isolated MariaDB 11.8.** The user approved this on 14 Nov 2026.

- **version-16 rather than develop:** develop (v17-dev) changes daily and isn't a sound base for client delivery. The user's `develop` checkout is untouched; version-16 is a **git worktree** of the same repo, which shares objects, so there's no second 2 GB clone.
- **Native bench rather than Docker:** Docker isn't installed and there isn't disk space for it. A native bench gives the fastest edit/reload loop for custom app development.
- **Isolated MariaDB rather than reusing MySQL:**
  - `mariadb@11.8` is keg-only. Homebrew lists no conflicts and no post-install step for it, so it can't relink over MySQL or write into `/opt/homebrew/var/mysql`.
  - Its datadir lives inside the bench, it listens on **127.0.0.1:3307** only, and it is started by the bench Procfile.

## 4. Changes made outside the ERPNext repo

| Change | Location |
|---|---|
| Bench | `~/frappe-bench` |
| Python 3.14.10, bench CLI 5.x | `~/.local/share/uv`, `~/.local/bin/bench` |
| `mariadb@11.8` (11.8.9), `pkgconf` | Homebrew (keg-only / standard) |
| Yarn 1.22.22 | global npm |
| ERPNext worktree + local branch `version-16` | registered in `/Users/vikassaroj/erpnext/.git/worktrees` |
| **Side effect: Node 26.3.0 → 26.13.1** | Homebrew. See below. |

**Node side effect:**
- `mariadb@11.8` → `groonga` pulled in `simdjson` 5.1.1.
- Node 26.3.0 was linked against the simdjson 4.x library (`libsimdjson.33.dylib`), so `node` stopped starting.
- The fix was the Homebrew-supported same-major upgrade, Node 26.3.0 → 26.13.1. The old simdjson keg is still installed. No other binaries linked the old library (checked with `otool`).
- MySQL was verified alive with all schemas present before and after.

## 5. Risks

1. **Disk space (high).**
   - About 4 GB is free (98 % used).
   - MariaDB, logs, backups and `node_modules` will grow, and a full disk can corrupt the database.
   - Free at least 20 GB before data migration or load testing.
2. **MariaDB only runs while `bench start` is running.** That's acceptable for development; production uses a managed service (see DEPLOYMENT_GUIDE, to be written).
3. **`~/.local/bin` isn't on PATH.** Add `export PATH="$HOME/.local/bin:$PATH"` to `~/.zshrc`.
4. **Client tools collide.** `mysqldump` and `mysql` on PATH are **MySQL 9** binaries. Put `/opt/homebrew/opt/mariadb@11.8/bin` first on PATH in any shell that runs `bench backup`, `bench mariadb` or restores.
