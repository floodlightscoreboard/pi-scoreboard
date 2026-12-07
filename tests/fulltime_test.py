#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The full-time card's table line survives a restart (25 Oct, MUN 0-3 BOU).

Installing an update restarts the board. The position before kick-off was only kept in
memory, so a full-time card drawn after the restart couldn't work out the move and just
said LOST, which the score already says. Now: the position is kept on disk, it's noted
from the event engine whatever the panel shows, the card shows the move alone
("DOWN TO 16TH"), and with no position from before but a table that has the game it
says where you are now ("NOW 16TH").

    python3 tests/fulltime_test.py
"""
import os
import sys
import tempfile
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import cards, design  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


design.set_style("floodlight")
EPL = LEAGUES["epl"]


class Espn:
    def __init__(self):
        self.rows = {"MAN": (13, 8)}
        self.asked = 0

    def standings(self, lg, ttl=None):
        self.asked += 1
        return [{"name": "", "rows": [{"abbr": a, "name": a, "rank": str(r), "played": str(p)}
                                      for a, (r, p) in self.rows.items()]}]


def game(state, hs="0", as_="3", gid="401"):
    return Game(id=gid, start=None, state=state, detail="FT" if state == "post" else "60'", clock="", period=2,
                home=Team(id="360", abbr="MAN", name="Manchester United", score=hs),
                away=Team(id="349", abbr="BOU", name="Bournemouth", score=as_))


def fresh():
    """What a restart does to the module: memory gone, the disk kept."""
    for d in (cards._BEFORE, cards._STAMP, cards._TRIED, cards._LOADED):
        d.clear()


said = []
real_cf = cards.centre_fit
cards.centre_fit = lambda img, y, s, col, roles=("data_bold",), **k: (said.append((s, col)), real_cf(img, y, s, col, roles, **k))[1]


def ft_line(ctx, g):
    said.clear()
    cards.fulltime_card(ctx, g, "epl", EPL, "Manchester United", [])
    return said[-1]


tmp = tempfile.mkdtemp()
espn = Espn()
events = SimpleNamespace(favs=["Manchester United"])
ctx = SimpleNamespace(width=128, height=32, data_dir=tmp, espn=espn, events=events, livetables=None,
                      logos=SimpleNamespace(get=lambda *a, **k: None))

# 1. noted from the event engine during the game (the panel was showing something else)
handle = cards.on_event(ctx)
handle(SimpleNamespace(kind="reading", game=game("in", "0", "1"), lg=EPL, mine=True))
check("noted at the first reading of your live game: 13th after 8 games (%s)" % (cards._BEFORE.get("401"),),
      cards._BEFORE.get("401") == (13, 8))
check("...and kept on disk", os.path.exists(os.path.join(tmp, "table_before.json")))
n = espn.asked
for _ in range(5):
    handle(SimpleNamespace(kind="reading", game=game("in", "0", "2"), lg=EPL, mine=True))
check("...asked once, not every reading", espn.asked == n)
handle(SimpleNamespace(kind="reading", game=game("in", gid="402"), lg=EPL, mine=False))
check("...not for other people's games", "402" not in cards._BEFORE)

# 2. the update is installed after full time: the board restarts
fresh()
espn.rows = {"MAN": (16, 9)}
line, col = ft_line(ctx, game("post"))
check("after a restart the card still shows the move: %r (was 'LOST')" % line, line == "DOWN TO 16TH")
check("...in AGAINST red (the colour still says how it went)", col == design.c("AGAINST"))

# 3. ESPN's table hasn't caught up yet: nothing about the table, just the result
fresh()
espn.rows = {"MAN": (13, 8)}
line, _ = ft_line(ctx, game("post"))
check("before ESPN's table has the game: the result word (%r)" % line, line == "LOST")

# 4. no position from before at all, but the live table knows the games played at kick-off
fresh()
os.remove(os.path.join(tmp, "table_before.json"))
espn.rows = {"MAN": (16, 9)}
ctx.livetables = SimpleNamespace(_base={"401": {"played": {"360": 8}}}, snapshot=lambda lg: None)
line, _ = ft_line(ctx, game("post"))
check("nothing kept from before, ESPN's table has the game: %r" % line, line == "NOW 16TH")
fresh()
espn.rows = {"MAN": (13, 8)}
ft_line(ctx, game("post"))
check("...ESPN's table doesn't have it yet: today's position is noted as before (%s)" % (cards._BEFORE.get("401"),),
      cards._BEFORE.get("401") == (13, 8))
espn.rows = {"MAN": (16, 9)}
line, _ = ft_line(ctx, game("post"))
check("...so once it does, the move: %r" % line, line == "DOWN TO 16TH")

# 5. the move alone, never the result word as well; a win and a stay too
fresh()
ctx.livetables = None
for gid, before, after, score, want in (("501", (5, 8), (1, 9), ("2", "0"), "UP TO 1ST"),
                                        ("502", (20, 8), (20, 9), ("1", "1"), "STAYS 20TH")):
    cards._BEFORE[gid] = before
    espn.rows = {"MAN": after}
    line, _ = ft_line(ctx, game("post", *score, gid=gid))
    check("%s-%s: %r" % (score + (line,)), line == want)

# 6. a cup game (no table row): the word, and the table isn't asked for every reading
fresh()
espn.rows = {}
n = espn.asked
for _ in range(5):
    handle(SimpleNamespace(kind="reading", game=game("in", gid="601"), lg=EPL, mine=True))
check("no table row: asked once in ten minutes, not every reading (%d)" % (espn.asked - n), espn.asked - n == 1)
line, _ = ft_line(ctx, game("post", "2", "1", gid="601"))
check("...and the card says WON (%r)" % line, line == "WON")

cards.centre_fit = real_cf
print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
