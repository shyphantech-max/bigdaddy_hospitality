"""Migrate the monthly "Common Control Chart" workbooks into the Purchase Control Tower registers (client, 1 Dec 2026).

	bench --site <site> execute bigdaddy_hospitality.migration.control_charts.run --kwargs "{'dry_run': 1}"

Files (default): COMMON CONTROL CHART SEPT 2026.xlsx and Comman Control Chart OCT_2026.xlsx in ~/Downloads. Same format as
the Purchase Control Tower.xlsx migration: BD Control Tower PO (one row per purchase order) and BD Control Tower PR (one
row per requisition / indent line), import_batch = the file name. source_row is an Int field, so it carries
<sheet number> * 10000 + <row number> (e.g. sheet 2 row 57 -> 20057); the report names "<sheet> <row>".

Sheets, by their header row (repeated header rows and "TOTAL ..." rows inside a sheet start a new section):
  * PO layout   (SR NO, PR Date, PR number, Vendor, PO Date, PO Number, PO Value, No. of PR orders / fulfilled / pending,
    Dept, PO Status, Remark): one PO per PO number. Several rows of one PO in a sheet are its lines: the PO value is
    the sum of the different values (the same value repeated is one line written twice).
  * Indent layout (Sr No, Indent Date, Particular, UOM, Qty, Receiving Qty, Pending Qty, PR No., PO NO., Dept, Vendor,
    Amount, Remarks): one PR line per particular. The status is the row colour (legend in the sheet / SUMMARY-MAINT):
    green = delivered (received = ordered), light blue / "working" / "order" = in process, yellow / no colour =
    pending, red = cancelled, grey "N/R" = not required, purple = hold. Cancelled, not required and hold lines are
    not pending work and are left out (counted in the report). Indent date and PR No. carry down to the lines below.
    The PO numbers written on indent lines (GG0029 = GG/<FY>/PO-0029) become POs when no PO sheet or the register
    has them: vendor and the sum of the line amounts, delivered when every line is green.
  * WWREPL - UPGRADATION (PO No., supplier, line items with amount incl. GST, payment / delivery status): one PO per
    PO number, value = sum incl. GST; the PO number and supplier carry down to the lines below.
  * Pure summary tables (SUMMARY-MAINT, SUMMERY PROJECT, empty sheets) are skipped.

De-duplication:
  * A PO number appears in a detail sheet, its "Summery" sheet and in both months. The October file wins over
    September, the detail sheet over the summary; a lower-priority copy only fills fields left empty. Differences in
    value / vendor / status between the months are reported.
  * POs already in BD Control Tower PO (the Purchase Control Tower workbook, or an earlier run): never duplicated;
    only fields still empty there are filled (listed in the report).
  * Rows without a PO number ("Below 5K", "Amazon", "Cash purchase", "Mail reference", blank) are kept as tracking
    rows when they carry a vendor or a value (spend that happened), keyed on company + vendor + PR + date + value so
    the summary / next month copies collapse; rows with neither are skipped.
  * PR lines: same PR number + item + quantity in both months -> one line (October wins); lines already in
    BD Control Tower PR with the same PR number and item are not added again.

Status text -> fields (po_status / delivery_status / approval_status):
  complete, completed, delivered, received, supplied, payment pending -> Fully Delivered / Delivered
  closed, closed on <date>                                 -> Closed / Delivered (the date becomes the delivery date)
  partial, partially, "<n> items pending", "1 completed"   -> Partially Delivered / Partially Delivered
  pending for approval, signing, awaiting approval         -> Pending Approval / Pending (approval Pending Approval)
  hold, on hold, not yet decided                           -> Pending / Pending (approval On Hold)
  cancel, discard                                          -> Cancelled / Cancelled (approval Cancelled)
  anything else (in process, po mailed / raised, awaiting delivery, in transit, delivery on <date>, quotes) ->
      Released when the PO has a number, else Pending; delivery Pending ("delivery on <date>" = expected date)
  When the counts say otherwise (pending orders = 0 -> delivered; some fulfilled -> partial) the counts decide.
  The full status text and the remark go into payment_remarks.

Currency: sections of a summary sheet end in "TOTAL INR" / "TOTAL USD" / "TOTAL POUND" lines; the rows adding up to a
foreign total are that currency, and their vendor is taken as billing in it everywhere.
Suppliers are matched on the normalised name; unknown ones are created (dry run: only counted).
Re-runnable; dry_run=1 (default) reads, maps and reports, and writes nothing.
"""

import datetime
import itertools
import os
import re
from collections import Counter, defaultdict

import frappe
from frappe.utils import flt

from bigdaddy_hospitality.migration.control_tower import PO_PREFIX, _key, _norm_name

DOWNLOADS = os.path.expanduser("~/Downloads")
FILES = ("COMMON CONTROL CHART SEPT 2026.xlsx", "Comman Control Chart OCT_2026.xlsx")  # later file wins
GGHPL, LEPL, WWREPL = PO_PREFIX["GGHPL"], PO_PREFIX["LEPL"], PO_PREFIX["WWREPL"]
SHEET_COMPANY = (("golden globe", GGHPL), ("lotto", LEPL), ("strike", WWREPL), ("wwrepl", WWREPL), ("feeder", GGHPL),
	("gghpl", GGHPL))
NO_PO = re.compile(r"^(below\s*5\s*k|amazon|cash|mail|-|n/?a|none|nil)", re.I)
TOTAL_RE = re.compile(r"^\s*(grand\s+)?total\b(?:\s+(?:value\s*:?|(inr|usd|pound|gbp|euro?|eur|aed|sgd)))?", re.I)
CUR_WORD = {"inr": "INR", "usd": "USD", "pound": "GBP", "gbp": "GBP", "euro": "EUR", "eur": "EUR", "aed": "AED", "sgd": "SGD"}
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}

# indent colours (fgColor) -> status
GREEN, BLUE, YELLOW, RED, PURPLE = "FF00B050", "FF00B0F0", "FFFFFF00", "FFFF0000", "FF7030A0"


