#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Showcase mode (W163): the one-minute reel with made-up clubs.

    python3 tests/showcase_test.py

Runs with and without the Premium pack (run_all --both): with it, the Premium moments are in, each
run of them opened by the PREMIUM sting and marked by the gold top line; without it, they're left out.
"""
import os
import sys
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
from scoreboard import cards, design, premium, render, showcase  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def pixels(img):
    return list(img.convert("RGB").getdata()) if False else [img.getpixel((x, y)) for y in range(img.height)
                                                               for x in range(img.width)]


ASKED = []


def override(key):
    ASKED.append(key)
    if "/scoreboard" in key or "/summary" in key:
        return {"events": []}
    return demo.override(key)


def make_app(cols=128, rows=32):
    tmp = tempfile.mkdtemp()
    p = os.path.join(tmp, "c.yaml")
    open(p, "w").write("timezone: Europe/London\ndisplay: {rows: %d, cols: %d, chainLength: 1}\ndataDir: %s\n"
                       "boards:\n  - {type: clock}\n" % (rows, cols, os.path.join(tmp, "d")))
    app = App(p, preview=True)
    app.ctx.http.override = override
    app.ctx.clock.freeze(datetime(2026, 12, 19, 14, 56, tzinfo=ZoneInfo("Europe/London")))
    return app


pack = premium.installed()
print("(with the Premium pack)" if pack else "(without the Premium pack)")
app = make_app()
notes = []
app.ctx.season = type("Notes", (), {"note": lambda self, ev: notes.append(ev)})()

import logging  # noqa: E402
left_out = []


class Grab(logging.Handler):
    def emit(self, r):
        if "left out" in r.getMessage():
            left_out.append(r.getMessage())


logging.getLogger("scoreboard.showcase").addHandler(Grab())
ASKED.clear()
fr = list(showcase.frames(app, countdown_first=False))
secs = sum(d for _, d in fr)
check("every moment drew (%s)" % (left_out or "none left out"), not left_out)
if pack:
    check("with the pack, about a minute (%.1f s)" % secs, 56.0 <= secs <= 62.0)
else:
    check("without the pack, shorter (%.1f s)" % secs, 20.0 <= secs <= 45.0)
check("every frame is the panel's size", all(im.size == (128, 32) for im, _ in fr))
asked = [k for k in ASKED if "standings" in k or "/summary" in k or "/scoreboard" in k]
check("the made-up games ask nothing of ESPN (%s)" % asked[:2], not asked)
check("nothing is noted for the season reel", not notes)
gold = design.c("HONOUR")
top_gold = [all(im.getpixel((x, 0)) != (0, 0, 0) for x in range(0, 128, 9)) and gold in
            [im.getpixel((x, 0)) for x in range(128)] for im, _ in fr]
stings = [i for i, (im, _) in enumerate(fr) if gold in pixels(im.crop((30, 10, 98, 22)))
          and not any(im.getpixel((x, 0)) != (0, 0, 0) for x in range(128))]
if pack:
    check("Premium moments have the gold line along the top", sum(top_gold) > 100)
    check("...and the PREMIUM sting opens each run of them (%d sting frames)" % len(stings), len(stings) >= 6 * 5)
else:
    check("no gold line without the pack", not any(top_gold))
last = fr[-1][0]
check("it ends on the end card: a QR code on the left", len(set(pixels(last.crop((2, 2, 30, 30))))) == 2)
check("...and FLOODLIGHT beside it", design.c("YOU") in pixels(last.crop((34, 0, 128, 9))))

# the countdown first, for filming
fr2 = list(showcase.reel(app, countdown=True).frames(128, 32))
check("Play once: 3, 2, 1 first (%.1f s more)" % (sum(d for _, d in fr2) - secs),
      2.5 <= sum(d for _, d in fr2) - secs <= 4.0)
loop = showcase.looped(app).frames(128, 32)
n = sum(1 for _ in zip(range(len(fr) + 50), loop))
check("Loop: carries on past the end", n == len(fr) + 50)

# made up: none of the board's real stand-ins' names
texts = {t.name for t in showcase._world()["teams"]} | {t.name for t in showcase._world()["nfl"]}
check("the clubs are the made-up ones", texts == {"Harbour City", "Ironbridge", "Fenwick Rovers", "Calder Vale",
                                                  "Ashford Town", "Morland", "Riverport Comets",
                                                  "Granite Bay Pioneers"})
check("the competitions are made up", showcase._world()["foot"].name == "Floodlight League")
check("the full time says UP TO 2ND without a table", cards.table_note(app.ctx, None, type(
    "G", (), {"id": "showcase-live3"})(), None) == "UP TO 2ND")

# a smaller panel: nothing breaks
left_out.clear()
small = make_app(64, 32)
fr3 = list(showcase.frames(small, countdown_first=False))
check("64x32: it plays (%d frames, %.1f s; %d moments left out)" % (len(fr3), sum(d for _, d in fr3), len(left_out)),
      len(fr3) > 100 and all(im.size == (64, 32) for im, _ in fr3))

# nothing goes over it on the panel
app._clean = True
img = render.canvas(128, 32)
check("while it's up: no banner", app._banner_on() is False)
check("...no dressing (Rail, glance edges, corner bug)", app._dress(img) is img)
check("...no retro look", app._look_frame(img) is img)
check("...no Director cut-in", app._cut_in({"shown": True}, 5.0) is False)
app._clean = False
app.show_scene(showcase.reel(app), "showcase", "showcase")
check("show_scene keeps it for the next frame", app._message and app._message[3] == "showcase")
app._message = None

src = open(os.path.join(os.path.dirname(HERE), "scoreboard", "home_page.py"), encoding="utf-8").read()
check("Home › More has Play once and Loop", "doShowcase(false)" in src and "doShowcase(true)" in src)

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
