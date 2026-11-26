"""Pictures for the weekly status deck, drawn locally and photographed in Orbit's browser.

    circle status-schedule milestones.json --from 2026-11-30 --months 3 --out DIR
    circle status-quote --image bg.png --quote "..." --by "..." --out card.png

status-schedule draws the 3-month resource schedule as Teamwork-style month
calendars, one PNG per month, from milestones the Teamwork connector returned
(the ones tagged "Resource Schedule"). The first month starts at the deck's own
W/C week. It prints each PNG with the slide title it belongs under.

milestones.json:
    {"items": [{"date": "2026-12-03", "title": "CC661_Costa Festive",
                "project": "CC661_Costa Festive (Costa Coffee)",
                "responsible": "Charlotte N.", "tags": ["Install Day", "Resource Schedule"]}],
     "tags": {"Install Day": "#f78234"}}          (tag colours; optional)

status-quote lays a quote over a picture (the Nano Banana image), as one 3:2 PNG
for the Thought of the Week slide. The text is set by the browser, not the image
model, so it is spelled exactly.
"""
import calendar
import datetime as dt
import html
import json
import os
import tempfile
import time
import urllib.parse

from . import browsercmd

TAG_COLOURS = {
    "Resource Schedule": "#2f8de4", "Install Day": "#f78234", "Live Day": "#53c944",
    "De-Rig Day": "#f78234", "Loading Day": "#d84640", "Tentative": "#f78234",
    "Staffing": "#f47fbe", "Kit return to WH": "#f4bd38", "Client Deadline": "#d84640",
    "Client notification": "#f3bd38",
}
# Tags shown in this order, with Resource Schedule last as Teamwork does.
TAG_ORDER = ["Install Day", "Loading Day", "De-Rig Day", "Live Day", "Tentative", "Staffing",
             "Kit return to WH", "Client Deadline", "Client notification", "Resource Schedule"]

CSS = """
body{margin:0;background:#fff;font-family:Inter,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
#cal{width:1384px;border-collapse:collapse;table-layout:fixed}
#cal th{font-size:13px;font-weight:600;color:#222;padding:4px 0;border:1px solid #ddd;background:#fff}
#cal td{vertical-align:top;border:1px solid #ddd;padding:2px 6px 6px;height:110px}
#cal td.out{background:#f4f4f4}
.n{text-align:right;font-size:12px;color:#333;height:16px}
.out .n{color:#bbb}
.m{background:#ebebeb;border-radius:3px;margin:3px 0 5px;padding:4px 6px 5px 14px;position:relative}
.m:before{content:"";position:absolute;left:5px;top:5px;bottom:5px;width:3px;background:#c4c4c4;border-radius:2px}
.t{font-size:12.5px;color:#111;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.s{font-size:10.5px;color:#888;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:13px}
.g{display:inline-block;color:#fff;font-size:10px;font-weight:600;border-radius:3px;padding:1px 4px;margin:3px 3px 0 0}
"""


def _weeks(first_day, last_day):
    """Monday-start weeks covering first_day..last_day."""
    start = first_day - dt.timedelta(days=first_day.weekday())
    weeks = []
    while start <= last_day:
        weeks.append([start + dt.timedelta(days=i) for i in range(7)])
        start += dt.timedelta(days=7)
    return weeks


def _month_html(year, month, weeks, by_day, colours):
    rows = []
    for wk in weeks:
        cells = []
        for d in wk:
            items = []
            for it in by_day.get(d, []):
                tags = sorted(it.get("tags") or [], key=lambda t: TAG_ORDER.index(t)
                              if t in TAG_ORDER else 0)
                chips = "".join('<span class="g" style="background:%s">%s</span>'
                                % (colours.get(t, "#888"), html.escape(t)) for t in tags)
                sub = "".join('<div class="s">%s</div>' % html.escape(x)
                              for x in (it.get("project"), (it.get("responsible") or "") and
                                        it["responsible"] + " responsible") if x)
                items.append('<div class="m"><div class="t">%s</div>%s<div>%s</div></div>'
                             % (html.escape(it.get("title", "")), sub, chips))
            cls = "" if d.month == month else ' class="out"'
            cells.append('<td%s><div class="n">%d</div>%s</td>' % (cls, d.day, "".join(items)))
        rows.append("<tr>%s</tr>" % "".join(cells))
    head = "".join("<th>%s</th>" % d for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))
    return ('<!doctype html><meta charset="utf-8"><style>%s</style>'
            '<table id="cal"><tr>%s</tr>%s</table>' % (CSS, head, "".join(rows)))


