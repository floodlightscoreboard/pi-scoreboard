#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline check of the golf extras: a major with your players picked out, and
the Ryder Cup match-play board.

    python3 tests/golf_demo.py out_dir
"""
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
import matchday_demo as md  # noqa: E402
from redesign_demo import FakeTime  # noqa: E402
from scoreboard.app import App  # noqa: E402

CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
golfPlayers: [Rory McIlroy, Tommy Fleetwood, Justin Rose]
# the demos show every board every time round (the calmer rotation is measured by rotation_time.py)
rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, fplWeekends: false, stocksMarketHours: false, reportTimes: 0, fplLeaguesTakeTurns: false}
boards:
  - {type: leaderboard, league: pga, layout: table}
"""

FIELD = [("1", "Scottie Scheffler", "-12", "F", 0), ("2", "Tommy Fleetwood", "-11", "16", 3),
         ("T3", "Xander Schauffele", "-9", "F", -1), ("T3", "Rory McIlroy", "-9", "14", 5),
         ("5", "Ludvig Aberg", "-8", "F", 0), ("T6", "Jon Rahm", "-7", "F", -2), ("T6", "Shane Lowry", "-7", "15", 1),
         ("8", "Viktor Hovland", "-6", "F", 0), ("9", "Collin Morikawa", "-5", "", 0),
         ("10", "Tyrrell Hatton", "-4", "F", -3), ("CUT", "Justin Rose", "+3", "", 0)]


def open_champ():
    comps = []
    for i, (pos, name, score, thru, move) in enumerate(FIELD):
        first, last = name.split(" ", 1)
        st = {"position": {"displayName": pos}, "thru": thru}
        if not thru and pos != "CUT":
            st["teeTime"] = "2026-07-18T13:45Z"
        comps.append({"order": i + 1, "score": score, "movement": move, "status": st,
                      "athlete": {"displayName": name, "shortName": "%s. %s" % (first[0], last)}})
    return {"events": [{"name": "The 155th Open Championship", "shortName": "The Open", "competitions": [{
        "date": "2026-07-16T06:30Z", "venue": {"fullName": "Royal Birkdale"},
        "status": {"type": {"state": "in", "shortDetail": "Round 3"}}, "competitors": comps}]}]}


def team(abbr, tid):
    return {"id": tid, "abbreviation": abbr, "displayName": abbr}


def holes(won):
    return [{"value": float(sum(won)), "linescores": [{"value": float(v)} for v in won]}]


def match(cid, kind, home, away, hs="", as_="", hw=(), aw=(), state="post"):
    def comp(side, who, score, won, tid, abbr):
        c = {"homeAway": side, "type": "athlete" if kind == "3" else "pair", "team": team(abbr, tid),
             "score": score, "linescores": holes(won)}
        if kind == "3":
            first, last = who.split(" ", 1)
            c["athlete"] = {"displayName": who, "shortName": "%s. %s" % (first[0], last)}
        return c
    return {"id": cid, "type": {"id": kind}, "status": {"type": {"state": state}},
            "competitors": [comp("home", home, hs, hw, "1", "USA"), comp("away", away, as_, aw, "2", "EUR")]}


def ryder():
    total = {"id": "0", "type": {"id": "1"}, "status": {"type": {"state": "in", "shortDetail": "Day 3"}},
             "competitors": [{"homeAway": "home", "type": "team", "team": team("USA", "1"), "score": "9.5"},
                             {"homeAway": "away", "type": "team", "team": team("EUR", "2"), "score": "10.5"}]}
    ms = [match("1", "5", "", "", "", "4 & 3"), match("2", "4", "", "", "2 Up", ""),
          match("3", "4", "", "", "Halved", "Halved"),
          match("4", "3", "Scottie Scheffler", "Rory McIlroy", hw=[1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0],
                aw=[0, 1, 1, 0, 1, 0, 1, 0, 1, 0, 0, 0], state="in"),
          match("5", "3", "Xander Schauffele", "Tommy Fleetwood", hw=[0, 1, 0, 0, 1, 0, 1, 0, 0],
                aw=[0, 0, 0, 1, 0, 0, 0, 0, 0], state="in"),
          match("6", "3", "Bryson DeChambeau", "Jon Rahm", hw=[0] * 7, aw=[0] * 7, state="in")]
    return {"events": [{"name": "Ryder Cup", "competitions": [total] + ms}]}


STATE = {"pga": None}


def override(key):
    if "golf/pga/scoreboard" in key:
        return STATE["pga"]
    return demo.override(key)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_golf")
    os.makedirs(out, exist_ok=True)
    cfg = os.path.join(out, "_cfg.yaml")
    with open(cfg, "w") as f:
        f.write(CONFIG % os.path.join(out, "_data"))
    import scoreboard.scenes as scn
    scn.time = FakeTime
    app = App(cfg, preview=True)
    app.ctx.http.override = override
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(datetime(2026, 7, 18, 12, 0, tzinfo=ZoneInfo("Europe/London")))
    W, H = app.display.width, app.display.height
    b = app.boards[0]
    for tag, data in (("1_major", open_champ()), ("2_ryder", ryder())):
        STATE["pga"] = data
        app.ctx.http._cache.clear()
        frames, firsts = md.play(b.safe_scenes(), W, H)
        md.save(frames, out, tag, md.keys(firsts, len(frames), 1))


if __name__ == "__main__":
    main()