# ---------------------------------------------------------------------------------------------- small helpers
def _s(v):
	if v is None:
		return None
	v = re.sub(r"\s+", " ", str(v)).strip()
	return v or None


def _num(v):
	if v in (None, "") or isinstance(v, bool):
		return None
	if isinstance(v, (int, float)):
		return float(v)
	s = str(v).replace(",", "").replace("₹", "").replace("/-", "").strip()
	try:
		return float(s)
	except ValueError:
		return None


def _date(v, problems=None, where=""):
	"""datetimes, 06.06.2026, 06-06-2026, 6/6/26, 9th Sep 2026, 1st August 2026, 08--8-2026, .26-09-2026, 03-08-2-26."""
	if v in (None, "") or isinstance(v, bool):
		return None
	if isinstance(v, datetime.datetime):
		d = v.date()
	elif isinstance(v, datetime.date):
		d = v
	elif isinstance(v, (int, float)):
		d = datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v)) if 30000 < v < 60000 else None
		if d is None:
			return None
	else:
		parts = str(v).strip().splitlines()
		s = parts[0].strip().strip(".,").strip() if parts else ""
		if not s or s in ("-", "NA", "N/A"):
			return None
		d = None
		m = re.match(r"^(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]{3,})\.?,?\s+(\d{2,4})$", s)
		if m and m.group(2)[:3].lower() in MONTHS:
			y = int(m.group(3))
			d = _safe(y + 2000 if y < 100 else y, MONTHS[m.group(2)[:3].lower()], int(m.group(1)))
		if d is None:
			m = re.match(r"^(\d{1,2})\s*[-./]+\s*(\d{1,2})\s*[-./]+\s*(\d{1,2}-?\d{2}|\d{4}|\d{2})$", s)
			if m:
				y = m.group(3).replace("-", "")
				y = int(y) if len(y) == 4 else 2000 + int(y[-2:])  # "2-26" (typo) -> 2026
				d = _safe(y, int(m.group(2)), int(m.group(1)))
		if d is None:
			m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
			if m:
				d = _safe(int(m.group(1)), int(m.group(2)), int(m.group(3)))
		if d is None:
			if problems is not None:
				problems.append(f"{where}: date '{s[:40]}' not understood, left empty")
			return None
	if not (2024 <= d.year <= 2027):
		if problems is not None:
			problems.append(f"{where}: date {d} looks wrong (year {d.year}), left empty")
		return None
	return d


def _safe(y, m, d):
	try:
		return datetime.date(y, m, d)
	except ValueError:
		return None


def _fill(c):
	f = c.fill
	if not f or f.fill_type in (None, "none"):
		return None
	col = f.fgColor
	if col is None:
		return None
	if col.type == "rgb":
		return col.rgb
	if col.type == "theme":
		return f"theme{col.theme}{'%+.2f' % col.tint if col.tint else ''}"
	return f"idx{col.indexed}"


def _po_key(v):
	"""'GG/26-27/PO-0264 ' / 'WWREPL/SC//26-27/0090' / 'LEPL/CAN*26-27/071' -> a comparable key."""
	s = (_s(v) or "").upper()
	s = re.sub(r"[*\\]", "/", s)
	s = re.sub(r"\s+", "", s)
	s = re.sub(r"/{2,}", "/", s)
	return s


def _company_from_po(po_no):
	if not po_no:
		return None
	pre = re.split(r"[/\s-]", po_no.strip().upper())[0]
	pre = re.sub(r"\d.*$", "", pre)  # "GG0029" -> GG, "WWREP" (typo) -> WWREP
	return PO_PREFIX.get(pre) or PO_PREFIX.get({"WWREP": "WWREPL"}.get(pre, ""))


def _company_from_sheet(name):
	n = name.lower()
	return next((c for k, c in SHEET_COMPANY if k in n), None)


def _fy(d):
	d = d or datetime.date.today()
	y = d.year if d.month >= 4 else d.year - 1
	return f"{y % 100:02d}-{(y + 1) % 100:02d}"


# ---------------------------------------------------------------------------------------------- reading


def _is_header(r):
	return any(re.sub(r"[\s.]", "", str(v or "")).lower() in ("srno", "sno") for v in r[:3])


def _layout(h):
	H = [re.sub(r"\s+", " ", str(x or "")).strip().upper() for x in h]
	j = " | ".join(H)
	if "TOTAL AMOUNT INCL" in j:
		return "upgr"
	if "PARTICULAR" in j and "INDENT DATE" in j:
		return "indent"
	if "PO NUMBER" in j and "PO VALUE" in j:
		return "po"
	return None


def _col(H, *names):
	for n in names:
		for i, h in enumerate(H):
			if h and h.startswith(n):
				return i
	return None


