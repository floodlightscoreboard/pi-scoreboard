#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The glance edges work only when they can matter (Dec 2026): once a second while one of your
games is in its window, once a minute otherwise, and woken at once by a kick-off, score or full
time of yours.

    python3 tests/glance_idle_test.py
"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scoreboard import design, glance  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402

good = True
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def team(a, score=""):
    return Team(id=a, abbr=a, name=a, short_name=a, score=score)


KO = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)


def game(state="pre", hs="", as_=""):
    return Game(id="1", start=KO, state=state, detail="", clock="", period=1, home=team("NOR", hs), away=team("BAT", as_))


class Clock:
    t = KO - timedelta(hours=3)

    def now(self):
        return self.t


class Fixture:
    def __init__(self, g):
        self.game, self.team = g, "NOR"


class MatchDay:
    hit = None

    def current(self):
        return self.hit


class Events:
    def __init__(self):
        self.subs = []

    def subscribe(self, fn, kinds):
        self.subs.append((fn, tuple(kinds)))


class Ev:
    def __init__(self, kind, mine):
        self.kind, self.mine = kind, mine


class Ctx:
    def spoiler(self):
        return False


class Board:
    live_favs = ["NOR"]

    def __init__(self):
        self.games = []

    def active(self):
        return True

    def _scoreboard(self):
        return self


class Dir:
    favs = ["NOR"]


ctx = Ctx()
ctx.clock, ctx.matchday, ctx.events, ctx.director, ctx.occasions = Clock(), MatchDay(), Events(), Dir(), None
board = Board()


class App:
    def __init__(self):
        self.ctx = ctx

    def _sticky_boards(self):
        return [board]


gl = glance.Glance(App())
gl.configure({})
calls = []
real_games = gl.games


def counted():
    calls.append(1)
    return real_games()


gl.games = counted


def run(seconds, step=0.2):
    """The display asks every frame (wait=False would use the thread; here the work is done inline)."""
    t = [0.0]
    real = glance.time.monotonic
    glance.time.monotonic = lambda: t[0]
    try:
        n0 = len(calls)
        while t[0] < seconds:
            gl.state(wait=True)
            t[0] += step
        return len(calls) - n0
    finally:
        glance.time.monotonic = real


check("subscribed to your kick-offs, scores and full times",
      any(k == ("kickoff", "score", "final") for _, k in ctx.events.subs))

gl._at = -1e9
n = run(120)
check("nothing of yours on today: worked out about once a minute, not every second (%d times in 2 min)" % n, n <= 3)

ctx.matchday.hit = ("pre", Fixture(game()))
ctx.clock.t = KO - timedelta(hours=1)
gl._at = -1e9
n = run(120)
check("match day, an hour before kick-off: still once a minute (%d times in 2 min)" % n, n <= 3)

ctx.clock.t = KO - timedelta(minutes=4)
gl._at = -1e9
n = run(30)
check("4 minutes before kick-off: every second (%d times in 30 s)" % n, n >= 25)

board.games = [game("in", "7", "3")]
ctx.matchday.hit = ("live", Fixture(board.games[0]))
gl._at = -1e9
n = run(30)
check("your game live: every second, and the edge is lit (%d times in 30 s)" % n, n >= 25 and gl._state[0] == ("win", False))

board.games = []
ctx.matchday.hit = None
ctx.clock.t = KO + timedelta(hours=5)
gl._at = -1e9
n = run(120)
check("the day over: back to once a minute (%d times in 2 min)" % n, n <= 3)

gl._at = 0.0
gl._state, gl._window = (None, None), False
fn = ctx.events.subs[-1][0]
fn(Ev("score", mine=False))
check("someone else's score doesn't wake it", gl._at == 0.0 and not gl.busy())
fn(Ev("kickoff", mine=True))
check("your kick-off wakes it at once", gl._at < -1e8 and gl.busy())

gl.configure({})
check("set up again (a settings save): still one subscription", len(ctx.events.subs) == 1)

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
