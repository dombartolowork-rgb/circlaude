"""The Revenue Forecast: what each job is expected to bill, and when.

Finance keeps one .xlsb workbook per financial year (calendar year) on the
Forecasting SharePoint site, named like "Revenue Forecast FY'26_16012026_HC.xlsb".
The name changes with every re-save, so the newest file per year is found by
search, never by a fixed path.

  circle forecast                      this year's and next year's jobs
  circle forecast SUB133 CCEP350       just these jobs
  circle forecast --client subway      one client
  circle forecast --due                billing months up to and including this one
  circle forecast --json               for a skill to parse

Only some people can open the Forecasting site (the SLT, as of Dec 2026). This
command NEVER fails hard for that: the first line it prints is always

  FORECAST: ok | not-signed-in | no-access | not-found | unreadable

and it exits 0 for all of them, so a skill can carry on without the forecast.
Read-only.
"""
import datetime
import json
import os
import re
import sys
import tempfile

from . import graph, xlsb

SITE = "circleagency.sharepoint.com:/sites/forecasting"
NAME_RE = re.compile(r"Revenue Forecast FY'?\s?(\d{2})", re.I)
CODE_RE = re.compile(r"^[A-Z]{2,5}\d{2,4}[A-Z]?$")
EPOCH = datetime.date(1899, 12, 30)


def _status(state, detail=""):
    print(f"FORECAST: {state}" + (f" - {detail}" if detail else ""))


def _find_files(years):
    """{yy: driveItem} newest file per financial year. Raises PermissionError."""
    st, _, site = graph.call_retry("GET", f"/sites/{SITE}?$select=id")
    if st in (401, 403, 404):
        raise PermissionError(f"the Forecasting site ({st})")
    if st != 200:
        raise RuntimeError(f"site lookup returned {st}")
    st, _, res = graph.call_retry(
        "GET", f"/sites/{site['id']}/drive/root/search(q='Revenue Forecast')"
               "?$select=id,name,lastModifiedDateTime,parentReference,file")
    if st in (401, 403, 404):
        raise PermissionError(f"the Forecasting files ({st})")
    if st != 200:
        raise RuntimeError(f"search returned {st}")
    best = {}
    for it in res.get("value", []):
        m = NAME_RE.search(it.get("name", ""))
        if not m or not it["name"].lower().endswith(".xlsb"):
            continue
        yy = m.group(1)
        if yy in years and (yy not in best or
                            it["lastModifiedDateTime"] > best[yy]["lastModifiedDateTime"]):
            best[yy] = it
    return best


def _download(item):
    drive = item["parentReference"]["driveId"]
    st, _, body = graph.call_retry("GET", f"/drives/{drive}/items/{item['id']}/content", raw=True)
    if st in (401, 403, 404):
        raise PermissionError(f"{item['name']} ({st})")
    if st != 200:
        raise RuntimeError(f"download returned {st}")
    fd, path = tempfile.mkstemp(suffix=".xlsb")
    with os.fdopen(fd, "wb") as f:
        f.write(body)
    return path


def _month(serial):
    try:
        return (EPOCH + datetime.timedelta(days=int(serial))).strftime("%Y-%m")
    except (TypeError, ValueError, OverflowError):
        return None


def parse(path, yy):
    """Job rows from the main forecast sheet, with their section and months."""
    book = xlsb.read(path)
    name = next((n for n in book if "FORECAST" in n.upper()), None) or next(iter(book))
    rows = book[name]

    head_r = next((r for r in sorted(rows)
                   if any(isinstance(v, str) and v.strip().lower().startswith("project no")
                          for v in rows[r].values())), None)
    if head_r is None:
        raise ValueError("no 'Project No.' header row")
    cols, months = {}, {}
    for c, v in rows[head_r].items():
        if isinstance(v, (int, float)) and 30000 < v < 80000:
            months[c] = _month(v)
            continue
        t = str(v).strip().lower()
        for key, start in (("client", "client"), ("code", "project no"),
                           ("campaign", "campaign"), ("director", "project director"),
                           ("budget", "total campaign"), ("fy_billing", "total fy"),
                           ("carried_over", "revenue carried")):
            if t.startswith(start):
                cols[key] = c
    if "code" not in cols:
        raise ValueError("no Project No. column")
    known = set(cols.values()) | set(months)
    # Notes sit just right of the month columns; further right there are lookup
    # tables (codes and sums) that are not about the row.
    note_max = max(known) + 1

    section = next((str(v).strip() for r in sorted(rows) if r < head_r
                    for v in rows[r].values() if re.match(r"\d+%", str(v).strip())), "")
    jobs, client = [], ""
    for r in sorted(rows):
        if r <= head_r:
            continue
        cells = rows[r]
        code = str(cells.get(cols["code"], "")).strip().upper()
        label = cells.get(cols.get("client", 1))
        if not CODE_RE.match(code):
            # a section title or a client heading row
            if isinstance(label, str) and label.strip():
                t = label.strip()
                if re.match(r"\d+%", t) or "NEW BUSINESS" in t.upper() or "INCREMENTAL" in t.upper():
                    section = t
                elif not t.lower().startswith("do not use"):
                    client = t
            continue
        if isinstance(label, str) and label.strip():
            client = label.strip()
        likelihood = cells.get(0)
        billing = {months[c]: cells[c] for c in sorted(months)
                   if isinstance(cells.get(c), (int, float)) and cells[c]}
        notes = [str(v).strip() for c, v in sorted(cells.items())
                 if c not in known and 1 < c <= note_max and isinstance(v, str)
                 and v.strip() and not CODE_RE.match(v.strip().upper())]
        jobs.append({
            "fy": f"FY'{yy}", "row": r + 1, "section": section,
            "likelihood": likelihood if isinstance(likelihood, (int, float)) else None,
            "client": client, "code": code,
            "campaign": str(cells.get(cols.get("campaign"), "")).strip(),
            "director": str(cells.get(cols.get("director"), "")).strip(),
            "budget": cells.get(cols.get("budget")),
            "fy_billing": cells.get(cols.get("fy_billing")),
            "billing": billing,
            "carried_over": cells.get(cols.get("carried_over")),
            "notes": notes,
        })
    return jobs


