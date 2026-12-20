#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The shop window release (16 Dec 2026): crest spins and the score glint (W148, motion.py), colour-blind
mode (W161, design.py) and big events ahead (W151, bigevents.py). The fourth official's moving boards
(W141) are in touchline_test, the station idents (W147) in the pack's idents_test.

    python3 tests/shopwindow_test.py
"""
import os
import sys
import tempfile
from datetime import date, datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
from scoreboard import bigevents, design, motion, showcase  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def pixels(im):
    px = im.convert("RGB").load()
    return [px[x, y] for y in range(im.height) for x in range(im.width)]


def make_app(extra="", boards="  - {type: clock}\n"):
    tmp = tempfile.mkdtemp()
    p = os.path.join(tmp, "c.yaml")
    open(p, "w").write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1%s}\ndataDir: %s\n"
                       "boards:\n%s" % (extra, os.path.join(tmp, "d"), boards))
    app = App(p, preview=True)
    app.ctx.http.override = lambda k: {"events": []} if ("/scoreboard" in k or "/summary" in k) else demo.override(k)
    app.ctx.clock.freeze(datetime(2026, 12, 19, 15, 1, tzinfo=LON))
    return app


# ---------------------------------------------------------------- W148 crest spins and the glint
app = make_app()
design.set_style("floodlight")
mday = app.ctx.matchday
w = showcase._world()
HAR, IRO = w["teams"][:2]
FOOT = w["foot"]
ko = showcase._game("t-ko", HAR, IRO, "0", "0", app.ctx.clock.now(), clock="1'", period=1)
check("off by default", motion.on() is False)
a0 = mday.live_frame(ko, "epl", FOOT, [], [HAR.abbr], 0.3)
a1 = mday.live_frame(ko, "epl", FOOT, [], [HAR.abbr], 3.0)
check("...the kick-off card is still (t 0.3 = t 3)", pixels(a0) == pixels(a1))
with motion.forced():
    b0 = mday.live_frame(ko, "epl", FOOT, [], [HAR.abbr], 0.3)
    b1 = mday.live_frame(ko, "epl", FOOT, [], [HAR.abbr], 3.0)
    check("on: at kick-off the crests are mid-spin at 0.3 s", pixels(b0.crop((0, 0, 32, 30))) != pixels(b1.crop((0, 0, 32, 30))))
    rs = {tuple(pixels(mday.live_frame(ko, "epl", FOOT, [], [HAR.abbr], i * 0.1).crop((96, 0, 128, 30))))
          for i in range(11)}
    check("...both of them (%d different frames on the right)" % len(rs), len(rs) >= 5)
    check("...and settled after a second", pixels(b1) == pixels(a1))
    later = showcase._game("t-ko2", HAR, IRO, "0", "0", app.ctx.clock.now(), clock="34'", period=1)
    c0 = mday.live_frame(later, "epl", FOOT, [], [HAR.abbr], 0.3)
    c1 = mday.live_frame(later, "epl", FOOT, [], [HAR.abbr], 3.0)
    check("...not at 34' (only at kick-off)", pixels(c0) == pixels(c1))
    # a goal: the score rolls, the scorer's crest spins, the glint runs
    g0 = showcase._game("t-goal", HAR, IRO, "0", "0", app.ctx.clock.now(), clock="22'", period=1)
    mday.live_frame(g0, "epl", FOOT, [], [HAR.abbr], 5.0)
    g1 = showcase._game("t-goal", HAR, IRO, "1", "0", app.ctx.clock.now(), clock="23'", period=1)
    frames = [mday.live_frame(g1, "epl", FOOT, [], [HAR.abbr], 5.0 + i * 0.1) for i in range(20)]
    lefts = {tuple(pixels(f.crop((0, 0, 32, 30)))) for f in frames[:10]}
    rights = {tuple(pixels(f.crop((96, 0, 128, 30)))) for f in frames[:10]}
    check("a goal: the scorer's crest spins (%d different frames), the other doesn't (%d)" % (len(lefts), len(rights)),
          len(lefts) >= 5 and len(rights) == 1)
    bright = [sum(1 for p in pixels(f.crop((32, 8, 96, 24))) if p == (255, 255, 255) or min(p) > 200) for f in frames]
    check("...a glint runs across the score (brighter dots mid-way)", max(bright[2:10]) > bright[-1])

# ---------------------------------------------------------------- the US sports' live cards (20 Dec)
from scoreboard import cards  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

CHM, LKP = Team(id="901", abbr="CHM", name="Chimney Hill", score="0"), Team(id="902", abbr="LKP", name="Lakeport", score="0")


def us_game(gid, clock, period=1, detail="", home="0", away="0", situation=None):
    g = Game(id=gid, start=app.ctx.clock.now(), state="in", detail=detail, clock=clock, period=period,
             home=Team(**{**CHM.__dict__, "score": home}), away=Team(**{**LKP.__dict__, "score": away}))
    g.situation = situation or {}
    return g


for key, clock, later in (("nfl", "14:40", "9:12"), ("nba", "11:30", "6:00"), ("nhl", "19:20", "8:40")):
    lg = LEAGUES[key]
    g = us_game("us-" + key, clock)
    with motion.forced():
        spun = {tuple(pixels(mday.live_frame(g, key, lg, [], ["Lakeport"], i * 0.1).crop((0, 0, 32, 30))))
                for i in range(11)}
        still = mday.live_frame(g, key, lg, [], ["Lakeport"], 3.0)
        g2 = us_game("us2-" + key, later)
        l0 = mday.live_frame(g2, key, lg, [], ["Lakeport"], 0.3)
        l1 = mday.live_frame(g2, key, lg, [], ["Lakeport"], 3.0)
    check("%s: the crests spin in at the start (%d different frames)" % (key.upper(), len(spun)), len(spun) >= 5)
    check("%s: ...and not later in the first period (%s on the clock)" % (key.upper(), later), pixels(l0) == pixels(l1))
    off0 = mday.live_frame(us_game("us3-" + key, clock), key, lg, [], ["Lakeport"], 0.3)
    off1 = mday.live_frame(us_game("us3-" + key, clock), key, lg, [], ["Lakeport"], 3.0)
    check("%s: off (the default): still" % key.upper(), pixels(off0) == pixels(off1))
with motion.forced():
    nfl = LEAGUES["nfl"]
    s0 = us_game("us-score", "8:00")
    mday.live_frame(s0, "nfl", nfl, [], ["Lakeport"], 5.0)
    s1 = us_game("us-score", "7:40", away="7")
    fr = [mday.live_frame(s1, "nfl", nfl, [], ["Lakeport"], 5.0 + i * 0.1) for i in range(10)]
    sides = [{tuple(pixels(f.crop(b))) for f in fr} for b in ((0, 0, 32, 30), (96, 0, 128, 30))]
    check("NFL: a score spins the scorer's crest only", (len(sides[0]) >= 5) != (len(sides[1]) >= 5))
    mlb = LEAGUES["mlb"]
    first = us_game("us-mlb", "", 1, "Top 1st", situation={"outs": 0})
    check("MLB: the first batter of the game counts as the start", cards._kicked_off(first, "baseball"))
    check("...one out later it doesn't", not cards._kicked_off(us_game("us-mlb2", "", 1, "Top 1st",
                                                                         situation={"outs": 1}), "baseball"))
    bs = {tuple(pixels(mday.live_frame(first, "mlb", mlb, [], ["Lakeport"], i * 0.1).crop((0, 0, 32, 30))))
          for i in range(11)}
    check("MLB: the crests spin in at the first pitch (%d different frames)" % len(bs), len(bs) >= 5)

# ---------------------------------------------------------------- W161 colour-blind mode
check("off: green is green", design.c("LIVE") == (40, 220, 90))
design.set_colour_blind(True)
check("on: wins and good news in blue", design.c("LIVE")[2] > 200 and design.c("LIVE")[1] < 200)
from PIL import Image  # noqa: E402
im = Image.new("RGB", (30, 6))
design.pips(im, 0, 0, "WDL", size=4, gap=1)
w_, d_, l_ = im.crop((0, 0, 4, 4)), im.crop((5, 0, 9, 4)), im.crop((10, 0, 14, 4))
check("...form pips: a win solid", (0, 0, 0) not in pixels(w_))
check("...a draw a bar", pixels(d_).count((0, 0, 0)) >= 8)
check("...a loss hollow", l_.getpixel((1, 1)) == (0, 0, 0) and l_.getpixel((0, 0)) != (0, 0, 0))
check("red v green shirts are 'confusable'; red v blue aren't",
      design.confusable((200, 16, 46), (20, 150, 60)) and not design.confusable((200, 16, 46), (31, 111, 208)))
FEN = w["teams"][2]
import dataclasses  # noqa: E402
red_t = dataclasses.replace(IRO, color="c8102e")
green_t = dataclasses.replace(FEN, color="14963c")
gg = showcase._game("t-cvd", red_t, green_t, "0", "0", app.ctx.clock.now(), clock="40'", period=1)
img = mday.live_frame(gg, "epl", FOOT, [], [], 3.0)
check("...on the live card the away side's touchline turns white", design.c("INK") in pixels(img.crop((126, 0, 128, 32))))
design.set_colour_blind(False)
img = mday.live_frame(gg, "epl", FOOT, [], [], 3.0)
check("...and not with the mode off", design.c("INK") not in pixels(img.crop((126, 0, 128, 32))))
cb = make_app(", colourBlind: true")
check("Settings › Look › Colour-blind mode switches it on", design.colour_blind())
make_app()
check("...and a board without it switches it off again", not design.colour_blind())

# ---------------------------------------------------------------- W151 big events ahead
cfg = {"boards": [{"type": "league", "league": "prem"}, {"type": "countdown", "leagues": ["epl"]},
                  {"type": "league", "league": "nfl", "enabled": False}]}
sp = bigevents.your_sports(cfg)
check("your sports from the boards that are on (%s)" % sorted(sp), sp == {"rugby", "soccer"})
today = date(2026, 12, 16)
ev = bigevents.ahead(today, sp)
names = [e[2] for e in ev]
check("only those sports, nearest first, within six months (%s)" % names,
      names[0] == "SIX NATIONS" and "SUPER BOWL" not in names and "RUGBY WC" not in names and
      [e[0] for e in ev] == sorted(e[0] for e in ev))
check("Six Nations 51 days away", (ev[0][0] - today).days == 51)
card = bigevents.card(ev[0], today)
check("the card: the name in gold", design.c("YOU") in pixels(card.crop((0, 8, 70, 17))))
check("...the days big on the right", sum(1 for p in pixels(card.crop((70, 8, 104, 24))) if p == design.c("INK")) > 40)
fr = bigevents.frames(ev, today)
check("a card each for the next three (the days ticking over), then the bars (%d frames, %.1f s)" %
      (len(fr), sum(d for _, d in fr)), len([1 for _, d in fr if d >= 1.8]) == 4 and fr[-1][1] == 3.5)
bars = fr[-1][0]
check("the bars: nearest first, the days in 5x7 on the right",
      design.c("YOU") in pixels(bars.crop((100, 8, 128, 15))))
today_card = bigevents.card(ev[0], ev[0][0])
check("on the day: TODAY", design.c("LIVE") in pixels(today_card))
check("nothing ahead for a board with no sport", bigevents.ahead(today, set()) == [])

app = make_app(boards="  - {type: league, league: sixnations}\n")
app.cfg["bigEvents"] = {"enabled": True, "every": "3h"}
app.ctx.bigevents.configure(app.cfg["bigEvents"], app.cfg)
app._period = lambda: "day"
played = []
app.play = lambda scenes, transition=True, why=(): played.append(why)
app.ctx.clock.freeze(datetime(2026, 12, 19, 15, 1, tzinfo=LON))
check("the board: due at 15:01 with a rugby board", app._bigevents_due())
check("...plays", app._bigevents_spot() and played and played[-1][0] == "bigevents")
check("...then not again for three hours", not app._bigevents_due())
app.ctx.bigevents._last = -1e9
app.ctx.clock.freeze(datetime(2026, 12, 19, 23, 1, tzinfo=LON))
check("...never after 22:00", not app._bigevents_due())

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
