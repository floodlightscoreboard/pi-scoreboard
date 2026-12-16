#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The touchline boards (Dec 2026, W01/W02/W04): the substitution board, the added-time board and
the crowd and referee at half time, read from the match page the live card already fetches.

The match page's shape is ESPN's (checked 3 and 9 Dec 2026 on a real MLS match page): a player
taken off has subbedOut, subbedOutFor {jersey, athlete} and the substitution in plays[].clock;
the commentary says "Fourth official has announced 4 minutes of added time."; gameInfo has the
attendance and the officials, the referee's position named "Referee".

    python3 tests/touchline_test.py
"""
import copy
import os
import sys
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
import live_demo as ld  # noqa: E402
from scoreboard import design, espn, slim, touchline  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def player(no, name, starter=True, off_for=None, at=""):
    p = {"active": True, "starter": starter, "jersey": str(no), "athlete": {"displayName": name},
         "subbedIn": False, "subbedOut": bool(off_for), "formationPlace": "1", "stats": [{"x": 1}]}
    if off_for:
        p["subbedOutFor"] = {"jersey": str(off_for[0]), "athlete": {"id": "9", "displayName": off_for[1], "links": []}}
        p["plays"] = [{"clock": {"displayValue": "23'"}, "yellowCard": True},
                      {"clock": {"displayValue": at}, "substitution": True}]
    return p


def page(subs_utd=(), subs_atm=(), added=(), crowd=73814, ref="Anthony Taylor"):
    utd = [player(37, "Kobbie Mainoo", off_for=subs_utd[0]) if subs_utd else player(37, "Kobbie Mainoo"),
           player(8, "Bruno Fernandes")]
    if len(subs_utd) > 1:
        utd.append(player(11, "Joshua Zirkzee", off_for=subs_utd[1]))
    atm = [player(6, "Koke", off_for=subs_atm[0]) if subs_atm else player(6, "Koke")]
    com = [{"sequence": 1, "time": {"displayValue": "12'"}, "text": "Offside, Atletico Madrid."}]
    for mins, clock in added:
        com.append({"sequence": 2, "time": {"displayValue": clock},
                    "text": "Fourth official has announced %d minutes of added time." % mins})
    return {"header": {"competitions": [{}]},
            "keyEvents": [ld.key_event("Goal", "23'", "360", "Bruno Fernandes", scoringPlay=True)],
            "rosters": [{"team": {"id": "1068"}, "roster": atm}, {"team": {"id": "360"}, "roster": utd}],
            "commentary": com,
            "gameInfo": {"attendance": crowd, "officials": [
                {"fullName": "Stuart Burt", "displayName": "Stuart Burt", "position": {"name": "Assistant Referee"}},
                {"fullName": ref, "displayName": ref, "position": {"name": "Referee", "displayName": "Referee"}}]}}


# ---------------------------------------------------------------- reading the match page
p = page(subs_utd=[(7, "Mason Mount", ), (None, "Chido Obi")], added=[(4, "45'"), (6, "90'")])
p["rosters"][1]["roster"][0] = player(37, "Kobbie Mainoo", off_for=(7, "Mason Mount"), at="66'")
p["rosters"][1]["roster"][2] = player(11, "Joshua Zirkzee", off_for=("", "Chido Obi"), at="78'")
lg = espn.LEAGUES["ucl"]


class FakeHttp:
    def __init__(self, data):
        self.data = data

    def get_json(self, url, ttl=0, params=None, essential=False):
        return copy.deepcopy(self.data)


def summary_of(data, slimmed):
    d = copy.deepcopy(data)
    if slimmed:
        slim._summary(d)
    c = espn.ESPN.__new__(espn.ESPN)
    c.http, c.region, c.lang, c.results = FakeHttp(d), "", "", None
    c.q = lambda extra=None: dict(extra or {})
    c._ess = lambda lg, ttl: False
    return c.summary(lg, "777")


full, sl = summary_of(p, False), summary_of(p, True)
subs = full["subs"]
check("two United subs read, in match order: MAINOO off 37, MOUNT on 7 at 66'; ZIRKZEE off for OBI at 78'",
      [(s["off"], s["off_no"], s["on"], s["on_no"], s["clock"]) for s in subs]
      == [("Kobbie Mainoo", "37", "Mason Mount", "7", "66'"), ("Joshua Zirkzee", "11", "Chido Obi", "", "78'")])
check("the sub's time is from the substitution, not the yellow card before it", subs[0]["secs"] == 65 * 60 + 30)
check("each sub says its team", all(s["team"] == "360" for s in subs))
check("added time: +4 at 45' (first half), +6 at 90' (second)",
      [(a["minutes"], a["period"]) for a in full["added_time"]] == [(4, 1), (6, 2)])
check("the attendance and the referee (not an assistant)", full["attendance"] == 73814 and full["referee"] == "Anthony Taylor")
check("the slimmed page (commentary dropped as it arrives) reads the same",
      all(full[k] == sl[k] for k in ("subs", "added_time", "attendance", "referee")))
d = copy.deepcopy(p)
slim._summary(d)
check("...and the commentary itself is gone, but for the added-time lines", "commentary" not in d and len(d["_addedTime"]) == 2)
none = summary_of({"header": {"competitions": [{}]}, "gameInfo": {"attendance": 0}}, True)
check("no subs, no announcement, attendance 0: nothing", none["subs"] == [] and none["added_time"] == []
      and none["attendance"] is None and none["referee"] == "")

def pixels(im):
    """Every dot's colour (getdata is going from Pillow; the Pi's 8.1 has no replacement)."""
    px = im.load()
    return [px[x, y] for y in range(im.height) for x in range(im.width)]


# ---------------------------------------------------------------- the boards
fr = touchline.sub_frames(subs[0], "MUN")
held = max(fr, key=lambda f: f[1])
on = held[0]
red = [p for p in pixels(on) if p == design.ident("CARD_RED")]
green = [p for p in pixels(on) if p == design.c("LIVE")]
check("the sub board: 37 off in red, 7 on in green, held 4 s", len(red) > 30 and len(green) > 20 and held[1] == 4.0)
check("...it rises into view: the first frame is below the panel's top half",
      fr[0][0].getbbox() is None or fr[0][0].getbbox()[1] >= 16)
check("...the numbers roll up into place before it's held (no red in the first rolling frame's top rows)",
      not [p for p in pixels(fr[12][0].crop((0, 8, 64, 16))) if p == design.ident("CARD_RED")])
check("...and it's lowered away at the end", fr[-1][0].getbbox() is None or fr[-1][0].getbbox()[1] >= 20)
check("...all in about 6 seconds", 5.0 <= sum(d for _, d in fr) <= 7.0)
fr = touchline.added_frames(6)
held = max(fr, key=lambda f: f[1])
check("the added-time board: +6 in green, held 2.5 s", held[1] == 2.5 and
      sum(1 for p in pixels(held[0]) if p == design.c("LIVE")) > 20)
ys = [f[0].getbbox()[1] for f in fr[:12] if f[0].getbbox()]
check("...rising into view first (%s)" % ys[:4], ys and ys[0] > 10 and min(ys) <= 1)
check("...the digits roll from +0 up to +6, then it's lowered away", fr[-1][0].getbbox() is None
      or fr[-1][0].getbbox()[1] >= 20)
fr = touchline.crowd_frames(73814, "Anthony Taylor")
check("the crowd card, 6 s", len(fr) == 1 and fr[0][1] == 6.0 and fr[0][0].getbbox() is not None)
check("the referee as A. TAYLOR", touchline._ref("Anthony Taylor") == "A. TAYLOR")

# ---------------------------------------------------------------- in a live game, through the board
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write(ld.CONFIG % (os.path.join(tmp, "d"), "4s"))
app = App(cfg, preview=True)
SUMM = {"page": page()}


def override(key):
    if "summary" in key:
        return copy.deepcopy(SUMM["page"])
    return ld.override(key)


app.ctx.http.override = override
app.ctx.celebrations.enabled = False
app.ctx.clock.freeze(datetime(2026, 10, 24, 15, 40, tzinfo=ZoneInfo("Europe/London")))
ucl = app.boards[2]


def live(minute, detail=None):
    ev = demo.event("777", "2026-10-24T14:00Z", "1068", "360", "1", "2", "in", detail or minute, minute, sport="soccer")
    ld.LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": [ev]}
    ld.LIVE["epl"], ld.LIVE["prem"] = {"events": []}, {"events": []}
    app.ctx.http._cache.clear()
    return [s.why for s in ucl.sticky_scenes() if isinstance(s, touchline.Frames)]


check("United live, no subs yet: just the live card", live("60'") == [])
pg = page(subs_atm=[(14, "Pablo Barrios")])
pg["rosters"][1]["roster"][0] = player(37, "Kobbie Mainoo", off_for=(7, "Mason Mount"), at="66'")
pg["rosters"][0]["roster"][0] = player(6, "Koke", off_for=(14, "Pablo Barrios"), at="66'")
SUMM["page"] = pg
check("United's sub at 66': the sub board, once (Atletico's own sub isn't shown)", live("67'") == ["substitution"])
check("...not again next time round", live("68'") == [])
pg = copy.deepcopy(pg)
pg["commentary"].append({"time": {"displayValue": "90'"}, "text": "Fourth official has announced 5 minutes of added time."})
SUMM["page"] = pg
check("the fourth official's +5 at 90': the added-time board, once", live("90'") == ["added time"] and live("90'+1'") == [])

# TV Sync: the TV is behind, so the sub waits
app2 = App(cfg, preview=True)
app2.ctx.http.override = override
app2.ctx.celebrations.enabled = False
app2.ctx.clock.freeze(datetime(2026, 10, 24, 15, 40, tzinfo=ZoneInfo("Europe/London")))
ucl2 = app2.boards[2]


class TV:
    def filter_plays(self, g, plays):
        m = int((g.clock or "0").rstrip("'").split("'")[0] or 0)
        return [x for x in plays if int((x.get("clock") or "0").split("'")[0] or 0) <= m]


app2.ctx.tvsync = TV()
SUMM["page"] = page()
SUMM["page"]["rosters"][1]["roster"][0] = player(37, "Kobbie Mainoo", off_for=(7, "Mason Mount"), at="66'")


def live2(minute, detail=None):
    ev = demo.event("777", "2026-10-24T14:00Z", "1068", "360", "1", "2", "in", detail or minute, minute, sport="soccer")
    ld.LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": [ev]}
    app2.ctx.http._cache.clear()
    return [s.why for s in ucl2.sticky_scenes() if isinstance(s, touchline.Frames)]


check("TV Sync: the TV is at 64', ESPN already has the 66' sub: nothing yet", live2("64'") == [])
check("...the TV reaches 66': now the sub board", live2("66'") == ["substitution"])
check("half time: the crowd and the referee, once", live2("45'", "HT") == ["the crowd"] and live2("45'", "HT") == [])

# switched on mid-game: an old sub isn't replayed
app3 = App(cfg, preview=True)
app3.ctx.http.override = override
app3.ctx.clock.freeze(datetime(2026, 10, 24, 15, 40, tzinfo=ZoneInfo("Europe/London")))
ev = demo.event("777", "2026-10-24T14:00Z", "1068", "360", "1", "2", "in", "80'", "80'", sport="soccer")
ld.LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": [ev]}
app3.ctx.http._cache.clear()
check("the board first sees the game at 80': the 66' sub isn't replayed",
      [s for s in app3.boards[2].sticky_scenes() if isinstance(s, touchline.Frames)] == [])

# spoiler mode, switched off, rugby
tl = touchline.Touchline()
check("hidden (Spoiler or Recording mode): nothing", tl.scenes(object(), "soccer", {"subs": [1]}, [], hide=True) == [])
check("rugby: nothing (ESPN's rugby line-ups don't mark replacements this way)",
      tl.scenes(object(), "rugby", {"subs": [1]}, []) == [])
app.ctx.touchline.configure({"subsBoard": False, "addedTimeBoard": False, "crowdCard": False})
pg = page()
pg["rosters"][1]["roster"][1] = player(8, "Bruno Fernandes", off_for=(16, "Amad Diallo"), at="88'")
SUMM["page"] = pg
check("all three switched off in Settings: nothing", live("89'") == [] and live("45'", "HT") == [])

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
