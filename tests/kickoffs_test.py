#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Kick-off moved (W16) and your club's colours on match day (W51).

    python3 tests/kickoffs_test.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import design, kickoffs  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


class Clock:
    t = datetime(2026, 12, 9, 9, 0, tzinfo=LON)

    def now(self):
        return self.t

    def local(self, d):
        return d.astimezone(LON)


class Alerts:
    def __init__(self):
        self.got = []

    def push_text(self, tag, text, colour, tail=""):
        self.got.append((tag, text, tail))


class Ctx:
    pass


def team(a):
    return Team(id=a, abbr=a, name=a, short_name=a)


def game(start, gid="1", state="pre"):
    return Game(id=gid, start=start, state=state, detail="", clock="", period=0, home=team("NOR"), away=team("BAT"))


ctx = Ctx()
ctx.clock, ctx.alerts = Clock(), Alerts()
path = os.path.join(tempfile.mkdtemp(), "kickoffs.json")
ko = kickoffs.Kickoffs(ctx, path)
ko.configure({})
sat3 = datetime(2026, 12, 19, 15, 0, tzinfo=LON)

ko.note(game(sat3))
check("first seen: only remembered", ctx.alerts.got == [])
ko.note(game(sat3))
check("same time again: nothing", ctx.alerts.got == [])
ko.note(game(sat3 + timedelta(minutes=5)))
check("five minutes different: ESPN tidying, not a move", ctx.alerts.got == [])
ko.note(game(datetime(2026, 12, 20, 16, 30, tzinfo=LON)))
check("moved to Sunday 16:30: MOVED NOR V BAT  SUN 16:30", ctx.alerts.got == [("MOVED", "NOR V BAT", "SUN 16:30")])
ko.save()
ko2 = kickoffs.Kickoffs(ctx, path)
ko2.configure({})
ko2.note(game(datetime(2026, 12, 20, 16, 30, tzinfo=LON)))
check("remembered through a restart (data/kickoffs.json)", len(ctx.alerts.got) == 1)
ko2.note(game(datetime(2026, 12, 20, 0, 0, tzinfo=LON), gid="2"))
ko2.note(game(datetime(2026, 12, 20, 12, 30, tzinfo=LON), gid="2"))
check("from midnight (ESPN's time not set yet) to 12:30: not called a move", len(ctx.alerts.got) == 1)
ko2.note(game(datetime(2026, 12, 9, 8, 0, tzinfo=LON), gid="3"))
check("a game already started isn't remembered", "3" not in ko2._known)
ko2.configure({"kickOffMoved": False})
ko2.note(game(datetime(2026, 12, 21, 19, 45, tzinfo=LON)))
check("switched off: no banner", len(ctx.alerts.got) == 1)
ctx.clock.t = datetime(2026, 12, 30, 9, 0, tzinfo=LON)
ko2.save()
check("games over two days old are forgotten", ko2._known == {})

# ---------------------------------------------------------------- your club's colours on match day
import live_demo as ld  # noqa: E402
import demo  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard import render  # noqa: E402

design.set_style("floodlight")
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write(ld.CONFIG % (os.path.join(tmp, "d"), "4s")
                     + "  - {type: countdown, team: Manchester United, leagues: [ucl]}\n")
app = App(cfg, preview=True)
app.ctx.http.override = ld.override
app.ctx.clock.freeze(datetime(2026, 10, 24, 11, 0, tzinfo=LON))
ld.LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": [
    demo.event("777", "2026-10-24T19:00Z", "1068", "360", "", "", "pre", "", "", sport="soccer")]}
app.ctx.http._cache.clear()
col = app._team_theme()
check("United play tonight: the theme is United's colour (%s)" % (col,), col is not None and col[0] > col[1] and col[0] > col[2])
design.set_team_theme(col)
img = render.canvas(128, 32)
design.rail_pages(img, 3, 1)
check("the Rail's page mark in United's colour", img.getpixel((60, 31)) == col)
plain = design.occasion_rail(render.canvas(128, 32))
check("a board with nothing on its bottom row gets a faint track in it",
      plain.getpixel((64, 31)) == tuple(int(v * 0.4) for v in col))
img = render.canvas(128, 32)
design.rail(img, 0.5, design.c("QUIET"))
check("a quiet Rail fill (days to go) in United's colour", img.getpixel((20, 31)) == tuple(int(v * 0.85) for v in col))
img = render.canvas(128, 32)
design.rail(img, 0.5, design.c("LIVE"))
check("a live game's green fill stays green", img.getpixel((20, 31)) == tuple(int(v * 0.85) for v in design.c("LIVE")))
design.set_occasion(True)
img = render.canvas(128, 32)
design.rail_pages(img, 3, 1)
check("a final's gold still wins", img.getpixel((60, 31)) == design.c("HONOUR"))
design.set_occasion(False)
app.cfg["matchDayColours"] = False
check("switched off: no theme", app._team_theme() is None)
app.cfg.pop("matchDayColours")
ld.LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": []}
app.ctx.http._cache.clear()
app.ctx.matchday._cache = (0, None)
check("no game of yours today: no theme", app._team_theme() is None)
design.set_team_theme(None)
img = render.canvas(128, 32)
design.rail_pages(img, 3, 1)
check("off again: the usual grey marks", img.getpixel((60, 31)) == design.c("QUIET"))

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
