#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The free board's side of the goal replay, shot map and pixel kits (W08/W11/W18): the shots and
kits kept from ESPN's match page (slim.shots, slim.kits), the touchline asking for each goal's
replay once and the half-time map once, and the shirt patterns from the Colours page.
Runs without the premium pack (a pretend one stands in).

    python3 tests/shots_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from datetime import datetime, timezone  # noqa: E402

from scoreboard import premium, settings, slim, style  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.touchline import Touchline  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def entry(seq, minute, kind, team, x, y, text, who="", pid=None, x2=100.0, gy=50.0):
    play = {"id": pid or str(seq), "type": {"id": "1", "text": kind}, "text": text,
            "period": {"number": 1 if minute <= 45 else 2}, "clock": {"value": minute * 60, "displayValue": "%d'" % minute},
            "team": {"id": team, "displayName": "?"}, "participants": [{"athlete": {"id": "9" + str(seq), "displayName": who}}],
            "fieldPositionX": x, "fieldPositionY": y, "fieldPosition2X": x2, "fieldPosition2Y": gy, "goalPositionY": gy}
    return {"sequence": seq, "time": {"displayValue": "%d'" % minute}, "text": text, "play": play}


COMMENTARY = [
    entry(8, 19, "Goal", "368", 97.3, 49.0, "Goal! Everton 1, Fulham 0. Thierno Barry (Everton) left footed shot from very close range.",
          "Thierno Barry", gy=49.0),
    entry(2, 5, "Shot On Target", "370", 92.1, 34.0, "Attempt saved. Rodrigo Muniz (Fulham) right footed shot from the right side of the box is saved.",
          "Rodrigo Muniz"),
    entry(1, 3, "Shot Off Target", "368", 77.1, 45.2, "Attempt missed. Tyler Dibling (Everton) left footed shot from outside the box.",
          "Tyler Dibling"),
    entry(6, 17, "Shot Blocked", "368", 91.4, 62.2, "Attempt blocked. Jack Grealish (Everton) right footed shot.", "Jack Grealish"),
    entry(9, 22, "Goal", "370", 93.6, 51.0, "Goal! Everton 1, Fulham 1. Hugo Larsson (Fulham) right footed shot from the centre of the box.",
          "Hugo Larsson"),
    entry(10, 55, "Own Goal", "368", 98.0, 47.0, "Own Goal by Michael Keane, Everton. Everton 1, Fulham 2.", "Michael Keane"),
    entry(11, 60, "Foul", "370", 60.0, 30.0, "Foul by somebody."),
    {"sequence": 12, "text": "Fourth official has announced 4 minutes of added time."},
    entry(13, 70, "Penalty - Scored", "368", 88.5, 50.0, "Goal! Everton 2, Fulham 2. Dominic Calvert-Lewin (Everton) converts the penalty with a right footed shot.",
          "Dominic Calvert-Lewin"),
]

shots = slim.shots({"commentary": COMMENTARY})
check("shots kept from the commentary, in match order", [s["clock"] for s in shots] == ["3'", "5'", "17'", "19'", "22'", "55'", "70'"])
kinds = {s["clock"]: s["kind"] for s in shots}
check("goal, on target, off target, blocked, own goal", (kinds["19'"], kinds["5'"], kinds["3'"], kinds["17'"], kinds["55'"])
      == ("goal", "on", "off", "blocked", "own_goal"))
check("a foul with a position isn't a shot", "60'" not in kinds)
check("a penalty is a goal, marked", kinds["70'"] == "goal" and [s for s in shots if s["clock"] == "70'"][0]["pen"])
barry = [s for s in shots if s["clock"] == "19'"][0]
check("the scorer, the foot, the team and where", barry["player"] == "Thierno Barry" and barry["foot"] == "LEFT FOOT"
      and barry["team"] == "368" and barry["x"] == 97.3 and barry["gy"] == 49.0)
data = {"commentary": COMMENTARY, "rosters": [
    {"homeAway": "home", "team": {"id": "368"}, "roster": [], "uniform": {"type": "home", "color": "0000CC", "alternateColor": "ffffff"}},
    {"homeAway": "away", "team": {"id": "370"}, "roster": [], "uniform": {"type": "away", "color": "zz", "alternateColor": ""}}]}