def _read_file(path, fno, problems):
	import openpyxl

	wb = openpyxl.load_workbook(path, data_only=True)
	out = {"po": [], "indent": [], "upgr": [], "sheets": []}
	fname = os.path.basename(path)
	for sno, ws in enumerate(wb.worksheets, 1):
		rows = list(ws.iter_rows())
		info = {"file": fname, "sheet": ws.title, "rows": 0, "layout": None, "used": 0, "skipped": Counter()}
		out["sheets"].append(info)
		hdr = next((i for i, r in enumerate(rows[:15]) if _is_header([c.value for c in r])), None)
		if hdr is None:
			info["layout"] = "summary / empty (skipped)"
			continue
		H = [re.sub(r"\s+", " ", str(c.value or "")).strip().upper() for c in rows[hdr]]
		lay = _layout(H)
		info["layout"] = lay or "summary (skipped)"
		if not lay:
			continue
		summary = "summ" in ws.title.lower()
		section, side_table = 0, False
		for r in rows[hdr + 1:]:
			vals = [c.value for c in r]
			if not any(v not in (None, "") and str(v).strip() for v in vals):
				continue
			if _is_header(vals):
				H = [re.sub(r"\s+", " ", str(v or "")).strip().upper() for v in vals]
				section += 1
				side_table = False
				continue
			filled = [v for v in vals if v not in (None, "") and str(v).strip()]
			if len(filled) == 1 and isinstance(vals[0], str) and not TOTAL_RE.match(vals[0]) and len(vals[0].strip()) > 3:
				side_table = True  # a titled side list without the PO columns ("WORK ORDER"): not orders
				info["skipped"]["side table"] += 1
				continue
			if side_table:
				info["skipped"]["side table"] += 1
				continue
			info["rows"] += 1
			rec = {"file": fname, "fno": fno, "sheet": ws.title, "sno": sno, "row": r[0].row, "summary": summary,
				"section": section, "where": f"{ws.title} {r[0].row}", "source_row": sno * 10000 + r[0].row}
			if lay == "po":
				c = lambda *n: (vals[_col(H, *n)] if _col(H, *n) is not None and _col(H, *n) < len(vals) else None)
				rec.update(sr=c("SR"), pr_date=c("PR DATE"), pr_no=c("PR NUMBER", "PR NO"), vendor=c("VENDOR"),
					po_date=c("PO DATE"), po_no=c("PO NUMBER", "PO NO"), value=c("PO VALUE"), n_orders=c("NO. OF PR", "NO.OF PR", "NO OF PR"),
					n_done=c("NO. OF ORDERS FUL", "NO OF ORDERS FUL"), n_pending=c("NO. OF PENDING", "NO OF PENDING"),
					dept=c("DEPT"), status=c("PO STATUS"), remark=c("REMARK"))
				if TOTAL_RE.match(str(rec["po_no"] or "")) or TOTAL_RE.match(str(rec["pr_date"] or "")) or \
						TOTAL_RE.match(str(rec["vendor"] or "")):
					m = TOTAL_RE.match(str(rec["po_no"] or "")) or TOTAL_RE.match(str(rec["vendor"] or "")) or TOTAL_RE.match(str(rec["pr_date"] or ""))
					rec["total_cur"] = CUR_WORD.get((m.group(2) or "").lower()) if m else None
					rec["kind"] = "total"
					out["po"].append(rec)
					info["skipped"]["total line"] += 1
					continue
				if not any(_s(rec[k]) for k in ("vendor", "po_no", "status", "pr_no")) and rec["value"] is not None:
					rec["kind"] = "total"  # a bare running total under a block
					info["skipped"]["total line"] += 1
					continue
				rec["kind"] = "row"
				out["po"].append(rec)
			elif lay == "indent":
				c = lambda *n: (vals[_col(H, *n)] if _col(H, *n) is not None and _col(H, *n) < len(vals) else None)
				ic = _col(H, "PARTICULAR")
				rec.update(date=c("INDENT DATE"), item=c("PARTICULAR"), uom=c("UOM"), qty=c("QTY"), rqty=c("RECEIVING QTY", "RECEIVED"),
					pqty=c("PENDING QTY"), pr_no=c("PR NO"), po_no=c("PO NO"), dept=c("FOR DEPARTMENT", "DEPARTMENT"),
					vendor=c("VENDOR"), amount=c("AMOUNT"), company=c("COMPANY NAME"), remark=c("REMARKS"),
					colour=_fill(r[ic]) if ic is not None and ic < len(r) else None)
				out["indent"].append(rec)
			else:
				c = lambda *n: (vals[_col(H, *n)] if _col(H, *n) is not None and _col(H, *n) < len(vals) else None)
				rec.update(po_no=c("PO NO"), vendor=c("SUPPLIER"), item=c("DESCRIPTION"), amount=c("TOTAL AMOUNT INCL"),
					amount_ex=c("TOTAL AMOUNT EXL"), payment=c("PAYMENT STATUS"), dept=c("DEPARTMENT"), remark=c("REMARKS"),
					delivery=c("DELIVERY STATUS"))
				out["upgr"].append(rec)
	return out


# ---------------------------------------------------------------------------------------------- status
def _status(text, has_po, n_orders, n_done, n_pending, problems, where):
	t = (_s(text) or "").lower()
	po, dl, ap, delivered_on, expected = None, None, "Approved" if has_po else None, None, None
	m = re.search(r"(?:closed|supplied|delivered|completed?)\s*(?:on)?\s*(\d{1,2}[-./]\d{1,2}[-./]\d{2,4})", t)
	if m:
		delivered_on = _date(m.group(1), problems, where)
	m2 = re.search(r"(?:delivery|deliver(?:ed)?|arrive|by)\s*(?:on|by)?\s*(\d{1,2}[-./]\d{1,2}[-./]\d{2,4})", t)
	if re.search(r"\bcancel|discard\b", t):
		po, dl, ap = "Cancelled", "Cancelled", "Cancelled"
	elif re.search(r"\bhold\b|not yet decided", t):
		po, dl, ap = "Pending", "Pending", "On Hold"
	elif re.search(r"approval|signing", t) and not re.search(r"closed|complete", t):
		po, dl, ap = "Pending Approval", "Pending", "Pending Approval"
	elif re.search(r"partial|\d+\s*items?\s*(are\s*)?pending|\d\s*completed?\s*,", t):
		po, dl = "Partially Delivered", "Partially Delivered"
	elif re.search(r"^closed|\bclosed\b", t) and not re.search(r"not\s+closed", t):
		po, dl = "Closed", "Delivered"
	elif re.search(r"complete|^delivered|\bdelivered\b(?!.*\bun)|received|supplied|payment pending", t) and "undelivered" not in t:
		po, dl = "Fully Delivered", "Delivered"
	elif t:
		po, dl = ("Released" if has_po else "Pending"), "Pending"
		if m2 and not delivered_on:
			expected = _date(m2.group(1), problems, where)
	# the order counts, when filled, have the last word on delivery
	no, nd, npd = _num(n_orders), _num(n_done), _num(n_pending)
	if po not in ("Cancelled",) and no:
		if npd == 0 and (nd or 0) >= no:
			if po not in ("Closed",):
				po, dl = "Fully Delivered", "Delivered"
		elif nd and npd:
			po, dl = "Partially Delivered", "Partially Delivered"
		elif nd == 0 and npd and po in ("Fully Delivered", "Closed"):
			po, dl = ("Released" if has_po else "Pending"), "Pending"
	if not po:
		po, dl = ("Released" if has_po else "Pending"), "Pending"
	return po, dl, ap, delivered_on, expected


