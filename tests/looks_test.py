#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The retro looks' hooks (looks.py, W47/W48) and the half-time board's choice of games (W48).

Without the premium pack every hook answers "no" and the board draws as before; with a pack (a
pretend one here, so this runs without it) the label line, the crests, the frame and the boards
ask it first, and a pack that fails never stops a board. The half-time board: the other games in
your leagues at half time (never yours), between boards for two or more, after your own half-time
card for one or more, once per half-time spell; the full-time board once per round.

    python3 tests/looks_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
import live_demo as ld  # noqa: E402
from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from scoreboard import design, looks, premium, render, style  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.scenes import Static  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def pixels(img):
    w, h = img.size
    px = img.load()
    return [px[x, y] for y in range(h) for x in range(w)]


design.set_style("floodlight")

# ---- no pack: nothing changes
real_pack = looks._pack
looks._pack = lambda: None
check("without the pack a look can't be chosen", looks.set_look("teletext") == "none" and not looks.on())
check("...and the label line is the board's own", design._look_label is None)
img = render.canvas(128, 32)
design.label(img, "PREM", "1/2")
plain = pixels(img)
check("the label line draws as before", any(p != (0, 0, 0) for p in plain[:128 * 7]))
check("the frame is left alone", looks.frame(img) is img)
check("no page search", looks.begin(("board", None), [1, 2], ("rotation",), 128, 32) == [1, 2])
check("crests are crests", looks.crest(28, 28, "BAT", (0, 0, 255)) is None)


# ---- a pretend pack
class Pack:
    def __init__(self):
        self.calls = []

    def header(self, look, img, page, title, right, right_col):
        self.calls.append(("header", look, page, title, right))
        design.box(img, 0, 0, img.width - 1, 6, design.ident("TT_BLUE"))
        return True

    def colours(self, look, img):
        self.calls.append(("colours", look))
        return img.point(lambda v: 255 - v)

    def crest(self, look, w, h, text, colour):
        self.calls.append(("crest", text))
        return render.canvas(w, h)

    def intro(self, look, prev, page, W, H, ctx=None):
        return [Static(render.canvas(W, H), 0.22)]

    def board_scenes(self, look, board):
        raise RuntimeError("the pack went wrong")


pack = Pack()
looks._pack = lambda: pack
check("with the pack Teletext can be chosen", looks.set_look("teletext") == "teletext" and looks.on())
check("an unknown look is off", looks.set_look("vhs") == "none")
looks.set_look("teletext")
img = render.canvas(128, 32)
design.label(img, "PREM", "64'")
check("the label line asks for the page header", pack.calls[-1][:2] == ("header", "teletext")
      and img.getpixel((60, 3)) == design.ident("TT_BLUE"))
inv = looks.frame(render.canvas(4, 4))
check("the frame goes through the look's colours", inv.getpixel((0, 0)) == (255, 255, 255))
check("GIFs and Spotify are left alone", looks.frame(img, "gifs") is img and looks.frame(img, "spotify") is img)
b = style.logo_box(None, None, 28, 28, "prem", "BAT", "1", fallback_text="BAT", fallback_color=(0, 0, 255))
check("crests ask for a block", pack.calls[-1] == ("crest", "BAT") and b.size == (28, 28))


class Board:
    kind, name, key = "weather", "weather", ""
    enabled = True

    def scenes(self):
        return ["own"]


check("a board whose look fails draws its own pages", Board().scenes() == ["own"]
      and looks.board_scenes(Board()) is None)
looks.set_look("amber")
got = looks.begin(("board", Board()), ["a"], ("rotation",), 128, 32)
check("amber has no page search", got == ["a"])
looks.set_look("teletext")
looks._state["page"] = 100
got = looks.begin(("board", Board()), ["a"], ("rotation",), 128, 32)
check("Teletext's page search goes in front of a board from the rotation", len(got) == 2 and got[-1] == "a"
      and looks.page() == 401)
got = looks.begin(("board", Board()), ["a"], ("rotation",), 128, 32)
check("...but not when the page is already up", got == ["a"])
looks.set_sub(1, 4)
check("the page counter", looks.sub() == (1, 4))
looks.set_look("none")
check("off again: the label line is the board's own", design._look_label is None)
img = render.canvas(128, 32)
design.label(img, "PREM", "1/2")
check("...and draws exactly as before", pixels(img) == plain)
looks._pack = real_pack

