#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Bin night (W59): the collection rules, a change of pattern from a date, one-off moves, when
BINS TONIGHT and BIN DAY show, Bins out, and the card.

    python3 tests/bins_test.py
"""
import os
import sys
import tempfile
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import bins, design  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def pixels(img):
    w, h = img.size
    return {img.getpixel((x, y)) for x in range(w) for y in range(h)}


class Clock:
    t = datetime(2026, 12, 14, 19, 0)

    def now(self):
        return self.t

    def local(self, d):
        return d


class Ctx:
    clock = Clock()


# Tuesdays, alternating: recycling one week, general the next; food every week; general goes
# every 3 weeks from 12 April (the council's change), first date not known yet.
CFG = {"enabled": True, "evening": "18:00", "outBy": "06:30", "list": [
    {"name": "Recycling", "colour": "blue", "every": 2, "next": "2026-12-15"},
    {"name": "General waste", "colour": "black", "every": 2, "next": "2026-12-22",
     "changes": [{"from": "2027-04-12", "every": 3}]},
    {"name": "Food waste", "colour": "brown", "every": 1, "next": "2026-12-15",
     "moved": [{"from": "2027-01-05", "to": "2027-01-06"}]},
]}

tmp = tempfile.mkdtemp()
b = bins.Bins(Ctx(), os.path.join(tmp, "bins.json"))
b.configure(CFG)
check("on, three bins", b.enabled and len(b.bins) == 3)

cols = dict((d, [x.name for x in bs]) for d, bs in b.collections(date(2026, 12, 14), 30))
check("Tue 15 Dec: recycling and food", cols.get(date(2026, 12, 15)) == ["Recycling", "Food waste"])
check("Tue 22 Dec: general first, then food", cols.get(date(2026, 12, 22)) == ["General waste", "Food waste"])
check("Tue 29 Dec: recycling again", "Recycling" in cols.get(date(2026, 12, 29), []))
check("a moved collection: food on Wed 6 Jan, not Tue 5 Jan",
      "Food waste" in cols.get(date(2027, 1, 6), []) and "Food waste" not in cols.get(date(2027, 1, 5), []))
check("...the rest of 5 Jan unaffected", cols.get(date(2027, 1, 5)) == ["General waste"])

gen = b.bins[1]
check("before April: general every 2 weeks", gen.dates(date(2027, 3, 1), date(2027, 4, 11)) ==
      [date(2027, 3, 2), date(2027, 3, 16), date(2027, 3, 30)])
check("from 12 April with no new date yet: no general shown",
      gen.dates(date(2027, 4, 12), date(2027, 6, 1)) == [])
check("...and the page is told it's waiting", b.status(datetime(2027, 3, 1, 9))["waiting"] ==
      [{"name": "General waste", "from": "2027-04-12"}])
CFG["list"][1]["changes"][0]["next"] = "2027-04-20"
b.configure(CFG)
check("with the new first date: every 3 weeks from 20 April", gen and b.bins[1].dates(date(2027, 4, 12), date(2027, 6, 1)) ==
      [date(2027, 4, 20), date(2027, 5, 11), date(2027, 6, 1)])
check("...nothing waiting now", b.status(datetime(2027, 3, 1, 9))["waiting"] == [])

check("Monday 17:59: not yet", b.due(datetime(2026, 12, 14, 17, 59)) is None)
due = b.due(datetime(2026, 12, 14, 18, 0))
check("Monday 18:00: BINS TONIGHT for Tuesday", due is not None and due[0] == "tonight" and due[1] == date(2026, 12, 15))
b.configure(dict(CFG, evening="12:00"))
check("Remind from midday: shows from 12:00 the day before", b.due(datetime(2026, 12, 14, 11, 59)) is None
      and (b.due(datetime(2026, 12, 14, 12, 0)) or ("",))[0] == "tonight")
b.configure(CFG)
check("Monday 23:00: stops for the night", b.due(datetime(2026, 12, 14, 23, 0)) is None)
check("Tuesday 06:00-09:00: BIN DAY", (b.due(datetime(2026, 12, 15, 7, 0)) or ("",))[0] == "today"
      and b.due(datetime(2026, 12, 15, 9, 0)) is None)
check("not on a Wednesday evening", b.due(datetime(2026, 12, 16, 19, 0)) is None)
check("every 10 minutes at most", b.spot_due(datetime(2026, 12, 14, 19, 0), 1000.0)
      and (b.shown(1000.0) or True) and not b.spot_due(datetime(2026, 12, 14, 19, 5), 1300.0)
      and b.spot_due(datetime(2026, 12, 14, 19, 10), 1600.0))

b.out(now=datetime(2026, 12, 14, 20, 0))
check("Bins out: no more reminders for Tuesday", b.due(datetime(2026, 12, 14, 21, 0)) is None
      and b.due(datetime(2026, 12, 15, 7, 0)) is None)
check("...remembered after a restart", bins.Bins(Ctx(), os.path.join(tmp, "bins.json")).configure(CFG) is None
      and True)
b2 = bins.Bins(Ctx(), os.path.join(tmp, "bins.json"))
b2.configure(CFG)
check("...still out after a restart", b2.due(datetime(2026, 12, 14, 21, 0)) is None)
check("...and next week's reminder comes as usual", (b2.due(datetime(2026, 12, 21, 19, 0)) or ("",))[0] == "tonight")

check("off when switched off", (b.configure(dict(CFG, enabled=False)) or True) and b.due(datetime(2026, 12, 21, 19)) is None)
b.configure(CFG)

fr = bins.frames("tonight", date(2026, 12, 22), [b.bins[1], b.bins[2]], b.out_by)
img = fr[-1][0]
check("the card: about 6 seconds, ends held", len(fr) == 5 and abs(sum(s for _, s in fr) - 6.0) < 0.01)
check("...the bins in their colours (general dark grey, food brown)",
      design.ident("BIN_DARK") in pixels(img.crop((0, 8, 34, 30))) and
      design.ident("BIN_BROWN") in pixels(img.crop((0, 8, 34, 30))))
check("...the names beside them", design.c("INK") in pixels(img.crop((36, 9, 127, 18))) and
      design.ident("BIN_BROWN") in pixels(img.crop((36, 20, 127, 29))))
check("the out-by time as the council puts it", bins.clock_text(6 * 60 + 30) == "6:30AM" and bins.clock_text(18 * 60) == "6PM")
check("a bad colour or date doesn't break it", bins.Bin({"name": "X", "colour": "tartan", "next": "soon"}).dates(
      date(2026, 1, 1), date(2026, 2, 1)) == [])

print("ALL OK" if good else "SOME FAILED")
sys.exit(0 if good else 1)
