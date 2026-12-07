#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The NFL playoff seed and the NBA conference place (us-sports-design.md, "Not yet"), from ESPN's
full standings, in What it means after your team's game.

The answers here are made up in ESPN's shape (conferences as children, each team's order in the
playoffSeed stat); the first real one comes with the next US recording.

    python3 tests/us_standings_test.py
"""
import os
import sys
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import cards, ussports  # noqa: E402
from scoreboard.espn import ESPN, Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def entry(tid, abbr, w, l, seed, t=None):
    stats = [{"name": "wins", "value": w, "displayValue": str(w)},
             {"name": "losses", "value": l, "displayValue": str(l)},
             {"name": "winPercent", "value": w / max(1, w + l), "displayValue": ".%03d" % (1000 * w // max(1, w + l))}]
    if t is not None:
        stats.append({"name": "ties", "value": t, "displayValue": str(t)})
    if seed is not None:
        stats.append({"name": "playoffSeed", "value": float(seed), "displayValue": str(seed)})
    return {"team": {"id": tid, "abbreviation": abbr, "displayName": abbr, "shortDisplayName": abbr}, "stats": stats}


def answer(conf_a, conf_b, a, b):
    return {"children": [{"name": conf_a, "standings": {"entries": a}}, {"name": conf_b, "standings": {"entries": b}}]}


espn = ESPN.__new__(ESPN)
espn.results = None
NFL, NBA = LEAGUES["nfl"], LEAGUES["nba"]
# the AFC: the Bills 7-1 seeded 1st; the Steelers 6-3 seeded 4th as a division winner, behind two
# wild cards on better records (5th, 6th) - the seed is ESPN's, not worked out from records
afc = [entry("23", "PIT", 6, 3, 4), entry("2", "BUF", 7, 1, 1), entry("12", "KC", 7, 2, 2, t=0),
       entry("33", "BAL", 7, 2, 5), entry("30", "JAX", 6, 2, 3), entry("17", "NE", 4, 5, 9)]
nfc = [entry("16", "MIN", 6, 2, 2), entry("6", "DAL", 2, 7, 15)]
groups = espn._standings(NFL, answer("American Football Conference", "National Football Conference", afc, nfc))
check("ESPN's conferences read: %s" % [(g["name"], [r["abbr"] for r in g["rows"]]) for g in groups],
      [g["name"] for g in groups] == ["American Football Conference", "National Football Conference"]
      and [r["abbr"] for r in groups[0]["rows"]][:3] == ["BUF", "KC", "JAX"])


def team(tid, rec):
    return Team(id=tid, abbr="X", record=rec)


from scoreboard import premium as _pm  # noqa: E402
_wim = _pm.module("whatitmeans")      # (What it means, with the conference place: premium)
if _wim is not None:  # (premium)
    lines = {k: _wim.conference_line(groups, team(tid, rec), "nfl")
             for k, tid, rec in (("bills", "2", "7-1"), ("steelers", "23", "6-3"), ("patriots", "17", "4-5"),
                                 ("cowboys", "6", "2-7"))}
    check("NFL: the playoff seed in the places, the conference place outside them: %s" % lines,
          lines == {"bills": "NO. 1 SEED · AFC", "steelers": "NO. 4 SEED · AFC", "patriots": "9TH IN THE AFC",
                    "cowboys": "15TH IN THE NFC"})
    check("...not while ESPN's table is behind the final whistle (Bills 8-1 on the scoreboard, 7-1 in the table)",
          _wim.conference_line(groups, team("2", "8-1"), "nfl") == "")
    early = espn._standings(NFL, answer("American Football Conference", "National Football Conference",
                                        [entry("2", "BUF", 3, 1, 1)], []))
    check("...nor before a third of the season (4 games of 17)", _wim.conference_line(early, team("2", "3-1"), "nfl") == "")
    unseeded = espn._standings(NFL, answer("American Football Conference", "National Football Conference",
                                           [entry("2", "BUF", 7, 1, None)], []))
    check("...nor when ESPN doesn't give its order (never a seed worked out from records)",
          _wim.conference_line(unseeded, team("2", "7-1"), "nfl") == "")

    east = [entry("14", "MIA", 18, 12, 8), entry("2", "BOS", 22, 8, 2), entry("20", "PHI", 23, 7, 1),
            entry("5", "CLE", 19, 11, 6), entry("18", "NY", 11, 19, 12)]
    west = [entry("13", "LAL", 21, 9, 3)]
    g2 = espn._standings(NBA, answer("Eastern Conference", "Western Conference", east, west))
    nba = {k: _wim.conference_line(g2, team(tid, rec), "nba") for k, tid, rec in
           (("heat", "14", "18-12"), ("cavs", "5", "19-11"), ("knicks", "18", "11-19"), ("lakers", "13", "21-9"))}
    check("NBA: the place in the East or West, the play-in for 7th-10th: %s" % nba,
          nba == {"heat": "8TH EAST · PLAY-IN", "cavs": "6TH IN THE EAST", "knicks": "12TH IN THE EAST",
                  "lakers": "3RD IN THE WEST"})
    check("...from 28 games of 82 (a third), not at 12", _wim.conference_line(
        espn._standings(NBA, answer("Eastern Conference", "Western Conference", [entry("14", "MIA", 7, 5, 6)], [])),
        team("14", "7-5"), "nba") == "")

# What it means after a Heat win: the record, the conference place, the top scorer
summ = {"us_division": [{"name": "SOUTHEAST", "rows": [{"id": "14", "w": 17, "l": 12, "t": 0},
                                                         {"id": "1", "w": 15, "l": 15, "t": 0}]}],
        "us_leaders": {"14": {"points": ["Tyler Herro", "31"], "assists": ["Tyler Herro", "9"]}}}
g = Game(id="9", start=None, state="post", detail="Final", clock="0.0", period=4,
         home=Team(id="14", abbr="MIA", name="Miami Heat", short_name="Heat", score="112", record="18-12"),
         away=Team(id="1", abbr="ATL", name="Atlanta Hawks", short_name="Hawks", score="104", record="15-15"))
from scoreboard import premium as _premium  # noqa: E402
if _premium.installed():  # (premium: What it means)
    from scoreboard import whatitmeans as wim  # noqa: E402
    ctx = NS(espn=NS(standings=lambda lg, **k: g2))
    got = wim.mattered_lines(ctx, g, NBA, "Miami Heat", summ)
    check("What it means: %s" % got, got == ["18-12 · 1ST SOUTHEAST", "8TH EAST · PLAY-IN", "HERRO 31 PTS 9 AST"])
    ctx_down = NS(espn=NS(standings=lambda lg, **k: (_ for _ in ()).throw(ConnectionError("no answer"))))
    got = wim.mattered_lines(ctx_down, g, NBA, "Miami Heat", summ)
    check("...and without the standings, as before: %s" % got, got == ["18-12 · 1ST SOUTHEAST", "HERRO 31 PTS 9 AST"])
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
