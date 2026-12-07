#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""ESPN's edition for the owner's country (2026.10.21.4), no network: the region from the
timezone or `espnRegion`, every ESPN request carrying it (and only then), and replays
matching recordings made with or without it.

    python3 tests/region_test.py
"""
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scoreboard.config import Clock  # noqa: E402
from scoreboard.espn import ESPN, region_for  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard.net import Http  # noqa: E402
from scoreboard.replay import plain_key  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


check("timezone -> edition: London gb, New York us, Sydney au",
      (region_for("Europe/London"), region_for("America/New_York"), region_for("Australia/Sydney")) == ("gb", "us", "au"))
check("anywhere else (Paris, Toronto, Dublin, none) -> ESPN's default",
      [region_for(t) for t in ("Europe/Paris", "America/Toronto", "Europe/Dublin", "")] == ["", "", "", ""])
check("espnRegion wins: us, off (YAML false), 'off', 'auto' follows the timezone",
      (region_for("Europe/London", "us"), region_for("Europe/London", False), region_for("Europe/London", "off"),
       region_for("Europe/London", "auto"), region_for("Europe/London", "GB")) == ("us", "", "", "gb", "gb"))

asked = []


def answer(key):
    asked.append(key)
    return {}


def client(region):
    http = Http()
    http.override = answer
    e = ESPN(http, Clock("Europe/London"))
    e.region = region
    return e


prem = LEAGUES["prem"]
e = client("gb")
e.standings(prem)
e.day(prem, date(2026, 10, 24), 60)
e.summary(prem, "604630")
e.headlines(prem)
e.season_info(prem)
check("with an edition every ESPN request carries region and lang (%d requests)" % len(asked),
      len(asked) == 5 and all("lang=en" in k and "region=gb" in k for k in asked))
check("... alongside its own parameters", any("dates=20261024" in k and "limit=300" in k for k in asked))
asked.clear()
e = client("")
e.standings(prem)
e.day(prem, date(2026, 10, 24), 60)
check("without one, the addresses are exactly as before",
      asked == ["https://site.api.espn.com/apis/v2/sports/rugby/267979/standings",
                "https://site.api.espn.com/apis/site/v2/sports/rugby/267979/scoreboard?dates=20261024&limit=300"])
check("replays match recordings made with or without a region",
      plain_key("https://x/scoreboard?dates=20261024&lang=en&limit=300&region=gb")
      == "https://x/scoreboard?dates=20261024&limit=300"
      and plain_key("https://x/standings?lang=en&region=gb") == "https://x/standings"
      and plain_key("https://x/standings") == "https://x/standings")

from scoreboard.app import Context  # noqa: E402

d = tempfile.mkdtemp()
c1 = Context({"timezone": "Europe/London", "dataDir": d}, 128, 32)
c2 = Context({"timezone": "Europe/London", "espnRegion": False, "dataDir": tempfile.mkdtemp()}, 128, 32)
c3 = Context({"timezone": "America/Chicago", "dataDir": tempfile.mkdtemp()}, 128, 32)
check("the board sets it from config.yaml (London gb; espnRegion: off none; Chicago us)",
      (c1.espn.region, c2.espn.region, c3.espn.region) == ("gb", "", "us"))

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
