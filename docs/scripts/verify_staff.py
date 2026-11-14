"""Verify staff logins and department permissions over real HTTP sessions.

usage: verify_staff.py <base_url> <logins.csv>
"""

import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from http.cookiejar import CookieJar

BASE, CSV = sys.argv[1], sys.argv[2]
logins = {r["Login (email)"]: r for r in csv.DictReader(open(CSV))}
results = []


class Session:
	def __init__(self, user):
		self.jar = CookieJar()
		self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
		self.login = self.call("POST", "/api/method/login", {"usr": user, "pwd": logins[user]["Password"]})

	def call(self, method, path, data=None):
		body = json.dumps(data).encode() if data is not None else None
		path = urllib.parse.quote(path, safe="/:?=&")
		req = urllib.request.Request(BASE + path, data=body, method=method, headers={"Content-Type": "application/json"})
		try:
			with self.op.open(req) as r:
				return r.status, json.loads(r.read() or b"{}")
		except urllib.error.HTTPError as e:
			try:
				return e.code, json.loads(e.read() or b"{}")
			except Exception:
				return e.code, {}

	def m(self, method, **kw):
		return self.call("POST", "/api/method/" + method, kw)


def check(name, ok, detail=""):
	results.append(("PASS" if ok else "FAIL", name, detail))


# 1. every login works
for user in logins:
	s = Session(user)
	code, body = s.login
	check(f"login {user}", code == 200 and body.get("message") == "Logged In", f"home={body.get('home_page')}")

# 2. entry desk sells, collects payment, issues and checks in
desk = Session("entrydesk1@bigdaddy.in")
company = "Golden Globe Hotels Private Limited"
code, gp = desk.call("POST", "/api/resource/Guest Pass", {
	"guest_name": "Staff Flow Test Guest", "customer": "Walk-in Guest", "package_plan": "Signature Combo",
	"company": company, "visit_date": date.today().isoformat(), "age_confirmed": 1, "id_type": "Passport", "id_number": "TEST123"})
gp_name = gp.get("data", {}).get("name")
check("entry desk creates Guest Pass", code == 200 and gp_name, gp_name or str(gp)[:200])

code, r = desk.m("bigdaddy_hospitality.api.make_sales_invoice", guest_pass=gp_name)
si_name = r.get("message")
check("entry desk creates invoice from pass", code == 200 and si_name, si_name or str(r)[:200])

code, si = desk.call("GET", f"/api/resource/Sales Invoice/{si_name}")
code, r = desk.m("frappe.client.submit", doc=si.get("data"))
check("entry desk submits invoice", code == 200, str(r.get("exception", ""))[:200])

code, r = desk.m("erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry", dt="Sales Invoice", dn=si_name)
pe = r.get("message") or {}
pe.update({"mode_of_payment": "Cash", "reference_no": "CASH", "reference_date": date.today().isoformat()})
code, r = desk.m("frappe.client.insert", doc=pe)
pe_doc = r.get("message") or {}
code2, r2 = desk.m("frappe.client.submit", doc=pe_doc) if code == 200 else (code, r)
check("entry desk collects payment", code == 200 and code2 == 200, (pe_doc.get("name") or "") + str(r2.get("exception", ""))[:200])

code, g = desk.call("GET", f"/api/resource/Guest Pass/{gp_name}")
code, r = desk.m("frappe.client.submit", doc=g.get("data"))
check("entry desk issues pass", code == 200 and (r.get("message") or {}).get("status") == "Issued", str(r.get("exception", ""))[:200])

code, r = desk.m("bigdaddy_hospitality.api.check_in", pass_ref=gp_name)
check("entry desk checks guest in", code == 200 and r.get("message", {}).get("status") == "Checked In", str(r)[:150])

code, r = desk.m("bigdaddy_hospitality.api.check_in", pass_ref=gp_name)
check("duplicate check-in refused", code != 200, f"HTTP {code}")

# 3. outlet captain redeems at own outlet
cap = Session("aishorum.captain@bigdaddy.in")
code, r = cap.m("bigdaddy_hospitality.api.redeem", pass_ref=gp_name, benefit="Buffet Dinner", outlet="Aish-O-Rum Bar and Restaurant")
check("captain redeems buffet", code == 200 and r.get("message", {}).get("redemption"), str(r.get("message", {}).get("redemption") or r)[:150])
code, r = cap.m("bigdaddy_hospitality.api.redeem", pass_ref=gp_name, benefit="Buffet Dinner", outlet="Aish-O-Rum Bar and Restaurant")
check("second buffet refused", code != 200, f"HTTP {code}")

# 4. department boundaries
code, _ = cap.call("GET", "/api/resource/Purchase Order")
check("captain blocked from Purchase Orders", code == 403, f"HTTP {code}")
code, _ = desk.call("GET", "/api/resource/GL Entry")
check("entry desk blocked from General Ledger", code == 403, f"HTTP {code}")
code, _ = Session("purchase@bigdaddy.in").call("GET", "/api/resource/Purchase Order")
check("purchase can list Purchase Orders", code == 200, f"HTTP {code}")
code, _ = Session("stores@bigdaddy.in").call("GET", "/api/resource/Stock Entry")
check("store keeper can list Stock Entries", code == 200, f"HTTP {code}")
code, _ = Session("accounts@bigdaddy.in").call("GET", "/api/resource/Journal Entry")
check("accounts can list Journal Entries", code == 200, f"HTTP {code}")
aud = Session("auditor@bigdaddy.in")
code, _ = aud.call("GET", "/api/resource/GL Entry")
check("auditor can read General Ledger", code == 200, f"HTTP {code}")
code, _ = aud.call("POST", "/api/resource/Journal Entry", {"company": company, "posting_date": date.today().isoformat(), "accounts": []})
check("auditor cannot create Journal Entry", code == 403, f"HTTP {code}")
code, _ = Session("entrydesk2@bigdaddy.in").call("POST", "/api/resource/User", {"email": "intruder@bigdaddy.in", "first_name": "X"})
check("entry desk cannot create users", code == 403, f"HTTP {code}")
code, _ = desk.call("POST", "/api/resource/Journal Entry", {"company": company, "posting_date": date.today().isoformat(), "accounts": []})
check("entry desk cannot create Journal Entry", code == 403, f"HTTP {code}")
code, r = desk.m("frappe.client.cancel", doctype="Sales Invoice", name=si_name)
check("entry desk cannot cancel invoices", code in (403, 417), f"HTTP {code}")

print("\n".join(f"[{s}] {n}  {d}" for s, n, d in results))
print(f"\n{sum(r[0] == 'PASS' for r in results)}/{len(results)} passed")
