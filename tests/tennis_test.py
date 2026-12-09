#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The tennis board (W28), against answers shaped like ESPN's tennis scoreboard (checked 9 Dec
2026 on the ATP Finals): events with `major`, groupings by slug (mens-singles, mens-doubles),
matches with round.displayName and status, players with athlete.shortName, flag.alt (the
country's name), curatedRank, winner and linescores {value, tiebreak, winner}. Doubles pairs are
"team" competitors and are left out.

    python3 tests/tennis_test.py
"""
import copy
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import boardlist, design  # noqa: E402
from scoreboard.boards import BOARD_TYPES, tennis  # noqa: E402
from scoreboard.scenes import HScroll, Static  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def player(order, full, country, seed, sets, winner=None):
    first, last = full.split(" ", 1)
    out = {"id": str(order * 1000 + len(full)), "order": order, "type": "athlete", "curatedRank": seed,
           "athlete": {"displayName": full, "shortName": "%s. %s" % (first[0], last), "flag": {"alt": country}},
           "linescores": [{"value": g, "tiebreak": tb, "winner": w} for g, tb, w in sets]}
    if winner is not None:
        out["winner"] = winner
    return out


def match(mid, rnd, state, date, a, b):
    return {"id": mid, "date": date, "round": {"displayName": rnd},
            "status": {"period": max(len(a.get("linescores") or []), 1), "type": {"state": state}}, "competitors": [a, b]}


def slam(events):
    return {"events": events}


def event(name, major, singles, doubles=(), women=()):
    gs = [{"grouping": {"displayName": "Men's Singles", "slug": "mens-singles"}, "competitions": list(singles)}]
    if women:
        gs.append({"grouping": {"displayName": "Women's Singles", "slug": "womens-singles"}, "competitions": list(women)})
    if doubles:
        gs.append({"grouping": {"displayName": "Men's Doubles", "slug": "mens-doubles"}, "competitions": list(doubles)})
    return {"id": "1-2027", "name": name, "shortName": name, "major": major, "groupings": gs}


LIVE_SF = match("1", "Semifinal", "in", "2027-01-30T08:30Z",
                player(1, "Jannik Sinner", "Italy", 1, [(6, None, True), (6, 5, False), (3, None, False)]),
                player(2, "Carlos Alcaraz", "Spain", 2, [(4, None, False), (7, 7, True), (2, None, False)]))
DRAPER = match("2", "Quarterfinal", "in", "2027-01-30T03:00Z",
               player(1, "Jack Draper", "Great Britain", 5, [(7, None, True), (2, None, False)]),
               player(2, "Ben Shelton", "USA", 7, [(5, None, False), (3, None, False)]))
DONE = match("3", "Quarterfinal", "post", "2027-01-29T08:30Z",
             player(1, "Alexander Zverev", "Germany", 3, [(6, None, True), (6, None, True), (6, None, True)], True),
             player(2, "Arthur Fils", "France", 6, [(2, None, False), (3, None, False), (4, None, False)], False))
OLD = match("4", "Round 3", "post", "2027-01-26T08:30Z",
            player(1, "Holger Rune", "Denmark", 9, [(6, None, True), (6, None, True), (6, None, True)], True),
            player(2, "Tommy Paul", "USA", 11, [(1, None, False), (1, None, False), (1, None, False)], False))
TBD = match("5", "Final", "pre", "2027-02-01T08:30Z",
            {"order": 1, "athlete": {"displayName": "TBD"}}, {"order": 2, "athlete": {"displayName": "TBD"}})
PAIR = {"id": "6", "date": "2027-01-30T05:00Z", "round": {"displayName": "Final"},
        "status": {"type": {"state": "in"}},
        "competitors": [{"order": 1, "type": "team", "roster": {"displayName": "A/B"}},
                        {"order": 2, "type": "team", "roster": {"displayName": "C/D"}}]}
WOMEN = match("7", "Semifinal", "in", "2027-01-30T06:00Z",
              player(1, "Emma Raducanu", "Great Britain", 20, [(6, None, True), (1, None, False)]),
              player(2, "Iga Swiatek", "Poland", 2, [(3, None, False), (4, None, False)]))
AO = event("Australian Open", True, [LIVE_SF, DRAPER, DONE, OLD, TBD], [PAIR], [WOMEN])
SMALL = event("Adelaide International", False, [match("8", "Final", "in", "2027-01-30T04:00Z",
                                                    player(1, "Jack Draper", "Great Britain", 1, [(6, None, True)]),
                                                    player(2, "Tommy Paul", "USA", 2, [(2, None, False)]))])


class Clock:
    t = datetime(2027, 1, 30, 9, 0, tzinfo=LON)

    def now(self):
        return self.t

    def local(self, d):
        return d.astimezone(LON)


class Espn:
    data = {}
    asked = []

    def leaderboard(self, lg, ttl=120):
        self.asked.append((lg.espn, ttl))
        return copy.deepcopy(self.data.get(lg.espn, {}))


class Ctx:
    width, height = 128, 32
    hide = False

    def spoiler(self):
        return self.hide


ctx = Ctx()
ctx.clock, ctx.espn = Clock(), Espn()
ctx.espn.data = {"atp": slam([AO]), "wta": slam([AO])}


def board(**cfg):
    return BOARD_TYPES["tennis"](dict({"type": "tennis"}, **cfg), ctx)


ms = tennis.parse(slam([AO]))
check("singles only: no doubles pair, no TBD final (%d matches)" % len(ms), len(ms) == 5 and
      all(m.id not in ("5", "6") for m in ms))
sf = next(m for m in ms if m.id == "1")
check("names and countries: SINNER ITA, ALCARAZ ESP", (sf.a.name, sf.a.country, sf.b.name, sf.b.country) ==
      ("SINNER", "ITA", "ALCARAZ", "ESP"))
check("Great Britain -> GBR, USA -> USA", (next(m for m in ms if m.id == "2").a.country,
                                          next(m for m in ms if m.id == "2").b.country) == ("GBR", "USA"))
check("rounds: SEMI-FINAL, QUARTER-FINAL, ROUND 3", [next(m for m in ms if m.id == i).round for i in "123"] ==
      ["SEMI-FINAL", "QUARTER-FINAL", "QUARTER-FINAL"] and next(m for m in ms if m.id == "4").round == "ROUND 3")
check("tiebreak kept: 6(5) and 7(7)", sf.a.sets[1] == (6, 5, False) and sf.b.sets[1] == (7, 7, True))
check("event name: AUSTRALIAN OPEN, major", sf.event == "AUSTRALIAN OPEN" and sf.major)
check("women's matches marked", next(m for m in ms if m.id == "7").women)

b = board()
sc = b.scenes()
check("the same Grand Slam match on both tours shown once: 3 live, 1 result (%d)" % len(sc), len(sc) == 4)
img = sc[0].image
check("live first: SET 3 in green on the top line", any(img.getpixel((x, y)) == design.c("LIVE")
                                                        for x in range(100, 127) for y in range(0, 6)))
check("the set in play in bold green on both rows", any(img.getpixel((x, y)) == design.c("LIVE")
                                                        for x in range(100, 127) for y in range(10, 17)) and
      any(img.getpixel((x, y)) == design.c("LIVE") for x in range(100, 127) for y in range(21, 28)))
check("ESPN asked every 30 s while a match is live", ctx.espn.asked[-1][1] in (tennis.TTL_DAY, tennis.TTL_LIVE))
b.scenes()
check("...then every 30 s", ctx.espn.asked[-1][1] == tennis.TTL_LIVE)
check("the latest round first: the semi-final before the quarter-final",
      [m.id for m in b.pick(b.matches())[0]][:1] == ["1"])
b2 = board(players=["Draper"])
check("your player first: DRAPER's quarter-final leads", [m.id for m in b2.pick(b2.matches())[0]][0] == "2")
check("today's result after the live ones, the old one left out",
      [m.id for m in b.pick(b.matches())[1]] == ["3"])
check("majors only: the Adelaide final isn't shown", "8" not in [m.id for m in board().matches()])
ctx.espn.data = {"atp": slam([AO, SMALL]), "wta": slam([AO])}
check("...unless your player is in it", "8" in [m.id for m in board(players=["Draper"]).matches()])
check("majorsOnly off: every tournament", "8" in [m.id for m in board(majorsOnly=False).matches()])
check("ATP only: no women's matches", "7" not in [m.id for m in board(tours=["atp"]).matches()])
check("WTA only: only women's matches", [m.id for m in board(tours=["wta"]).matches()] == ["7"])

# the final: CHAMPION, the winner in gold
FINAL = match("9", "Final", "post", "2027-02-01T08:30Z",
              player(1, "Jannik Sinner", "Italy", 1, [(6, None, True), (3, None, False), (7, 7, True)], True),
              player(2, "Novak Djokovic", "Serbia", 4, [(4, None, False), (6, None, True), (6, 4, False)], False))
ctx.espn.data = {"atp": slam([event("Australian Open", True, [FINAL])])}
ctx.clock.t = datetime(2027, 2, 1, 12, 0, tzinfo=LON)
sc = board(tours=["atp"]).scenes()
img = sc[0].image
check("a final: CHAMPION in gold on the top line", any(img.getpixel((x, y)) == design.c("HONOUR")
                                                       for x in range(80, 127) for y in range(0, 6)))
check("the champion's name in gold", any(img.getpixel((x, y)) == design.c("HONOUR") for x in range(15, 60)
                                         for y in range(10, 17)))
check("the runner-up grey", not any(img.getpixel((x, y)) == design.c("INK") for x in range(15, 60)
                                    for y in range(21, 28)))

ctx.hide = True
check("spoiler mode: nothing", board().scenes() == [])
ctx.hide = False
ctx.clock.t = datetime(2027, 2, 3, 12, 0, tzinfo=LON)
check("days after the final: not shown", board(tours=["atp"]).scenes() == [])
ctx.clock.t = datetime(2027, 1, 30, 9, 0, tzinfo=LON)
ctx.espn.data = {"atp": slam([AO])}
ctx.width = 64
sc = board(tours=["atp"]).scenes()
check("one 64x32 panel: a scrolling line", len(sc) == 1 and isinstance(sc[0], HScroll))
ctx.width = 128
nb = boardlist.new_board({"kind": "tennis"})
check("Add a board: tennis starts as %s" % nb, nb.get("type") == "tennis" and nb.get("majorsOnly") is True)
ctx.espn.data = {}
check("no data: nothing, quietly", board().scenes() == [])

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