# ---------------------------------------------------------------------------------------------- currency
def _currencies(po_rows, problems):
	"""vendor key -> currency, from "TOTAL USD" style lines: the rows of the section adding up to the total."""
	by_vendor = {}
	sections = defaultdict(list)
	for r in po_rows:
		sections[(r["file"], r["sheet"], r["section"])].append(r)
	for key, rs in sections.items():
		totals = [r for r in rs if r["kind"] == "total" and r.get("total_cur") and r["total_cur"] != "INR"]
		rows = [r for r in rs if r["kind"] == "row" and _num(r["value"])]
		for t in totals:
			target = round(_num(t["value"]) or 0, 2)
			if not target or len(rows) > 22:
				continue
			hit = None
			for n in range(1, min(len(rows), 8) + 1):
				for combo in itertools.combinations(rows, n):
					if abs(round(sum(_num(x["value"]) for x in combo), 2) - target) < 0.6:
						hit = combo
						break
				if hit:
					break
			if not hit:
				problems.append(f"{t['where']}: rows adding up to {t['total_cur']} {target} not found; currency left as INR")
				continue
			for x in hit:
				k = _key(_norm_name(_s(x["vendor"]) or ""))
				if k:
					by_vendor[k] = t["total_cur"]
	return by_vendor


# ---------------------------------------------------------------------------------------------- build POs
PO_FIELDS = ("po_no", "po_date", "company", "supplier", "vendor_name", "pr_no", "pr_date", "department", "currency", "po_amount",
	"approval_status", "expected_delivery_date", "actual_delivery_date", "delivery_status", "po_status", "payment_remarks")


def _po_records(r, problems, cur_by_vendor):
	"""One record per PO; a cell holding several PO numbers (one per line) gives several POs, the values paired."""
	pos = [_s(p) for p in re.split(r"\n|\s{3,}", str(r["po_no"] or "")) if _s(p)]
	vals = re.findall(r"\d[\d,]*(?:\.\d+)?", str(r["value"])) if isinstance(r["value"], str) else []
	if len(pos) > 1:
		if len(vals) == len(pos):
			return [_po_record(dict(r, po_no=p, value=float(v.replace(",", ""))), problems, cur_by_vendor) for p, v in zip(pos, vals)]
		out = [_po_record(dict(r, po_no=p, value=None if i else r["value"]), problems, cur_by_vendor) for i, p in enumerate(pos)]
		problems.append(f"{r['where']}: {len(pos)} PO numbers in one cell and {len(vals) or 'one'} value(s); value kept on the first")
		return out
	if len(vals) > 1 and not re.search(r"[A-Za-z]", str(r["value"]).replace("$", "")):
		return [_po_record(dict(r, value=sum(float(v.replace(",", "")) for v in vals)), problems, cur_by_vendor)]
	return [_po_record(r, problems, cur_by_vendor)]


def _po_record(r, problems, cur_by_vendor):
	w = r["where"]
	raw_po = _s(r["po_no"])
	extra = ""
	usd = isinstance(r["value"], str) and r["value"].strip().startswith("$")
	if usd:
		r = dict(r, value=_num(r["value"].replace("$", "")))
	has_po = bool(raw_po) and not NO_PO.match(raw_po) and bool(re.search(r"\d", raw_po))
	pr_date, pr_no = r["pr_date"], r["pr_no"]
	# PROJECT sheet: PR date and PR number columns swapped
	if _date(pr_date) is None and _date(pr_no) is not None and not isinstance(pr_no, (int, float)):
		pr_date, pr_no = pr_no, pr_date
	vendor = _norm_name(_s(r["vendor"]) or "") or None
	hold_vendor = vendor and re.search(r"on hold by management", vendor, re.I)
	status_text = _s(r["status"]) or ""
	if hold_vendor:
		vendor, status_text = None, (status_text + " (on hold by management)").strip()
	po, dl, ap, delivered_on, expected = _status(status_text, has_po, r.get("n_orders"), r.get("n_done"), r.get("n_pending"), problems, w)
	if hold_vendor:
		ap = "On Hold"
	value = _num(r["value"])
	if value is None and _s(r["value"]) and not re.match(r"^below", str(r["value"]).strip(), re.I):
		problems.append(f"{w}: PO value '{_s(r['value'])[:30]}' not a number, left empty")
	company = _company_from_po(raw_po) if has_po else None
	company = company or _company_from_sheet(r["sheet"])
	remarks = "; ".join(x for x in (f"Status: {status_text}" if status_text else None, _s(r["remark"]),
		extra.strip() or None, f"From {r['file']} / {r['sheet']}") if x)
	return {
		"key": _po_key(raw_po) if has_po else None, "has_po": has_po, "raw_po": raw_po, "rec": r,
		"values": {"po_no": raw_po if has_po else (raw_po or "No PO no."), "po_date": _date(r["po_date"], problems, w), "company": company,
			"vendor_name": vendor, "pr_no": (_s(pr_no) or "")[:140] or None, "pr_date": _date(pr_date, problems, w),
			"department": _s(r["dept"]), "currency": "USD" if usd else cur_by_vendor.get(_key(vendor or ""), "INR"), "po_amount": value,
			"approval_status": ap, "expected_delivery_date": expected, "actual_delivery_date": delivered_on,
			"delivery_status": dl, "po_status": po, "payment_remarks": remarks[:1000]},
	}


