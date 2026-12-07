#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""List ESPN leagues and their ids, to add a competition to config.yaml.

    python3 tools/find_leagues.py rugby
    python3 tools/find_leagues.py rugby-league
    python3 tools/find_leagues.py soccer | grep -i cup

Then add a board like:
    - type: league
      sport: rugby
      espnLeague: "270563"
      name: "NPC"
"""
import sys

import requests

sport = sys.argv[1] if len(sys.argv) > 1 else "rugby"
r = requests.get("https://site.api.espn.com/apis/site/v2/leagues/dropdown",
                 params={"sport": sport, "limit": "500"}, timeout=15)
r.raise_for_status()
for lg in r.json().get("leagues", []):
    print("%-12s %s" % (lg.get("slug"), lg.get("name")))
