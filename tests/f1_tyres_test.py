#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""F1 tyres after the race (W32) on the weekend card.

OpenF1's answers are shaped as checked on 9 Dec 2026: /v1/sessions gives session_key and date_start
for each race (Abu Dhabi 2025: 9839, 2025-12-07T13:00:00+00:00); /v1/stints gives driver_number,
stint_number, lap_start, lap_end and compound (SOFT/MEDIUM/HARD/INTERMEDIATE/WET). Jolpica's
results give each car's number, code, team and laps. The data here is made up for the São Paulo
race in tests/data/jolpica/races.json.

    python3 tests/f1_tyres_test.py
"""
import json
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import design, f1weekend  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


class Http:
    def __init__(self, missing=()):
        self.calls, self.missing = [], set(missing)

    def get_json(self, url, ttl=60.0, params=None, **k):
        self.calls.append((url, ttl, params))
        name = url.rsplit("/", 1)[-1]
        if name in self.missing:
            return None
        folder = "openf1" if "openf1" in url else "jolpica"
        name = name if name.endswith(".json") else name + ".json"
        with open(os.path.join(HERE, "data", folder, name), encoding="utf-8") as f:
            return json.load(f)


class Clock:
    t = datetime(2026, 11, 8, 18, 0, tzinfo=LON)

    def now(self):
        return self.t

    def local(self, d):
        return d.astimezone(LON)


class Ctx:
    pass


ctx = Ctx()
ctx.clock, ctx.http = Clock(), Http()
wk = f1weekend.F1Weekend(ctx)
race = wk.weekend()
check("the São Paulo weekend", race is not None and race["round"] == "19")

Clock.t = datetime(2026, 11, 8, 18, 30, tzinfo=LON)            # an hour and a half into the race
check("during the race: no tyres yet", wk.stints(race) == {} and wk.results(race) == [])
check("...and OpenF1 not asked", not any("openf1" in u for u, _, _ in ctx.http.calls))

Clock.t = datetime(2026, 11, 8, 20, 0, tzinfo=LON)             # three hours after the start
st = wk.stints(race)
check("the race's session found by its start time (11400, not Mexico)",
      any(p == {"session_key": 11400} for u, _, p in ctx.http.calls if u.endswith("/stints")))
check("stints per car, in order: NOR medium 1-24 then hard 25-71",
      st[4] == [("MEDIUM", 1, 24), ("HARD", 25, 71)])
check("a retirement's last stint has no end", st[27][-1] == ("MEDIUM", 9, None))
res = wk.results(race)
cars, laps = wk._cars(res, st)
check("71 laps", laps == 71)
check("finishing order kept: %s" % [c[1] for c in cars], [c[1] for c in cars] ==
      ["NOR", "VER", "LEC", "PIA", "RUS", "HAM", "HUL"])
check("the retirement shown as R, its strip ending on lap 40", cars[-1][0] == "R" and cars[-1][3][-1] == ("MEDIUM", 9, 40))

frames = wk.tyre_frames(race, res, st)
check("the winner's page, then 3 pages of strips = %d" % len(frames), len(frames) == 4)
img = frames[1]
soft, med, hard = (design.ident(k) for k in ("TYRE_SOFT", "TYRE_MEDIUM", "TYRE_HARD"))
row = lambda im, y: [im.getpixel((x, y)) for x in range(34, 126)]   # noqa: E731
r1 = row(img, design.row(0))
check("NOR: yellow then white", r1[0] == med and r1[-1] == hard)
gap = next(i for i in range(1, len(r1)) if r1[i] == (0, 0, 0) and r1[i - 1] == med)
check("a dark gap at the stop, about a third of the way (lap 24 of 71 at dot %d)" % gap, 28 <= gap <= 34)
r3 = row(img, 24)
check("LEC: red, white, yellow", r3[0] == soft and hard in r3 and r3[-1] == med)
check("the compound's letter inside a stint", (0, 0, 0) in [img.getpixel((x, 10)) for x in range(35, 40)])
last = frames[3]
hul = row(last, design.row(0))
check("HUL's intermediates green, the strip stopping short", hul[0] == design.ident("TYRE_INTER") and hul[-1] == (0, 0, 0))
win = frames[0]
check("the winner's page: one big strip", win.getpixel((20, 12)) == med and win.getpixel((120, 12)) == hard)

sc = wk.scenes()
check("on the weekend card after the race: sessions, standings and tyres (%d frames)" % len(sc), len(sc) >= 4)
reqs = [u for u, _, _ in ctx.http.calls if "openf1" in u or "results" in u]
check("asked at most hourly (OpenF1's race list twice a day)",
      all(t >= 3600 for u, t, _ in ctx.http.calls if "openf1" in u or "results" in u))

ctx.http = Http(missing={"stints"})
wk2 = f1weekend.F1Weekend(ctx)
check("OpenF1 not answering: no tyre pages, the rest of the card as before",
      wk2.tyre_frames(race, wk2.results(race), wk2.stints(race)) == [] and len(wk2.scenes()) >= 1)
ctx.http = Http()
off = f1weekend.F1Weekend(ctx, tyres=False)
check("tyreStints off: OpenF1 never asked", len(off.scenes()) == len(sc) - 4 and
      not any("openf1" in u for u, _, _ in ctx.http.calls))
Clock.t = datetime(2026, 11, 10, 9, 0, tzinfo=LON)
check("Tuesday: the card and the tyres gone", wk.scenes() == [])

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
