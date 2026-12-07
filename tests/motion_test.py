#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Score roll, touchline flare and the floodlight sweep (strategy step 2.5),
with made-up frames (no network). Saves preview pictures if given a folder.

    python3 tests/motion_test.py [out_dir]
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from PIL import Image  # noqa: E402

from scoreboard import cards, design, render  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


cards._ROLLS.clear()
check("first sight: no roll", cards.roll_state("g", ("7", "0"), 0.0) is None)
check("same score next frame: no roll", cards.roll_state("g", ("7", "0"), 0.5) is None)
r = cards.roll_state("g", ("7", "3"), 1.0)
check("score changes: roll starts from the old score", r and r["from"] == ("7", "0") and r["age"] == 0)
r = cards.roll_state("g", ("7", "3"), 1.3)
check("...still rolling 0.3 s later", r and abs(r["age"] - 0.3) < 1e-9)
check("...flare over after 1.2 s", cards.roll_state("g", ("7", "3"), 2.5) is None)
cards.roll_state("g", ("7", "3"), 9.0)
r = cards.roll_state("g", ("14", "3"), 0.0)
check("a new scene showing a new score rolls from the start", r and r["from"] == ("7", "3"))
check("a new scene with no change: no roll", cards.roll_state("h", ("1", "1"), 3.0) is None and
      cards.roll_state("h", ("1", "1"), 0.0) is None)

W, H = 128, 32
frames = []
for age in [i * 0.06 for i in range(8)] + [0.6, 1.0]:
    img = render.canvas(W, H)
    roll = {"from": ("1", "0"), "age": age}
    cards.score_roll(img, 8, "2", "0", design.c("YOU"), design.c("INK"), roll)
    design.touchlines(img, (220, 40, 40), (240, 240, 240))
    cards.flare(img, "left", (220, 40, 40), roll)
    frames.append(img)
end = render.canvas(W, H)
cards.score_pair(end, 8, "2", "0", design.c("YOU"), design.c("INK"))
check("the roll ends on the plain new score", frames[-1].crop((2, 8, 126, 24)).tobytes() ==
      end.crop((2, 8, 126, 24)).tobytes())
check("mid-roll differs from both ends", frames[3].tobytes() != frames[0].tobytes() and
      frames[3].crop((2, 8, 126, 24)).tobytes() != end.crop((2, 8, 126, 24)).tobytes())
check("flare: left touchline 2 dots wide and brighter", frames[0].getpixel((1, 5)) != (0, 0, 0) and
      sum(frames[0].getpixel((0, 5))) > sum((220, 40, 40)))

old = render.canvas(W, H)
design.text(old, 10, 10, "OLD BOARD", "data_bold", design.c("INK"))
new = render.canvas(W, H)
design.text(new, 10, 10, "NEW BOARD", "data_bold", design.c("LIVE"))
sw = design.sweep_frames(old, new)
check("sweep: 9 frames ending on the new board", len(sw) == 9 and sw[-1].tobytes() == new.convert("RGB").tobytes())
check("sweep: halfway shows the new board on the left, the old on the right",
      sw[3].crop((0, 0, 40, H)).tobytes() == new.crop((0, 0, 40, H)).tobytes() and
      sw[3].crop((90, 0, W, H)).tobytes() == old.crop((90, 0, W, H)).tobytes())
t0 = time.perf_counter()
for _ in range(50):
    design.sweep_frames(old, new)
ms = (time.perf_counter() - t0) / 50 / 9 * 1000
check("sweep is cheap (%.2f ms a frame here)" % ms, ms < 5)

if len(sys.argv) > 1:
    import matchday_demo as md
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    md.save([(f, 0.06) for f in frames] + [(f, 0.035) for f in sw], out, "motion", [0, 2, 4, 9, 12, 14])
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
