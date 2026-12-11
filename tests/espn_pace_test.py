#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""How often the board asks ESPN (the request count, 11 Dec 2026).

- Your game's pace (every 10 s, 5 s with TV Sync's delay) is for the competition your game is in;
  every other competition's list for today keeps its own pace.
- Today's list for a competition with nothing on is read every 15 minutes, back to every 2 from 45
  minutes before the next kick-off, and while anything is live or just over.
- Health counts the requests each site gets in an hour.

    python3 tests/espn_pace_test.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

import demo  # noqa: E402
from scoreboard.config import Clock  # noqa: E402
from scoreboard.espn import ESPN  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard.net import Http  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


LON = ZoneInfo("Europe/London")
clock = Clock("Europe/London")
clock.freeze(datetime(2026, 10, 24, 11, 0, tzinfo=LON))
http = Http()
asked = []
DATA = {}


def override(key):
    asked.append(key)
    for k, v in DATA.items():
        if k in key:
            return v
    return {"events": []}


http.override = override
espn = ESPN(http, clock)


class TV:
    watching = staticmethod(lambda g: g.involves(["Manchester United"]))

    def fast(self):
        return True

    def pace(self):
        return 10.0

    def apply(self, games, lg=None):
        return games

    def delay_for(self, *a, **k):
        return 0.0


espn.tvsync = TV()
EPL, LIGA = LEAGUES["epl"], LEAGUES["laliga"]
demo.TEAMS.setdefault("360", ("MUN", "Manchester United", "da291c"))
DATA["eng.1/scoreboard"] = {"leagues": [{"name": "EPL"}], "events": [
    demo.event("701", "2026-10-24T09:30Z", "360", "359", "1", "0", "in", "40'", "40'", sport="soccer")]}
clock.freeze(datetime(2026, 10, 24, 11, 10, tzinfo=LON))


def ttl_of(fn):
    seen = {}
    real = http.get_json

    def spy(url, ttl=60.0, params=None, headers=None, essential=None):
        seen.setdefault("ttl", ttl)
        return real(url, ttl=ttl, params=params, headers=headers, essential=essential)
    http.get_json = spy
    try:
        fn()
    finally:
        http.get_json = real
    return seen.get("ttl")


espn.scoreboard(EPL)                         # United live: the EPL becomes "yours"
check("your game's competition at your game's pace", ttl_of(lambda: espn.scoreboard(EPL)) == 10.0)
today = clock.now().date()
check("...a day of it too", ttl_of(lambda: espn.day(EPL, today, 600.0)) == 10.0)
check("another competition's today keeps its own pace while your game is on",
      ttl_of(lambda: espn.day(LIGA, today, 600.0)) == 600.0)

# a quiet day: La Liga's games are tonight
DATA["esp.1/scoreboard"] = {"leagues": [{"name": "LaLiga"}], "events": [
    demo.event("801", "2026-10-24T19:00Z", "359", "382", "", "", "pre", "20:00", "", sport="soccer")]}
http._cache.clear()
espn.scoreboard(LIGA)
key = [k for k in espn._quiet if "esp.1" in k][0]
check("nothing on until tonight: every 15 minutes", espn._quiet_ttl(key, 120.0) == 900.0)
clock.freeze(datetime(2026, 10, 24, 19, 30, tzinfo=LON))
check("from 45 minutes before kick-off: the usual 2 minutes", espn._quiet_ttl(key, 120.0) == 120.0)
clock.freeze(datetime(2026, 10, 24, 19, 5, tzinfo=LON))
check("...and closing in before that", 120.0 < espn._quiet_ttl(key, 120.0) < 900.0)
DATA["esp.1/scoreboard"] = {"events": []}
http._cache.clear()
espn.scoreboard(LIGA)
check("nothing at all today: every 15 minutes", espn._quiet_ttl(key, 120.0) == 900.0)
DATA["esp.1/scoreboard"] = {"leagues": [{"name": "LaLiga"}], "events": [
    demo.event("802", "2026-10-24T16:00Z", "359", "382", "2", "1", "post", "FT", "FT", sport="soccer")]}
http._cache.clear()
espn.scoreboard(LIGA)
check("a game just finished: the usual pace", espn._quiet_ttl(key, 120.0) == 120.0)
DATA["esp.1/scoreboard"] = {"leagues": [{"name": "LaLiga"}], "events": [
    demo.event("803", "2026-10-24T17:30Z", "359", "382", "0", "0", "in", "30'", "30'", sport="soccer")]}
http._cache.clear()
espn.scoreboard(LIGA)
check("a game on: the usual pace", espn._quiet_ttl(key, 120.0) == 120.0)

# Health: requests an hour
h = Http()
h.sent("https://site.api.espn.com/a")
h.sent("https://site.api.espn.com/b")
h.sent("https://api.met.no/x")
check("requests counted per site", h.per_hour() == {"site.api.espn.com": 2, "api.met.no": 1})
h._sent["site.api.espn.com"][0] = time.monotonic() - 3700
check("...over the last hour", h.per_hour()["site.api.espn.com"] == 1)

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