k = slim.kits(data)
check("the kit worn: Everton's", k.get("368") == {"type": "home", "color": "#0000cc", "alt": "#ffffff"})
check("...a broken colour is left out", "370" not in k)
slim._summary(data)
check("slimming keeps the shots, drops the commentary", "commentary" not in data and len(data.get("_shots") or []) == 7)

# ---- the touchline asks for each goal once, and the half-time map once
EVE = Team(id="368", abbr="EVE", name="Everton", short_name="Everton", score="1")
FUL = Team(id="370", abbr="FUL", name="Fulham", short_name="Fulham", score="1")


def game(detail, clock, secs, hs="1", as_="1"):
    EVE.score, FUL.score = hs, as_
    g = Game(id="1", start=datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc), state="in", detail=detail, clock=clock,
             period=1, home=EVE, away=FUL)
    g.clock_secs = secs
    return g


class Pack:
    def __init__(self):
        self.replays, self.maps = [], []

    def replay_scene(self, g, s, summ):
        self.replays.append(s["clock"])
        return "replay " + s["clock"]

    def shotmap_scene(self, g, shots, word):
        self.maps.append(word)
        return "map"


pack = Pack()
real = premium.module
premium.module = lambda name: pack if name == "goalreplay" else None
summ = {"shots": [s for s in shots if s["clock"] in ("5'", "19'", "22'")]}
tl = Touchline()
tl.configure({"goalReplay": True, "shotMap": True, "subsBoard": False, "addedTimeBoard": False, "crowdCard": False})
out = tl.scenes(game("23'", "23'", 23 * 60), "soccer", summ, ["Everton"])
check("both goals replayed (goals against too)", out == ["replay 19'", "replay 22'"])
out = tl.scenes(game("24'", "24'", 24 * 60), "soccer", summ, ["Everton"])
check("...once each", out == [])
out = tl.scenes(game("HT", "HT", 45 * 60), "soccer", summ, ["Everton"])
check("half time: the shot map, once", out == ["map"] and tl.scenes(game("HT", "HT", 45 * 60), "soccer", summ, ["Everton"]) == [])
tl2 = Touchline()
tl2.configure({"goalReplay": True, "subsBoard": False, "addedTimeBoard": False, "crowdCard": False})
tl2.scenes(game("10'", "10'", 600, "0", "0"), "soccer", {"shots": []}, ["Everton"])
out = tl2.scenes(game("40'", "40'", 40 * 60), "soccer", summ, ["Everton"])
check("a goal from long before the board saw it isn't replayed", out == [])


class TV:
    def filter_plays(self, g, plays):
        return [p for p in plays if p["clock"] != "22'"]     # Fulham's goal isn't on your TV yet


tl3 = Touchline()
tl3.configure({"goalReplay": True, "subsBoard": False, "addedTimeBoard": False, "crowdCard": False})
out = tl3.scenes(game("23'", "23'", 23 * 60), "soccer", summ, ["Everton"], tv=TV())
check("TV Sync: never ahead of your TV", out == ["replay 19'"])
tl4 = Touchline()
tl4.configure({"subsBoard": False, "addedTimeBoard": False, "crowdCard": False})
check("off unless switched on", tl4.scenes(game("23'", "23'", 23 * 60), "soccer", summ, ["Everton"]) == [])
tl5 = Touchline()
tl5.configure({"goalReplay": True})
check("hidden (spoiler or recording): nothing", tl5.scenes(game("23'", "23'", 23 * 60), "soccer", summ, ["Everton"],
                                                           hide=True) == [])
premium.module = real

# ---- shirt patterns from the Colours page
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
open(cfg, "w").write("boards: []\n")
settings.save_team_shirt(cfg, "Northampton Saints", "hoops")
text = open(cfg).read()
check("a shirt is saved under teamShirts", "teamShirts:" in text and "hoops" in text)
style.set_team_shirts({"Northampton Saints": "hoops"})
check("...and read back", style.shirt_for("Northampton Saints") == "hoops" and style.shirt_for("Bath") is None)
settings.save_team_shirt(cfg, "Northampton Saints", None)
check("back to the usual shirt", "hoops" not in open(cfg).read())
try:
    settings.save_team_shirt(cfg, "Bath", "tartan")
    check("an unknown pattern is refused", False)
except ValueError:
    check("an unknown pattern is refused", True)
style.set_team_shirts({})

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
