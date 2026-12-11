#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The free board's side of VAR decisions, clinched and safe, and the kicker's tee (W05/W21/W06):
the VAR decisions kept from ESPN's commentary (slim.var_calls), each shown once by the touchline;
ESPN's table zones kept with the standings; the game's plays on a celebration; the clinched card
put before the table. Runs without the pack (a pretend one stands in).

    python3 tests/var_and_zones_test.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from datetime import datetime, timezone  # noqa: E402

from scoreboard import premium, slim  # noqa: E402
from scoreboard.espn import ESPN, Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard.touchline import Touchline  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def entry(seq, minute, kind, text, team="382"):
    return {"sequence": seq, "text": text, "play": {"id": str(seq), "type": {"text": kind}, "text": text,
            "clock": {"displayValue": "%d'" % minute}, "period": {"number": 2}, "team": {"id": team}}}


COMMENTARY = [   # as ESPN gave Man United v Man City (13 Sep 2026) and Arsenal v Man City (29 Nov 2026)
    entry(1, 60, "Goal", "Goal awarded following VAR Review."),
    entry(2, 60, "VAR - Referee decision cancelled", "VAR Decision: Goal Manchester United 0-1 Manchester City (Erling Haaland)."),
    entry(3, 83, "Goal", "Goal confirmed following VAR Review.", "359"),
    entry(4, 85, "Start Delay", "Delay in match because of an injury Gianluigi Donnarumma (Manchester City)."),
    entry(5, 88, "VAR - Referee decision cancelled", "VAR Decision: No Penalty Manchester United."),
    entry(6, 90, "Shot Off Target", "Attempt missed. Somebody (Manchester City) right footed shot."),
]
calls = slim.var_calls({"commentary": COMMENTARY})
check("three VAR decisions, nothing else", [c["clock"] for c in calls] == ["60'", "83'", "88'"])
check("an overturned goal: GOAL, by whom", calls[0]["decision"] == "GOAL" and calls[0]["player"] == "Erling Haaland")
check("a goal confirmed after a check: GOAL STANDS", calls[1]["decision"] == "GOAL STANDS")
check("NO PENALTY", calls[2]["decision"] == "NO PENALTY")
data = {"commentary": COMMENTARY}
slim._summary(data)
check("kept when the commentary's dropped", "commentary" not in data and len(data.get("_var") or []) == 3)

# ---- the touchline: each once
MUN = Team(id="360", abbr="MUN", name="Manchester United", short_name="Man United", score="0")
MCI = Team(id="382", abbr="MCI", name="Manchester City", short_name="Man City", score="1")
g = Game(id="9", start=datetime(2026, 9, 13, 15, 0, tzinfo=timezone.utc), state="in", detail="61'", clock="61'",
         period=2, home=MUN, away=MCI)
g.clock_secs = 61 * 60


class Pack:
    def __init__(self):
        self.asked = []

    def scene(self, g, call):
        self.asked.append(call["decision"])
        return "var " + call["decision"]


pack = Pack()
real = premium.module
premium.module = lambda name: pack if name == "varscreen" else None
tl = Touchline()
tl.configure({"varScreen": True, "subsBoard": False, "addedTimeBoard": False, "crowdCard": False})
summ = {"var": calls[:1]}
check("a decision in your game: the VAR screen", tl.scenes(g, "soccer", summ, ["Manchester United"]) == ["var GOAL"])
check("...once", tl.scenes(g, "soccer", summ, ["Manchester United"]) == [])
tl2 = Touchline()
tl2.configure({"subsBoard": False, "addedTimeBoard": False, "crowdCard": False})
check("off unless switched on", tl2.scenes(g, "soccer", summ, ["Manchester United"]) == [])
check("football only", tl.scenes(g, "rugby", {"var": calls}, ["Manchester United"]) == [])
premium.module = real

# ---- ESPN's table zones
espn = ESPN(None, None)
groups = espn._standings_read(LEAGUES["epl"], {"standings": {"entries": [
    {"team": {"id": "1", "abbreviation": "ARS"}, "note": {"color": "#81D6AC", "description": "Champions League", "rank": 1},
     "stats": [{"name": "rank", "value": 1}, {"name": "points", "value": 30}]},
    {"team": {"id": "2", "abbreviation": "MUN"}, "stats": [{"name": "rank", "value": 2}]}]}})
rows = groups[0]["rows"]
check("the zone note kept with the row", rows[0]["note"] == "Champions League" and rows[1]["note"] == "")

# ---- a celebration carries the game's plays (the kicker's record)
from scoreboard.celebrate import Celebrations  # noqa: E402
c = Celebrations.__new__(Celebrations)
c.theme_for = lambda t: {}
SAI = Team(id="25907", abbr="NOR", name="Northampton Saints", score="7")
BAT = Team(id="25898", abbr="BAT", name="Bath Rugby", score="0")
rg = Game(id="5", start=None, state="in", detail="12'", clock="12'", period=1, home=SAI, away=BAT,
          plays=[{"team": "25907", "kind": "try"}, {"team": "25907", "kind": "conversion", "player": "Fin Smith"}])
ev = c._event(rg, "prem", "rugby", True, True, "score", "CONVERSION", "CONVERSION", True)
check("the event has the game's plays so far", len(ev.plays) == 2 and ev.plays[1]["player"] == "Fin Smith")

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
