#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Dates the UK way or the US way (datefmt.py, 18 Nov 2026): automatic from where you are, UK-style
with no place set, or chosen in Setup and Settings.

    python3 tests/datefmt_test.py
"""
import os
import sys
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import datefmt, settings  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


check("no place set: UK-style", datefmt.order_for({}) == "dmy")
check("a place in the UK: UK-style", datefmt.order_for({"country": "GB", "timezone": "Europe/London"}) == "dmy")
check("a place in the US: US-style", datefmt.order_for({"country": "US"}) == "mdy")
check("...or just a US time zone (boards set up before 19 Nov)", datefmt.order_for({"timezone": "America/Chicago"}) == "mdy")
check("Canada, Australia, Ireland: UK-style", all(datefmt.order_for({"timezone": z}) == "dmy" for z in
                                                  ("America/Toronto", "Australia/Sydney", "Europe/Dublin")))
check("chosen: US in London, UK in Chicago", datefmt.order_for({"dateFormat": "us", "country": "GB"}) == "mdy"
      and datefmt.order_for({"dateFormat": "uk", "country": "US"}) == "dmy")

d, sat5 = datetime(2026, 10, 24, 15, 0), date(2026, 12, 5)
datefmt.configure({})
check("UK: SAT 24 OCT, 24 OCT, 24/10, Saturday 24 October",
      (datefmt.wdm(d).upper(), datefmt.dm(d).upper(), datefmt.numeric(d), datefmt.long(d)) ==
      ("SAT 24 OCT", "24 OCT", "24/10", "Saturday 24 October"))
check("...the panel keeps its 05 where it always had one, and 5 where it didn't",
      datefmt.wdm(sat5).upper() == "SAT 05 DEC" and datefmt.dm(sat5) == "5 Dec")
check("...a weekend: SAT 24-SUN 25 OCT; across months: 31 OCT-01 NOV",
      datefmt.span(date(2026, 10, 24), date(2026, 10, 25)).upper() == "SAT 24-SUN 25 OCT"
      and datefmt.span(date(2026, 10, 31), date(2026, 11, 1)).upper() == "31 OCT-01 NOV")
datefmt.configure({"country": "US"})
check("US: SAT OCT 24, OCT 24, 10/24, Saturday, October 24",
      (datefmt.wdm(d).upper(), datefmt.dm(d).upper(), datefmt.numeric(d), datefmt.long(d)) ==
      ("SAT OCT 24", "OCT 24", "10/24", "Saturday, October 24"))
check("...a weekend: SAT OCT 24-SUN 25; across months: OCT 31-NOV 01",
      datefmt.span(date(2026, 10, 24), date(2026, 10, 25)).upper() == "SAT OCT 24-SUN 25"
      and datefmt.span(date(2026, 10, 31), date(2026, 11, 1)).upper() == "OCT 31-NOV 01")
check("...the same width on the panel as the UK way", len(datefmt.wdm(d)) == len("Sat 24 Oct"))
datefmt.configure({})

f = settings.field(("dateFormat",)) if hasattr(settings, "field") else None
flat = [x for _, items in settings.SECTIONS for x in items] if hasattr(settings, "SECTIONS") else []
check("Settings › Panel look has the choice", f is not None or any(x[0] == ("dateFormat",) for x in flat))

print("\nALL GOOD" if good else "\nSOMETHING FAILED")
sys.exit(0 if good else 1)
