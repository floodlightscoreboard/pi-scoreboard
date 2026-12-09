#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Top scorers (W24) on football league boards.

ESPN's leaders are shaped as checked on 9 Dec 2026 (Premier League, season 2026): categories
named "goalsLeaders", "assistsLeaders", "goals", ...; each leader has value/displayValue and
$ref links (http://) to the athlete (displayName, shortName "E. Haaland", lastName) and the team.

    python3 tests/scorers_test.py
"""
import os
import sys
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import design, scorers as sc  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


CORE = "http://sports.core.api.espn.com/v2/sports/soccer/leagues/eng.1/seasons/2026/"
PEOPLE = {"253989": ("Erling Haaland", "E. Haaland", "Haaland", "382"),
          "1": ("Bryan Mbeumo", "B. Mbeumo", "Mbeumo", "360"),
          "2": ("Antoine Semenyo", "A. Semenyo", "Semenyo", "349"),
          "3": ("Ollie Watkins", "O. Watkins", "Watkins", "362"),
          "4": ("Jean-Philippe Mateta", "J. Mateta", "Mateta", "384"),
          "5": ("Igor Thiago", "I. Thiago", "Thiago", "337"),
          "6": ("Viktor Gyökeres", "V. Gyökeres", "Gyökeres", "359")}
TEAMS = {"382": ("Manchester City", "MCI", "6cabdd"), "360": ("Manchester United", "MAN", "da291c"),
         "349": ("AFC Bournemouth", "BOU", "d71920"), "362": ("Aston Villa", "AVL", "670e36"),
         "384": ("Crystal Palace", "CRY", "1b458f"), "337": ("Brentford", "BRE", "e30613"),
         "359": ("Arsenal", "ARS", "ef0107")}
GOALS = [("253989", 14), ("1", 10), ("2", 9), ("3", 9), ("4", 8), ("5", 7), ("6", 7)]


def leaders(goals):
    return {"categories": [
        {"name": "goalsLeaders", "leaders": []},
        {"name": "assists", "leaders": [{"value": 5.0, "athlete": {"$ref": CORE + "athletes/1?lang=en"}}]},
        {"name": "goals", "displayName": "Goals", "leaders": [
            {"displayValue": str(g), "value": float(g), "rel": ["athlete"],
             "athlete": {"$ref": CORE + "athletes/%s?lang=en&region=us" % a},
             "team": {"$ref": CORE + "teams/%s?lang=en&region=us" % PEOPLE[a][3]}} for a, g in goals]}]}


class Http:
    def __init__(self, goals=GOALS):
        self.calls, self.goals, self.down = [], goals, set()

    def get_json(self, url, ttl=60.0, **k):
        self.calls.append((url, ttl))
        assert url.startswith("https://"), url
        if any(d in url for d in self.down):
            return None
        if url.endswith("/leaders"):
            return leaders(self.goals)
        if "/athletes/" in url:
            a = url.split("/athletes/")[1].split("?")[0]
            d, s, last, t = PEOPLE[a]
            return {"id": a, "displayName": d, "shortName": s, "lastName": last}
        if "/teams/" in url:
            t = url.split("/teams/")[1].split("?")[0]
            n, ab, col = TEAMS[t]
            return {"id": t, "displayName": n, "abbreviation": ab, "color": col}
        return None


class Espn:
    year = 2026

    def season_info(self, lg, ttl=0):
        return {"year": self.year}


class Ctx:
    pass


ctx = Ctx()
ctx.http, ctx.espn = Http(), Espn()
s = sc.Scorers(ctx)
epl = LEAGUES["epl"]
check("nothing before the background fetch (the display thread never fetches)", s.top(epl) == [] and not ctx.http.calls)
rows = s.refresh(epl)
check("the top six: %s" % [(r.pos, r.name, r.goals) for r in rows], [(r.pos, r.name, r.goals) for r in rows] ==
      [("1", "HAALAND", 14), ("2", "MBEUMO", 10), ("3", "SEMENYO", 9), ("=", "WATKINS", 9), ("5", "MATETA", 8),
       ("6", "THIAGO", 7)])
check("the 'goals' category, not assists", rows[1].name == "MBEUMO" and rows[1].goals == 10)
check("each with their club", rows[0].team.name == "Manchester City" and rows[1].team.abbr == "MAN")
check("the list every six hours, players and clubs once a week",
      all(t == sc.LIST_TTL for u, t in ctx.http.calls if u.endswith("/leaders")) and
      all(t == sc.REF_TTL for u, t in ctx.http.calls if "/athletes/" in u or "/teams/" in u))
check("ESPN's http links asked over https", all(u.startswith("https://") for u, _ in ctx.http.calls))

frames = s.frames(epl, ["Manchester United"])
check("the Golden Boot card and two pages of three = %d" % len(frames), len(frames) == 3)
gb = frames[0]
check("the leader's goals in gold", any(gb.getpixel((x, y)) == design.c("HONOUR") for x in range(100, 127)
                                        for y in range(9, 23)))
check("your player on the Golden Boot card in yellow (MBEUMO 10, 2ND)",
      any(gb.getpixel((x, y)) == design.c("YOU") for x in range(1, 120) for y in range(25, 31)))
p1 = frames[1]
check("your team's player in yellow on the list", any(p1.getpixel((x, y)) == design.c("YOU")
                                                      for x in range(13, 60) for y in range(16, 23)))
check("...and the others in white", any(p1.getpixel((x, y)) == design.c("INK") for x in range(13, 60)
                                        for y in range(8, 15)))
check("no favourites: no yellow anywhere", not any(f.getpixel((x, y)) == design.c("YOU") for f in s.frames(epl, [])
                                                   for x in range(128) for y in range(32)))
check("one 64x32 panel: none", s.frames(epl, [], 64, 32) == [])

ctx.http = Http(goals=[("253989", 12), ("1", 12), ("2", 9)])
s2 = sc.Scorers(ctx)
s2.refresh(epl)
check("level at the top: '=' and LEVEL WITH", [r.pos for r in s2.top(epl)] == ["1", "=", "3"])
ctx.http = Http()
ctx.http.down = {"/athletes/1?"}
s3 = sc.Scorers(ctx)
check("a player ESPN won't give is left out, the rest kept", [r.name for r in s3.refresh(epl)][:2] == ["HAALAND", "SEMENYO"])
ctx.http = Http()
ctx.http.down = {"/leaders"}
s4 = sc.Scorers(ctx)
check("no leaders from ESPN: nothing", s4.refresh(epl) == [] and s4.frames(epl, []) == [])
ctx.espn.year = None
check("no season year: nothing asked", sc.Scorers(ctx).refresh(epl) == [])
ctx.espn.year = 2026

# ---------------------------------------------------------------- on a real league board
import live_demo as ld  # noqa: E402
from scoreboard.app import App  # noqa: E402

LEAD = leaders(GOALS)


def override(key):
    if key.endswith("/leaders") or "/leaders?" in key:
        return LEAD
    if "/athletes/" in key or "/teams/" in key:
        return Http().get_json(key.split("?")[0].replace("http://", "https://") +
                               ("?lang=en" if "?" in key else ""))
    return ld.override(key)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write(ld.CONFIG % (os.path.join(tmp, "d"), "4s"))
app = App(cfg, preview=True)
app.ctx.http.override = override
app.ctx.clock.freeze(datetime(2026, 12, 9, 11, 0, tzinfo=LON))
ld.LIVE["epl"] = {"leagues": [{"name": "Premier League", "season": {"year": 2026}}], "events": []}
sc._one = None
epl_b = next(b for b in app.boards if getattr(b, "key", "") == "epl")
prem_b = next(b for b in app.boards if getattr(b, "key", "") == "prem")
check("football board: top scorers on", epl_b.top_scorers)
check("rugby board: no top scorers", not prem_b.top_scorers)
epl_b.prefetch()
got = epl_b._scorer_scenes()
check("after the background fetch the board has the three frames (%d)" % len(got), len(got) == 3)
epl_b.cfg_off = True
epl_b.top_scorers = False
check("topScorers off: none", epl_b._scorer_scenes() == [])

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
