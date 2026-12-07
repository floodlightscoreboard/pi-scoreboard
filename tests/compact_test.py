#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The compact family (sizes step 3) on the demo data, no panel needed: a single 64x32
panel gets the Floodlight compact designs (not the Classic fallback), your team is in
yellow, spoiler mode hides scores, and the 128-wide designs don't change.

    python3 tests/compact_test.py
"""
import os
import shutil
import sys
import tempfile
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import redesign_demo as rd  # noqa: E402
from scoreboard import compact, design  # noqa: E402
from scoreboard.scenes import Static  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


design.set_style("floodlight")
check("compact only below 128 wide, in Floodlight", compact.on(64) and compact.on(96) and not compact.on(128)
      and not compact.on(256) and not compact.on(32))
design.set_style("classic")
check("...and not in the Classic style", not compact.on(64))
design.set_style("floodlight")


def make_app(w, h):
    from scoreboard.app import App
    tmp = tempfile.mkdtemp()
    cfg = os.path.join(tmp, "cfg.yaml")
    with open(cfg, "w") as f:
        f.write(rd.CONFIG.replace("display: {rows: 32, cols: 128, chainLength: 1}",
                                  "display: {rows: %d, cols: %d, chainLength: 1}" % (h, w)) % os.path.join(tmp, "d"))
    app = App(cfg, preview=True)
    app.ctx.http.override = rd.override
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(datetime(2026, 10, 24, 12, 40, tzinfo=ZoneInfo("Europe/London")))
    for b in app.boards:
        b.prefetch()
    return app, tmp


def statics(scenes):
    out = []
    for s in scenes:
        if isinstance(s, Static):
            out.append(s.image)
        elif hasattr(s, "scenes"):
            out += statics(s.scenes)
    return out


def colours(img):
    return {img.getpixel((x, y)) for x in range(img.width) for y in range(img.height)}


YOU, LIVE, QUIET = design.c("YOU"), design.c("LIVE"), design.c("QUIET")
app, tmp = make_app(64, 32)
try:
    board = {b.kind + ":" + str(getattr(b, "key", "")): b for b in app.boards}
    prem = next(b for b in app.boards if b.kind == "league" and b.key == "prem")
    frames = statics(prem.scenes())
    games = [f for f in frames if f.size == (64, 32)]
    check("league board: a 64x32 frame per game (%d)" % len(games), len(games) >= 4)
    check("...your team's code and score in yellow", any(YOU in colours(f) for f in games))
    check("...a live game's minute in green", any(LIVE in colours(f.crop((0, 0, 64, 7))) for f in games))
    sc = prem._standings_scene("ask")
    tf = statics([sc])
    check("table: a title frame, then four rows a frame (%d frames)" % len(tf), len(tf) >= 3 and
          all(f.size == (64, 32) for f in tf))
    check("...your team's row in yellow", any(YOU in colours(f) for f in tf[1:]))
    # spoiler mode hides your team's score
    from scoreboard.cards import _side_colour  # noqa: F401  (the same colours as the 128-wide card)
    old = type(prem).__dict__["hide_fav"]
    type(prem).hide_fav = property(lambda self: True)
    try:
        g = next(g for g in prem._filter(prem._scoreboard().games) if g.involves(prem.favs) and g.state == "post")
        img = compact.league_game(prem, g)
        check("spoiler mode: ?-? in grey, no yellow score", YOU not in colours(img.crop((15, 7, 49, 23))) and
              QUIET in colours(img.crop((15, 7, 49, 23))))
    finally:
        type(prem).hide_fav = old
    cd = next(b for b in app.boards if b.kind == "countdown")
    f = statics(cd.scenes())
    check("countdown: the compact card (days to go, the opponent's crest)", f and f[0].size == (64, 32))
    clock = next(b for b in app.boards if b.kind == "clock")
    img = next(iter(clock.scenes()[0].frames(64, 32)))[0]
    check("clock: time, date and your next game in yellow", img.size == (64, 32) and YOU in colours(img))
    fpl = next(b for b in app.boards if b.kind == "fpl")
    f = statics(fpl.scenes())
    check("FPL: the gameweek card, then mini-leagues four rows a frame (%d)" % len(f), len(f) >= 4 and
          any(YOU in colours(x) for x in f[2:]))
    lb = [b for b in app.boards if b.kind == "leaderboard"]
    for b in lb:
        f = statics(b.scenes())
        check("%s: a title frame and rows (%d frames)" % (b.key, len(f)), len(f) >= 2)
    drawn = 0
    for b in app.boards:
        try:
            scenes = b.scenes()
        except Exception as e:
            check("%s draws at 64x32 (%s)" % (b.kind, e), False)
            continue
        for s in scenes:
            for img, _d in s.frames(64, 32):
                if img.size != (64, 32):
                    check("%s draws at 64x32 (%s)" % (b.kind, img.size), False)
                drawn += 1
                break
    check("every board draws at 64x32 (%d scenes)" % drawn, drawn > 20)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# the usual 128-wide board doesn't use any of it
app, tmp = make_app(128, 32)
try:
    prem = next(b for b in app.boards if b.kind == "league" and b.key == "prem")
    frames = [img for s in prem.scenes() for img, _d in [next(iter(s.frames(128, 32)))]]
    check("128x32: the boards still draw at 128 wide", frames and all(f.width == 128 for f in frames))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# a 64x64 panel: compact boards on top, a companion below
app, tmp = make_app(64, 64)
try:
    d = app.display
    check("64x64: the boards get 64x32 and the compact designs", (d.width, d.height) == (64, 32) and
          compact.on(d.width))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
