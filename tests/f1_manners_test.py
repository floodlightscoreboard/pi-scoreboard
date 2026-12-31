#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""How the board treats Jolpica, the volunteers its F1 times and results come from (28 Dec 2026, from their terms), and
OpenF1, which has the tyres: it says which program and version it is, keeps what it's been told, and stops asking once a
result is final. It used to ask for the grid every ten minutes until the day after the race, and for everything again
each morning and after a restart.

A whole race weekend, turn by turn, through the board's real fetching code with made-up sites at the other end.

    python3 tests/f1_manners_test.py
"""
import collections
import json
import logging
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import requests  # noqa: E402
from scoreboard import f1story, f1weekend, guide, net  # noqa: E402

logging.disable(logging.CRITICAL)
good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


LON = ZoneInfo("Europe/London")
at = lambda *a: datetime(2027, 11, *a, tzinfo=LON)                    # noqa: E731
NOW = [at(3, 7, 0)]
wall = lambda: NOW[0].timestamp()                                    # noqa: E731
net.time = NS(time=wall, monotonic=lambda: wall() - 1.7e9, sleep=lambda s: None)
utime = os.utime
os.utime = lambda path, times=None, **k: utime(path, times or (wall(), wall()), **k)
into = os.replace


def _into(a, b, **k):                                                # (a file written now is dated now, by this test's clock)
    into(a, b, **k)
    utime(b, (wall(), wall()))


os.replace = _into

QUALI, RACE = at(6, 18, 0), at(7, 17, 0)
z = lambda t: {"date": t.astimezone(timezone.utc).strftime("%Y-%m-%d"), "time": t.astimezone(timezone.utc).strftime("%H:%M:%SZ")}      # noqa: E731
GP = dict(z(RACE), season="2027", round="19", raceName="Sao Paulo Grand Prix", FirstPractice=z(at(5, 14, 30)), Qualifying=z(QUALI))
IN = {"quali": QUALI + timedelta(minutes=95), "results": RACE + timedelta(hours=3), "tables": RACE + timedelta(hours=5)}
cars = [{"number": str(n), "position": str(n), "positionText": str(n), "grid": str(n), "points": "1", "laps": "71", "status": "Finished",
         "Driver": {"code": "D%02d" % n, "familyName": "Driver%d" % n, "driverId": "d%d" % n},
         "Constructor": {"name": "Ferrari"}, "Constructors": [{"name": "Ferrari"}]} for n in range(1, 23)]
ASKED, OPEN, DOWN, PAGES = [], [], [False], []
STINTS_IN = RACE + timedelta(hours=3, minutes=20)
earlier = {"session_key": 11300, "date_start": at(7, 17, 0).astimezone(timezone.utc).replace(month=10).isoformat()}
this_one = {"session_key": 11400, "date_start": RACE.astimezone(timezone.utc).isoformat()}


TIMES = [(lap, n) for lap in range(1, 72) for n in range(1, 23)]                  # everybody's place on every lap: 1,562 rows
PART = [None]                                                         # how many of them are in yet, when it's only some


def lap_page(params):
    """A page of the laps, the way Jolpica cuts them: by the row, so a lap can be split between two."""
    off, size = int((params or {}).get("offset", 0)), min(100, int((params or {}).get("limit", 30)))
    rows = TIMES[:PART[0]] if NOW[0] >= IN["results"] else []
    out = {}
    for lap, n in rows[off:off + size]:
        out.setdefault(lap, []).append({"driverId": "d%d" % n, "position": str(n), "time": "1:12.000"})
    return {"total": str(len(rows)), "RaceTable": {"Races": [dict(GP, Laps=[{"number": str(k), "Timings": v} for k, v in out.items()])] if out else []}}


def answer(url, params=None, headers=None, timeout=None, **k):
    r = requests.Response()
    r.url, r.status_code = url, 200
    if "openf1" in url:
        OPEN.append((NOW[0], url.rsplit("/", 1)[-1], dict(params or {}), (headers or {}).get("User-Agent")))
        if DOWN[0]:
            raise requests.ConnectionError("OpenF1's down")
        if url.endswith("sessions"):
            d = [earlier] + ([this_one] if NOW[0] >= RACE + timedelta(hours=3) else [])
        else:
            d = [{"driver_number": n, "stint_number": 1, "lap_start": 1, "lap_end": 71, "compound": "HARD"} for n in range(1, 23)
                 ] if NOW[0] >= STINTS_IN else []
        r._content = json.dumps(d).encode()
        return r
    ASKED.append((NOW[0], url.rsplit("/ergast/f1", 1)[1], (headers or {}).get("User-Agent")))
    if DOWN[0]:
        raise requests.ConnectionError("Jolpica's down")
    t, round_ = NOW[0], "19" if NOW[0] >= IN["tables"] else "18"
    if url.endswith("races.json"):
        d = {"RaceTable": {"Races": [GP]}}
    elif url.endswith("qualifying.json"):
        d = {"RaceTable": {"Races": [dict(GP, QualifyingResults=cars)] if t >= IN["quali"] else []}}
    elif url.endswith("results.json"):
        d = {"RaceTable": {"Races": [dict(GP, Results=cars)] if t >= IN["results"] else []}}
    elif url.endswith("laps.json"):
        PAGES.append((t, int((params or {}).get("offset", 0))))
        d = lap_page(params)
    elif url.endswith("pitstops.json"):
        d = {"RaceTable": {"Races": [dict(GP, PitStops=[{"driverId": "d3", "lap": "20", "stop": "1"}])] if t >= IN["results"] else []}}
    else:
        what = "DriverStandings" if "driver" in url else "ConstructorStandings"
        d = {"StandingsTable": {"StandingsLists": [{"round": round_, what: cars if "driver" in url else [{"points": "1", "Constructor": {"name": "Ferrari"}}] * 5}]}}
    r._content = json.dumps({"MRData": d}).encode()
    return r


def board(folder):
    """The board starting: nothing in memory, whatever is on the card."""
    http = net.Http()
    http.set_disk(folder)
    http.session = NS(get=answer, headers={})
    return f1weekend.F1Weekend(NS(clock=NS(now=lambda: NOW[0], local=lambda d: d.astimezone(LON)), http=http))


folder = tempfile.mkdtemp()
wk = board(folder)
shown = {}
while NOW[0] < at(10, 0, 0):
    if 7 <= NOW[0].hour < 23:                                        # on from 7 until 11, the F1 board round every five minutes
        wk.scenes()
        race = wk.weekend()
        if race:
            for what, got in (("grid", len(wk.grid(race))), ("results", len(wk.results(race))), ("standings", len(wk.standings(race)[0])),
                              ("tyres", len(wk.stints(race))), ("story", wk.memo.get("story") is not None)):
                if got and what not in shown:
                    shown[what] = NOW[0]
    if NOW[0] == at(7, 12, 0):
        wk = board(folder)                                          # restarted at Sunday lunchtime
    NOW[0] += timedelta(minutes=5)

by = collections.Counter(p for _, p, _ in ASKED)
last = {p: max(t for t, q, _ in ASKED if q == p) for p in by}
q, res, drv = "/current/19/qualifying.json", "/current/19/results.json", "/current/driverStandings.json"
print("     asked %d times: %s" % (len(ASKED), dict(by)))
laps, pits = "/current/19/laps.json", "/current/19/pitstops.json"
check("a race weekend, a week of turns every five minutes: %d requests, and the laps" % (len(ASKED) - by[laps]), len(ASKED) - by[laps] <= 42)
check("...every lap of the race: %d pages, each asked for once" % by[laps], sorted(off for _, off in PAGES) == list(range(0, 1562, 100)))
burst = max(collections.Counter(t for t, _ in PAGES).values())
check("...three at a time at most (%d)" % burst, burst <= 3)
check("...so how it was won is on the board half an hour after the results are", shown["results"] <= shown["story"] <= shown["results"] + timedelta(minutes=35))
check("the calendar twice a day at most (%d in 7 days)" % by["/current/races.json"], by["/current/races.json"] <= 14)
check("the grid is on the board within ten minutes of being out", IN["quali"] <= shown["grid"] <= IN["quali"] + timedelta(minutes=15))
check("the results within the hour", IN["results"] <= shown["results"] <= IN["results"] + timedelta(minutes=65))
after = [t for t, p, _ in ASKED if p == q and t > shown["grid"]]
check("once it's in: the grid is asked for once more, the next morning, and never again", len(after) == 1 and after[0] >= QUALI + timedelta(hours=12))
for p in (res, drv, "/current/constructorStandings.json"):
    late = [t for t, x, _ in ASKED if x == p and t > RACE + timedelta(hours=24)]
    check("%s: one last look a day after the race" % p.rsplit("/", 1)[-1], len(late) == 1)
check("a restart on Sunday asks for nothing it already had", not [1 for t, p, _ in ASKED if at(7, 12, 0) <= t < at(7, 13, 0)])

check("every request says who's asking, and the version: %s" % ASKED[0][2],
      {u for _, _, u in ASKED} == {"FloodlightScoreboard/" + open(os.path.join(ROOT, "VERSION")).read().strip()})

# ------------------------------------------------------------------ OpenF1, the same way
lists, stints = [t for t, p, _, _ in OPEN if p == "sessions"], [t for t, p, _, _ in OPEN if p == "stints"]
print("     OpenF1 asked %d times: %d for the list of races, %d for the tyres" % (len(OPEN), len(lists), len(stints)))
check("OpenF1: %d requests a race" % len(OPEN), len(OPEN) <= 6)
check("...its list of races until this one's on it, and never again", len(lists) <= 2 and lists[-1] <= shown["tyres"])
check("...the tyres on the board within the hour", STINTS_IN <= shown["tyres"] <= STINTS_IN + timedelta(minutes=65))
check("...and one last look a day after the race", len([t for t in stints if t > shown["tyres"] + timedelta(minutes=5) and t > RACE + timedelta(hours=24)]) == 1)
check("...for this race, not the last one", {p.get("session_key") for _, x, p, _ in OPEN if x == "stints"} == {11400})
check("...saying who's asking", {u for _, _, _, u in OPEN} == {ASKED[0][2]})

# ------------------------------------------------------------------ when it can't answer
NOW[0], DOWN[0] = at(8, 9, 0), True                                    # the morning after, a board that was off all weekend
wk = board(folder)
race = wk.weekend()
check("both down: what's on the card is still shown", race is not None and len(wk.grid(race)) == 10 and len(wk.stints(race)) == 22)
NOW[0] = QUALI + timedelta(hours=2)
wk = board(tempfile.mkdtemp())
check("...and with nothing kept, no card and no fuss", wk.scenes() == [])
DOWN[0] = False

# ------------------------------------------------------------------ a race that's only part way in
PART[0], NOW[0] = 700, RACE + timedelta(hours=4)
wk = board(tempfile.mkdtemp())
for _ in range(12):
    wk.scenes()
check("half the laps in: no story yet, and nothing made of half a race", wk.story(wk.weekend()) is None)
PART[0] = None
for _ in range(50):
    NOW[0] += timedelta(minutes=5)
    wk.scenes()
got = wk.story(wk.weekend())
check("...and once the rest is, the whole of it", got is not None and got.laps == 71 and got.winner.code == "D01")

# ------------------------------------------------------------------ the credit
CREDIT = "Data provided by jolpica-f1 API"
read = lambda p: " ".join(open(os.path.join(ROOT, p), encoding="utf-8").read().replace("[", "").split())       # noqa: E731
card = next(ln for ln in open(os.path.join(ROOT, "scoreboard", "settings.py"), encoding="utf-8").read().split('("weekendCard"')[1:])
check("credited in their words on the F1 board's settings", CREDIT in card[:300])
check("...and in the README, the notices and the guide", all(CREDIT in read(p) for p in ("README.md", "THIRD_PARTY_NOTICES.md"))
      and CREDIT in guide.BOARD_HELP["leaderboard:weekendCard"])
check("OpenF1 too, in all four", "yre data from OpenF1" in guide.BOARD_HELP["leaderboard:tyreStints"]
      and all("yre data from OpenF1" in read(p) for p in ("README.md", "THIRD_PARTY_NOTICES.md", "scoreboard/settings.py")))

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
