#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Add a countdown board for a team to config.yaml.

    python3 tools/add_countdowns.py "Leicester Tigers" prem championscup challengecup

The easier way is the control page's Setup page, which finds the team and its
competitions for you. Keeps everything else in your config as it is and saves a
backup as config.yaml.bak. (SAINTS / UNITED / CELEBRATIONS below are used by
tools/update_config.py for the original 2026 config only.)
"""
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "config.yaml")

SAINTS = """  # Countdown to the next Saints match (days to go; a ticking clock on match day)
  - type: countdown
    team: Northampton Saints
    leagues: [prem, championscup, challengecup]
    lookAheadDays: 14
    boardDelay: "8s"

"""
UNITED = """  # Countdown to the next United match
  - type: countdown
    team: Manchester United
    leagues: [epl, ucl, europa, facup, eflcup]
    lookAheadDays: 14
    boardDelay: "8s"

"""
CELEBRATIONS = """
# ---------------------------------------------------------------------
# Celebrations when a favourite team scores (see README). Test them from
# the buttons on the web control page.
# ---------------------------------------------------------------------
celebrations:
  enabled: true
  opposition: true          # sad ball when the other side scores
  wins: true                # fireworks at full time when you win
  themes:                   # branded animations: saints, united (others use team colours)
    Northampton Saints: saints
    Manchester United: united
"""


def insert_before_league(lines, league, block):
    pat = re.compile(r"^\s*league:\s*%s\b" % re.escape(league))
    for i, line in enumerate(lines):
        if pat.match(line):
            j = i
            while j > 0 and not lines[j].lstrip().startswith("- "):
                j -= 1
            lines[j:j] = block.splitlines(True)
            return True
    return False


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    team, leagues = sys.argv[1].strip(), [a.strip().lower() for a in sys.argv[2:]]
    if not re.match(r"^[A-Za-z0-9 .&'()-]{2,60}$", team):
        print("That team name looks unusual - use letters, numbers and spaces.")
        sys.exit(1)
    text = open(CFG, encoding="utf-8").read()
    import yaml
    data = yaml.safe_load(text) or {}
    for b in data.get("boards") or []:
        if isinstance(b, dict) and b.get("type") == "countdown" and str(b.get("team", "")).lower() == team.lower():
            print("There's already a countdown for %s - nothing to do." % team)
            return
    block = ("  # Countdown to the next %s match (also drives the match-day show)\n"
             "  - type: countdown\n    team: %s\n    style: crests\n    leagues: [%s]\n"
             "    lookAheadDays: 14\n    boardDelay: \"8s\"\n\n") % (team, team, ", ".join(leagues))
    lines = text.splitlines(True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    if not insert_before_league(lines, leagues[0], block):
        lines.append("\n" + block)
    new = "".join(lines)
    try:
        yaml.safe_load(new)
    except Exception as e:
        print("Something went wrong, config.yaml not changed:", e)
        sys.exit(1)
    shutil.copy(CFG, CFG + ".bak")
    open(CFG, "w", encoding="utf-8").write(new)
    print("Added a countdown for %s. Backup saved as config.yaml.bak" % team)


if __name__ == "__main__":
    main()
