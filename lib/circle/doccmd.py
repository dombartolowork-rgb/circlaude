"""Editing sessions from SharePoint and OneDrive version history, for timesheets.

    circle doc-sessions --from 2026-11-23 [--to 2026-11-27] [--skip-onedrive] [--json]

Finds the documents the signed-in user modified in the period, reads each one's
version history, keeps only the versions they saved, and groups those saves into
sessions per file: a gap of more than 45 minutes starts a new session, a session
runs from its first save to its last, and a lone save counts as 5 minutes.
Times are UK local. This is evidence of desk work that leaves no trace in the
calendar or Sent Items; the timesheet skill decides how it combines with
meetings.

Uses Orbit's own sign-in (Files and Sites read), so `circle whoami` must show
one. Read-only.
"""
import datetime as dt
import json
import re
import sys
import urllib.parse

from . import graph

GAP = dt.timedelta(minutes=45)
LONE = 5
LONG_MIN = 180
LATE_HOUR = 19
CODE_RE = re.compile(r"\b([A-Z]{2,4}\d{3}[A-Z]?)\b")


# ---------------------------------------------------------------- UK time

def _last_sunday(year, month):
    d = dt.date(year, month + 1, 1) - dt.timedelta(days=1) if month < 12 else dt.date(year, 12, 31)
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def uk(t):
    """UTC datetime to UK local (BST from 01:00 UTC on the last Sunday in March to
    01:00 UTC on the last Sunday in October). No zoneinfo: Windows lacks tzdata."""
    y = t.year
    start = dt.datetime.combine(_last_sunday(y, 3), dt.time(1), dt.timezone.utc)
    end = dt.datetime.combine(_last_sunday(y, 10), dt.time(1), dt.timezone.utc)
    off = 1 if start <= t < end else 0
    return (t + dt.timedelta(hours=off)).replace(tzinfo=None)


def _parse(s):
    # Graph sends 7-digit fractions (.5171332), which fromisoformat rejects before 3.11.
    s = re.sub(r"(\.\d{6})\d+", r"\1", s.replace("Z", "+00:00"))
    t = dt.datetime.fromisoformat(s)
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)


# ---------------------------------------------------------------- finding files

def _search(query):
    out, start = [], 0
    while True:
        body = {"requests": [{"entityTypes": ["driveItem"], "query": {"queryString": query},
                              "from": start, "size": 200}]}
        st, _, d = graph.call_retry("POST", "/search/query", body)
        if st != 200:
            raise SystemExit("SharePoint search failed (%s): %s" % (st, json.dumps(d)[:300]))
        hits = []
        for c in d.get("value", [{}])[0].get("hitsContainers", []):
            hits += c.get("hits", [])
            more = c.get("moreResultsAvailable")
        out += [h.get("resource", {}) for h in hits]
        if not hits or not more or start > 2000:
            return out
        start += len(hits)


def _recent():
    st, _, d = graph.call_retry("GET", "/me/drive/recent?$top=200")
    if st != 200:
        return []
    out = []
    for it in d.get("value", []):
        rem = it.get("remoteItem") or it
        out.append({"id": rem.get("id"), "name": rem.get("name") or it.get("name"),
                    "webUrl": rem.get("webUrl") or it.get("webUrl"),
                    "parentReference": rem.get("parentReference") or {},
                    "lastModifiedDateTime": rem.get("lastModifiedDateTime")
                    or it.get("lastModifiedDateTime")})
    return out


def files_touched(me_name, since):
    q = ('(ModifiedBy:"%s" OR Author:"%s") AND LastModifiedTime>=%s AND IsDocument:true'
         % (me_name, me_name, since.isoformat()))
    seen, out = set(), []
    for r in _search(q) + _recent():
        drive = (r.get("parentReference") or {}).get("driveId")
        if not drive or not r.get("id") or (drive, r["id"]) in seen:
            continue
        lm = r.get("lastModifiedDateTime")
        if lm and _parse(lm).date() < since:
            continue
        seen.add((drive, r["id"]))
        out.append(r)
    return out


# ---------------------------------------------------------------- versions

