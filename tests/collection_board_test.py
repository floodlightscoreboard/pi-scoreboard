#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The collection, the mascot and the match's extras on the board's side (23 Dec 2026): every switch Premium, off by
default, and harmless without the pack, even when the settings ask for it. Made-up clubs.

    python3 tests/collection_board_test.py
"""
import os
import sys
import tempfile
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import home, premium, settings, testcards, web  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


KEYS = ("stickers", "scrapbook", "yearInSport", "scorerFacts", "tableShuffle", "tifo", "tifoAlways", "tifoMessage", "breakingNews")
check("every switch is Premium", all(settings.premium_of(("matchDay", k)) for k in KEYS) and settings.premium_of(("display", "mascot")))
fields = {tuple(f[0]): f[3] for _, fs in settings.SECTIONS for f in fs}
check("...in Setup, and off to start with", all(not fields[("matchDay", k)].get("default") for k in KEYS)
      and fields[("display", "mascot")]["default"] == "none")
check("the page and its pictures are the pack's", all(web.premium_route(p) == "collection" for p in (
    "/collection", "/api/collection", "/api/collection/remove", "/clip.gif", "/clip.png", "/year.png")))
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1, mascot: owl}\ndataDir: %s\n"
                     "almanac: {catchUpDays: 0}\nmatchDay: {%s}\nboards:\n  - {type: clock}\n"
                     % (os.path.join(tmp, "d"), ", ".join("%s: true" % k for k in KEYS if k != "tifoMessage")))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
PACK = premium.module("stickers") is not None
check("switched on: only with the pack", bool(app.ctx.matchday.stickers) == PACK and (app.ctx.mascot is not None) == PACK)
seen = []
app.play = lambda scenes, **k: seen.append(sum(1 for s in scenes for _ in s.frames(128, 32)))
app.ctx.celebrations.test("rugby_try", "Harbour Hornets")
app._celebrate()
check("a celebration plays as ever", len(seen) == 1 and seen[0] > 20)
app._extras_tick()
clock = app.boards[0]
app._now = ("board", clock)
app._under_scene(128, 32)
check("the clock draws", next(iter(clock.safe_scenes()[0].frames(128, 32)))[0].size == (128, 32))
check("nothing due on a quiet day", not app._breaking_due())
check("Home's data has a place for it", "share" in home.info(app) and (PACK or home.info(app)["share"] is None))
n = sum(1 for _ in testcards.scene(NS(ctx=app.ctx, display=NS(width=128, height=32)), "t13").frames(128, 32))
check("test card T13: %s" % ("plays" if PACK else "says it needs the pack"), n > (900 if PACK else 0))
print("all good" if good else "PROBLEMS")
os._exit(0 if good else 1)
