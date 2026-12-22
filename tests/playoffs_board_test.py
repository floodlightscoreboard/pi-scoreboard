#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The US playoffs on the free board (23 Dec 2026): ESPN's series read from the scoreboard, which games can win
a title or end a series (W73, W76), and the NHL's playoff overtime - 20-minute periods, no shootout. The cards
are the pack's (premium/tests/playoffs_test.py). The shape of `series` and the notes are ESPN's from the 2026
playoffs; the teams are made up.

    python3 tests/playoffs_board_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import espn, moments, premium, settings, ussports  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.matchday import MatchDay  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def event(note, hw, aw, state="pre", hs=0, as_=0, period=0, clock="0:00", detail="", best=7, series=True):
    """One event as ESPN's scoreboard has it: H (id 1) at home to A (id 2)."""
    comp = {"date": "2027-05-20T00:30Z", "notes": [{"type": "event", "headline": note}],
            "status": {"period": period, "displayClock": clock,
                       "type": {"state": state, "completed": state == "post", "shortDetail": detail}},
            "competitors": [{"id": i, "homeAway": ha, "score": str(s), "team": {"id": i, "abbreviation": ab,
                                                                               "displayName": n, "color": col}}
                            for i, ha, s, ab, n, col in (("1", "home", hs, "HAR", "Harbour City", "1f6fd0"),
                                                         ("2", "away", as_, "IRO", "Ironbridge", "c8102e"))]}
    if series:
        comp["series"] = {"type": "playoff", "title": "Playoff Series", "summary": "x", "completed": False,
                          "totalCompetitions": best, "competitors": [{"id": "1", "wins": hw, "ties": 0},
                                                                     {"id": "2", "wins": aw, "ties": 0}]}
    return {"id": "9", "date": comp["date"], "competitions": [comp]}


def game(*a, **k):
    return espn.parse_scoreboard({"events": [event(*a, **k)]}).games[0]


g = game("NBA Finals - Game 5", 3, 1)
check("ESPN's series is read", g.series == {"best": 7, "wins": {"1": 3, "2": 1}})
check("a regular game has none", game("", 0, 0, series=False).series == {} and not ussports.playoff(game("", 0, 0, series=False)))
odd = event("NBA Finals - Game 5", 3, 1)
odd["competitions"][0]["series"]["competitors"] = [{"id": "1"}, None]
check("an odd series is no series, and the game still reads", espn.parse_scoreboard({"events": [odd]}).games[0].series == {})
odd["competitions"][0]["series"] = [{"type": "season"}]
check("...nor a list of them (the match page's)", espn.parse_scoreboard({"events": [odd]}).games[0].series == {})

# which game can win it
occ = lambda *a, **k: ussports.occasion(a[0], game(*a, **k))       # noqa: E731
check("a Finals game either side can't win yet isn't the final", occ("NBA Finals - Game 3", 1, 1)[0] == "playoff")
check("Game 5 at 3-1 is", occ("NBA Finals - Game 5", 3, 1) == ("final", "NBA FINALS · GAME 5", "CHAMPIONS"))
check("Game 7 is", occ("Stanley Cup Final - Game 7", 3, 3) == ("final", "STANLEY CUP FINAL · GAME 7", "CHAMPIONS"))
check("a series that can end: ELIMINATION GAME", occ("East 1st Round - Game 5", 3, 1) == ("playoff", "ELIMINATION GAME", ""))
check("...and GAME 7", occ("East 1st Round - Game 7", 3, 3)[1] == "GAME 7")
check("an ordinary playoff game: PLAYOFFS", occ("East 1st Round - Game 2", 1, 0)[1] == "PLAYOFFS")
check("the note alone still works", ussports.occasion("NBA Finals - Game 7")[0] == "final")

# at the final whistle, before and after ESPN adds the game to the series
late = game("NBA Finals - Game 5", 3, 1, "post", 101, 95)
done = game("NBA Finals - Game 5", 4, 1, "post", 101, 95)
check("the title's won whether or not ESPN has counted this game yet",
      ussports.series_won(late) == ussports.series_won(done) == "1")
