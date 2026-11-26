"""Calendar events through Orbit's own Microsoft sign-in, for people who opt in.

    circle graph-enable calendar      opt in (once): lets Orbit create calendar events
    circle graph-disable calendar     opt out again
    circle event --subject "..." --start 2026-11-27T10:00 --end 2026-11-27T10:30 \\
                 [--attendees a@x.com,b@y.com] [--teams] [--location "..."] \\
                 [--body-file notes.html] [--free] [--create]

The Microsoft 365 connector can read the calendar but has no tool to create an
event, so meeting invites and plan-day blocks come here. Without --create it only
prints what it would do. With --create and attendees it sends an invite from the
user's own account, so Orbit's send guard asks them to confirm first. With no
attendees it is a private block in their own diary and reaches nobody.

Times are UK local (Europe/London).
"""
import json
import os
import sys

from . import graph

TZ = "Europe/London"
FEATURES = ("calendar",)


def _cfg_read():
    try:
        with open(graph.CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _cfg_write(cfg):
    os.makedirs(graph.CONFIG_DIR, exist_ok=True)
    with open(graph.CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def enabled(feature):
    return feature in (_cfg_read().get("graph_features") or [])


def _has_scope():
    try:
        _, scp = graph.whoami()
    except Exception:
        return None
    return "Calendars.ReadWrite" in scp.split()


def cmd_enable(a):
    cfg = _cfg_read()
    feats = set(cfg.get("graph_features") or [])
    feats.add(a.feature)
    cfg["graph_features"] = sorted(feats)
    _cfg_write(cfg)
    ok = _has_scope()
    if ok:
        print("Calendar is on: Orbit can now create events and send invites from your "
              "account. Every invite still asks you to confirm before it goes.")
    elif ok is None:
        print("Calendar is switched on. One sign-in is still needed: run `circle login` "
              "and enter the code it shows at microsoft.com/devicelogin.")
    else:
        print("Calendar is switched on, but your current sign-in does not include "
              "calendar access. Run `circle login` once more to add it.")


def cmd_disable(a):
    cfg = _cfg_read()
    cfg["graph_features"] = sorted(set(cfg.get("graph_features") or []) - {a.feature})
    _cfg_write(cfg)
    print("Calendar is off. Orbit will no longer create events through its own sign-in.")


def _split(s):
    out = []
    for chunk in (s or "").replace(";", ",").split(","):
        out += [p.strip() for p in chunk.split() if p.strip()]
    return out


def cmd_event(a):
    if not enabled("calendar"):
        raise SystemExit(
            "Creating calendar events is an optional extra that is not switched on yet. "
            "The user can turn it on themselves: `circle graph-enable calendar`, then "
            "`circle login` if it asks. No need to involve IT or Dom.")
    attendees = _split(a.attendees)
    body = {
        "subject": a.subject,
        "start": {"dateTime": a.start, "timeZone": TZ},
        "end": {"dateTime": a.end, "timeZone": TZ},
        "attendees": [{"emailAddress": {"address": x}, "type": "required"} for x in attendees],
        "showAs": "free" if a.free else "busy",
    }
    if a.body_file:
        with open(a.body_file, encoding="utf-8") as f:
            body["body"] = {"contentType": "HTML", "content": f.read()}
    elif a.body:
        body["body"] = {"contentType": "HTML", "content": a.body}
    if a.location:
        body["location"] = {"displayName": a.location}
    if a.teams:
        body["isOnlineMeeting"] = True
        body["onlineMeetingProvider"] = "teamsForBusiness"
    if not attendees:
        body["isReminderOn"] = False

    kind = "INVITE to %s" % ", ".join(attendees) if attendees else "private block (nobody invited)"
    print("%s\n  %s\n  %s to %s (UK)%s%s" % (
        kind, a.subject, a.start.replace("T", " "), a.end.split("T")[-1],
        "\n  Teams meeting" if a.teams else "",
        ("\n  at " + a.location) if a.location else ""))
    if not a.create:
        print("\nPreview only. Add --create to put it in the calendar%s."
              % (" and send the invite" if attendees else ""))
        return
    if _has_scope() is False:
        raise SystemExit("Your sign-in has no calendar access yet. Run `circle login` again.")
    st, _, d = graph.call("POST", "/me/events", body)
    if st not in (200, 201):
        raise SystemExit("Could not create it (%s): %s" % (st, json.dumps(d)[:300]))
    print("\nCreated%s." % (" and invite sent" if attendees else ""))
    if (d.get("onlineMeeting") or {}).get("joinUrl"):
        print("  join:", d["onlineMeeting"]["joinUrl"])
    print("  open:", d.get("webLink"))
    print("  id:  ", d.get("id"))


def register(sub):
    p = sub.add_parser("graph-enable", help="opt in to an extra Orbit feature (calendar)")
    p.add_argument("feature", choices=FEATURES)
    p.set_defaults(func=cmd_enable)

    p = sub.add_parser("graph-disable", help="opt out of an extra Orbit feature")
    p.add_argument("feature", choices=FEATURES)
    p.set_defaults(func=cmd_disable)

    p = sub.add_parser("event", help="create a calendar event or send an invite (preview "
                                     "unless --create)")
    p.add_argument("--subject", required=True)
    p.add_argument("--start", required=True, help="YYYY-MM-DDTHH:MM, UK time")
    p.add_argument("--end", required=True, help="YYYY-MM-DDTHH:MM, UK time")
    p.add_argument("--attendees", help="comma-separated addresses; omit for a private block")
    p.add_argument("--teams", action="store_true", help="make it a Teams meeting")
    p.add_argument("--location")
    p.add_argument("--body", help="HTML body")
    p.add_argument("--body-file", help="read the HTML body from a file")
    p.add_argument("--free", action="store_true", help="show as free rather than busy")
    p.add_argument("--create", action="store_true", help="actually create it")
    p.set_defaults(func=cmd_event)