def _money(v):
    return f"£{v:,.2f}" if isinstance(v, (int, float)) else "-"


def cmd_forecast(a):
    today = datetime.date.today()
    years = a.fy or [f"{today.year % 100:02d}", f"{(today.year + 1) % 100:02d}"]
    try:
        files = _find_files(set(years))
    except graph.AuthError as e:
        return _status("not-signed-in", str(e).splitlines()[0])
    except PermissionError as e:
        return _status("no-access", f"this login cannot open {e}")
    except Exception as e:  # network, throttling, anything: never fall over
        return _status("unreadable", str(e)[:200])
    if not files:
        return _status("not-found", "no Revenue Forecast for FY'" + ", FY'".join(years))

    jobs, sources, problems = [], [], []
    for yy in sorted(files):
        item = files[yy]
        path = None
        try:
            path = _download(item)
            jobs += parse(path, yy)
            sources.append(f"{item['name']} (saved {item['lastModifiedDateTime'][:10]})")
        except PermissionError as e:
            problems.append(f"FY'{yy}: no access to {e}")
        except Exception as e:
            problems.append(f"FY'{yy}: could not read {item['name']}: {str(e)[:120]}")
        finally:
            if path:
                os.unlink(path)  # client financials: never left on disk

    if not sources:
        return _status("unreadable", "; ".join(problems))

    want = {c.upper() for c in a.codes}
    if want:
        jobs = [j for j in jobs if j["code"] in want]
    if a.client:
        jobs = [j for j in jobs if a.client.lower() in j["client"].lower()]
    if a.due:
        now = today.strftime("%Y-%m")
        jobs = [dict(j, billing={m: v for m, v in j["billing"].items() if m and m <= now})
                for j in jobs]
        jobs = [j for j in jobs if j["billing"]]

    _status("ok", "; ".join(sources) + (" | " + "; ".join(problems) if problems else ""))
    if want:
        missing = sorted(want - {j["code"] for j in jobs})
        if missing:
            print("not in the forecast: " + " ".join(missing))
    if a.json:
        print(json.dumps(jobs, indent=1, default=str))
        return
    for j in jobs:
        pct = f"{int(j['likelihood'] * 100)}%" if j["likelihood"] is not None else "?"
        months = ", ".join(f"{m} {_money(v)}" for m, v in j["billing"].items()) or "no months set"
        print(f"{j['fy']} {pct:>4}  {j['code']:<9} {j['client'][:14]:<14} {j['campaign'][:34]:<34} "
              f"{j['director'][:18]:<18} budget {_money(j['budget'])}  billing: {months}")
        for n in j["notes"]:
            print(f"{'':16}note: {n}")


def register(sub):
    p = sub.add_parser("forecast", help="the Revenue Forecast: expected billing per job (SLT access)")
    p.add_argument("codes", nargs="*", help="job codes, e.g. SUB133 CCEP350")
    p.add_argument("--client", help="only this client (matches part of the name)")
    p.add_argument("--fy", nargs="+", metavar="YY", help="financial years, e.g. 26 27 (default this year and next)")
    p.add_argument("--due", action="store_true", help="only billing months up to and including this month")
    p.add_argument("--json", action="store_true", help="JSON rows after the status line")
    p.set_defaults(func=cmd_forecast)
