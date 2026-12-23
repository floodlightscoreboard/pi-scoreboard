#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The results, typed out (wishlist W15): when an afternoon is over, whose league goes first, and what's typed.

    python3 tests/typed_test.py [contact sheet .png]
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scoreboard import design, typedresults as T  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nmatchDay: {typedResults: true}\n"
            "boards:\n  - {type: clock}\n" % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
design.set_style("floodlight")
soccer = next(lg for lg in LEAGUES.values() if lg.sport == "soccer")
rugby = next(lg for lg in LEAGUES.values() if lg.sport == "rugby")
KO = datetime(2027, 1, 16, 15, 0, tzinfo=timezone.utc)           # a Saturday
NOW = [KO + timedelta(minutes=112)]
app.ctx.clock.now = lambda: app.ctx.clock.local(NOW[0])


def team(name, score):
    return Team(id=name, abbr=name[:3].upper(), name=name, short_name=name.split()[0], score=str(score))


def game(a, x, b, y, state="post", ko=KO, detail="FT", hidden=False):
    g = Game(id=a + b, start=ko, state=state, detail=detail, clock="", period=2, home=team(a, x), away=team(b, y))
    g.hidden = hidden
    return g


class Board:
    kind, enabled = "league", True

    def __init__(self, key, lg, games, favs=()):
        self.key, self.lg, self.games, self.favs = key, lg, games, list(favs)

    def _scoreboard(self):
        return self


def look(*boards):
    app.boards = list(boards)
    t = app.ctx.typed
    t._at, t._next = -1e9, None
    return t.due()


GAMES = [game("Harbour City", 3, "Ironbridge", 1), game("Fenwick", 0, "Calder", 0), game("Redwood United", 7, "Moreland", 0),
         game("Northfield", 1, "Lakeport", 2)]
check("on from its setting", app.ctx.typed.enabled)
a = Board("one", soccer, GAMES)
hit = look(a)
check("an afternoon that's over is due", hit is not None and hit[0] is a and len(hit[1]) == 4)
check("...and the board says so too", app._typed_due())
check("not with one still on", look(Board("one", soccer, GAMES + [game("Ashworth", 1, "Granite", 1, "in", detail="88'")])) is None)
check("not with one still to come", look(Board("one", soccer, GAMES + [game("Ashworth", 0, "Granite", 0, "pre", KO + timedelta(minutes=90))])) is None)
check("half past five isn't the afternoon: it doesn't wait for that",
      look(Board("one", soccer, GAMES + [game("Ashworth", 0, "Granite", 0, "pre", KO + timedelta(minutes=150))])) is not None)
check("one that's off doesn't hold it up", look(Board("one", soccer, GAMES + [game("Ashworth", 0, "Granite", 0, "pre", detail="Postponed")])) is not None)
check("two games aren't an afternoon", look(Board("one", soccer, GAMES[:2])) is None)
check("a game you're recording is left out", len(look(Board("one", soccer, GAMES[:3] + [game("Ashworth", 4, "Granite", 0, hidden=True)]))[1]) == 3)
b = Board("two", rugby, [game("Fenwick", 24, "Calder", 17), game("Marlow", 7, "Sable", 36), game("Tarn", 12, "Holt", 12)], ["Fenwick"])
check("your team's league goes first", look(a, b)[0] is b)
real = app.ctx.spoiler
app.ctx.spoiler = lambda *x, **k: True
check("not in Spoiler mode", look(a) is None)
app.ctx.spoiler = real
md = app.ctx.matchday
cur = md.current
md.current = lambda *x: ("live", None)
check("not during your live game", look(a) is None)
md.current = cur
NOW[0] = KO + timedelta(hours=6)
check("not at nine at night: it isn't news any more", look(a) is None)
NOW[0] = KO + timedelta(minutes=112)

played = []
app.play = lambda scenes, transition=False, why=None: played.append((why, list(scenes[0].frames(128, 32))))
a.favs = ["Harbour City"]
look(a)
check("it plays between boards", app._typed_spot() and played[-1][0][0] == "typed")
app.ctx.typed._at = -1e9
check("...once", app.ctx.typed.due() is None)
seq = played[-1][1]
secs = sum(d for _, d in seq)
check("four results take under a minute: %.0f s" % secs, 15 < secs < 45)
check("every frame is the panel's size", all(im.size == (128, 32) for im, _ in seq))
fast = [d for _, d in seq if d < 0.05]
check("the paper rolls: %d quick frames" % len(fast), len(fast) == 3 * 4)
check("seven is spelt out in football, not in rugby", T._score(7, True) == "7 (SEVEN)" and T._score(7, False) == "7" and T._score(6, True) == "6")
check("yours yellow, a beaten side grey, a draw white", (T._ink(True, -3), T._ink(False, -1), T._ink(False, 0))
      == (design.c("YOU"), design.c("QUIET"), design.c("INK")))
long = team("Kingsbridge and Marlow Wanderers", 1)
long.short_name, long.abbr = "Kingsbridge", "KMW"
check("a long name gives way to the short one: %s" % T._name(long, 128), T._name(long, 128) == "KINGSBRIDGE")
check("...and so does one with a seven to spell: %s" % T._name(GAMES[2].home, 128, "7 (SEVEN)"), T._name(GAMES[2].home, 128, "7 (SEVEN)") == "REDWOOD")
for W, H in ((64, 32), (128, 64), (192, 32), (256, 64)):
    fr = T.frames([((T._name(g.home, W), int(g.home.score), T._name(g.away, W), int(g.away.score), -1), T._names(g.home, W), T._names(g.away, W)) for g in GAMES],
                  "SATURDAY", "16:52", "PREM", True, W, H)
    check("%dx%d: every frame fits" % (W, H), all(im.size == (W, H) for im, _ in fr))

if len(sys.argv) > 1:
    from PIL import Image, ImageDraw
    at, ends = 0, []
    for _, d in seq:
        at += d
        ends.append(at)
    want = [1.0, 2.4, 3.4, 4.6, 6.0, 8.5, 11, 13.5, 16, 19, secs - 6, secs - 1]
    sheet = Image.new("RGB", (2 * 520, (len(want) + 1) // 2 * 144), (52, 52, 58))
    d = ImageDraw.Draw(sheet)
    for i, w in enumerate(want):
        img = seq[next((k for k, e in enumerate(ends) if e > w), len(seq) - 1)][0]
        x, y = i % 2 * 520, i // 2 * 144
        d.text((x + 2, y + 1), "%.1f s" % w, fill=(255, 255, 255))
        sheet.paste(img.convert("RGB").resize((512, 128), 0), (x, y + 14))
    sheet.save(sys.argv[1])
print("\nall good" if not bad else "\n%d problems: %s" % (len(bad), bad))
sys.exit(1 if bad else 0)