# ---- the half-time board's games
LON = ZoneInfo("Europe/London")
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write(ld.CONFIG % (os.path.join(tmp, "d"), "4s") + "halfTimeBoard: true\n")
app = App(cfg, preview=True)
app.ctx.http.override = ld.override
app.ctx.celebrations.enabled = False
app.ctx.clock.freeze(datetime(2026, 10, 24, 15, 50, tzinfo=LON))
app.screen_on = lambda: True


class Halftime:
    def __init__(self):
        self.asked = []

    def scenes(self, rows, full, W, H):
        self.asked.append(([r["home"] for r in rows], full))
        return [Static(render.canvas(W, H), 0.1)]


ht = Halftime()
real_module = premium.module
premium.module = lambda name: ht if name == "halftime" else real_module(name)
played = []
app.play = lambda scenes, transition=False, why=None: played.append(why)


def ev(eid, h, a, hs, as_, state, short, start="2026-10-24T14:00Z", sport="soccer"):
    return demo.event(eid, start, h, a, hs, as_, state, short, short, sport=sport)


def fresh():
    app.__dict__.pop("_ht_held", None)
    app.ctx.http._cache.clear()


ld.LIVE["epl"] = {"leagues": [{"name": "EPL"}], "events": [
    ev("21", "359", "382", "1", "0", "in", "HT"), ev("22", "364", "363", "0", "0", "in", "40'")]}
ld.LIVE["prem"] = {"events": []}
ld.LIVE["ucl"] = {"events": []}
fresh()
check("one other game at half time: not between boards", not app._halftime_due())
ld.LIVE["epl"]["events"][1] = ev("22", "364", "363", "0", "0", "in", "HT")
fresh()
check("two at half time: due", app._halftime_due())
check("...and it plays", app._halftime_spot() and played[-1][0] == "between" and ht.asked[-1][1] is False)
check("...lettered in kick-off order", ht.asked[-1][0] == ["Arsenal", "Liverpool"])
fresh()
check("once per half-time spell", not app._halftime_due())
ld.LIVE["prem"] = {"leagues": [{"name": "Prem"}], "events": [
    ev("901", "25907", "25898", "10", "3", "in", "HT", sport="rugby"),
    ev("902", "25903", "25909", "7", "14", "in", "HT", start="2026-10-24T14:05Z", sport="rugby")]}
fresh()
got = app._halftime_games()
check("your game is never on it", "Northampton Saints" not in [r["home"] for r in got["ht"]]
      and "Leicester Tigers" in [r["home"] for r in got["ht"]])
check("your game at half time is noticed", got["mine_ht"])
check("after your own half-time card: a round-up of all the others", app._halftime_spot(own=True)
      and ht.asked[-1][0] == ["Arsenal", "Liverpool", "Leicester Tigers"])
app.ctx.spoiler = lambda: True
fresh()
ld.LIVE["epl"]["events"].append(ev("23", "382", "359", "2", "2", "in", "HT"))
check("never in spoiler mode", not app._halftime_due())
app.ctx.spoiler = lambda: False
app.cfg["halfTimeBoard"] = False
fresh()
check("off unless it's switched on", not app._halftime_due())
app.cfg["halfTimeBoard"] = True

# full time: a round that kicked off together has finished
ld.LIVE["prem"] = {"events": []}
ld.LIVE["epl"] = {"leagues": [{"name": "EPL"}], "events": [
    ev("31", "359", "382", "2", "1", "post", "FT", start="2026-10-24T14:00Z"),
    ev("32", "364", "363", "0", "0", "post", "FT", start="2026-10-24T14:00Z"),
    ev("33", "382", "364", "", "", "pre", "17:30", start="2026-10-24T16:30Z")]}
fresh()
check("a finished round: the full-time board", app._halftime_due() and app._halftime_spot()
      and ht.asked[-1] == (["Arsenal", "Liverpool"], True))
fresh()
check("once per round", not app._halftime_due())
premium.module = real_module

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
