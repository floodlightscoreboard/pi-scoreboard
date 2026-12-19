#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Weather warnings and floods (W57), on this day in sport (W65) and quiz night (W44).

    python3 tests/home_extras_test.py
"""
import os
import sys
import tempfile
import time
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import design, onthisday, quiz, wxwarn  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")
TMP = tempfile.mkdtemp()


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def pixels(img):
    w, h = img.size
    return {img.getpixel((x, y)) for x in range(w) for y in range(h)}


class Clock:
    t = datetime(2026, 12, 12, 10, 0, tzinfo=LON)

    def now(self):
        return self.t

    def local(self, d):
        return d.astimezone(LON)


class Alerts:
    def __init__(self):
        self.got = []

    def push_text(self, tag, text, colour, tail=""):
        self.got.append((tag, text, tail))


RSS = """<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>
<title>Met Office warnings for East Midlands</title>
<item><title>Amber warning of wind affecting East Midlands</title>
<description>Amber warning of wind affecting East Midlands: Derbyshire, Leicestershire, Lincolnshire, Northamptonshire,
 Nottinghamshire, Rutland valid from 0600 Sun 13 Dec to 2100 Sun 13 Dec</description>
<pubDate>Sat, 12 Dec 2026 10:02:00 GMT</pubDate></item>
<item><title>Yellow warning of rain affecting East Midlands</title>
<description>Yellow warning of rain affecting East Midlands: Northamptonshire, Rutland valid from 0300 Mon 14 Dec to 1800 Mon 14 Dec</description>
<pubDate>Sat, 12 Dec 2026 11:00:00 GMT</pubDate></item>
<item><title>Yellow warning of snow affecting East Midlands</title>
<description>Yellow warning of snow affecting East Midlands: Derbyshire valid from 0000 Tue 15 Dec to 1200 Tue 15 Dec</description>
<pubDate>Sat, 12 Dec 2026 11:00:00 GMT</pubDate></item>
<item><title>Yellow warning of fog affecting East Midlands</title>
<description>Yellow warning of fog affecting East Midlands: Northamptonshire valid from 0000 Thu 10 Dec to 1000 Thu 10 Dec</description>
</item>
</channel></rss>"""
FLOODS = {"items": [
    {"description": "River Nene at Billing and Cogenhoe", "severity": "Flood warning", "severityLevel": 2,
     "timeRaised": "2026-12-12T09:00:00"},
    {"description": "Upper River Ise", "severity": "Flood alert", "severityLevel": 3},
    {"description": "Somewhere dry again", "severity": "Warning no longer in force", "severityLevel": 4}]}


class Http:
    override = None
    asked = []

    def __init__(self, floods=FLOODS):
        self.floods = floods
        self.override = lambda url: (Http.asked.append(url) or RSS)

    def get_json(self, url, ttl=60, params=None, **k):
        Http.asked.append(url)
        return self.floods


class Ctx:
    clock = Clock()
    alerts = Alerts()
    http = Http()


now = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)
ws = wxwarn.parse_rss(RSS, now)
check("Met Office RSS: four warnings read", len(ws) == 4)
w = ws[0]
check("...level, weather, times (UTC, this year)", (w.level, w.what) == ("amber", "WIND") and
      w.start == datetime(2026, 12, 13, 6, 0, tzinfo=timezone.utc) and w.end.hour == 21)
check("...issued time from pubDate", w.issued is not None and w.issued.hour == 10 and w.issued.minute == 2)
check("only Northamptonshire: snow in Derbyshire left out", [x.what for x in wxwarn.parse_rss(RSS, now, "northamptonshire")]
      == ["WIND", "RAIN", "FOG"])
check("a date across New Year lands in the right year",
      wxwarn._when("0600 Fri 01 Jan", datetime(2026, 12, 30, tzinfo=timezone.utc)).year == 2027)
check("region from the place: Northampton East Midlands, Cardiff and Wrexham Wales, Leeds Yorkshire, Oxford South East",
      [wxwarn.region_for(*p) for p in ((52.24, -0.90), (51.48, -3.18), (53.04, -3.00), (53.80, -1.55), (51.75, -1.26))]
      == ["em", "wl", "wl", "yh", "se"])
fl = wxwarn.parse_floods(FLOODS)
check("floods: warnings and alerts kept, 'no longer in force' dropped", [f.kind for f in fl] == ["FLOOD WARNING", "FLOOD ALERT"])

APPCFG = {"boards": [{"type": "weather", "latitude": 52.24, "longitude": -0.90}]}
W = wxwarn.Warnings(Ctx(), os.path.join(TMP, "warnings.json"))
W.configure({"enabled": True, "county": "Northamptonshire"}, APPCFG)
W.tick()
check("the East Midlands feed asked for", any(u.endswith("/Region/em") for u in Http.asked))
check("past warnings dropped (the fog ended 10 Dec)", [x.what for x in W.met] == ["WIND", "RAIN"])
got = Ctx.alerts.got
check("a banner for each new warning, amber first, and the flood warning (not the alert)",
      got == [("NEW WARNING", "AMBER · WIND", "SUN"), ("NEW WARNING", "YELLOW · RAIN", "MON"),
              ("FLOOD WARNING", "RIVER NENE AT BILLING AND COGENHOE", "")])
W._next_met = W._next_flood = 0
W.tick()
check("...once only", len(Ctx.alerts.got) == 3)
W2 = wxwarn.Warnings(Ctx(), os.path.join(TMP, "warnings.json"))
W2.configure({"enabled": True, "county": "Northamptonshire"}, APPCFG)
W2.tick()
check("...not again after a restart", len(Ctx.alerts.got) == 3)
RSS = RSS.replace("Yellow warning of rain", "Amber warning of rain")
W2._next_met = 0
W2.tick()
check("an upgrade gets its own banner", Ctx.alerts.got[-1] == ("UPGRADED", "AMBER · RAIN", "MON"))
fr = W.frames()
check("the card: each warning (two pages), then each flood", len(fr) >= 5)
first = fr[0][0]
check("...the amber triangle and the word in amber", design.ident("WARN_AMBER") in pixels(first.crop((0, 8, 20, 24)))
      and design.ident("WARN_AMBER") in pixels(first.crop((21, 8, 90, 22))))
check("...the second page gives the time of issue", design.c("QUIET") in pixels(fr[1][0].crop((21, 23, 127, 31))))
check("due every half hour while in force", W.card_due(10000.0) and (W.shown(10000.0) or True) and not W.card_due(10600.0)
      and W.card_due(11801.0))
W3 = wxwarn.Warnings(Ctx(), os.path.join(TMP, "w3.json"))
W3.configure({"enabled": False}, APPCFG)
n = len(Http.asked)
W3.tick()
check("off: nothing fetched", len(Http.asked) == n)

# ---------------------------------------------------------------- on this day
EVENTS = {"events": [
    {"text": "A scientist discovers a thing.", "year": 1901, "pages": [{"description": "Physicist"}]},
    {"text": "Max Verstappen wins the 2021 Abu Dhabi Grand Prix, beating Lewis Hamilton to the title.", "year": 2021,
     "pages": [{"description": "2021 Formula One motor race", "thumbnail": {}}, {"description": "Dutch racing driver"}]},
    {"text": "A darts final.", "year": 1999, "pages": [{"description": "darts player"}]}]}
BIRTHS = {"births": [
    {"year": 2001, "text": "Michael Olise, French footballer", "pages": [
        {"titles": {"normalized": "Michael Olise"}, "description": "French footballer (born 2001)", "thumbnail": {},
         "extract": "Michael Olise (born 12 December 2001) is a French footballer."}]},
    {"year": 1965, "text": "Will Carling, English rugby player", "pages": [
        {"titles": {"normalized": "Will Carling"}, "description": "English rugby union player", "thumbnail": {},
         "extract": "William David Charles Carling (born 12 December 1965) is an English former rugby union player."}]},
    {"year": 1912, "text": "Henry Armstrong", "pages": [
        {"titles": {"normalized": "Henry Armstrong (boxer)"}, "description": "American boxer",
         "extract": "Henry Armstrong (December 12, 1912 – October 22, 1988) was an American boxer."}]},
    {"year": 1943, "text": "A musician", "pages": [{"titles": {"normalized": "A Musician"}, "description": "American musician"}]}]}
yours = {"rugby", "soccer"}
e = onthisday.pick_event(EVENTS, yours)
check("the sporting event picked (F1 over darts, nothing else)", e and e["year"] == 2021 and e["sport"] == "f1")
b = onthisday.pick_birth(BIRTHS, yours)
check("the birthday: your sport and British first (Carling over Olise)", b and b["name"] == "Will Carling" and b["alive"])
bx = onthisday.pick_birth({"births": BIRTHS["births"][2:]}, yours)
check("someone no longer living: the year, not an age; '(boxer)' dropped", bx and bx["name"] == "Henry Armstrong" and not bx["alive"])
check("no sport at all: nothing picked", onthisday.pick_event({"events": EVENTS["events"][:1]}, yours) is None)
img = onthisday.frames(b, date(2026, 12, 12))[0][0]
check("the birthday card: name in white, '61 TODAY' in gold", design.c("INK") in pixels(img.crop((0, 8, 127, 21)))
      and design.c("HONOUR") in pixels(img.crop((0, 23, 127, 31))))
fr = onthisday.frames(e, date(2026, 12, 12))
check("the event card: the year in gold, the long text scrolls", design.c("HONOUR") in pixels(fr[0][0].crop((0, 8, 32, 22)))
      and len(fr) > 30)
check("text made plain for the panel", onthisday._plain("Pelé’s goal – Mexico.") == "PELE'S GOAL - MEXICO")
check("your sports from your boards (the Premiership: rugby)",
      onthisday.your_sports({"boards": [{"type": "league", "league": "prem"}]}) == {"rugby"})


class Http2:
    override = None

    def __init__(self):
        self.n = 0

        def ov(url):
            self.n += 1
            return EVENTS if "/events/" in url else BIRTHS
        self.override = ov


class Ctx2:
    clock = Clock()
    http = Http2()


o = onthisday.OnThisDay(Ctx2(), os.path.join(TMP, "otd.json"))
o.configure({"enabled": True}, {"boards": []})
o.tick()
o.tick()
check("read once a day (events and births: two requests)", Ctx2.http.n == 2 and len(o.picks()) == 2)
Ctx2.clock.t = datetime(2026, 12, 12, 8, 0, tzinfo=LON)
check("not before 08:30", not o.due(1e9))
Ctx2.clock.t = datetime(2026, 12, 12, 12, 0, tzinfo=LON)
check("due at midday, then not for 3 hours", o.due(1e9) and o.next_frames() and not o.due(time.monotonic() + 60))
o2 = onthisday.OnThisDay(Ctx2(), os.path.join(TMP, "otd.json"))
o2.configure({"enabled": True}, {"boards": []})
o2.tick()
check("after a restart the day's picks are kept, not fetched again", Ctx2.http.n == 2 and len(o2.picks()) == 2)

# ---------------------------------------------------------------- quiz night
q = quiz.Quiz(os.path.join(TMP, "quiz.json"))
try:
    q.act({"do": "score", "team": 0})
    check("nothing before a quiz starts", False)
except ValueError:
    check("nothing before a quiz starts", True)
st = q.act({"do": "start", "teams": ["Brains", "Quiz On", "<b>Family</b>", "Guesses", "", "Five", "Six", "Seven"], "rounds": 6})
check("start: up to six teams, names cleaned", q.on and [t["name"] for t in st["teams"]] ==
      ["Brains", "Quiz On", "bFamilyb", "Guesses", "Five", "Six"])
q.act({"do": "score", "team": 1, "points": 3})
q.act({"do": "score", "team": 0, "points": 2})
check("scores: Quiz On leads", [t["name"] for _, t in q.standings()][:2] == ["Quiz On", "Brains"])
q.act({"do": "round", "step": 1})
q.act({"do": "name", "name": "Music"})
check("round 2, named", q.s["round"] == 2 and q.s["name"] == "Music")
img = quiz.draw(q, 128, 32, mono=time.monotonic() + 10)
check("the table: six teams in three rows, each with its colour", all(
    design.ident(quiz.COLOURS[i]) in pixels(img) for i in range(6)))
check("...the leader's score in gold", design.c("HONOUR") in pixels(img.crop((0, 7, 64, 14))))
q.act({"do": "timer", "seconds": 60})
t_img = quiz.draw(q, 128, 32)
check("the timer takes the panel: big digits and the Rail", design.c("INK") in pixels(t_img.crop((20, 8, 108, 30)))
      and q.state()["timer"] in (59, 60))
base = time.monotonic()                       # it flashes three times a second: one of these is lit
check("then TIME'S UP (in red, flashing)", any(design.c("AGAINST") in pixels(quiz.draw(q, 128, 32, mono=base + 61.0 + k))
                                              for k in (0.0, 0.15, 0.3, 0.45)))
after = quiz.draw(q, 128, 32, mono=time.monotonic() + 70)
check("...then back to the scores", design.ident(quiz.COLOURS[0]) in pixels(after))
q.act({"do": "winners"})
win = quiz.draw(q, 128, 32, mono=0.0)
check("the winners: QUIZ CHAMPIONS in gold", design.c("HONOUR") in pixels(win.crop((0, 12, 127, 28))))
q2 = quiz.Quiz(os.path.join(TMP, "quiz.json"))
check("the scores survive a restart", q2.on and q2.s["teams"][1]["score"] == 3)
q.act({"do": "end"})
check("end: the scene stops", not q.on and list(quiz.QuizScene(q).frames(128, 32)) == [])

print("ALL OK" if good else "SOME FAILED")
sys.exit(0 if good else 1)
