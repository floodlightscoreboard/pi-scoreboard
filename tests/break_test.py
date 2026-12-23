#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The break from your live game (stickyBreak): the other live scores, those and then one of your own boards, or every
board. Which board's turn it is, how long it has, and what's left out.

    python3 tests/break_test.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scoreboard import render, settings  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.scenes import Scene, Static  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w") as f:
    f.write("display: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nsportsDefaults: {favoriteSticky: true, stickyDelay: 2m, stickyBreak: one}\n"
            "boards:\n  - {type: clock}\n  - {type: league, league: epl, favoriteTeams: [Harbour City]}\n" % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: {}
check("the setting reaches the board: %s" % app.sticky_break_mode, app.sticky_break_mode == "one")
opts = next(e for _, fs in settings.SECTIONS for p, l, k, e in fs if p == ("sportsDefaults", "stickyBreak"))["options"]
check("three choices in Setup: %s" % [o[0] for o in opts], [o[0] for o in opts] == ["live", "one", "all"])


class Scroll(Scene):
    """Moves for `secs`, then holds still."""

    def __init__(self, secs):
        self.secs = secs

    def frames(self, w, h):
        for _ in range(int(self.secs / 0.5)):
            yield render.canvas(w, h), 0.5
        yield render.canvas(w, h), 3.0
        yield render.canvas(w, h), 3.0


class Board:
    show_between = False
    enabled = True
    data_age = 0

    def __init__(self, name, scenes, on=True, live=False, between=False):
        self.name = self.key = self.kind = name
        self.scenes, self.on, self.live, self.show_between = scenes, on, live, between

    def active(self):
        return self.on

    def fav_live(self):
        return [1] if self.live else []

    def safe_scenes(self):
        return list(self.scenes)


page = lambda s: Static(render.canvas(128, 32), s)  # noqa: E731
clock, wx = Board("clock", [page(8)]), Board("weather", [page(6), page(6)])
long_ = Board("table", [page(6) for _ in range(7)])
scroll = Board("scroll", [Scroll(40)])
mine, off, empty = Board("football", [page(5)], live=True), Board("off", [page(5)], on=False), Board("empty", [])
spot = Board("spotify", [page(5)], between=True)
app.boards = [clock, mine, wx, off, empty, long_, spot, scroll]
played = []


def play(scenes, transition=False, why=None):
    secs = pages = 0
    for sc in scenes:
        n = 0
        for _img, d in sc.frames(128, 32):
            secs += d
            n += 1
        pages += n > 0
    played.append((why[0], why[1], secs, pages, app._now[0], app.__dict__.get("_cutting")))


app.play = play
for _ in range(6):
    app._own_turn()
names = [p[1] for p in played]
check("they take turns, one a break; not your game's board, one that's off, an empty one or Spotify: %s" % names,
      names == ["clock", "weather", "table", "scroll", "clock", "weather"])
by = {p[1]: p for p in played[:4]}
check("a short board has its own time", by["clock"][2] == 8 and by["weather"][2] == 12)
check("a long one stops after the page that reaches 20 seconds: %.0f s, %d pages" % by["table"][2:4], by["table"][2:4] == (24, 4))
check("a scroll that won't stop is stopped: %.0f s" % by["scroll"][2], 20 <= by["scroll"][2] <= 31)
check("it's a board in the rotation to everything else, without extra games cutting in", all(p[0] == "rotation" and p[4] == "board" and p[5] for p in played)
      and not app.__dict__.get("_cutting"))
app._own_turn()
check("the long one carries on from the next page: %d pages" % played[-1][3], played[-1][1] == "table" and played[-1][3] == 3)
for _ in range(3):
    app._own_turn()
app._own_turn()
check("...then starts again: %d pages" % played[-1][3], played[-1][1] == "table" and played[-1][3] == 4)
real, app.ctx.profiles.allows = app.ctx.profiles.allows, lambda b: b is clock
played.clear()
app._own_turn()
app._own_turn()
check("the mode in force still says what's allowed", [p[1] for p in played] == ["clock", "clock"])
app.ctx.profiles.allows = real
played.clear()
app.wake.set()
check("Next board: straight back to the game", not app._own_turn() and not played)
app.wake.clear()
for mode in ("live", "all"):
    app.sticky_break_mode = mode
    check("not with %s" % mode, not app._own_turn() and not played)
app.sticky_break_mode = "one"

# --- the whole break, on the real loop: the game, the other scores, then a board
app.sticky_delay = 1.0
app._sticky = lambda: [page(1.0)]
app._director_break = lambda: played.append(("other_live", "others", 0, 0, "live", None))
app.ctx.director.on = lambda: True
import time  # noqa: E402
t0 = time.monotonic()
real_mono = time.monotonic
app.play = lambda scenes, transition=False, why=None: played.append((why[0], why[1]))
import scoreboard.app as A  # noqa: E402


class Clock:
    """Each look at the clock is a second on."""
    t = 0.0

    def __getattr__(self, name):
        return getattr(time, name)

    def monotonic(self):
        Clock.t += 1.0
        return Clock.t


A.time = Clock()
app._live_mode()
A.time = time
check("your game, the other scores, then one of your boards: %s" % [p[:2] for p in played],
      [p[0] for p in played] == ["live", "other_live", "rotation"])
print("\nall good" if not bad else "\n%d problems: %s" % (len(bad), bad))
sys.exit(1 if bad else 0)
