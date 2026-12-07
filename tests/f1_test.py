#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""F1 timing tower: every driver gets their team's colour bar and their proper code.

Found 25 Oct 2026 (US GP): ESPN's F1 feed names each driver but gives no team, car or
three-letter code, so every bar fell back to grey and codes were made from surnames
(HÜL). The test data had teams in it, so nothing failed. This test uses ESPN's real
answer from that day (tests/data_espn/f1_2026_usgp.json).

    python3 tests/f1_test.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import render  # noqa: E402
from scoreboard.boards import leaderboard as lb  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


data = json.load(open(os.path.join(HERE, "data_espn", "f1_2026_usgp.json"), encoding="utf-8"))
comps = data["events"][0]["competitions"]
race = next(c for c in comps if c["type"]["abbreviation"] == "Race")
drivers = race["competitors"]
check("ESPN's real answer has no team or code for any driver (why this broke)",
      not any(k in d for d in drivers for k in ("team", "vehicle", "manufacturer"))
      and not any(d["athlete"].get("abbreviation") for d in drivers))

rows = []
for d in drivers:
    code, team = lb.f1_driver(d)
    rows.append((d["athlete"]["displayName"], code, team, lb._team_col(d, team)))
grey = [n for n, _, _, col in rows if col == render.GREY]
check("all %d race drivers have a team colour, none grey (%s)" % (len(rows), grey or "none"), not grey)
codes = {n: c for n, c, _, _ in rows}
check("official codes, plain letters: HUL, PER, ANT, LIN (%s %s %s %s)" % (
      codes["Nico Hülkenberg"], codes["Sergio Pérez"], codes["Kimi Antonelli"], codes["Arvid Lindblad"]),
      (codes["Nico Hülkenberg"], codes["Sergio Pérez"], codes["Kimi Antonelli"], codes["Arvid Lindblad"])
      == ("HUL", "PER", "ANT", "LIN"))
check("no two drivers share a code", len(set(codes.values())) == len(codes))
by_team = {}
for n, _, team, col in rows:
    by_team.setdefault(team, set()).add(col)
check("11 teams, two drivers each, team-mates the same colour (%s)" % sorted(by_team),
      len(by_team) == 11 and all(len(v) == 1 for v in by_team.values()))
check("...and the 11 teams in 11 different colours", len({next(iter(v)) for v in by_team.values()}) == 11)

# every driver in every session (Herta drove FP1)
every = {d["athlete"]["displayName"]: lb._team_col(d, lb.f1_driver(d)[1]) for c in comps for d in c["competitors"]}
check("every driver in all five sessions has a colour (%d drivers)" % len(every),
      render.GREY not in every.values())

# a driver who changes team: the board's setting wins
extra = lb.driver_teams(["Lindblad = Red Bull", "rubbish", "Hülkenberg=Ferrari"])
lin = next(d for d in drivers if d["athlete"]["displayName"] == "Arvid Lindblad")
hul = next(d for d in drivers if d["athlete"]["displayName"] == "Nico Hülkenberg")
check("Settings 'Lindblad = Red Bull' moves him to Red Bull's colour",
      lb.f1_colour(lin, extra)[1] == lb._team_col({}, "Red Bull"))
check("...accents optional, bad lines ignored (%s)" % extra,
      lb.f1_driver(hul, extra)[1] == "Ferrari" and len(extra) == 2)
newbie = {"id": "9999", "athlete": {"displayName": "Jack Newman", "shortName": "J. Newman"}}
check("a driver not on the grid: grey, code from the surname (%s)" % (lb.f1_driver(newbie),),
      lb.f1_driver(newbie) == ("NEW", "") and lb._team_col(newbie, "") == render.GREY)
check("...set in Settings, he gets his team's colour",
      lb.f1_colour(newbie, lb.driver_teams(["Newman = Alpine"]))[1] == lb._team_col({}, "Alpine"))
fake = {"id": "1", "athlete": {"shortName": "L. Norris", "abbreviation": "NOR"}, "vehicle": {"manufacturer": "Williams"}}
check("if ESPN ever names the team again, ESPN's team is used over the built-in grid",
      lb.f1_colour(fake)[1] == lb._team_col({}, "Williams"))
check("...but a team you set in Settings beats ESPN's",
      lb.f1_colour(fake, lb.driver_teams(["Norris = Ferrari"]))[1] == lb._team_col({}, "Ferrari"))

# the tower itself, from the real answer: a coloured bar beside every driver
from types import SimpleNamespace  # noqa: E402
from scoreboard import design, others  # noqa: E402
design.set_style("floodlight")
rws = [{"pos": str(d["order"]), "name": "", "code": lb.f1_driver(d)[0], "gap": "",
        "col": lb._team_col(d, lb.f1_driver(d)[1])} for d in drivers]
scene = others.f1_tower(SimpleNamespace(width=128, height=32, scroll_delay=0.05), rws, "RACE", "", "post")
img = scene.first_frame(128, 32) if hasattr(scene, "first_frame") else None
if img is None:
    img = next(iter(scene.frames(128, 32)))[0]
img = img.convert("RGB")
bars = {img.getpixel((x, 15)) for x in range(24, 128)} - {(0, 0, 0)}
check("the tower on the panel shows team colours, not just grey and white (%d colours at the bar height)" % len(bars),
      any(col in bars for col in (lb._team_col({}, t) for t in ("Mercedes", "Ferrari", "Red Bull"))))

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
