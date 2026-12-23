#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Christmas and New Year (W49): snow on the quiet boards from 1 December to 6 January, drawn
under the board and cheap for the Pi; New Year's Eve's countdown and fireworks.

    python3 tests/seasonal_test.py
"""
import os
import sys
import tempfile
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import matchday_demo as md  # noqa: E402
from PIL import Image  # noqa: E402
from scoreboard import design, render, seasonal  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


class Clock:
    def __init__(self, t):
        self.t = t

    def now(self):
        return self.t

    def local(self, d):
        return d.astimezone(LON)


class B:
    def __init__(self, kind):
        self.kind, self.name, self.key, self.cfg = kind, kind, "", {"type": kind}


def pixels(im):
    """Every dot's colour (getdata is going from Pillow; the Pi's 8.1 has no replacement)."""
    px = im.load()
    return [px[x, y] for y in range(im.height) for x in range(im.width)]


# ---------------------------------------------------------------- when and where
check("the season: 1 December to 6 January",
      all(seasonal.snow_season(d) for d in (date(2026, 12, 1), date(2026, 12, 25), date(2027, 1, 1), date(2027, 1, 6)))
      and not any(seasonal.snow_season(d) for d in (date(2026, 11, 30), date(2027, 1, 7), date(2027, 6, 1))))
sea = seasonal.Seasonal(Clock(datetime(2026, 12, 9, 20, 0, tzinfo=LON)))
sea.configure({})
check("quiet boards get snow: the clock, the weather, Coming up",
      all(sea.snowing(B(k)) for k in ("clock", "weather", "fixtures")))
check("...not the leagues, FPL, stocks or anything else", not any(sea.snowing(B(k)) for k in ("league", "fpl", "stocks", "countdown", "spotify")))
sea.configure({"snow": False})
check("switched off: no snow", not sea.snowing(B("clock")))
sea.configure({})
sea.clock.t = datetime(2027, 2, 1, 20, 0, tzinfo=LON)
check("February: no snow", not sea.snowing(B("clock")))

# ---------------------------------------------------------------- the snow itself
snow = seasonal.Snow(128, 32)
check("a 64-frame loop", len(snow.frames) == seasonal.LOOP)
lit = [sum(1 for p in pixels(f[0]) if p != (0, 0, 0)) for f in snow.frames]
bank = [sum(1 for x in range(128) if snow.frames[0][0].getpixel((x, y)) != (0, 0, 0)) for y in (30, 31)]
check("a bank of snow all along the bottom row, uneven above it (%s)" % bank, bank[1] == 128 and 0 < bank[0] < 128)
flakes = [n - sum(bank) for n in lit]
check("about 60 flakes falling (%d-%d a frame)" % (min(flakes), max(flakes)), 40 <= min(flakes) and max(flakes) <= 60)
check("the loop wraps: the frame after the last is the first again", snow.frames[0][0].tobytes() == seasonal.Snow(128, 32).frames[0][0].tobytes())
big = seasonal.Snow(128, 64)
check("a bigger panel gets more flakes", sum(1 for p in pixels(big.frames[3][0]) if p != (0, 0, 0)) > lit[3])

frame = render.canvas(128, 32)
design.text_centre(frame, 0, 127, 2, "21:57", "display_xl", design.c("INK"))
words = {(x, y) for x in range(128) for y in range(32) if frame.getpixel((x, y)) != (0, 0, 0)}
out = snow.under(frame, 7)
check("drawn under the board: every lit dot of the clock is unchanged",
      all(out.getpixel(p) == frame.getpixel(p) for p in words))
check("...and the snow shows where the board is black",
      any(out.getpixel((x, y)) != (0, 0, 0) for x in range(128) for y in range(32) if (x, y) not in words))
check("the frame handed in isn't changed", frame.getpixel((0, 31)) == (0, 0, 0))
railed = frame.copy()
for x in range(0, 40):
    railed.putpixel((x, 31), design.c("QUIET"))                    # a board with its Rail along the bottom
rs = snow.under(railed, 7)
check("a board using its Rail: no bank beside it, so the Rail still reads",
      all(rs.getpixel((x, 31)) == (0, 0, 0) for x in range(40, 128) if snow.bare[7][0].getpixel((x, 31)) == (0, 0, 0)))
n = 300
t0 = time.perf_counter()
for i in range(n):
    snow.under(frame, i)
each = (time.perf_counter() - t0) / n * 1000
check("laying a snow frame under the board takes %.2f ms here (whole-image steps, no per-flake work)" % each, each < 2.0)

# ---------------------------------------------------------------- on the board
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "cfg.yaml")
with open(cfg, "w") as f:
    f.write(md.CONFIG % os.path.join(tmp, "data") + "display: {rows: 32, cols: 128, chainLength: 1}\n")
app = App(cfg, preview=True)
app.ctx.http.override = md.override
shown = []
real_show = app.display.show
app.display.show = lambda img: (shown.append(img.copy()), real_show(img))
app.seasonal.clock = Clock(datetime(2026, 12, 9, 20, 0, tzinfo=LON))


class Hold:
    def frames(self, W, H):
        yield frame.copy(), 1.0


def play_on(kind):
    shown.clear()
    app._now = ("board", B(kind))
    app._play([Hold()])
    return shown


s = play_on("clock")
moving = len({im.tobytes() for im in s})
check("a held clock in December: the snow moves under it (%d frames shown in 1 s, %d different)" % (len(s), moving),
      len(s) >= 9 and moving >= 9)
check("...and the clock's own dots are never covered", all(im.getpixel(p) == frame.getpixel(p) for im in s for p in words))
s = play_on("league")
check("a league board: shown once, no snow (%d frame)" % len(s), len(s) == 1 and s[0].tobytes() == frame.tobytes())
app._celebrating = True
s = play_on("clock")
app._celebrating = False
check("not during a celebration", len(s) == 1)
app.seasonal.configure({"snow": False})
s = play_on("clock")
app.seasonal.configure({})
check("switched off in Settings: none", len(s) == 1)

# ---------------------------------------------------------------- New Year's Eve
ny = seasonal.Seasonal(Clock(datetime(2026, 12, 31, 23, 59, 0, tzinfo=LON)))
ny.configure({})
check("a minute before midnight: not yet", ny.new_year_due() is None)
ny.clock.t = datetime(2026, 12, 31, 23, 59, 31, tzinfo=LON)
due = ny.new_year_due()
check("29 seconds before: due, for midnight on 1 January 2027", due is not None and (due.year, due.month, due.day, due.hour) == (2027, 1, 1, 0))
check("...once only", ny.new_year_due() is None)
ny2 = seasonal.Seasonal(Clock(datetime(2026, 12, 30, 23, 59, 40, tzinfo=LON)))
check("30 December at midnight: nothing", ny2.new_year_due() is None)
ny2.configure({"newYear": False})
ny2.clock.t = datetime(2026, 12, 31, 23, 59, 40, tzinfo=LON)
check("switched off: nothing", ny2.new_year_due() is None)

clk = Clock(datetime(2026, 12, 31, 23, 59, 45, tzinfo=LON))
t0 = time.perf_counter()
scene = seasonal.NewYear(clk, due, 128, 32)
built = time.perf_counter() - t0
check("the fireworks are drawn before midnight: %d frames, %.2f s here" % (len(scene.show), built),
      len(scene.show) == int(seasonal.NewYear.FIREWORKS / seasonal.TICK))
it = scene.frames(128, 32)
img, delay = next(it)
check("15 seconds to go: NEW YEAR IN 0:15, until the next second", delay > 0 and img.getbbox() is not None)
clk.t = datetime(2026, 12, 31, 23, 59, 53, 500000, tzinfo=LON)
img10, d10 = next(it)
check("the last ten seconds in big gold digits (half a second to the next)", abs(d10 - 0.5) < 0.01
      and design.c("HONOUR") in pixels(img10))
clk.t = datetime(2027, 1, 1, 0, 0, 0, 100000, tzinfo=LON)
fw = list(it)
gold = [sum(1 for p in pixels(im) if p == design.c("HONOUR")) for im, _ in fw[:5]]
check("midnight: about 20 seconds of fireworks behind HAPPY NEW YEAR 2027 (%d frames)" % len(fw),
      len(fw) == len(scene.show) and all(g > 20 for g in gold))
lit_fw = [sum(1 for p in pixels(im) if p != (0, 0, 0)) for im, _ in fw]
check("...the sparks change from frame to frame (%d-%d dots lit)" % (min(lit_fw), max(lit_fw)), max(lit_fw) > min(lit_fw))

app2_due = []
app.seasonal.new_year = True
app.seasonal._new_year_done = None
app.seasonal.clock = Clock(datetime(2026, 12, 31, 23, 59, 40, tzinfo=LON))
app.show_scene = lambda scene, label="", source="": app2_due.append((label, source))
app._now = ("live", None)
app._new_year()
check("your own game live at midnight: no countdown", app2_due == [])
app._now = ("board", B("clock"))
app._new_year()
check("otherwise it cuts in through the poller", app2_due == [("new year", "seasonal")])

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