def my_saves(item, me_ids, lo, hi):
    drive = item["parentReference"]["driveId"]
    st, _, d = graph.call_retry("GET", "/drives/%s/items/%s/versions?$top=500" % (drive, item["id"]))
    if st != 200:
        return []
    saves = []
    for v in d.get("value", []):
        who = ((v.get("lastModifiedBy") or {}).get("user") or {})
        ids = {str(who.get(k, "")).lower() for k in ("email", "id", "displayName")} - {""}
        if not ids & me_ids:
            continue
        t = uk(_parse(v["lastModifiedDateTime"]))
        if lo <= t.date() <= hi:
            saves.append(t)
    return sorted(saves)


def sessions(saves):
    out = []
    for t in saves:
        if out and t - out[-1][1] <= GAP:
            out[-1][1] = t
        else:
            out.append([t, t])
    res = []
    for a, b in out:
        mins = max(LONE, round((b - a).total_seconds() / 60))
        flags = []
        if mins >= LONG_MIN:
            flags.append("long")
        if b.hour >= LATE_HOUR or a.hour < 7:
            flags.append("late")
        res.append({"start": a, "end": b if b > a else a + dt.timedelta(minutes=LONE),
                    "minutes": mins, "saves": None, "flags": flags})
    return res


def _where(item):
    url = urllib.parse.unquote(item.get("webUrl") or "")
    path = re.sub(r"^https://[^/]+", "", url)
    return path


def run(lo, hi, skip_onedrive=False):
    st, _, me = graph.call_retry("GET", "/me?$select=id,displayName,mail,userPrincipalName")
    if st != 200:
        raise SystemExit("Not signed in to Orbit's SharePoint sign-in. Run `circle login` first.")
    me_ids = {str(me.get(k, "")).lower() for k in ("id", "displayName", "mail", "userPrincipalName")} - {""}
    rows = []
    for item in files_touched(me["displayName"], lo):
        where = _where(item)
        if skip_onedrive and "/personal/" in where:
            continue
        saves = my_saves(item, me_ids, lo, hi)
        for s in sessions(saves):
            s["saves"] = sum(1 for t in saves if s["start"] <= t <= s["end"])
            codes = sorted(set(CODE_RE.findall(where)))
            rows.append(dict(s, file=item.get("name"), path=where, codes=codes,
                             onedrive="/personal/" in where))
    rows.sort(key=lambda r: r["start"])
    return rows


# ---------------------------------------------------------------- command

def _date(s):
    return dt.date.fromisoformat(s)


def cmd_doc_sessions(a):
    lo = a.date_from
    hi = a.date_to or lo
    rows = run(lo, hi, a.skip_onedrive)
    if a.json:
        print(json.dumps([dict(r, start=r["start"].strftime("%Y-%m-%d %H:%M"),
                               end=r["end"].strftime("%Y-%m-%d %H:%M")) for r in rows], indent=2))
        return
    if not rows:
        print("No saves of yours in SharePoint or OneDrive between %s and %s." % (lo, hi))
        return
    day = None
    for r in rows:
        d = r["start"].strftime("%a %d %b")
        if d != day:
            day = d
            print("\n" + d)
        flag = ("  [%s]" % ", ".join(r["flags"])) if r["flags"] else ""
        code = ("  " + "/".join(r["codes"])) if r["codes"] else ""
        print("  %s-%s  %4d min  %2d saves  %s%s%s" % (
            r["start"].strftime("%H:%M"), r["end"].strftime("%H:%M"), r["minutes"],
            r["saves"], r["file"], code, flag))
        print("                 %s" % r["path"])
    print("\nSessions per file: gaps over 45 min split a session; a lone save is 5 min. "
          "UK time. Meetings take precedence where they overlap.")


def register(sub):
    p = sub.add_parser("doc-sessions", help="editing sessions from your SharePoint/OneDrive "
                                            "version history, for timesheets")
    p.add_argument("--from", dest="date_from", type=_date, required=True, help="YYYY-MM-DD")
    p.add_argument("--to", dest="date_to", type=_date, help="YYYY-MM-DD (default: same day)")
    p.add_argument("--skip-onedrive", action="store_true", help="leave out personal OneDrive files")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_doc_sessions)
