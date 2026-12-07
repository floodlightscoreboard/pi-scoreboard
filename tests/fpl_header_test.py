#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The FPL mini-league card's top-left corner while a gameweek is live (27 Nov): the word LIVE
overlapped "GW12" from gameweek 10 on. Now the gameweek turns green with a live dot, and nothing
in the 29-dot column overlaps at any gameweek."""
import os
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scoreboard import design, others  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


design.set_style("floodlight")
board = NS(width=128, height=32, team_id="1", limit=0, cfg={}, scroll_pause=2.0, table_delay=0.05)
res = [{"entry": i, "entry_name": "TEAM %d" % i, "rank": i, "last_rank": i, "event_total": 50, "total": 500}
       for i in range(1, 6)]


def corner(gw, live):
    d = {"gw": gw, "live": live, "history": {"points": 47, "overall_rank": 1160000}, "entry": {}, "prev_rank": None}
    sc = others.fpl_split(board, d, {"league": {"name": "DEMO"}, "standings": {"results": res}})
    return next(iter(sc.frames(128, 32)))[0].convert("RGB").crop((0, 0, 30, 6))


lf = design.font("label")
green = design.c("LIVE")
for gw in (1, 9, 10, 12, 38):
    img = corner(gw, True)
    end = 1 + lf.width("GW%d" % gw)
    gap = [img.getpixel((x, y)) for x in range(end, 26) for y in range(6)]
    check("GW%d live: the gameweek in green, a gap, then the live dot" % gw,
          img.getpixel((27, 2)) == green and not any(sum(p) for p in gap)
          and any(img.getpixel((x, y)) == green for x in range(1, end) for y in range(6)))
img = corner(12, False)
check("not live: the gameweek in grey, no dot", not any(img.getpixel((x, y)) == green for x in range(30) for y in range(6)))

print("\n" + ("All good" if not bad else "%d FAILED" % len(bad)))
sys.exit(1 if bad else 0)
