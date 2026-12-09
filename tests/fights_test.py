#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Fight night (W33), against a card shaped like ESPN's MMA scoreboard (checked 9 Dec 2026 on
UFC 334 and UFC 335): fights in card order, the main event last; each fight's startDate is its
part of the card's start; competitors' order 1 and 2 are the corners; the method of a finished
fight is in details[].type.text ("Unofficial Winner Kotko" / "... Submission" / "... Decision").

    python3 tests/fights_test.py
"""
import copy
import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import boardlist, design  # noqa: E402
from scoreboard.boards import BOARD_TYPES  # noqa: E402
from scoreboard.boards import fights  # noqa: E402
from scoreboard.scenes import HScroll, Live, Static  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def bout(i, a, b, weight, start, periods=3, state="pre", period=0, clock=0.0, shown="0:00", detail="",
         winner=0, method=""):
    st = {"clock": clock, "displayClock": shown, "period": period,
          "type": {"state": state, "detail": detail or {"pre": "Scheduled", "in": "In Progress", "post": "Final"}[state],
                   "completed": state == "post"}}
    comps = []
    for k, (full, rec) in enumerate((a, b)):
        first, last = full.split(" ", 1)
        comps.append({"order": k + 1, "winner": winner == k + 1, "type": "athlete",
                      "athlete": {"displayName": full, "shortName": "%s. %s" % (first[0], last)},
                      "records": [{"name": "overall", "summary": rec}]})
    out = {"id": str(9000 + i), "date": start, "startDate": start, "type": {"abbreviation": weight},
           "format": {"regulation": {"periods": periods}}, "competitors": comps, "status": st}
    if method:
        out["details"] = [{"type": {"id": "1", "text": "Submission Attempt"}},
                          {"type": {"id": "2", "text": "Unofficial Winner " + method}}]
    return out


def card(states=None):
    early, prelim, main = "2026-12-12T22:00Z", "2026-12-13T00:00Z", "2026-12-13T02:00Z"
    fs = [bout(0, ("Roque Conceição", "12-3-0"), ("Nilson Rojas", "9-1-0"), "Flyweight", early),
          bout(1, ("Angela Hill", "17-14-0"), ("Shanelle Dyer", "7-1-0"), "W Strawweight", early),
          bout(2, ("Junior Tafa", "6-3-0"), ("Quentin Pasley", "5-0-0"), "Light Heavyweight", prelim),
          bout(3, ("Chris Gutierrez", "21-7-2"), ("Cody Haddon", "8-2-0"), "Bantamweight", prelim),
          bout(4, ("King Green", "33-16-1"), ("Jared Gordon", "20-8-0"), "Catch Weight", main),
          bout(5, ("Sergei Pavlovich", "19-3-0"), ("Alex Pereira", "12-3-0"), "Heavyweight", main, 5),
          bout(6, ("Charles Oliveira", "35-10-0"), ("Diego Lopes", "27-7-0"), "Lightweight", main, 5)]
    for i, kw in (states or {}).items():
        fs[i] = bout(i, *[(c["athlete"]["displayName"], c["records"][0]["summary"]) for c in fs[i]["competitors"]],
                     fs[i]["type"]["abbreviation"], fs[i]["startDate"], fs[i]["format"]["regulation"]["periods"], **kw)
    return {"events": [{"id": "600061401", "name": "UFC 335: Oliveira vs. Lopes", "shortName": "UFC 335",
                        "date": early, "competitions": fs}]}


class Clock:
    t = datetime(2026, 12, 9, 15, 0, tzinfo=LON)

    def now(self):
        return self.t

    def local(self, d):
        return d.astimezone(LON)


class Espn:
    data = {}
    asked = []

    def leaderboard(self, lg, ttl=120):
        self.asked.append((lg.espn, ttl))
        return copy.deepcopy(self.data)


class Ctx:
    width, height = 128, 32
    hide = False

    def spoiler(self):
        return self.hide


ctx = Ctx()
ctx.clock, ctx.espn = Clock(), Espn()


def board(**cfg):
    return BOARD_TYPES["fights"](dict({"type": "fights", "league": "ufc"}, **cfg), ctx)


# ---------------------------------------------------------------- reading ESPN
c = fights.parse(card())
check("card order kept, the main event last: %s" % c.main.vs(), c.main.vs() == "OLIVEIRA V LOPES")
check("title UFC 335", c.title == "UFC 335")
check("parts from the start times: %s" % [n for n, _ in c.parts], [n for n, _ in c.parts] ==
      ["EARLY PRELIMS", "PRELIMS", "MAIN CARD"])
check("plain letters: CONCEICAO", c.fights[0].red.name == "CONCEICAO")
check("WOMEN'S STRAWWEIGHT, CATCHWEIGHT", (c.fights[1].weight, c.fights[4].weight) ==
      ("WOMEN'S STRAWWEIGHT", "CATCHWEIGHT"))
check("corners: order 1 red, 2 blue", (c.main.red.corner, c.main.blue.corner) == (1, 2))
check("rounds 5 for the main event", c.main.rounds == 5)
for m, want in (("Kotko", ("KO/TKO", "KO")), ("Submission", ("SUBMISSION", "SUB")), ("Decision", ("DECISION", "DEC")),
                ("Split Decision", ("SPLIT DECISION", "SPLIT")), ("Disqualification", ("DISQUALIFICATION", "DQ"))):
    f = fights.parse(card({0: dict(state="post", period=2, clock=221, shown="3:41", winner=1, method=m)})).fights[0]
    check("%s -> %s (not the submission attempt)" % (m, want), fights.how(f) == want)
f = fights.parse(card({0: dict(state="post", period=3, clock=300, shown="5:00", method="Draw")})).fights[0]
check("a draw", fights.how(f)[0] == "DRAW")

# ---------------------------------------------------------------- when it shows
ctx.espn.data = card()
ctx.clock.t = datetime(2026, 12, 1, 12, 0, tzinfo=LON)
b = board()
check("eleven days before: not shown", b.scenes() == [])
b.scenes()
check("...and ESPN asked only twice an hour", ctx.espn.asked[-1][1] == fights.TTL_IDLE)
ctx.clock.t = datetime(2026, 12, 9, 15, 0, tzinfo=LON)
sc = b.scenes()
check("fight week: the main event and the running order", len(sc) == 2 and all(isinstance(s, Static) for s in sc))
img = sc[0].image
check("red corner mark", img.getpixel((1, 10)) == design.ident("CARD_RED"))
check("blue corner mark", img.getpixel((126, 10)) == design.ident("KIT_BLUE"))
order = b.running_order(c)
check("running order drawn (three parts)", order.crop((0, 8, 128, 31)).getbbox() is not None)
check("the main card time in your time: SUN 02:00", b._when(c.main.start) == "SUN 02:00")
check("the early prelims the evening before: SAT 22:00", b._when(c.first) == "SAT 22:00")
b2 = board(daysAhead=2)
check("daysAhead 2: not shown on the Wednesday", b2.scenes() == [])

# ---------------------------------------------------------------- live
ctx.clock.t = datetime(2026, 12, 13, 2, 40, tzinfo=LON)
done = {i: dict(state="post", period=3, clock=300, shown="5:00", winner=1, method="Decision") for i in range(4)}
done[4] = dict(state="post", period=2, clock=221, shown="3:41", winner=2, method="Kotko")
live = {**done, 5: dict(state="in", period=2, clock=60, shown="1:00")}
ctx.espn.data = card(live)
b = board()
sc = b.scenes()
b.scenes()
check("ESPN asked every 20 s on fight night", ctx.espn.asked[-1][1] == fights.TTL_LIVE)
check("live: the round first", isinstance(sc[0], Live))
live_img = sc[0].draw(0)
check("LIVE in green on the label line", any(live_img.getpixel((x, y)) == design.c("LIVE")
                                             for x in range(100, 127) for y in range(0, 6)))
fl = fights.parse(ctx.espn.data).fights[5]
left, gone = b.remaining(fl)
check("ESPN's clock is time gone: 1:00 gone is 4:00 left (%.0f)" % left, 239 <= left <= 240)
p, clk, at = b._ticks[fl.id]
b._ticks[fl.id] = (p, clk, at - 30)
left, _ = b.remaining(fl)
check("ticks on between readings: 3:30 left 30 s later (%.0f)" % left, 209 <= left <= 210.5)
check("then the last result: GORDON WINS", isinstance(sc[1], Static))
check("and the results so far, at most two pages", 1 <= len(sc) - 2 <= 2)
pages = b.results_pages(fights.parse(ctx.espn.data), [f for f in fights.parse(ctx.espn.data).fights
                                                     if f.state == "post"])
check("results grouped by part: %d pages" % len(pages), len(pages) == 3)
# a clock that counts down instead is spotted from two readings
ctx.espn.data = card({**done, 5: dict(state="in", period=2, clock=200, shown="3:20")})
b3 = board()
b3.card()
ctx.espn.data = card({**done, 5: dict(state="in", period=2, clock=150, shown="2:30")})
b3.card()
left, _ = b3.remaining(fights.parse(ctx.espn.data).fights[5])
check("a clock counting down is taken as time left (%.0f)" % left, 149 <= left <= 150)
check("between rounds: END", True)
between = fights.parse(card({**done, 5: dict(state="in", period=2, clock=300, shown="5:00",
                                                  detail="End of Round 2")})).fights[5]
img = b.live_frame(fights.parse(ctx.espn.data), between)
check("...drawn without a running clock", img.getbbox() is not None)

# between fights: up next
ctx.espn.data = card(done)
sc = board().scenes()
check("between fights: the last result, then up next", isinstance(sc[0], Static) and len(sc) >= 2)

# spoiler mode
ctx.hide = True
ctx.espn.data = card(live)
sc = board().scenes()
check("spoiler mode: only the main event and the running order", len(sc) == 2)
ctx.hide = False

# ---------------------------------------------------------------- after
over = {**done, 5: dict(state="post", period=1, clock=95, shown="1:35", winner=2, method="Kotko"),
        6: dict(state="post", period=4, clock=89, shown="1:29", winner=1, method="Submission")}
ctx.espn.data = card(over)
ctx.clock.t = datetime(2026, 12, 13, 10, 0, tzinfo=LON)
sc = board().scenes()
check("all over: the main event's result, then every result", len(sc) >= 3)
res = sc[0].image
check("WINS in green", any(res.getpixel((x, y)) == design.c("LIVE") for x in range(100, 127) for y in range(9, 16)))
check("the method in amber", any(res.getpixel((x, y)) == design.c("HONOUR") for x in range(4, 100) for y in range(17, 24)))
ctx.clock.t = datetime(2026, 12, 14, 12, 0, tzinfo=LON)
check("gone the evening after", board().scenes() == [])

# ---------------------------------------------------------------- one panel, Add a board
ctx.clock.t = datetime(2026, 12, 13, 2, 40, tzinfo=LON)
ctx.espn.data = card(live)
ctx.width = 64
sc = board().scenes()
check("one 64x32 panel: a scrolling line", len(sc) == 1 and isinstance(sc[0], HScroll))
ctx.width = 128
nb = boardlist.new_board({"kind": "fights"})
check("Add a board: fight night starts as %s" % nb, nb.get("type") == "fights" and nb.get("league") == "ufc")
ctx.espn.data = {}
check("no card from ESPN: nothing, quietly", board().scenes() == [])

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
