#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Match-day theatre on the free board (16 Dec 2026): the five Premium switches (all off by default), the
match-day settings they set, and the touchline's big moments (W137): a penalty in place of the goal replay,
the scorer after a goal's replay, red cards. The drawings themselves are tested in the pack
(premium/tests/theatre_test.py).

    python3 tests/theatre_board_test.py
"""
import os
import sys
import tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import design, premium, settings, touchline  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


KEYS = ("stadium", "duel", "playerCards", "weatherEffects", "bigMoments")
fields = {tuple(f[0]): f for f in settings.FIELDS} if hasattr(settings, "FIELDS") else {}
src = open(os.path.join(os.path.dirname(HERE), "scoreboard", "settings.py")).read()
for k in KEYS:
    check("Settings › Match day: %s, off by default" % k,
          ("(('matchDay', '%s')" % k) in src and settings.premium_of(("matchDay", k)) == "theatre")
feat = next((f for f in premium.FEATURES if f["key"] == "theatre"), None)
check("a Premium feature, Match-day theatre, with its five switches",
      feat and sorted(feat["settings"]) == sorted("matchDay." + k for k in KEYS) and feat["modules"] == ["theatre"])
check("an identity colour for the stadium's sky", design.ident("SKY_NIGHT_TOP") and design.ident("SPRINKLER"))

tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
                     "boards:\n  - {type: clock}\n" % os.path.join(tmp, "d"))
app = App(cfg, preview=True)
md = app.ctx.match_day if hasattr(app.ctx, "match_day") else None
if md is None:
    from scoreboard.matchday import MatchDay
    md = MatchDay(app.ctx)
md.configure({})
check("all off by default", not any((md.stadium, md.duel, md.player_cards, md.weather_fx)))
md.configure({k: True for k in KEYS})
have = premium.module("theatre") is not None
check("switched on: on with the pack, off without it",
      all((md.stadium, md.duel, md.player_cards, md.weather_fx)) == have)

# ---- the touchline's big moments
H = Team(id="1", abbr="HAR", name="Harbour City", short_name="Harbour", score="1", color="1e64c8")
A = Team(id="2", abbr="IRO", name="Ironbridge", short_name="Ironbridge", score="0", color="c81e1e")


def game(clock="37'"):
    return Game(id="tb1", start=datetime(2026, 12, 19, 15, 0, tzinfo=timezone.utc), state="in", detail=clock,
                clock=clock, period=1, home=H, away=A)


SHOTS = [{"id": "s1", "clock": "33'", "period": 1, "team": "1", "kind": "goal", "x": 89, "y": 44, "x2": None, "y2": None,
          "gy": 48, "player": "Luc Dubois", "athlete": "9", "foot": "right", "pen": False},
         {"id": "s2", "clock": "35'", "period": 1, "team": "1", "kind": "goal", "x": 89, "y": 50, "x2": None, "y2": None,
          "gy": 44, "player": "Jan Kowalski", "athlete": "5", "foot": "", "pen": True}]
PLAYS = [{"kind": "red", "team": "2", "player": "Ola Berg", "clock": "35'", "secs": 2100.0, "period": 1}]
SUMM = {"shots": SHOTS, "plays": PLAYS, "lineups": {}}


def whys(cfg_):
    tl = touchline.Touchline()
    tl.configure(cfg_)
    return [getattr(s, "why", "") for s in tl.scenes(game(), "soccer", SUMM, ["HAR"])]


off = whys({"goalReplay": True})
check("goal replay alone: as before, a replay a goal (the penalty too), no red card",
      len(off) == (2 if premium.module("goalreplay") else 0) and "a red card" not in off)
on = whys({"bigMoments": True})
if have:
    check("big moments: the goal's replay, then the scorer", "the goal, the scorer" in on)
    check("...the penalty in three beats, in place of its replay", "a penalty" in on and len(on) == 4)
    check("...the red card", "a red card" in on)
else:
    check("big moments without the pack: nothing", on == [])
check("not in rugby", touchline.Touchline().scenes(game(), "rugby", SUMM, ["HAR"]) == [])

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
