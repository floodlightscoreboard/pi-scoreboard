#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Some data is ours to use for free but not to sell (24 Dec 2026): Jolpica's and OpenF1's terms are for
non-commercial use, and Fantasy Premier League's are much the same. So nothing in the Premium pack may read it, and
nothing the board does with it may be Premium:

- f1weekend.py is the only file that talks to either service;
- only the F1 board and lights out use f1weekend.py, both free;
- no file in the pack names either service, f1weekend or lightsout, or tells a race's story (f1story.py);
- no file in the pack reads the FPL board or its site (a mode may still say whether that board is shown).

    python3 tests/free_data_test.py
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import premium, settings  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def using(pattern, folder):
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, folder, "**", "*.py"), recursive=True)):
        if "/vendor/" in p.replace(os.sep, "/"):
            continue
        with open(p, encoding="utf-8") as f:
            if re.search(pattern, f.read()):
                out.append(os.path.relpath(p, os.path.join(ROOT, folder)).replace(os.sep, "/"))
    return out


hosts = using(r"https?://(api\.)?(jolpi\.ca|openf1\.org)", "scoreboard")
check("only f1weekend.py talks to Jolpica and OpenF1: %s" % hosts, hosts == ["f1weekend.py"])
users = using(r"import F1Weekend|import f1weekend", "scoreboard")
check("only the F1 board and lights out read it: %s" % users, users == ["app.py", "boards/leaderboard.py"])
paid = [f["key"] for f in premium.FEATURES if {"f1weekend", "lightsout"} & set(f["modules"])]
check("neither is a Premium feature %s" % paid, not paid)
check("...nor are their settings, nor FPL's banners", not any(settings.premium_of(p) for p in (("fpl", "liveAlerts"),
    ("matchDay", "lightsOut"), ("matchDay", "lightsOutAfter"), ("leaderboard", "weekendCard"), ("leaderboard", "tyreStints"),
    ("leaderboard", "raceStory"))))
if os.path.isdir(os.path.join(ROOT, "premium", "scoreboard")):
    pack = using(r"(?i)jolpi|openf1|f1weekend|lightsout|f1story", "premium/scoreboard")
    check("nothing in the pack uses it %s" % pack, not pack)
    pack = using(r"boards\.fpl|boards import .*\bfpl\b|FPLBoard|fantasy\.premierleague|== [\"']fpl[\"']", "premium/scoreboard")
    check("nothing in the pack reads FPL's data %s" % pack, not pack)

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
