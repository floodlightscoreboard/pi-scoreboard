#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""FPL's live points are read every minute only while a match is on (30 Nov 2026): the 72-hour report
had 150-200 late frames an hour on Sunday and Monday mornings of a live gameweek with no match playing,
against about 45 an hour on other days. From 5 minutes before a kick-off to 4 hours after it (bonus
points come about an hour after full time), or while FPL says a match is under way: every 60 s.
Otherwise every 30 minutes."""
import os
import sys
from datetime import datetime, timezone
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scoreboard.boards import fpl  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


def at(h, m=0, d=29):
    return datetime(2026, 11, d, h, m, tzinfo=timezone.utc)


FX = [{"kickoff_time": "2026-11-29T14:00:00Z", "started": False, "finished": False},
      {"kickoff_time": "2026-11-29T16:30:00Z", "started": False, "finished": False},
      {"kickoff_time": "2026-11-28T20:00:00Z", "started": True, "finished": True}]
check("Sunday 10:00, first kick-off at 14:00: not in play", not fpl.in_play(FX, at(10)))
check("13:56, four minutes before kick-off: in play", fpl.in_play(FX, at(13, 56)))
check("20:29, under 4 hours after the 16:30 kick-off: in play (bonus points)", fpl.in_play(FX, at(20, 29)))
check("20:31: not in play", not fpl.in_play(FX, at(20, 31)))
check("Monday morning after Saturday's 20:00 game: not in play", not fpl.in_play(FX[2:], at(9, 0, 30)))
late = [{"kickoff_time": "2026-11-29T09:00:00Z", "started": True, "finished": False}]
check("FPL says a match is under way (a long delay): in play", fpl.in_play(late, at(14)))
check("no fixture list to go on: in play, as before", fpl.in_play([], at(10)) and fpl.in_play(None, at(10)))

# what the board asks FPL for, and how fresh
asked = {}
boot = {"events": [{"id": 13, "is_current": True, "finished": False}], "elements": [], "teams": []}


def get(path, ttl):
    asked[path.split("/")[0] if not path.startswith("event/") else "live"] = ttl
    if path.startswith("fixtures"):
        return FX
    if path.startswith("entry/1/event"):
        return {"picks": [], "entry_history": {}}
    return {"id": 1}


for when, want in ((at(10), 1800), (at(15), 60)):
    asked.clear()
    fake = NS(team_id="1", gameweek="current", ctx=NS(clock=NS(now=lambda w=when: w)), _get=get,
              _bootstrap=lambda: boot)
    fake._event = lambda b, f=fake: fpl.FPLBoard._event(f, b)
    fpl.FPLBoard._data(fake)
    check("%s: live points read every %d s (asked: %s)" % (when.strftime("%a %H:%M"), want, asked),
          asked.get("live") == want)

print("\n" + ("All good" if not bad else "%d FAILED" % len(bad)))
sys.exit(1 if bad else 0)
