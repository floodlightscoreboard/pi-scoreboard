#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The tools for the panel checks (audit P0.6): the transition test times every frame of
the board-to-board sweep and reports it on Health; test card N shows the night colour
pairs at night brightness, then at the Ember clock's, and puts the brightness back.

    python3 tests/panelcheck_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import matchday_demo as md  # noqa: E402
from scoreboard import design, health, testcards  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "cfg.yaml")
with open(cfg, "w") as f:
    f.write(md.CONFIG % os.path.join(tmp, "data") + "display: {rows: 32, cols: 128, chainLength: 1, nightBrightness: 30}\n"
            "ember: {brightness: 8}\n")
app = App(cfg, preview=True)
app.ctx.http.override = md.override
design.set_style("floodlight")
W, H = app.display.width, app.display.height

# ---------------------------------------------------------------- the transition test
shown = []
real_show = app.display.show
app.display.show = lambda img: (shown.append(img), real_show(img))
app.display.show(testcards.t1_page(W, H, 0))
before = app.sweep_pacing.runs
app.play([testcards.transition_test_scene(app, sweeps=8, hold=0.05)])
t = getattr(app, "sweep_test", None)
check("the transition test runs 8 sweeps through the rotation's own sweep (%d frames shown)" % len(shown),
      app.sweep_pacing.runs - before == 8 and len(shown) >= 8 * 8)
check("...and every sweep frame is timed: %s" % t, t and t["runs"] == 8 and t["frames"] >= 50
      and t["on_time_pct"] is not None and t["worst_ms"] >= 30)
check("...the test's own meter is gone afterwards", app.sweep_meters == [])
sm = health.panel_check(app)
check("Health has the sweeps since start and the last test", sm["sweeps"]["runs"] >= 8 and sm["sweep_test"] is t)
r = {"sources": [], "events": {}, "temp_c": 40, "smooth": {"pacing": {}, "sweeps": {"on_time_pct": 82.0}}}
check("jerky transitions reach the headline: %r" % health.headline(r)["text"],
      health.headline(r)["text"] == "Transitions are jerky (82.0% of frames on time)")

# ---------------------------------------------------------------- test card N
levels = []
day = app.display.brightness
scene = testcards.night_pairs_scene(app, each=0.2)
for img, d in scene.frames(W, H):
    levels.append((app.display.brightness, design.mode()))
check("N runs at night brightness, then at the Ember clock's, in the night palette (%s)" % sorted(set(levels)),
      (30, "night") in levels and (8, "night") in levels and levels[0][0] == 30 and levels[-1][0] == 8)
check("...and the board's own brightness comes back afterwards (%d)" % app.display.brightness,
      app.display.brightness == day or app._auto_bright is not None)
design.set_mode("night")
img = testcards.night_pairs_card(W, H, "35%")
px = {img.getpixel((x, y))[:3] for x in range(W) for y in range(H)}
want = {n: design.c(n) for n in ("YOU", "CARD_TIME", "HONOUR", "LIVE", "INK", "RIVAL", "QUIET", "RULE")}
check("every pair's colours are on the card (%s)" % ", ".join(n for n, c in want.items() if c in px),
      all(c in px for c in want.values()))
design.set_mode("day")
check("N is on the test card list", testcards.CARDS.get("n") == "Night pairs")
levels = []
for img, d in testcards.night_pairs_scene(app, each=0.2, draw=testcards.timer_options_card).frames(W, H):
    levels.append(app.display.brightness)
opts = testcards.timer_options()
check("NA: the sin-bin timer options at both brightnesses (%s), the full amber first, then darker ones (%s)" % (
      sorted(set(levels)), [o[2] for o in opts]), set(levels) == {30, 8} and opts[0][2] == design.c("CARD")
      and sum(opts[2][2]) < sum(opts[1][2]) < sum(opts[0][2]) and testcards.CARDS.get("na"))
design.set_mode("night")
opts = testcards.timer_options()
check("the chosen timer colour is NA's option 3, 65%% of the amber, in use on the N card (%s)" % (design.c("CARD_TIME"),),
      design.c("CARD_TIME") == opts[2][2] and design.c("CARD_TIME") in
      {testcards.night_pairs_card(W, H, "35%").getpixel((x, y))[:3] for x in range(30) for y in range(20, 28)})
design.set_mode("day")
check("...and in the day palette too (%s)" % (design.c("CARD_TIME"),),
      design.c("CARD_TIME") == tuple(int(round(v * 0.65)) for v in design.c("CARD")))

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
