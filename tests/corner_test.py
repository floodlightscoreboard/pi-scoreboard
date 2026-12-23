#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your score in the corner of whatever else is on (wishlist W144): where it goes, what it covers (nothing), when it
stays away, and that the panel is drawn again when the minute or the score changes under a board that holds still.

    python3 tests/corner_test.py [contact sheet .png]
"""
import os
import sys
import tempfile
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scoreboard import corner, design, render  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.design import text  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard.scenes import Scene  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w") as f:
    f.write("display: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nmatchDay: {cornerScore: true}\n"
            "boards:\n  - {type: clock}\n" % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
design.set_style("floodlight")

KO = datetime(2027, 1, 16, 15, 0, tzinfo=timezone.utc)
soccer = next(lg for lg in LEAGUES.values() if lg.sport == "soccer")
nfl = LEAGUES["nfl"]


def team(a, name, col, score="0"):
    return Team(id=a, abbr=a, name=name, short_name=name, color=col, score=score)


def game(hs="1", as_="0", clock="52'", plays=(), **kw):
    g = Game(id=kw.pop("id", "1"), start=KO, state=kw.pop("state", "in"), detail=clock, clock=clock, period=2,
             home=team("HAR", "Harbour City", "1E7A5A", hs), away=team("IRO", "Ironbridge", "C8102E", as_), **kw)
    g.plays = list(plays)
    return g


class Board:
    """A league board following Harbour City."""
    live_favs = ["Harbour City"]
    key, name, enabled = "prem", "Football", True
    lg = soccer
    games = []

    def active(self):
        return True

    def _scoreboard(self):
        return self


class Other:
    key, name = "weather", "Weather"


mine = Board()
app._sticky_boards = lambda: [mine]
app.ctx.director.favs = ["Harbour City"]
cn = app.corner
app._now = ("board", Other())
check("on from its setting", cn.enabled)


def carry(img, source="rotation", games=None):
    if games is not None:
        mine.games = games
    cn.read()
    cn.begin(source)
    return cn.overlay(img)


def page(rows):
    """Words on a page: (x, y, words)."""
    img = render.canvas(128, 32)
    for x, y, s in rows:
        text(img, x, y, s, "data", design.c("INK"))
    return img


blank = render.canvas(128, 32)
busy = page([(1, y, "HOLT MARSH REY VANCE BRANDT") for y in (0, 8, 16, 24)])
left_only = page([(1, y, "LIGHT RAIN 8C") for y in (1, 12, 23)])
narrow = page([(1, 1, "SATURDAY 16 JANUARY"), (1, 12, "THE GAFFER ORDERS"), (1, 23, "SOME MORE")])
small = page([(1, 0, "HARBOUR CITY V CALDER"), (1, 7, "FENWICK V REDWOOD UTD"), (1, 24, "NORTHFIELD V CALDER")])


def untouched(before, after):
    """Everything that was lit is still there, dot for dot."""
    a, b = before.convert("RGB").load(), after.convert("RGB").load()
    return all(b[x, y] == a[x, y] for y in range(32) for x in range(128) if max(a[x, y]) > corner.LIT)


one = [game()]
shots = []
for name, img in (("empty", blank), ("left", left_only), ("words", narrow), ("small", small)):
    out = carry(img, games=one)
    shots.append((name, out))
    check("%s: it's there (%s), and covers nothing" % (name, cn._mode), cn._mode in ("strip", "stack") and untouched(img, out)
          and out.tobytes() != img.convert("RGB").tobytes())
    x, y, w, h = cn._rect
    check("...two dots in from the lit edges: %s" % (cn._rect,), x >= 2 and x + w <= 126 and y >= 1 and y + h <= 31)

# --- a full board
out = carry(busy, games=one)
check("a full board keeps all of itself to begin with", cn._mode == "full" and out.tobytes() == busy.tobytes())
cn._from -= corner.FIRST + corner.SLIDE + 0.5
out = cn.overlay(busy)
shots.append(("full board, 2 s in", out))
check("...then the strip is up along the bottom, nine dots", out.crop((0, 0, 128, 23)).tobytes() == busy.crop((0, 0, 128, 23)).tobytes()
      and out.tobytes() != busy.tobytes())
cn._from -= corner.UP + 1
check("...and away again", cn.overlay(busy).tobytes() == busy.tobytes())
cn._from -= corner.EVERY - corner.UP
check("...and back 20 seconds later", cn.overlay(busy).tobytes() != busy.tobytes())

# --- a snowflake isn't a word; a scroll moves it, then sends it to the bottom
snowy = blank.copy()
snowy.putpixel((100, 26), (200, 200, 200))
snowy.putpixel((110, 28), (200, 200, 200))
carry(snowy, games=one)
check("a snowflake or two doesn't move it", cn._rect[0] + cn._rect[2] == 126)

# --- when it stays away
for src in ("live", "matchday", "celebration", "ember", "screen_off", "idle", "whileout", "walkout", "setup", "highlights"):
    check("not on: %s" % src, carry(blank, src, one).tobytes() == blank.tobytes())
app._now = ("board", mine)
check("not on the same competition's board, which has the score already", carry(blank, games=one).tobytes() == blank.tobytes())
app._now = ("board", Other())
app._celebrating = True
check("not on a celebration", carry(blank, games=one).tobytes() == blank.tobytes())
app._celebrating = False
hidden = game()
hidden.hidden = True
check("nothing for a game you're recording", carry(blank, games=[hidden]).tobytes() == blank.tobytes())
check("nothing for a game that isn't on", carry(blank, games=[game(state="post")]).tobytes() == blank.tobytes())
check("nothing for a score it can't read", carry(blank, games=[game("?", "?")]).tobytes() == blank.tobytes())
real = app.ctx.spoiler
app.ctx.spoiler = lambda *a, **k: True
check("nothing in Spoiler mode", carry(blank, games=one).tobytes() == blank.tobytes())
app.ctx.spoiler = real
cn.configure({"cornerScore": False})
check("nothing when it's off", carry(blank, games=one).tobytes() == blank.tobytes())
cn.configure({"cornerScore": True})

# --- what it says
b = (carry(blank, games=[game(plays=[{"kind": "goal", "player": "Jan Okafor", "clock": "23'"}])]), cn._picture())[1]
check("football: home first, the minute, the last scorer: %s" % b,
      (b["left"], b["right"], b["ls"], b["rs"], b["clock"]) == ("HAR", "IRO", "1", "0", "52'") and "23'" in b["last"])
b = (carry(blank, games=[game(clock="HT")]), cn._picture())[1]
check("half time says HT: %s" % b["clock"], b["clock"] == "HT")
mine.lg = nfl
g = game("24", "17", "4:12")
g.period = 3
shots.append(("NFL", carry(blank, games=[g])))
b = cn._picture()
check("American sports: away first, Q3 4:12: %s" % b, (b["left"], b["clock"]) == ("IRO", "Q3 4:12"))
mine.lg = soccer
two = [game(), game(id="2")]
carry(blank, games=two)
ids = set()
base = time.monotonic
for k in (0, 10):
    corner.time.monotonic = lambda k=k: 1000.0 + k
    ids.add(cn._picture()["id"])
corner.time.monotonic = base
check("two of yours on at once take turns", ids == {"1", "2"})

# --- a goal: the flash, the growth into the celebration, the shrink
carry(blank, games=[game("1", "0")])
cn.overlay(blank)
mine.games = [game("2", "0")]
cn.read()
cn.overlay(blank)
check("your goal flashes your side: %s" % (cn._flash[0],), cn._flash[0] == "left" and cn.moving())
mine.games = [game("1", "0")]
cn._flash = ("", -1e9)
cn.read()
cn.overlay(blank)
check("one ruled out doesn't", cn._flash[0] == "")
last = cn.overlay(blank)
steps = cn.grow(last)
solid = steps[-1].getcolors(4) if steps else None
check("it grows to fill the panel: %d steps, %s" % (len(steps), solid), len(steps) == 7 and solid and len(solid) == 1)
shots += [("grow %d" % i, s) for i, s in enumerate(steps[1:6:2])]
cn.grew()
back = cn.overlay(blank)
check("...and shrinks back afterwards", back.tobytes() != last.tobytes() and cn.moving())
cn._shrink = -1e9
cn.overlay(blank)
app.display.show(last)
no = app.display.frame_no
app._grow_corner()
check("...and the board does both around a celebration: %d frames" % (app.display.frame_no - no),
      app.display.frame_no - no == 7 and time.monotonic() - cn._shrink < 1)
cn._shrink = -1e9
cn._seen = (time.monotonic() - 5, cn._rect, (1, 2, 3))
check("no growing when it hasn't been on the panel", cn.grow(last) == [])

# --- on the real display loop: a board that holds still is drawn again when the score changes
seen = []
real_show = app.display.show


def show(img):
    seen.append(img.convert("RGB").tobytes())
    return real_show(img)


app.display.show = show
app._slide = lambda img: None
app.glance.state = lambda wait=True: (None, None)


class Still(Scene):
    def frames(self, w, h):
        yield left_only.copy(), 1.6


mine.games = [game("1", "0", "52'")]
cn.read()
import threading  # noqa: E402


def later():
    mine.games = [game("1", "0", "53'")]
    cn.read()


threading.Timer(0.5, later).start()
app.play([Still()], why=("rotation", "Weather", "", ""))
check("the minute goes up under a page that isn't moving: %d different frames" % len(set(seen)), len(set(seen)) == 2)
check("...without redrawing it all the time: %d" % len(seen), len(seen) <= 4)
seen.clear()
mine.games = []
cn.read()
app.play([Still()], why=("rotation", "Weather", "", ""))
check("no game on: the page is left alone", len(seen) == 1 and seen[0] == left_only.convert("RGB").tobytes())
cn.source = "live"
app.play([Still()], why=("hold", "Weather", "", ""))
check("afterwards it knows what it interrupted: %s" % cn.source, cn.source == "live")

# --- what it costs a frame
mine.games = one
cn.read()
cn.begin("rotation")
cost = []
for _ in range(100):
    t = time.perf_counter()
    cn.overlay(left_only)
    cost.append((time.perf_counter() - t) * 1000)
ms = sorted(cost)[25]                                      # (a busy computer makes some of them slow, not most)
check("under 2 ms a frame here: %.2f" % ms, ms < 2)

if len(sys.argv) > 1:
    from PIL import Image, ImageDraw
    sheet = Image.new("RGB", (2 * 520, (len(shots) + 1) // 2 * 144), (52, 52, 58))
    d = ImageDraw.Draw(sheet)
    for i, (name, img) in enumerate(shots):
        x, y = i % 2 * 520, i // 2 * 144
        d.text((x + 2, y + 1), name, fill=(255, 255, 255))
        sheet.paste(img.convert("RGB").resize((512, 128), 0), (x, y + 14))
    sheet.save(sys.argv[1])
print("\nall good" if not bad else "\n%d problems: %s" % (len(bad), bad))
sys.exit(1 if bad else 0)
