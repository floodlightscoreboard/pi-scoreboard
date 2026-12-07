#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Banners for other games in the US leagues (27 Nov): an NFL touchdown says TD with the quarter's
clock, not GOAL; an extra point is quiet; an NBA basket puts up no banner; the NHL says GOAL with the
period; MLB says RUN. Football and rugby are unchanged."""
import os
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scoreboard import alerts  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


def banners(league, delta, last_play=None, detail="6:11 - 3rd", clock="6:11", period=3):
    a = alerts.Alerts(NS())
    a.configure({"leagues": [league]}, [], [])
    h = Team(id="1", abbr="HOM", name="Home", score="7")
    w = Team(id="2", abbr="AWY", name="Away", score="0")
    g = Game(id="x", start=None, state="in", detail=detail, clock=clock, period=period, home=h, away=w,
             situation={"lastPlay": last_play} if last_play else {})
    a.on_event(NS(kind="score", game=g, lg=LEAGUES[league], key=league, side="home", delta=delta))
    return [(x.kind, x.minute) for x in a.queue]


check("NFL touchdown: TD with the quarter's clock", banners("nfl", 6) == [("TD", "Q3 6:11")])
check("NFL field goal: FG", banners("nfl", 3) == [("FG", "Q3 6:11")])
check("NFL safety from the last play", banners("nfl", 2, {"type": "Safety", "team": "1"}) == [("SAFETY", "Q3 6:11")])
check("NFL two-point try from the last play",
      banners("nfl", 2, {"type": "Two-Point Conversion", "team": "1"}) == [("2-PT", "Q3 6:11")])
check("NFL extra point: no banner", banners("nfl", 1) == [])
check("NBA basket: no banner", all(banners("nba", d) == [] for d in (1, 2, 3)))
check("NHL goal: GOAL with the period", banners("nhl", 1) == [("GOAL", "P3 6:11")])
check("MLB: RUN, 2 RUNS", banners("mlb", 1, detail="Top 7th") == [("RUN", "TOP 7TH")]
      and banners("mlb", 2, detail="Top 7th") == [("2 RUNS", "TOP 7TH")])
check("football unchanged: GOAL", banners("epl", 1, detail="52'", clock="52'")[0][0] == "GOAL")
check("rugby unchanged: TRY", banners("prem", 5, detail="52'", clock="52'")[0][0] == "TRY")

print("\n" + ("All good" if not bad else "%d FAILED" % len(bad)))
sys.exit(1 if bad else 0)
