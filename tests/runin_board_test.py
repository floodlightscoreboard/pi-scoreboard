#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The end of the football season on the free board (23 Dec 2026): two-legged ties (legs.py, W86), the EFL
play-off finals as finals (W85), and the switches. The fields are ESPN's: aggregateScore on second legs, the note
("2nd Leg - Hull City advance 2-0 on aggregate") and the round in the event's season. Made-up clubs.

    python3 tests/runin_board_test.py
"""
import os
import sys
import tempfile
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import cards, design, espn, legs, moments, premium, results, settings, tables, testcards  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard.matchday import MatchDay  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def game(hs, as_, agg=None, state="in", note="2nd Leg", slug="semifinals", gid="1", clock="60'", **extra):
    side = lambda i, ha, s, n, a, k: dict({"id": i, "homeAway": ha, "score": str(s), "team": {           # noqa: E731
        "id": i, "abbreviation": n[:3].upper(), "displayName": n + " Town", "shortDisplayName": n, "color": "1f6fd0"}},
        **({"aggregateScore": a} if a is not None else {}), **(extra.get(k) or {}))
    h, a = agg if agg else (None, None)
    return espn.parse_scoreboard({"events": [{"id": gid, "date": "2027-01-27T20:00Z", "season": {"year": 2026, "slug": slug},
        "competitions": [{"date": "2027-01-27T20:00Z", "notes": [{"headline": note}] if note else [],
                          "status": {"period": 2, "displayClock": clock, "type": {"state": state, "completed": state == "post",
                                                                                "shortDetail": "FT" if state == "post" else clock}},
                          "competitors": [side("10", "home", hs, "Harbour", h, "home"),
                                          side("20", "away", as_, "Ironbridge", a, "away")]}]}]}).games[0]


g = game(0, 0, (2, 1.0), "pre", "2nd Leg - Harbour Town lead 2-1 on aggregate")
check("the aggregate and the round are read", g.agg == {"home": 2, "away": 1} and g.round == "semifinals")
check("a first leg or a league game has none", game(1, 0, None, note="1st Leg").agg == {} and legs.aggregate(game(1, 0)) is None)
check("before kick-off: the first leg", legs.aggregate(g) == (2, 1) and legs.says(g)[0] == "HAR LEAD")
check("a goal the aggregate hasn't caught up with still counts", legs.aggregate(game(0, 2, (2, 1))) == (2, 3))
check("...and once it has", legs.aggregate(game(0, 2, (2, 3))) == (2, 3) and legs.says(game(0, 2, (2, 3)))[0] == "IRO THROUGH")
check("TV Sync: an older score, the newer aggregate: never ahead of the card", legs.aggregate(game(0, 1, (2, 3))) == (2, 2)
      and legs.says(game(0, 1, (2, 3)))[0] == "LEVEL ON AGG")
check("joined part-way through", legs.aggregate(game(1, 0, (3, 1), gid="2")) == (3, 1) and legs.first_leg(game(1, 0, (3, 1), gid="2")) == (2, 1))
end = game(0, 1, (3, 2), "post", "2nd Leg - Harbour Town advance 3-2 on aggregate", gid="3")
check("over: through on aggregate, though they lost on the night", legs.through(end).abbr == "HAR" and legs.says(end)[0] == "HAR GO THROUGH")
pens = game(1, 0, (2, 2), "post", "2nd Leg - Tied on aggregate - Ironbridge Town advance 4-2 on penalties", gid="4")
check("level: whoever ESPN says advanced", legs.through(pens).abbr == "IRO")
flag = game(1, 0, (2, 2), "post", "2nd Leg", gid="5", home={"advance": True}, away={"advance": False})
check("...from its flag too", legs.through(flag).abbr == "HAR")
check("...and nobody until it does", legs.through(game(1, 0, (2, 2), "post", "2nd Leg", gid="6")) is None)
check("an odd aggregate is none", game(1, 0, ("x", None)).agg == {})

# the play-off finals
f = game(0, 0, None, "pre", "", "promotion-final")
check("an EFL play-off final is a final, by its round or its note", moments.promotion_final(f) and moments.final_game(f)
      and moments.promotion_final(game(0, 0, None, "pre", "Play-off Final", "")))
check("the semi-finals and the eliminators aren't", not any(moments.final_game(game(0, 0, None, "pre", n, s)) for n, s in (
    ("1st Leg", "promotion-semifinals"), ("Eliminator", "promotion-eliminators"), ("Play-off", "knockout-round-playoffs"))))
check("a cup final by its round alone", moments.final_game(game(0, 0, None, "pre", "", "final"))
      and not moments.promotion_final(game(0, 0, None, "pre", "", "final")))
check("a league game isn't", not moments.final_game(game(0, 0, None, "pre", "", "2026-27-english-premier-league")))
check("play-off legs stay out of a table worked out from results", results.knockout("2nd Leg - Harbour Town lead 2-1 on aggregate"))

# the switches
src = open(os.path.join(os.path.dirname(HERE), "scoreboard", "settings.py")).read()
check("two switches: two legs free, the lines Premium", "'twoLegs')" in src and settings.premium_of(("matchDay", "twoLegs")) == ""
      and settings.premium_of(("matchDay", "zoneLines")) == "zonelines")
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
                     "boards:\n  - {type: clock}\n" % os.path.join(tmp, "d"))
app = App(cfg, preview=True)
md = MatchDay(app.ctx)
md.configure({})
check("both off by default", md.two_legs is False and md.zone_lines is False)
md.configure({"twoLegs": True, "zoneLines": True})
check("on: the lines need the pack", md.two_legs is True and md.zone_lines == (premium.module("zonelines") is not None))

# the cards
design.set_style("floodlight")
lg = LEAGUES["eflcup"]
lv = game(1, 0, (3, 2), gid="7")
legs.first_leg(lv)
seg = lambda t: "".join(s for s, _ in legs.live_line(lv, lg, t) or [])          # noqa: E731
check("the live card's line takes turns", [seg(t) for t in (0, 6, 9)] == ["", "AGG 3-2", "HAR THROUGH"])
a = cards.live_card(md, lv, "eflcup", lg, [], ["Harbour"], 7.0).tobytes()
md.two_legs = False
check("...on the card with the switch on, not with it off", a != cards.live_card(md, lv, "eflcup", lg, [], ["Harbour"], 7.0).tobytes())
fr = legs.tie_frames(app.ctx, lv, "eflcup", lg, ["Harbour"])
check("the tie card: the aggregate, then the legs", len(fr) == 2 and fr[0][0].size == (128, 32))
check("...not on a 64-wide panel", legs.tie_frames(app.ctx, lv, "eflcup", lg, [], 64, 32) == [])
b = NS(ctx=app.ctx, lg=lg, key="eflcup", width=128, height=32, favs=["Ironbridge"], spoils=lambda g_: False,
       _scoreboard=lambda: NS(games=[game(1, 0, None, gid="8"), lv, end]))
check("the cup's board: the second legs only", len(legs.board_scenes(b)) == 2)
b.spoils = lambda g_: True
check("...none in spoiler mode", legs.board_scenes(b) == [])

# the final whistle
got = []
cel = app.ctx.celebrations
cel.enabled = cel.wins = True
cel._push = lambda ev, key: got.append(ev)
app.ctx.matchday.configure({"twoLegs": True})
cel.finished(end, "eflcup", "soccer", True, True)
check("through though beaten on the night: celebrated, THROUGH 3-2", len(got) == 1 and got[0].tag == "THROUGH 3-2")
got.clear()
cel.finished(end, "eflcup", "soccer", True, False)
check("...and the side that won on the night but is out: not", got == [])
cel.finished(game(2, 0, None, "post", ""), "eflcup", "soccer", True, True)
check("an ordinary win is as it was", got[0].tag == "FULL TIME")

# the table's lines
rows = [{"rank": i + 1, "abbr": "T%02d" % i, "name": "", "points": str(60 - i), "played": "40", "diff": "0"} for i in range(24)]
mark = design.ident("LINE_UP")
kit = lambda r: [design.c("QUIET")]                                              # noqa: E731
plain = [im.tobytes() for im, _ in tables.full_table_scene("X", rows, kit, [], "soccer", 0.05, 1.0).frames(128, 32)]
same = [im.tobytes() for im, _ in tables.full_table_scene("X", rows, kit, [], "soccer", 0.05, 1.0, lines=None).frames(128, 32)]
lined = [im.tobytes() for im, _ in tables.full_table_scene("X", rows, kit, [], "soccer", 0.05, 1.0, lines={1: mark}).frames(128, 32)]
check("a line on the full table; without it, the table's unchanged", plain == same and plain != lined)
held = [im for im, d in tables.full_table_scene("X", rows, kit, [], "soccer", 0.05, 1.0, lines={20: mark}).frames(128, 32) if d >= 1]
check("...and one that falls between two pages shows on the next", any(im.getpixel((1, design.row(0) - 1)) == mark for im in held)
      and held[0].getpixel((1, 7)) != mark)
app._lines_tick()                                                                # off or nothing on: quiet
card = NS(ctx=app.ctx, display=NS(width=128, height=32))
n = sum(1 for _ in testcards.t11_scene(card).frames(128, 32))
check("test card T11 plays, with the pack and without", n >= 3)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
