#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The story of the season on the free board (16 Dec 2026): four Premium switches under Setup › Match day, all
off by default, read by the match-day show and the league boards' tables. The drawings are tested in the pack
(premium/tests/seasonstory_test.py).

    python3 tests/seasonstory_board_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import premium, settings  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.matchday import MatchDay  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


KEYS = {"titleRace": "title_race", "finalDay": "final_day", "recordWatch": "record_watch", "rivalry": "rivalry"}
src = open(os.path.join(os.path.dirname(HERE), "scoreboard", "settings.py")).read()
for k in KEYS:
    check("Settings › Match day: %s, off by default" % k,
          ("(('matchDay', '%s')" % k) in src and settings.premium_of(("matchDay", k)) == "seasonstory")
feat = next((f for f in premium.FEATURES if f["key"] == "seasonstory"), None)
check("a Premium feature, the story of the season", feat and feat["modules"] == ["seasonstory"]
      and sorted(feat["settings"]) == sorted("matchDay." + k for k in KEYS))
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
                     "boards:\n  - {type: clock}\n" % os.path.join(tmp, "d"))
app = App(cfg, preview=True)
md = MatchDay(app.ctx)
md.configure({})
check("all off by default", not any(getattr(md, a) for a in KEYS.values()))
md.configure({k: True for k in KEYS})
check("switched on: on with the pack, off without it",
      all(getattr(md, a) for a in KEYS.values()) == (premium.module("seasonstory") is not None))
tables_src = open(os.path.join(os.path.dirname(HERE), "scoreboard", "tables.py")).read()
check("the league boards' tables ask for the race and the final day",
      "race_scenes(board.ctx, board.lg, board.key, groups, throttle=1800.0)" in tables_src
      and "room_scenes(board.ctx, board.lg, board.key, live)" in tables_src)

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