def _render(html_text, out, css, scale=1.0, wait=1.0):
    fd, path = tempfile.mkstemp(suffix=".html", prefix="orbit-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(html_text)
    url = "file:///" + urllib.parse.quote(os.path.abspath(path).replace(os.sep, "/").lstrip("/"))
    info = browsercmd.open_tab(url)
    time.sleep(wait)
    tab = browsercmd.Tab(info)
    try:
        for _ in range(20):
            if tab.eval("document.readyState") == "complete":
                break
            time.sleep(0.25)
        tab.eval("document.fonts ? document.fonts.ready.then(() => true) : true")
        browsercmd.shot(tab, out, css, scale)
    finally:
        tab.close()
        try:
            browsercmd._http("/json/close/" + info["id"])
        except Exception:
            pass
        os.remove(path)
    return out


def cmd_schedule(a):
    with open(a.data, encoding="utf-8") as f:
        data = json.load(f)
    items = data["items"] if isinstance(data, dict) else data
    colours = dict(TAG_COLOURS, **((data.get("tags") or {}) if isinstance(data, dict) else {}))
    by_day = {}
    for it in items:
        d = dt.date.fromisoformat(it["date"][:10])
        by_day.setdefault(d, []).append(it)
    os.makedirs(a.out, exist_ok=True)
    wc = a.date_from - dt.timedelta(days=a.date_from.weekday())
    y, m = wc.year, wc.month
    for i in range(a.months):
        last = dt.date(y, m, calendar.monthrange(y, m)[1])
        first = wc if i == 0 else dt.date(y, m, 1)
        weeks = _weeks(first, last)
        name = calendar.month_name[m]
        title = "Resource Schedule - %s" % (name if i else "%s %d" % (name, wc.day)
                                            if wc.day != 1 else name)
        out = os.path.join(a.out, "resource-%d-%02d.png" % (y, m))
        _render(_month_html(y, m, weeks, by_day, colours), out, "#cal", a.scale)
        n = sum(len(by_day.get(d, [])) for wk in weeks for d in wk if d.month == m)
        print("%s  ->  %s  (%d milestones)" % (title, out, n))
        m += 1
        if m > 12:
            y, m = y + 1, 1


QUOTE_CSS = """
body{margin:0}
#card{width:1500px;height:1000px;position:relative;overflow:hidden;background:#0f2b2e}
#card img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
#shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 30%,rgba(0,0,0,.62) 100%)}
#q{position:absolute;left:110px;right:110px;bottom:95px;color:#fff;text-align:center;
   font-family:Inter,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;text-shadow:0 2px 14px rgba(0,0,0,.45)}
#q .t{font-size:58px;font-weight:700;line-height:1.18}
#q .b{font-size:32px;font-weight:500;margin-top:26px;opacity:.95}
"""


def cmd_quote(a):
    with open(a.image, "rb") as f:
        head = f.read(4)
    img = os.path.abspath(a.image)
    url = "file:///" + urllib.parse.quote(img.replace(os.sep, "/").lstrip("/"))
    size = a.size or (58 if len(a.quote) < 90 else 48 if len(a.quote) < 150 else 40)
    page = ('<!doctype html><meta charset="utf-8"><style>%s #q .t{font-size:%dpx}</style>'
            '<div id="card"><img src="%s"><div id="shade"></div><div id="q">'
            '<div class="t">&ldquo;%s&rdquo;</div><div class="b">%s</div></div></div>'
            % (QUOTE_CSS, size, url, html.escape(a.quote), html.escape(a.by)))
    if head[:2] not in (b"\x89P", b"\xff\xd8"):
        raise SystemExit("The background must be a PNG or JPEG.")
    print(_render(page, a.out, "#card", 1.0, wait=1.5))


def _date(s):
    return dt.date.fromisoformat(s)


def register(sub):
    p = sub.add_parser("status-schedule", help="draw the status deck's 3-month resource schedule "
                                               "from Teamwork milestones")
    p.add_argument("data", help="milestones JSON (see circle status-schedule --help)")
    p.add_argument("--from", dest="date_from", type=_date, required=True,
                   help="the deck's W/C Monday, YYYY-MM-DD")
    p.add_argument("--months", type=int, default=3)
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--out", required=True, help="folder for the PNGs")
    p.set_defaults(func=cmd_schedule)

    p = sub.add_parser("status-quote", help="a Thought of the Week card: quote over a picture")
    p.add_argument("--image", required=True, help="background PNG or JPEG")
    p.add_argument("--quote", required=True)
    p.add_argument("--by", required=True, help="who said it")
    p.add_argument("--size", type=int, help="quote font size in px (default by length)")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_quote)