def _merge_sheet_rows(items):
	"""Several rows of one PO in one sheet: sum the different values; first non-empty for the rest."""
	first = dict(items[0]["values"])
	vals = [x["values"]["po_amount"] for x in items if x["values"]["po_amount"]]
	if len(set(vals)) > 1:
		first["po_amount"] = sum(vals)
	elif vals:
		first["po_amount"] = vals[0]
	for x in items[1:]:
		for k, v in x["values"].items():
			if first.get(k) in (None, "") and v not in (None, ""):
				first[k] = v
	vendors = {x["values"]["vendor_name"] for x in items if x["values"]["vendor_name"]}
	return first, vendors


# ---------------------------------------------------------------------------------------------- run

# ---------------------------------------------------------------------------------------------- supplier cleaning
# Names in the charts that are not suppliers: kept as vendor_name text on the row, no Supplier record
NON_NAME = re.compile(r"^(cancel+ed|cancel|n\.?\s*/?\s*a|nil|none|-+|\.+|tbd|hold|on hold.*|cash.*|below\s*5\s*k.*|mail ref.*|"
	r"ref\.?\s*e-?mail.*|direct|local purchase|various|multiple|not decided.*|po not done.*)$", re.I)
SUFFIX = {"pvt", "private", "ltd", "limited", "llp", "co", "company", "the", "and", "india", "m", "s", "ms", "inc", "corp", "corporation"}


def _skey(name):
	s = (name or "").lower()
	s = re.sub(r"^\s*(m\s*/\s*s\.?|messrs\.?)\s*", "", s)
	s = re.sub(r"^\s*contractor\s*[-:]\s*", "", s)
	s = re.sub(r"\.(in|com|co\.in)\b", "", s)
	toks = [t for t in re.findall(r"[a-z0-9]+", s) if t not in SUFFIX]
	return "".join(toks)


def _display(name):
	n = _norm_name(re.sub(r"^\s*contractor\s*[-:]\s*", "", name or "", flags=re.I))
	return re.sub(r"\s+", " ", n).strip(" .,-")


GENERIC = {"enterprises", "enterprise", "traders", "trader", "trading", "electricals", "electrical", "industries", "industrial",
	"services", "service", "solutions", "solution", "technologies", "technology", "agencies", "agency", "sales", "systems", "system",
	"infotech", "hardware", "suppliers", "supplies", "supply", "marketing", "engineering", "engineers", "works", "centre", "center",
	"stores", "store", "products", "international", "global", "group", "associates", "distributors", "distribution"}


def _core(name):
	"""The distinctive part of a name: the normalised key without generic business words."""
	s = (name or "").lower()
	s = re.sub(r"^\s*(m\s*/\s*s\.?|messrs\.?)\s*", "", s)
	return "".join(t for t in re.findall(r"[a-z0-9]+", s) if t not in SUFFIX and t not in GENERIC)


def _alike(a_key, a_core, b_key, b_core):
	"""A clear spelling match: whole names >= 0.90 alike AND their distinctive parts >= 0.80 alike; or one name is a
	shortened form of the other (>= 0.92 over the shorter length, at least 10 letters) with the same distinctive start."""
	import difflib

	r = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()
	if len(a_key) >= 6 and r(a_key, b_key) >= 0.90 and (not a_core or not b_core or r(a_core, b_core) >= 0.80):
		return r(a_key, b_key)
	n = min(len(a_key), len(b_key))
	m = min(6, len(a_core or ""), len(b_core or ""))
	if n >= 10 and m >= 4 and a_core[:m] == b_core[:m] and r(a_key[:n], b_key[:n]) >= 0.92:
		return round(r(a_key[:n], b_key[:n]), 2)
	return 0


# clear typos in the charts, checked by hand against the supplier list (client data, 1 Dec 2026)
ALIAS = {"ASAKIRAN AENCIES": "ASHAKIRAN AGENCIES", "SHREELAXMI ELECTCALS": "SHREE LAXMI ELECTRICALS",
	"MS MODRAN REFRIGERATION": "MODERN REFRIGERATION INDUSTRIES", "MS. BHATTI PLYWOOD": "Bhati Plywood Hub"}


def resolve_suppliers(vendor_names, dry_run=True):
	"""Clean supplier names from the charts. Returns (mapping _key(vendor_name) -> Supplier or None, report).
	Order: non-name -> skip; same normalised name as an existing Supplier -> that one; a clear spelling match
	(difflib >= 0.90 on the normalised name, at least 6 letters) -> that one; otherwise one new Supplier per normalised
	name (new names that are themselves >= 0.92 alike share one)."""
	import difflib

	existing = {}
	for x in frappe.get_all("Supplier", fields=["name", "supplier_name"]):
		existing.setdefault(_skey(x.supplier_name), (x.name, x.supplier_name))
	keys = [k for k in existing if k]
	ecore = {k: _core(v[1]) for k, v in existing.items()}
	new_core, new_name = {}, {}
	amazon = next((v for k, v in existing.items() if k.startswith("amazon")), None)
	mapping, rep = {}, {"skipped": [], "exact": 0, "fuzzy": [], "new": []}
	new_by_key = {}
	for raw in sorted({x for x in vendor_names if x and str(x).strip()}, key=str.lower):
		k1 = _key(raw)
		if k1 in mapping:
			continue
		disp = _display(raw)
		sk = _skey(raw)
		if not sk or NON_NAME.match(disp) or len(sk) < 3:
			mapping[k1] = None
			rep["skipped"].append(raw)
			continue
		if re.match(r"^am[ao]zon", sk) and amazon:
			mapping[k1] = amazon[0]
			rep["fuzzy"].append((raw, amazon[1], 1.0))
			continue
		alias = {_skey(k): _skey(v) for k, v in ALIAS.items()}.get(sk)
		if alias and alias in existing:
			mapping[k1] = existing[alias][0]
			rep["fuzzy"].append((raw, existing[alias][1], "typo"))
			continue
		if sk in existing:
			mapping[k1] = existing[sk][0]
			rep["exact"] += 1
			continue
		core = _core(raw)
		hits = sorted(((_alike(sk, core, k, ecore[k]), k) for k in keys), reverse=True)
		if hits and hits[0][0]:
			k = hits[0][1]
			mapping[k1] = existing[k][0]
			rep["fuzzy"].append((raw, existing[k][1], round(hits[0][0], 2)))
			continue
		twins = sorted(((_alike(sk, core, k, new_core[k]), k) for k in new_by_key), reverse=True)
		if twins and twins[0][0]:
			k = twins[0][1]
			mapping[k1] = new_by_key[k]
			rep["fuzzy"].append((raw, f"(new) {new_name[k]}", round(twins[0][0], 2)))
			continue
		if sk in new_by_key:
			mapping[k1] = new_by_key[sk]
			continue
		if dry_run:
			name = disp
		else:
			from bigdaddy_hospitality.migration.control_tower import _supplier_group

			doc = frappe.get_doc({"doctype": "Supplier", "supplier_name": disp, "supplier_group": _supplier_group(),
				"supplier_type": "Company", "country": "India"})
			doc.insert(ignore_permissions=True)
			name = doc.name
		new_by_key[sk] = name
		new_core[sk], new_name[sk] = core, disp
		mapping[k1] = name if not dry_run else None
		rep["new"].append(disp)
	return mapping, rep


