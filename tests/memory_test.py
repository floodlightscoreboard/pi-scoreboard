#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Memory over weeks (the 72-hour run, 8-11 Nov 2026: +27% in the first day and still creeping):
answers nobody asks for any more are dropped from memory after 45 minutes (6 hours until 2026.11.16.2) (every day's fixtures for
every league, and every match page, used to stay for good), and the live event engine forgets
games after two days (it always did).

    python3 tests/memory_test.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import net  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


clock = [1000.0]
real_mono = time.monotonic
time.monotonic = lambda: clock[0]
try:
    h = net.Http()
    h.override = lambda key: {"events": [{"id": key, "pad": "x" * 2000}]}
    BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"
    held = []
    for day in range(30):                         # a month: each day the board reads today and the next week,
        for hour in range(0, 24, 2):              # and today's list every couple of hours
            clock[0] += 7200
            for d in range(day, day + 8):
                h.get_json(BASE, ttl=900, params={"dates": "202611%02d" % (1 + d % 30), "n": str(d)})
            h.get_json(BASE.replace("scoreboard", "standings"), ttl=1800)
        held.append(h.held())
    check("a month of daily fixtures: answers held in memory stay level (%s ... %s), not growing (%d keys asked for)"
          % (held[:3], held[-3:], 30 * 8 + 1), max(held[-10:]) <= max(held[2:5]) + 2)
    h2 = net.Http()
    h2.override = h.override
    for i in range(50):
        h2.get_json(BASE, ttl=60, params={"dates": str(i)})
    clock[0] += net.IDLE_KEEP * 0.5                                    # (45 minutes since 2026.11.16.2; it was 6 hours)
    h2.get_json(BASE, ttl=60, params={"dates": "7"})                   # still in use
    keep = h2.peek(BASE, {"dates": "8"})                                # read without a request: in use too
    clock[0] += net.IDLE_KEEP * 0.67
    h2.get_json(BASE, ttl=60, params={"dates": "x"})                   # (a request triggers the tidy)
    check("after the keep time only what was asked for within it stays: %d held" % h2.held(), h2.held() == 3)
    check("...the peeked one among them", keep is not None and h2.peek(BASE, {"dates": "8"}) is not None)
finally:
    time.monotonic = real_mono

# the event engine already forgets games after two days (hourly, run_forever)
from scoreboard.events import EventEngine  # noqa: E402
ev = EventEngine.__new__(EventEngine)
import threading  # noqa: E402
ev.lock = threading.RLock()
now = time.time()
ev._seen = {"old": {"state": "post", "t": now - 50 * 3600}, "recent": {"state": "post", "t": now - 3600}}
ev.forget()
check("the event engine forgets games after two days (kept: %s)" % sorted(ev._seen), sorted(ev._seen) == ["recent"])
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