check("...and it's still the deciding game", ussports.one_away(late) == ussports.one_away(done) == ["1"])
lost = game("NBA Finals - Game 5", 3, 2, "post", 90, 95)
check("the side a win short lost: nobody's champions", ussports.series_won(lost) == "" and not ussports.title_game(lost))
check("...but it is a title game when they win", ussports.title_game(done))
check("an early game read back after the series ended doesn't end it again",
      ussports.series_won(game("NBA Finals - Game 2", 4, 1, "post", 99, 90)) == "")
check("best of three and five", ussports.one_away(game("NL Wild Card Series - Game 2", 1, 0, best=3)) == ["1"]
      and ussports.one_away(game("ALDS - Game 3", 1, 1, best=5)) == [])
check("the conference finals aren't the final", not moments.is_final("East Finals - Game 7")
      and not moments.is_final("Western Conference Final") and moments.is_final("Final")
      and moments.is_final("NBA Finals - Game 7"))

# playoff overtime
ot2 = game("East 1st Round - Game 6", 3, 2, "in", 2, 2, 5, "12:31", "12:31 - 2nd OT")
so = game("", 0, 0, "in", 2, 2, 5, "0:00", "SO", series=False)
check("the fifth period: second overtime in the playoffs, a shootout in the season",
      not ussports.shootout_time(ot2) and ussports.shootout_time(so))
check("the clock says 2OT", ussports.clock_text(ot2, "hockey") == "2OT 12:31")
check("game time counts 20-minute overtimes", ussports.elapsed(ot2, "hockey") == 3600 + 1200 + (1200 - 751))
check("a goal's time on the TV clock", ussports.tv_clock(5, "7:29", 1200) == "2OT 12:31"
      and ussports.tv_clock(4, "1:00") == "OT 4:00")
plays = [{"id": "p1", "sequenceNumber": "1", "scoringPlay": True, "shootingPlay": True, "period": {"number": 5},
          "clock": {"displayValue": "7:29"}, "team": {"id": "1"}, "type": {"text": "Goal"}, "homeScore": 3, "awayScore": 2}]
po = espn._us_hockey({"plays": plays, "header": {"season": {"year": 2027, "type": 3}}})
rs = espn._us_hockey({"plays": plays, "header": {"season": {"year": 2027, "type": 2}}})
check("the match page: a playoff goal in 2OT is a goal, not a shootout attempt",
      len(po["goals"]) == 1 and po["shootout"] == [] and rs["goals"] == [] and len(rs["shootout"]) == 1)

tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
                     "boards:\n  - {type: clock}\n" % os.path.join(tmp, "d"))
app = App(cfg, preview=True)




got = []
cel = app.ctx.celebrations
cel.enabled = True
cel._push = lambda ev, key: got.append(ev)
win = game("East 1st Round - Game 6", 3, 2, "in", 3, 2, 5, "12:31", "12:31 - 2nd OT")
cel._scored_nhl(win, "nhl", False, True, True)
check("your goal in second overtime is celebrated as the series winner (big, with the pack)",
      len(got) == 1 and got[0].extra == {"ot": 2, "series": True} and got[0].level == ("big" if cel.scale else "normal"))
got.clear()
cel._scored_nhl(game("East 1st Round - Game 2", 0, 1, "in", 3, 2, 4, "9:00", "9:00 - OT"), "nhl", False, True, True)
check("...the overtime winner when it doesn't end the series", got[0].extra == {"ot": 1, "series": False})
got.clear()
cel._scored_nhl(game("", 0, 0, "in", 3, 2, 5, "0:00", "SO", series=False), "nhl", False, True, True)
check("a shootout's point still isn't a goal", got == [])

# the switch
src = open(os.path.join(os.path.dirname(HERE), "scoreboard", "settings.py")).read()
check("Settings › Match day: the playoffs, Premium", "(('matchDay', 'playoffs')" in src
      and settings.premium_of(("matchDay", "playoffs")) == "playoffs")
check("...a Premium feature with its module",
      next(x for x in premium.FEATURES if x["key"] == "playoffs")["modules"] == ["playoffs"])
md = MatchDay(app.ctx)
md.configure({})
check("off by default", md.playoffs is False)
md.configure({"playoffs": True})
check("on with the pack, off without it", md.playoffs == (premium.module("playoffs") is not None))
app._playoffs_tick()                                          # off: does nothing, raises nothing
check("nothing's read when it's off", not app.__dict__.get("_sudden"))
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
