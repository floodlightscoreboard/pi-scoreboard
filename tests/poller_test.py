#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The poller's round does all its jobs, whatever the kick-off store does.

2026.12.10.1 to 2026.12.12.1 had the live event engine, the recorder, FPL live points, the
Almanac catch-up and the results tables indented under the kick-off store's `except`, so they ran
only when saving the kick-offs failed (found 10 Dec 2026). This keeps it from coming back.

    python3 tests/poller_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import live_demo as ld  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


class Count:
    def __init__(self, fail=False):
        self.n, self.fail = 0, fail

    def __call__(self, *a, **k):
        self.n += 1
        if self.fail:
            raise OSError("disk full")


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write(ld.CONFIG % (os.path.join(tmp, "d"), "4s"))
app = App(cfg, preview=True)
app.ctx.http.override = ld.override
app.screen_on = lambda: True

polls, recs, saves, steps = Count(), Count(), Count(), Count()
app.ctx.events.poll = polls
app.ctx.recorder.poll = recs
app.ctx.kickoffs.save = saves
app.ctx.results.step = steps
app._watch_once(0.0, 0.0)
check("the live event engine polled", polls.n == 1)
check("the recorder polled", recs.n == 1)
check("the results tables stepped", steps.n == 1)
check("the kick-offs saved", saves.n == 1)

app.ctx.kickoffs.save = Count(fail=True)
app._watch_once(0.0, 0.0)
check("saving the kick-offs failing doesn't stop the rest", polls.n == 2 and recs.n == 2 and steps.n == 2)

app.screen_on = lambda: False
app._watch_once(0.0, 0.0)
check("screen off: the live work rests, the kick-offs still saved", polls.n == 2 and saves.n == 1)

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
