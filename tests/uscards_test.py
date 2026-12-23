#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your US team's live card (scoreboard/uscards.py, us-sports-design.md): the NFL's down and
distance with the spot (red in the red zone), the ball by the team that has it, timeouts, the
last score between drives (never ahead of the card's score); the NBA's run and top scorer;
spoiler mode.

    python3 tests/uscards_test.py
"""
import os
import sys
import tempfile
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import cards, design, uscards  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


design.set_style("floodlight")
held = {}


class Espn:
    def summary_held(self, lg, gid):
        return held.get(gid, {})


class Logos:
    small = "badge"

    def get(self, *a, **k):
        return None


ctx = NS(espn=Espn(), logos=Logos(), tvsync=None, recording=None, spoiler=lambda: False)
mday = NS(W=128, H=32, ctx=ctx)
nfl, nba = LEAGUES["nfl"], LEAGUES["nba"]


def team(i, abbr, score):
    return Team(id=i, abbr=abbr, name=abbr, short_name=abbr, color="00338d", alt_color="c60c30", score=score)


def frame(g, lg, favs=("BUF",), hide=False, t=0.0):
    cards._ROLLS.clear()
    return uscards.live_card(mday, g, "x", lg, list(favs), t, hide)


def lit(img, x0, y0, x1, y1, col=None):
    px = img.load()
    return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
            if px[x, y] != (0, 0, 0) and (col is None or px[x, y] == col)]


def text_of(img, y0, y1):
    """What colours the bottom line uses (a cheap way to see INK / QUIET / AGAINST)."""
    px = img.load()
    return {px[x, y] for y in range(y0, y1 + 1) for x in range(cards.X0, cards.X1 + 1)} - {(0, 0, 0)}


hook = getattr(cards, "hourglass")
cards.hourglass = lambda img, ctx, g: None
buf, mn = team("2", "BUF", "10"), team("16", "MIN", "3")
g = Game(id="1", start=None, state="in", detail="6:11 - 3rd", clock="6:11", period=3, home=mn, away=buf,
         situation={"shortDownDistanceText": "3rd & 4", "possessionText": "MIN 35", "possession": "2",
                    "isRedZone": False, "homeTimeouts": 2, "awayTimeouts": 3})
img = frame(g, nfl)
cols = text_of(img, 23, 29)
check("NFL: down and distance in white, the spot in grey", design.c("INK") in cols and design.c("QUIET") in cols
      and design.c("AGAINST") not in cols)
check("...the ball by Buffalo (left: away team first)", lit(img, cards.X0 - 3, 12, cards.X0, 14, design.ident("BALL_BROWN")))
check("...and not by Minnesota", not lit(img, cards.X1, 12, cards.X1 + 3, 14, design.ident("BALL_BROWN")))
left_to = lit(img, 2, 30, 30, 30, design.c("QUIET"))
right_to = lit(img, 98, 30, 126, 30, design.c("QUIET"))
check("...timeouts: Buffalo 3 left, Minnesota 2 (%d / %d dots lit)" % (len(left_to), len(right_to)),
      len(left_to) == 6 and len(right_to) == 4)
g.situation.update(isRedZone=True, shortDownDistanceText="3rd & Goal", possessionText="MIN 4")
img = frame(g, nfl)
check("...in the red zone: a red chip and the spot in red", design.c("AGAINST") in text_of(img, 23, 29))

# between drives: the last score, never ahead of the card's score
g.situation = {}
held["1"] = {"scoringPlays": [
    {"text": "Tyler Bass 39 Yd Field Goal", "type": {"text": "Field Goal Good"}, "team": {"id": "2"},
     "period": {"number": 1}, "clock": {"displayValue": "1:57"}, "homeScore": 0, "awayScore": 3},
    {"text": "Keleki Latu 25 Yd pass from Josh Allen (Tyler Bass Kick)", "type": {"text": "Passing Touchdown"},
     "team": {"id": "2"}, "period": {"number": 2}, "clock": {"displayValue": "0:44"}, "homeScore": 3, "awayScore": 10},
    {"text": "Will Reichard 53 Yd Field Goal", "type": {"text": "Field Goal Good"}, "team": {"id": "16"},
     "period": {"number": 2}, "clock": {"displayValue": "0:05"}, "homeScore": 6, "awayScore": 10}]}
last = uscards._last_score(mday, g, nfl)
check("between drives: the last score the card has reached (MIN 3: the TD, not the later FG): %s %s"
      % (last and last["kind"], last and last["player"]), last and last["player"] == "Keleki Latu")
mn.score = "6"
check("...and once the card shows 10-6, the field goal",
      uscards._last_score(mday, g, nfl)["player"] == "Will Reichard")
g.detail, g.clock, g.period = "Halftime", "0:00", 2
img = frame(g, nfl)
check("half time: HALF in grey, no ball, no timeouts", not lit(img, 2, 30, 30, 30, design.c("QUIET"))
      and not lit(img, cards.X0 - 3, 12, cards.X0, 14, design.ident("BALL_BROWN")))

img = frame(g, nfl, hide=True)
check("spoiler mode: ? - ? and SPOILER MODE", design.c("HIDDEN") in text_of(img, 23, 29))

# the NBA: the top scorer, a run
lal, atl = team("13", "LAL", "95"), team("1", "ATL", "90")
gb = Game(id="2", start=None, state="in", detail="2:31 - 4th", clock="2:31", period=4, home=atl, away=lal)
held["2"] = {"header": {"competitions": [{"competitors": [{"homeAway": "home", "score": "90"},
                                                          {"homeAway": "away", "score": "95"}]}]},
             "leaders": [{"team": {"id": "13"}, "leaders": [{"name": "points", "leaders": [
                 {"displayValue": "31", "athlete": {"displayName": "Luka Doncic"}}]}]},
                         {"team": {"id": "1"}, "leaders": [{"name": "points", "leaders": [
                             {"displayValue": "24", "athlete": {"displayName": "Trae Young"}}]}]}]}
top = uscards._top_scorer(mday, gb, nba)
check("NBA: the game's top scorer: %s" % (top,), top == ("13", "Luka Doncic", 31))
lal.score = "93"
check("...not while the card's score is behind the match page's", uscards._top_scorer(mday, gb, nba) is None)
lal.score, atl.score = "95", "90"
uscards._RUNS.update("2", 90, 95)
uscards._RUNS.update("2", 90, 99)
uscards._RUNS.update("2", 90, 102)
img0 = frame(gb, nba, favs=("LAL",), t=0.0)
img1 = frame(gb, nba, favs=("LAL",), t=3.0)
check("...the bottom line takes turns: a 7-0 run, then the top scorer", design.c("LIVE") in text_of(img0, 23, 29)
      and design.c("LIVE") not in text_of(img1, 23, 29))
# ------------------------------------------------------------------ before and after the game
from scoreboard import ussports  # noqa: E402
from scoreboard.espn import _us_extras  # noqa: E402


def entry(i, name, w, l, gb=""):
    return {"team": name, "id": i, "stats": [{"name": "wins", "displayValue": str(w)}, {"name": "losses", "displayValue": str(l)},
                                             {"name": "gamesBehind", "displayValue": gb}]}


page = {"standings": {"groups": [{"header": "2026 AFC East Standings", "standings": {"entries": [
            entry("2", "Buffalo", 6, 1), entry("17", "New England", 6, 2), entry("20", "New York", 2, 7)]}},
        {"header": "2026 NFC North Standings", "standings": {"entries": [entry("16", "Minnesota", 6, 1), entry("3", "Chicago", 7, 2)]}}]},
        "injuries": [{"team": {"id": "2"}, "injuries": [
            {"status": "Out", "athlete": {"shortName": "D. Dawkins"}}, {"status": "Injured Reserve", "athlete": {"shortName": "X. Old"}},
            {"status": "Questionable", "athlete": {"shortName": "Q. Maybe"}}, {"status": "Doubtful", "athlete": {"shortName": "G. Gaines"}}]}],
        "leaders": [{"team": {"id": "2"}, "leaders": [
            {"name": "passingYards", "leaders": [{"displayValue": "21/30, 243 YDS, 2 TD", "athlete": {"displayName": "Josh Allen"}}]},
            {"name": "rushingYards", "leaders": [{"displayValue": "15 CAR, 98 YDS", "athlete": {"displayName": "James Cook III"}}]}]}],
        "seasonseries": [{"summary": "DAL leads series 1-0"}]}
summ = _us_extras(page)
check("the match page's divisions: %s" % [d["name"] for d in summ["us_division"]], [d["name"] for d in summ["us_division"]]
      == ["AFC EAST", "NFC NORTH"])
check("injuries: out and doubtful only (not injured reserve or questionable): %s" % summ["us_injuries"],
      summ["us_injuries"] == {"2": [("OUT", "D. Dawkins"), ("DOUBTFUL", "G. Gaines")]})
buf2 = team("2", "BUF", "20")
buf2.record = "7-1"                                       # the scoreboard has the win, the table not yet
check("after the win: %r" % ussports.standing_line(summ, buf2), ussports.standing_line(summ, buf2) == "7-1 · 1ST AFC EAST")
buf2.record = "6-2"
check("after a defeat, level with New England on 6-2: still shares 1ST: %r" % ussports.standing_line(summ, buf2),
      ussports.standing_line(summ, buf2) == "6-2 · 1ST AFC EAST")
from scoreboard import premium as _pm  # noqa: E402
_wim, _show = _pm.module("whatitmeans"), _pm.module("matchshow")
if _wim is not None:  # (premium)
    check("leaders: %s" % _wim.leader_lines("football", "2", summ),
          _wim.leader_lines("football", "2", summ) == ["ALLEN 243 YDS 2 TD", "COOK 98 RUSH YDS"])
check("the NBA's series: %r" % summ["us_series"], summ["us_series"] == "DAL LEADS 1-0")
if _show is not None:  # (premium)
    check("weather: an open-air NFL ground yes, a roof or basketball no",
          _show.outdoors("football", "Highmark Stadium") and not _show.outdoors("football", "U.S. Bank Stadium")
          and not _show.outdoors("basketball", "Crypto.com Arena"))
ctx.clock = NS(local=lambda t: t)
fx = NS(game=NS(start=None), lg=nfl, mine=buf2, other=team("16", "MIN", "17"), team="BUF")
mday.card_time = 6.0
if _show is not None:  # (premium)
    sc = _show.records_card(mday, fx, summ)
    check("RECORDS card before the game", sc is not None and sc.frames(128, 32))
    from scoreboard import usshow as _us
    fx.sides = (fx.other, fx.mine)
    news = _us.team_news(NS(W=128, H=32), fx, summ)
    check("TEAM NEWS: who's out, yours (the Vikings have nobody listed)", len(news) >= 1 and len(summ["us_out"]["2"]) == len(summ["us_injuries"]["2"]))
    check("...and none when nobody's out", _us.team_news(NS(W=128, H=32), fx, {"us_out": {}}) == [])
cards.hourglass = hook
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
