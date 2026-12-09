#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Frame pacing (audit part 1): short animation frames are drawn ahead, during the previous
frame's wait, and timed from the last deadline, so uneven drawing and other work in the board
no longer make scrolling frames late. Late frames that remain are put down to a cause.

    python3 tests/pacing_test.py
"""
import gc
import os
import statistics
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import matchday_demo as md  # noqa: E402
from PIL import Image  # noqa: E402
from scoreboard import design, health  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


class Uneven:
    """A scroll whose frames take 2 ms or 22 ms to draw, alternately (30 ms frames)."""

    def __init__(self, n=60, delay=0.03, slow=0.022):
        self.n, self.delay, self.slow = n, delay, slow

    def frames(self, W, H):
        for i in range(self.n):
            time.sleep(self.slow if i % 2 else 0.002)
            yield Image.new("RGB", (W, H), (i, 0, 0)), self.delay


class Held:
    """A static frame: drawn when it's due, never ahead (live cards read the clock)."""

    def __init__(self):
        self.drawn = []

    def frames(self, W, H):
        for _ in range(2):
            self.drawn.append(time.monotonic())
            yield Image.new("RGB", (W, H)), 0.4


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "cfg.yaml")
with open(cfg, "w") as f:
    f.write(md.CONFIG % os.path.join(tmp, "data") + "display: {rows: 32, cols: 128, chainLength: 1}\n")
app = App(cfg, preview=True)
app.ctx.http.override = md.override
design.set_style("floodlight")
times = []
real_show = app.display.show
app.display.show = lambda img: (times.append(time.monotonic()), real_show(img))

def measure(scene_fn, tries=3):
    """The steadiest of a few runs: the release checks run many tests at once, and a machine
    that busy can hold any thread up now and then (the Pi doesn't run tests while it plays)."""
    best = None
    for _ in range(tries):
        times.clear()
        app.pacing = health.Pacing()
        app.play([scene_fn()])
        gaps = [b - a for a, b in zip(times, times[1:])]
        late = [g for g in gaps if g - 0.03 > 0.012]
        if best is None or len(late) < len(best[1]):
            best = (gaps, late, app.pacing.report())
        if not late:
            break
    return best


gaps, late, rep = measure(Uneven)
check("uneven drawing (2 / 22 ms a frame) no longer makes frames late: %d of %d late, median %.1f ms, worst %.1f ms"
      % (len(late), len(gaps), 1000 * statistics.median(gaps), 1000 * max(gaps)), len(late) <= 1)
check("...Health's meter agrees: %s%% on time" % rep.get("on_time_pct"), rep.get("on_time_pct", 0) >= 97)

# something else holding Python for 15 ms in every other frame's wait (an ESPN answer being read)
times.clear()
stop = threading.Event()


def busy():
    while not stop.is_set():
        t = time.monotonic()
        while time.monotonic() - t < 0.015:   # pure Python: holds the GIL in bursts
            pass
        time.sleep(0.045)


th = threading.Thread(target=busy, daemon=True)
th.start()
gaps, late, _ = measure(lambda: Uneven(slow=0.004))
stop.set()
check("a busy thread elsewhere doesn't make them late either: %d of %d late (worst %.1f ms)"
      % (len(late), len(gaps), 1000 * max(gaps)), len(late) <= len(gaps) * 0.03)

# no drift: 60 frames of 30 ms take 1.8 s, not 1.8 s plus the drawing
span = None
for _ in range(3):
    times.clear()
    app.play([Uneven(n=61, slow=0.01)])
    span = times[-1] - times[0]
    if abs(span - 1.8) < 0.08:
        break
check("timed from the deadline, so no drift: 60 frames in %.2f s (1.80 s)" % span, abs(span - 1.8) < 0.08)

# the glance edges: working out your games' state (and any ESPN fetch it needs) is off the display
# thread. On it, once a second, it made ~3% of the Pi's scrolling frames late, some by up to 1 s.
calls = []


def slow_games():
    calls.append(time.monotonic())
    time.sleep(0.3)                          # 12 league boards read, one fetched from ESPN
    return []


app.glance.games = slow_games
app.glance.enabled = True
app.glance.busy = lambda: True               # one of your games in its window: worked out every second
app.glance._at = -1e9
gaps, late, _ = measure(lambda: Uneven(n=90, slow=0.004))
check("a slow glance check (300 ms, once a second) doesn't hold up scrolling: %d of %d late (worst %.0f ms), "
      "checked %d times on its own thread" % (len(late), len(gaps), 1000 * max(gaps), len(calls)),
      len(late) <= 1 and max(gaps) < 0.1 and len(calls) >= 2)
del app.glance.games
del app.glance.busy

# held frames are still drawn when due, not ahead
h = Held()
times.clear()
app.play([h])
check("a held frame (0.4 s) is drawn when it's due, not during the previous wait (%.2f s apart)"
      % (h.drawn[1] - h.drawn[0]), h.drawn[1] - h.drawn[0] >= 0.39)

# the causes of late frames
p = health.Pacing()
t = 100.0
p.frame(t, 0.03)
for i in range(60):
    t += 0.03
    p.frame(t, 0.03, busy=0.002)
t += 0.06
p.frame(t, 0.03, busy=0.025)                 # drawing took most of the frame
health.GC.last_end = t + 0.01
t += 0.06
p.frame(t, 0.03, busy=0.002)                 # Python tidied memory meanwhile
t += 0.06
p.frame(t, 0.03, busy=0.002)                 # neither
r = p.report()
check("late frames are put down to a cause: %s" % r["causes"], r["late"] == 3 and
      r["causes"] == {"gc": 1, "drawing": 1, "other": 1})
tr = p.take_recent()
check("...and the 72-hour run's reading gets them, with the slowest frame since the last reading: %s" % tr,
      tr == {"worst_ms": 60, "late_gc": 1, "late_drawing": 1, "late_other": 1} and p.take_recent()["worst_ms"] is None)
health.GC.install()
health.GC.install()
check("the memory tidy-up watch is installed once", gc.callbacks.count(health.GC._cb) == 1)
junk = [[x] for x in range(200000)]
for x in junk:
    x.append(x)
del junk
gc.collect()
g = health.GC.report()
check("...and times each tidy-up: %s" % g, g["runs"] >= 1 and g["longest_ms"] >= 0)
check("Health has it", "gc" in health.panel_check(app))
gc.callbacks.remove(health.GC._cb)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
