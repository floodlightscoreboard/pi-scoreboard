#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""US sports for an owner: an NFL or NBA team can be picked in Setup, every US celebration can be
tested from the Colours and tests page (and draws), and the half-time / full-time stats card has
the US rows (us-sports-design.md).

    python3 tests/us_setup_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import matchday_demo as md  # noqa: E402
from scoreboard import design, setup, teamfinder  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
from scoreboard.app import App  # noqa: E402
from scoreboard.celebrate import Artist  # noqa: E402
from scoreboard.espn import Game, Team, _us_extras  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


design.set_style("floodlight")
groups = {g: [k for k, _ in ks] for g, ks in ((g, [(k, 0) for k in ks]) for g, ks in setup.PICKER)}
check("Setup › Teams offers the US sports: %s" % groups.get("US sports"), groups.get("US sports") == ["nfl", "nba", "nhl", "mlb"])
check("...each team's countdown follows its own league", [teamfinder.countdown_leagues(k) for k in ("nfl", "nba")]
      == [["nfl"], ["nba"]])
check("...a US name is only looked for in its own sport (Giants, Kings...)",
      teamfinder.CLUB_LEAGUES["football"] == ["nfl"] and "nfl" not in teamfinder.CLUB_LEAGUES["soccer"])

tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "cfg.yaml")
with open(cfg, "w") as f:
    f.write(md.CONFIG % os.path.join(tmp, "data") + "display: {rows: 32, cols: 128, chainLength: 1}\n")
app = App(cfg, preview=True)
app.ctx.http.override = md.override
cel = app.ctx.celebrations
names = cel.test_names()
us = [n for n in names if n.startswith(("football_", "basketball_", "hockey_"))]
check("the US celebration tests: %s" % us, len(us) == 15)
art = Artist(128, 32, lambda *a: None)
drawn = []
for n in us:
    cel.queue.clear()
    ok = cel.test(n, "")
    ev = cel.queue[-1] if cel.queue else None
    frames = list(art.scaled(ev).gen()) if ev is not None else []
    drawn.append((n, ok, len(frames)))
check("...each one queues a celebration that draws: %s" % [(n.split("_", 1)[1], k) for n, _, k in drawn],
      all(ok and k > 20 for _, ok, k in drawn))
check("...an unknown one is refused", not cel.test("football_hail_mary", ""))
page = open(os.path.join(ROOT, "scoreboard", "web_pages.py"), encoding="utf-8").read()
check("...and every one has a button", all("cel('%s')" % n in page for n in us))

# the stats card's US rows: the NFL's from the match page's box score, the NBA's from the scoreboard
if PACK:  # (premium)
    from scoreboard import stats
    _us_extras({"header": {"id": "9"}, "boxscore": {"teams": [
        {"team": {"id": "2"}, "statistics": [{"name": "totalYards", "displayValue": "312"}, {"name": "netPassingYards", "displayValue": "201"},
                                              {"name": "rushingYards", "displayValue": "111"}, {"name": "thirdDownEff", "displayValue": "5-11"},
                                              {"name": "turnovers", "displayValue": "1"}, {"name": "possessionTime", "displayValue": "31:02"}]},
        {"team": {"id": "16"}, "statistics": [{"name": "totalYards", "displayValue": "254"}, {"name": "netPassingYards", "displayValue": "180"},
                                               {"name": "rushingYards", "displayValue": "74"}, {"name": "thirdDownEff", "displayValue": "3-12"},
                                               {"name": "turnovers", "displayValue": "2"}, {"name": "possessionTime", "displayValue": "28:58"}]}]}})
    g = Game(id="9", start=None, state="in", detail="Halftime", clock="0:00", period=2,
             home=Team(id="16", abbr="MIN"), away=Team(id="2", abbr="BUF"))
    rows = stats.rows_for(g, LEAGUES["nfl"], [])
    check("NFL stats rows: %s" % [(r[0], r[3], r[4]) for r in rows],
          [r[0] for r in rows] == ["TOTAL YARDS", "PASSING", "RUSHING", "3RD DOWNS", "TURNOVERS", "POSSESSION"]
          and rows[3][3] == "5-11" and rows[5][1] == 31 * 60 + 2)
    gb = Game(id="10", start=None, state="in", detail="Halftime", clock="0.0", period=2,
              home=Team(id="1", abbr="ATL", stats={"fieldGoalPct": "48.2", "threePointFieldGoalPct": "36.1", "rebounds": "22", "assists": "14"}),
              away=Team(id="13", abbr="LAL", stats={"fieldGoalPct": "51.0", "threePointFieldGoalPct": "40.0", "rebounds": "19", "assists": "17"}))
    rows = stats.rows_for(gb, LEAGUES["nba"], [])
    check("NBA stats rows from the scoreboard: %s" % [(r[0], r[3], r[4]) for r in rows],
          [r[0] for r in rows] == ["FIELD GOALS", "THREES", "REBOUNDS", "ASSISTS"] and rows[0][3] == "51%")
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
