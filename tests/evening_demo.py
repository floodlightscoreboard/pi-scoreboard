#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""On a call and the free quiet scenes, for the reference pictures.

    python3 tests/evening_demo.py [out_dir]
"""
import os
import sys
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

from scoreboard import design, oncall, quiet                 # noqa: E402
from scoreboard.espn import Game, Team                       # noqa: E402
from scoreboard.leagues import LEAGUES                       # noqa: E402


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "evening_demo_out"
    os.makedirs(out, exist_ok=True)
    design.set_style("floodlight")
    soccer = next(lg for lg in LEAGUES.values() if lg.sport == "soccer")
    har, iro = (Team(id=a, abbr=a, name=n, short_name=n, color=c, score=s) for a, n, c, s in (("HAR", "Harbour City", "1E7A5A", "2"), ("IRO", "Ironbridge", "C8102E", "1")))
    goals = [{"kind": "goal", "team": "HAR", "player": "Tom Hart", "clock": "58'"}, {"kind": "goal", "team": "IRO", "player": "Ben Cole", "clock": "71'"}]
    g = Game(id="1", start=None, state="in", detail="74'", clock="74'", period=2, home=har, away=iro, plays=goals)
    ft = Game(id="1", start=None, state="post", detail="FT", clock="", period=2, home=har, away=iro, plays=goals)
    app = NS(ctx=NS(), cfg={})
    fire, ground = quiet.fire(app), quiet.ground(app)
    S = quiet.Sky
    shots = [oncall.sign("ON A CALL", "CALL_RED", 1, "FREE AT 11:30", "24 MIN"), oncall.sign("ON A CALL", "CALL_RED", .1, "FREE AT 11:30", "60 MIN"),
             oncall.sign("NEARLY", "CALL_AMBER", 1, "FREE IN", "2 MIN"), oncall.sign("COME IN", "CALL_GREEN"), oncall.sign("RECORDING", "CALL_RED", 1, "QUIET PLEASE", "2:41"),
             oncall.sign("DO NOT DISTURB PLEASE", "CALL_RED", 1, "FREE AT 11:30", "24 MIN"), oncall.sign("ON A CALL", "CALL_RED", 1, "FREE AT 11:30", "24 MIN", W=64),
             oncall.missed_card("", soccer, g, True), oncall.missed_card("", soccer, ft, False),
             fire(0.0, "21:47", S()), fire(5.0, "21:47", S()), ground(0.0, "22:14", S()), ground(3.3, "22:14", S(.9, .9)), ground(3.3, "22:14", S(.9, .3)), ground(3.3, "22:14", S(.9, 0, 1))]
    for i, im in enumerate(shots):
        im.save(os.path.join(out, "%02d.png" % i))
    print("wrote %s (%d frames)" % (out, len(shots)))


if __name__ == "__main__":
    main()
