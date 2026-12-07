#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""A big game elsewhere cuts in between the pages of a long board (30 Nov 2026): the month's flight
log had 60+ games unseen for 5-15 minutes while the NHL board's 5-minute turn was on. The board asks
the Director at a page (a frame that holds still), never before its first frame, never mid-scroll,
at most every CUT_IN_EVERY seconds, and only for a board in the rotation; afterwards the board
carries on where it was, and the pause isn't counted as a late frame."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scoreboard.app import App  # noqa: E402
from scoreboard import render  # noqa: E402
from scoreboard.scenes import Scene  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w") as f:
    f.write("display: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nboards:\n  - {type: clock}\n"
            % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
app.CUT_IN_EVERY = 0.0
app._slide = lambda img: None


class Pages(Scene):
    """A long board: pages that hold (1 s) with a quick scroll between them. Each frame carries
    its kind in a corner pixel, so the test can see what went on the panel and in what order."""
    def __init__(self, log, pages=3):
        self.log, self.pages = log, pages

    def frames(self, w, h):
        for p in range(self.pages):
            for k in range(3):                  # a scroll into the page: quick frames
                img = render.canvas(w, h)
                img.putpixel((0, 0), (1, 0, 0))
                yield img, 0.02
            img = render.canvas(w, h)
            img.putpixel((0, 0), (2, 0, 0))
            yield img, 1.0


class Board:
    key, name = "nhl", "NHL"


calls = []
log = []


def fake_spot(just_shown="", matchday=False, cut_in=False):
    calls.append((len(log), just_shown, cut_in))
    log.append(("cut in", just_shown))
    return True


app._director_spot = fake_spot
real_show = app.display.show


def show(img):
    px = img.convert("RGB").getpixel((0, 0))[0] if img is not None else 0
    if px in (1, 2):
        log.append(("scroll", "page")[px - 1])
    return real_show(img)


app.display.show = show
app._now = ("board", Board())
app.current = "NHL"
import time  # noqa: E402
app.wake.wait = lambda t: False if time.sleep(min(t, 0.01)) is None else False
app.play([Pages(log)])
order = [x if isinstance(x, str) else x[0] for x in log]
check("asked only after a page has had its time, never mid-scroll: %s" % order,
      all(c[2] for c in calls) and order[0] == "scroll"
      and all(order[i - 1] == "page" for i, x in enumerate(order) if x == "cut in"))
check("...between pages, not after the last (the rotation's own gap comes then): %d" % len(calls), len(calls) == 2)
check("...with the board's own competition, so its games aren't shown twice", all(c[1] == "nhl" for c in calls))
check("the board carries on afterwards: every page shown", order.count("page") == 3)
check("the board's place is kept (still the NHL, in the rotation)", app._now[0] == "board" and app.current == "NHL")
calls.clear()
log.clear()
app._now = ("live", None)
app.play([Pages(log)])
check("not during your live game (it has its own breaks)", not calls)
calls.clear()
log.clear()
app._now = ("board", Board())
app.CUT_IN_EVERY = 3600.0
app.__dict__.pop("_cut_asked", None)
app.play([Pages(log)])
check("at most once per CUT_IN_EVERY (%d)" % len(calls), len(calls) == 1)
print("\n" + ("All good" if not bad else "%d FAILED" % len(bad)))
sys.exit(1 if bad else 0)
