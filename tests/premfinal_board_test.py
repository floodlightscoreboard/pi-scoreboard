#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The Prem final on the board's side (23 Dec 2026): the switches (off by default, and only with the pack), the
extra-time clock and Rail, and what the board does without the pack. Made-up clubs.

    python3 tests/premfinal_board_test.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import cards, design, home, premium, settings, testcards  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import ClockFixer, Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard.matchday import MatchDay  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


PACK = premium.module("roadto") is not None
KO = datetime(2027, 6, 19, 14, 0, tzinfo=timezone.utc)
lg = LEAGUES["prem"]


def game(hs, as_, state="in", clock="60'", period=2):
    t = lambda i, n, s: Team(id=i, abbr=n[:3].upper(), name=n, short_name=n, color="1f6fd0", score=str(s))      # noqa: E731
    return Game(id="f", start=KO, state=state, detail=clock, clock=clock, period=period, home=t("1", "Harbour", hs),
                away=t("2", "Ironbridge", as_), note="Final")


check("both switches are Premium", settings.premium_of(("matchDay", "roadToFinal")) == "premfinal"
      and settings.premium_of(("matchDay", "championsReel")) != "")
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
                     "boards:\n  - {type: clock}\n" % os.path.join(tmp, "d"))
app = App(cfg, preview=True)
md = MatchDay(app.ctx)
md.configure({})
check("off by default", not md.road and not md.champions_reel)
md.configure({"roadToFinal": True, "championsReel": True})
check("on: only with the pack", bool(md.road) == PACK and bool(md.champions_reel) == PACK)
check("a kick with no game on is refused", app.kick("home", True)["ok"] is False)
check("the phone's buttons need the switch", home._kicks(app, game(27, 27, clock="100'", period=4), lg) is None)

# the clock and the Rail: an ordinary game is untouched
design.set_style("floodlight")
check("an ordinary game's Rail is 80 minutes", cards.et_length(game(20, 20), "rugby") is None
      and cards.et_length(game(20, 20, clock="83'"), "rugby") is None)
check("extra time's is 100", cards.et_length(game(20, 20, clock="85'", period=3), "rugby") == 6000)
check("football's isn't rugby's", cards.et_length(game(1, 1, clock="60'"), "soccer") is None)


def stuck(period, mins):
    f = ClockFixer(NS(now=lambda: KO + timedelta(minutes=mins)))
    g = game(20, 20, clock="1'", period=period)
    f.fix([g], "rugby")
    return int(g.clock.split(":")[0].split("+")[0].rstrip("'"))


a, b = stuck(2, 80), stuck(3, 112)
check("a stuck second-half clock's still in the 80 (%d'), extra time's past it (%d')" % (a, b), 40 <= a <= 80 < b <= 100)
n = sum(1 for _ in testcards.scene(NS(ctx=app.ctx, display=NS(width=128, height=32)), "t12").frames(128, 32))
check("test card T12: %s" % ("plays" if PACK else "says it needs the pack"), n > (300 if PACK else 0))
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
