#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""US live games on the other panel sizes (us-sports-design.md): one 64x32 panel gets "Q3 6:11",
the ball and the down and distance; a 128x64 panel gets the 128x32 live card with the line score
underneath - never ahead of the (TV Sync delayed) score on the card, from the match page when
ESPN's list was stuck, and blank in Recording mode.

    python3 tests/us_sizes_test.py
"""
import copy
import os
import sys
from datetime import datetime, timezone
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import us_demo  # noqa: E402
from scoreboard import cards, compact, design, ussports, uscards  # noqa: E402
from scoreboard.boards.sports import LeagueBoard  # noqa: E402
from scoreboard.espn import _team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard.results import ResultBook  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


design.set_style("floodlight")
cards.hourglass = lambda img, ctx, g: None
G = {name: (lg, g) for name, lg, g in us_demo.games()}
now = datetime(2026, 11, 16, 20, 0, tzinfo=timezone.utc)
ctx = NS(espn=NS(summary_held=lambda lg, gid: {}), logos=us_demo.Logos(), tvsync=None, recording=None,
         spoiler=lambda: False, clock=NS(now=lambda: now, local=lambda d: d))
favs = ["Buffalo Bills", "Miami Heat"]


def lit(img, x0, y0, x1, y1, col=None):
    px = img.load()
    return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
            if px[x, y] != (0, 0, 0) and (col is None or px[x, y] == col)]


# ESPN's linescores
t = _team({"team": {"id": "2", "abbreviation": "BUF"}, "score": "17",
           "linescores": [{"value": 7.0, "period": 1}, {"value": 7.0, "period": 3}, {"value": 3.0, "period": 2}]})
check("ESPN's linescores read in period order: %s" % t.periods, t.periods == [7, 3, 7])

lg, g = G["nfl_drive"]
board = NS(lg=lg, ctx=ctx)
check("the status on every layout: %s" % LeagueBoard._status(board, g, now)[0],
      LeagueBoard._status(board, g, now)[0] == "Q3 6:11")
check("the line score: %s" % (ussports.line_score(g),), ussports.line_score(g) == ([0, 10, 3, None], [7, 3, 7, None]))
lg, g = G["nba_ot"]
check("...overtime summed into one column: %s" % (ussports.line_score(g),),
      ussports.line_score(g) == ([28, 25, 31, 26, 8], [24, 30, 22, 34, 5]))
lg, g = G["nfl_tvsync"]
check("...none when it doesn't add up to the score on the card (TV Sync holding a score back)",
      ussports.line_score(g) is None)

# 128x64
if PACK:  # (premium)
    from scoreboard import tall as _tall
    mday = NS(W=128, H=32, ctx=ctx)
    lg, g = G["nfl_drive"]
    img = _tall.tall_card(mday, g, "x", lg, favs, 0.0)
    check("128x64: the live card on top (the score in rows 8-22), the line score below",
          img.size == (128, 64) and lit(img, 40, 8, 88, 22) and lit(img, 40, 42, 126, 59))
    check("...the quarter being played in green (Q3)", lit(img, 71, 34, 87, 39, design.c("LIVE")) and
          not lit(img, 39, 34, 55, 39, design.c("LIVE")))
    check("...the Rail on the bottom row, not under the top card", lit(img, 1, 63, 20, 63) and not lit(img, 30, 31, 100, 31))
    lg, g = G["nfl_tvsync"]
    img = _tall.tall_card(mday, g, "x", lg, favs, 0.0)
    check("...both names instead when the line score is ahead of the card", lit(img, 1, 41, 60, 47, design.c("YOU"))
          and not lit(img, 40, 50, 126, 59))
    lg, g = G["nba_q4"]
    img = _tall.tall_card(mday, g, "x", lg, favs, 0.0, hide=True)
    check("...spoiler mode: no score, no line score (the names only)", not lit(img, 30, 49, 126, 62) and not lit(img, 40, 8, 88, 22, design.c("INK")))

# 64x32
lg, g = G["nfl_redzone"]
b = NS(lg=lg, favs=favs, width=64, height=32, ctx=ctx, key="nfl", hide_fav=False, spoils=lambda g: False, _highlight={})
b._status = lambda g, now: LeagueBoard._status(b, g, now)
img = compact.league_game(b, g)
check("64x32: the ball in the top corner of the side that has it (BUF, left)",
      lit(img, 1, 1, 4, 3, design.ident("BALL_BROWN")) and not lit(img, 59, 1, 62, 3, design.ident("BALL_BROWN")))
check("...the down and distance in red in the red zone (1&GOAL fits between the codes)",
      lit(img, 17, 24, 46, 29, design.c("AGAINST")))
check("...the Rail as game time (Q4 1:48: most of the way)", len(lit(img, 1, 31, 62, 31, None)) > 50)
lg, g = G["nfl_half"]
b.lg = lg
img = compact.league_game(b, g)
check("...HALF in grey, no down and distance", not lit(img, 0, 0, 63, 6, design.c("LIVE")) and not lit(img, 17, 24, 46, 29))

# the line score follows TV Sync, Recording mode and the match page
lg, g = G["nfl_drive"]
old = copy.deepcopy(g)
if PACK:  # (premium)
    from scoreboard.tvsync import TVSync
    g2 = copy.deepcopy(g)
    g2.home.score, g2.home.periods = "20", [0, 10, 10]
    TVSync._show(g2, old)
    check("TV Sync's held-back game carries its own line score: %s" % g2.home.periods,
          g2.home.periods == [0, 10, 3] and ussports.line_score(g2) is not None)
    from scoreboard.recording import Recording  # noqa: E402
    rec = Recording.__new__(Recording)
    rec.games = {g2.id: {}}
    rec.mask([g2])
    check("...Recording mode blanks it", g2.home.periods == [] and g2.away.periods == [])
g3 = copy.deepcopy(g)
g3.home.periods = g3.away.periods = []
ResultBook._apply(g3, {"state": "in", "hs": "13", "as": "17", "hp": [0, 10, 3], "ap": [7, 3, 7]}, [])
check("...and a game mended from its match page gets the page's line score", ussports.line_score(g3) is not None)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