def run(dry_run: int = 1, files=None) -> dict:
	dry_run = int(dry_run)
	paths = [os.path.join(DOWNLOADS, f) if not os.path.isabs(f) else f for f in (files or FILES)]
	problems, notes = [], []
	data = [_read_file(p, i, problems) for i, p in enumerate(paths)]
	all_po = [r for d in data for r in d["po"]]
	cur_by_vendor = _currencies(all_po, problems)

	# ---------------- PO-level rows (incl. upgradation)
	recs = [x for r in all_po if r["kind"] == "row" for x in _po_records(r, problems, cur_by_vendor)]
	for d in data:
		last = {"po": None, "vendor": None}
		groups = defaultdict(list)
		for r in d["upgr"]:
			po_no = _s(r["po_no"]) or last["po"]
			vendor = _s(r["vendor"]) or (last["vendor"] if not _s(r["po_no"]) else None)
			last = {"po": po_no, "vendor": vendor}
			if po_no:
				groups[(po_no, r["sheet"])].append(dict(r, po_no=po_no, vendor=vendor))
		for (po_no, sheet), rs in groups.items():
			amt = sum(_num(x["amount"]) or 0 for x in rs)
			dels = {(_s(x["delivery"]) or "").upper() for x in rs}
			pays = {(_s(x["payment"]) or "").upper() for x in rs if _s(x["payment"])}
			dl = "Delivered" if dels == {"DELIVERED"} else "Partially Delivered" if "DELIVERED" in dels else "Pending"
			po = {"Delivered": "Fully Delivered", "Partially Delivered": "Partially Delivered"}.get(dl, "Released")
			r0 = rs[0]
			vendor = _norm_name(_s(r0["vendor"]) or "") or None
			recs.append({"key": _po_key(po_no), "has_po": True, "raw_po": po_no, "rec": r0, "values": {
				"po_no": re.sub(r"/{2,}", "/", po_no), "po_date": None, "company": _company_from_po(po_no) or WWREPL, "vendor_name": vendor,
				"pr_no": None, "pr_date": None, "department": _s(r0["dept"]), "currency": "INR", "po_amount": round(amt, 2),
				"approval_status": "Approved", "expected_delivery_date": None, "actual_delivery_date": None, "delivery_status": dl,
				"po_status": po, "payment_remarks": "; ".join(x for x in (f"Payment: {', '.join(sorted(pays))}" if pays else None,
					f"{len(rs)} line(s): " + ", ".join((_s(x["item"]) or "")[:30] for x in rs[:4]) + ("…" if len(rs) > 4 else ""),
					_s(r0["remark"]), f"From {r0['file']} / {sheet}") if x)[:1000]}})

	# group: key -> sheet -> items; priority = (file no, detail over summary)
	by_key = defaultdict(lambda: defaultdict(list))
	no_po = []
	for x in recs:
		if x["key"]:
			by_key[x["key"]][(x["rec"]["fno"], not x["rec"]["summary"], x["rec"]["sheet"])].append(x)
		else:
			no_po.append(x)
	merged, conflicts = {}, []
	for key, sheets in by_key.items():
		order = sorted(sheets, key=lambda s: (s[0], s[1]), reverse=True)
		best, vendors = _merge_sheet_rows(sheets[order[0]])
		src = sheets[order[0]][0]["rec"]
		if len(vendors) > 1:
			problems.append(f"{src['where']}: PO {best['po_no']} has several vendors ({', '.join(sorted(vendors))}); first kept")
		for s in order[1:]:
			other, _v = _merge_sheet_rows(sheets[s])
			for k, v in other.items():
				if best.get(k) in (None, "") and v not in (None, ""):
					best[k] = v
			if s[0] != order[0][0]:  # the other month
				for f in ("po_amount", "vendor_name", "po_status"):
					a, b = best.get(f), other.get(f)
					if a not in (None, "") and b not in (None, "") and (round(flt(a), 2) != round(flt(b), 2) if f == "po_amount" else
							_key(str(a)) != _key(str(b))):
						conflicts.append(f"{best['po_no']}: {f} Oct '{a}' vs Sep '{b}' (Oct kept)" if f != "po_status" else f"status:{best['po_no']}")
		merged[key] = (best, src)
	# rows without a PO number: keep spend, collapse copies
	tracked = {}
	skipped_nopo = 0
	for x in sorted(no_po, key=lambda x: (x["rec"]["fno"], not x["rec"]["summary"]), reverse=True):
		v = x["values"]
		if not v["vendor_name"] and not v["po_amount"]:
			skipped_nopo += 1
			x["rec"]["_skip"] = "no PO no., vendor or value"
			continue
		k = (v["company"], _key(v["vendor_name"] or ""), _key(v["pr_no"] or ""), str(v["po_date"] or v["pr_date"] or ""), round(flt(v["po_amount"]), 0))
		if k in tracked:
			x["rec"]["_skip"] = "copy of a row already taken"
			continue
		tracked[k] = (v, x["rec"])

	# ---------------- indent lines -> PR lines
	carry = {}
	lines, left_out = [], Counter()
	colour_status = Counter()
	for d in data:
		for r in d["indent"]:
			sk = (r["file"], r["sheet"])
			item = _s(r["item"])
			date, pr = _date(r["date"], problems, r["where"]), _s(r["pr_no"])
			if pr or date:
				carry[sk] = {"date": date or (carry.get(sk) or {}).get("date"), "pr": pr or (None if date else (carry.get(sk) or {}).get("pr"))}
			c = carry.get(sk) or {}
			if not item:
				left_out["no item"] += 1
				continue
			col = r["colour"]
			st = {GREEN: "delivered", BLUE: "in process", YELLOW: "pending", RED: "cancelled", PURPLE: "hold"}.get(col)
			if st is None:
				st = "not required" if (col or "").startswith("theme7-0.25") else "bill pending" if (col or "").startswith("theme0-0.50") \
					else "in process" if (col or "").startswith(("theme7-0.50", "theme2")) else "pending"
			colour_status[st] += 1
			if st in ("cancelled", "not required", "hold"):
				left_out[st] += 1
				continue
			qty, rq = _num(r["qty"]), _num(r["rqty"])
			if qty is None and _num(r["pqty"]) is not None:
				qty = (rq or 0) + _num(r["pqty"])
			if st in ("delivered", "bill pending") and qty:
				rq = qty  # the colour says received
			company = {"golden globe": GGHPL, "lotto": LEPL}.get((_s(r.get("company")) or "").lower().split(" hotel")[0].strip(), None) \
				or _company_from_sheet(r["sheet"])
			lines.append({"rec": r, "status": st, "values": {"pr_no": (pr or c.get("pr") or "")[:140] or None, "pr_date": date or c.get("date"),
				"priority": "Regular", "company": company, "department": _s(r["dept"]), "item_name": item[:140], "uom": _s(r["uom"]),
				"ordered_qty": qty, "received_qty": rq}, "po_ref": _s(r["po_no"]), "vendor": _s(r["vendor"]), "amount": _num(r["amount"])})
	# Sept vs Oct copies of the same line: Oct wins
	seen, uniq = set(), []
	for x in sorted(lines, key=lambda x: x["rec"]["fno"], reverse=True):
		v = x["values"]
		k = (v["company"], _key(v["pr_no"] or ""), _key(v["item_name"]), flt(v["ordered_qty"]), str(v["pr_date"] or ""))
		k2 = (v["company"], _key(v["pr_no"] or ""), _key(v["item_name"]), flt(v["ordered_qty"]))
		if k in seen or (k2 in seen and v["pr_no"]):
			left_out["copy in the other month"] += 1
			continue
		seen.add(k)
		seen.add(k2)
		uniq.append(x)
	existing_pr = {(_key(p.pr_no or ""), _key(p.item_name or "")) for p in frappe.get_all("BD Control Tower PR",
		filters={"import_batch": ["not in", [os.path.basename(p) for p in paths]]}, fields=["pr_no", "item_name"])}
	pr_new, pr_dupe = [], 0
	for x in uniq:
		v = x["values"]
		if v["pr_no"] and (_key(v["pr_no"]), _key(v["item_name"])) in existing_pr:
			pr_dupe += 1
			continue
		pr_new.append(x)
	# POs written on indent lines (GG0029)
	indent_po = defaultdict(list)
	for x in uniq:
		ref = x["po_ref"]
		if not ref or NO_PO.match(ref):
			continue
		m = re.match(r"^\s*(GG)A?\s*0*(\d{2,5})\s*$", ref, re.I)
		full = f"GG/{_fy(x['values']['pr_date'])}/PO-{int(m.group(2)):04d}" if m else ref
		indent_po[_po_key(full)].append((full, x))

	# ---------------- compare with the register
	batches = [os.path.basename(p) for p in paths]
	reg = {}
	for p in frappe.get_all("BD Control Tower PO", fields=["name", "po_no", "import_batch"] + [f for f in PO_FIELDS if f != "po_no"]):
		reg.setdefault(_po_key(p.po_no), p)
	for key, lst in indent_po.items():
		if key in merged or key in reg:
			continue
		full, x0 = lst[0]
		amt = sum(x["amount"] or 0 for _f, x in lst)
		vendors = [_norm_name(x["vendor"]) for _f, x in lst if x["vendor"]]
		all_done = all(x["status"] == "delivered" for _f, x in lst)
		some = any(x["status"] == "delivered" for _f, x in lst)
		merged[key] = ({"po_no": full, "po_date": None, "company": _company_from_po(full) or x0["values"]["company"],
			"vendor_name": vendors[0] if vendors else None, "pr_no": x0["values"]["pr_no"], "pr_date": x0["values"]["pr_date"],
			"department": x0["values"]["department"], "currency": "INR", "po_amount": round(amt, 2) or None, "approval_status": "Approved",
			"expected_delivery_date": None, "actual_delivery_date": None,
			"delivery_status": "Delivered" if all_done else "Partially Delivered" if some else "Pending",
			"po_status": "Fully Delivered" if all_done else "Partially Delivered" if some else "Released",
			"payment_remarks": f"From the engineering indent chart ({x0['rec']['sheet']}, written as {lst[0][1]['po_ref']}); "
				f"{len(lst)} line(s)"}, x0["rec"])
		notes.append(f"PO {full} built from {len(lst)} indent line(s) of {x0['rec']['sheet']}")

	new_po, upd_po, upd_fields = [], [], Counter()
	for key, (v, src) in merged.items():
		e = reg.get(key)
		if e and e.import_batch not in batches:
			fill = {k: v[k] for k in PO_FIELDS if k not in ("po_no", "payment_remarks") and v.get(k) not in (None, "")
				and e.get(k) in (None, "", 0) and not (k == "currency" and v[k] == "INR")}
			if fill:
				upd_po.append((e.name, e.po_no, fill))
				upd_fields.update(fill.keys())
		else:
			new_po.append((v, src, e.name if e else None))
	for k, (v, src) in tracked.items():
		new_po.append((v, src, None))

	# ---------------- suppliers, company check
	vendors = [v["vendor_name"] for v, _s2, _e in new_po if v.get("vendor_name")] + \
		[f.get("vendor_name") for _n, _p, f in upd_po if f.get("vendor_name")]
	suppliers, sup_report = resolve_suppliers(vendors, dry_run=True)
	new_suppliers = sup_report["new"]
	no_company = sorted({v["po_no"] for v, _s2, _e in new_po if not v.get("company")})

	# ---------------- write
	written = Counter()
	if not dry_run:
		import bigdaddy_hospitality.procurement.suppliers as SP

		saved_notify, saved_enqueue = SP.notify_new, frappe.enqueue
		SP.notify_new, frappe.enqueue = (lambda *a, **k: None), (lambda *a, **k: None)  # quiet: no 'new supplier' alerts
		try:
			suppliers, sup_report = resolve_suppliers(vendors, dry_run=False)
		finally:
			SP.notify_new, frappe.enqueue = saved_notify, saved_enqueue
		new_suppliers = sup_report["new"]
		for v, src, name in new_po:
			doc = frappe.get_doc("BD Control Tower PO", name) if name else frappe.new_doc("BD Control Tower PO")
			doc.update({k: v.get(k) for k in PO_FIELDS if k != "supplier"})
			doc.supplier = suppliers.get(_key(v.get("vendor_name") or "")) if v.get("vendor_name") else None
			doc.import_batch, doc.source_row = src["file"], src["source_row"]
			doc.flags.ignore_permissions = True
			doc.save() if name else doc.insert()
			written["po " + ("updated" if name else "inserted")] += 1
		for name, _po, fill in upd_po:
			doc = frappe.get_doc("BD Control Tower PO", name)
			if "vendor_name" in fill and not doc.supplier:
				fill["supplier"] = suppliers.get(_key(fill["vendor_name"]))
			doc.update(fill)
			doc.flags.ignore_permissions = True
			doc.save()
			written["po filled"] += 1
		for x in pr_new:
			r = x["rec"]
			name = frappe.db.get_value("BD Control Tower PR", {"import_batch": r["file"], "source_row": r["source_row"]}, "name")
			doc = frappe.get_doc("BD Control Tower PR", name) if name else frappe.new_doc("BD Control Tower PR")
			doc.update(x["values"])
			doc.import_batch, doc.source_row = r["file"], r["source_row"]
			doc.flags.ignore_permissions = True
			doc.save() if name else doc.insert()
			written["pr " + ("updated" if name else "inserted")] += 1
		frappe.db.commit()
	else:
		frappe.db.rollback()

	# ---------------- report
	used = Counter()
	for v, src, _e in new_po:
		used[(src["file"], src["sheet"])] += 1
	for x in pr_new:
		used[(x["rec"]["file"], x["rec"]["sheet"])] += 1
	sheets = [{"file": s["file"][:12], "sheet": s["sheet"], "layout": s["layout"], "rows": s["rows"],
		"taken_as_new_rows": used.get((s["file"], s["sheet"]), 0), "skipped": dict(s["skipped"])} for d in data for s in d["sheets"] if s["rows"] or s["layout"]]
	by_company = Counter()
	for v, _s2, _e in new_po:
		by_company[(v.get("company") or "(none)", v.get("currency") or "INR")] += flt(v.get("po_amount"))
	stat_map = Counter((v.get("po_status"), v.get("delivery_status"), v.get("approval_status")) for v, _s2, _e in new_po)
	return {
		"dry_run": dry_run, "files": batches,
		"sheets": sheets,
		"po": {"with_po_number": len(merged), "new": sum(1 for v, s, e in new_po if not e) - len(tracked),
			"no_po_tracking_rows": len(tracked), "no_po_rows_skipped": skipped_nopo,
			"existing_in_register_to_fill": len(upd_po), "fields_filled": dict(upd_fields),
			"fill_samples": [(p, f) for _n, p, f in upd_po[:6]],
			"from_indent_lines": sum(1 for n in notes if n.startswith("PO ")), "without_company": no_company},
		"pr_lines": {"read": sum(len(d["indent"]) for d in data), "new": len(pr_new), "already_in_register": pr_dupe,
			"left_out": dict(left_out), "colour_status": dict(colour_status),
			"line_status_after": dict(Counter("Received" if flt(x["values"]["received_qty"]) >= flt(x["values"]["ordered_qty"]) and
				x["values"]["ordered_qty"] else "Pending/partial" for x in pr_new))},
		"suppliers": {"to_create": len(new_suppliers), "create": new_suppliers, "matched_exact": sup_report["exact"],
			"matched_fuzzy": sup_report["fuzzy"], "skipped_non_names": sup_report["skipped"]},
		"currency_by_vendor": cur_by_vendor,
		"po_value_by_company": {f"{c} ({cur})": round(v, 2) for (c, cur), v in sorted(by_company.items())},
		"status_combinations": {f"{a} / {b} / {c}": n for (a, b, c), n in stat_map.most_common()},
		"sept_vs_oct_conflicts": sorted({c for c in conflicts if not c.startswith("status:")}),
		"status_moved_on_between_months": len({c for c in conflicts if c.startswith("status:")}),
		"problems": list(dict.fromkeys(problems)), "notes_sample": notes[:5], "written": dict(written),
	}
