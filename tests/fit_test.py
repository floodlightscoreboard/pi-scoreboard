#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Fit and content rules (audit P1.2).

The acceptance check: every board the golden pictures cover (Floodlight at 128x32, 64x32
and 128x64) is drawn with the text drawing recorded, and nothing is cut part-way through a
word, runs off the panel or is drawn over other text (tests/fitcheck.py). Then the rules
one by one: word-boundary fitting, event names, the age tag's place, no empty stats rows,
no line repeated from the card before, one meaning per Ladder row.

    python3 tests/fit_test.py
"""
import os
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from PIL import Image  # noqa: E402

from scoreboard import design, render, scenes, tables  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


design.set_style("floodlight")

# ---------------------------------------------------------------- 1. fitting words
cases = [("HAALAND GLOBETROTTERS", "label", 36, "HAALAND"), ("FLEETWOOD", "data_bold", 45, "FLEETW."),
         ("SLEIGHTHOLME", "label", 28, "SLEIGH."), ("VAN DER MERWE", "label", 28, "MERWE"),
         ("VAN DER MERWE", "label", 40, "V D MERWE"), ("NOR", "label", 20, "NOR"), ("HT", "label", 20, "HT")]
for s, role, w, want in cases:
    got = design.fit(s, role, w)
    check("fit %r in %d dots -> %r" % (s, w, got), got == want and design.font(role).width(got) <= w)
for s, want in [("BUTTERFIELD BERMUDA CHAMPIONSHIP", "BERMUDA CHAMP."),
                ("PIRELLI UNITED STATES GRAND PRIX", "US GRAND PRIX"),
                ("BMW CHAMPIONSHIP", "BMW CHAMP."), ("THE MASTERS", "THE MASTERS")]:
    got = design.fit_title(s, "data_bold", 94)
    check("event name %r -> %r (the sponsor goes only if the rest still names it)" % (s, got), got == want)
check("...and a long one keeps whole words: %r" % design.fit_title("ARNOLD PALMER INVITATIONAL PRESENTED BY MASTERCARD",
                                                                   "data_bold", 94),
      design.fit_title("ARNOLD PALMER INVITATIONAL PRESENTED BY MASTERCARD", "data_bold", 94) == "ARNOLD PALMER")

# ---------------------------------------------------------------- 2. the age tag's place
W, H = 128, 32
img = render.canvas(W, H)
design.text(img, 1, 1, "15:58", "display_xl", design.c("INK"))        # the clock: the time big...
design.text_right(img, 126, 0, "TUE 27 OCT", "data_bold", design.c("INK"))   # ...the date top right
design.text(img, 1, 24, "NEXT NOR V BAT", "data", design.c("INK"))
design.text(img, 105, 24, "LIVE", "data", design.c("QUIET"))
x, y = scenes.Stale.find_spot(img, 7)
check("the age tag doesn't cover the date: it goes to the gap on the bottom line (%d, %d)" % (x, y),
      y == H - 8 and x >= 1 + design.font("data").width("NEXT NOR V BAT") + 3 and x + 7 + 3 <= 105)
free = render.canvas(W, H)
check("top right when that's free", scenes.Stale.find_spot(free, 7) == (W - 8, 0))
crest = render.canvas(W, H)
crest.paste((200, 200, 200), (100, 0, 128, 30))
crest.paste((200, 200, 200), (0, 0, 28, 30))
design.text(crest, 56, 0, "49'", "data", design.c("LIVE"))
x, y = scenes.Stale.find_spot(crest, 13)
check("on a score card it sits by the crest, clear of it and of the minute (%d, %d)" % (x, y),
      y == 0 and x + 13 + 3 <= 100 and x >= 56 + design.font("data").width("49'") + 3)
st = scenes.Stale(scenes.Static(img, 1.0), 3 * 3600)
out = next(iter(st.frames(W, H)))[0]
check("the date is untouched by the tag", all(out.getpixel((x_, y_)) == img.getpixel((x_, y_))
                                              for x_ in range(60, 128) for y_ in range(0, 7)))

# ---------------------------------------------------------------- 3. content rules
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
g = Game(id="1", start=datetime(2026, 10, 24, 14, 5, tzinfo=timezone.utc), state="post", detail="FT", clock="",
         period=2, home=Team(id="a", abbr="LEI", name="Leicester", score="7"),
         away=Team(id="b", abbr="NOR", name="Saints", score="28"))
plays = [{"kind": "try", "team": "b"}] * 4 + [{"kind": "try", "team": "a"}, {"kind": "conversion", "team": "a"}]
if PACK:  # (premium)
    from scoreboard import stats
    rows = stats.rows_for(g, LEAGUES["prem"], plays)
    labels = [r[0] for r in rows]
    check("stats: no row where both sides have nothing (%s)" % ", ".join(labels),
          "PENALTIES" not in labels and "CARDS" not in labels and "TRIES" in labels)
    conv = next((r for r in rows if r[0] == "CONVERSIONS"), None)
    check("...but CONVERSIONS 1/1 v 0/4 stays (it says something)", conv is not None and conv[4] == "0/4")


def lrow(ab, pts, w, l, playing="", score="", bp=0):
    return {"abbr": ab, "name": ab, "full_name": ab, "points": str(pts), "won": str(w), "drawn": "0",
            "lost": str(l), "bp": str(bp), "playing": playing, "score": score, "diff": "0"}


six = [lrow("ENG", 15, 3, 0, "in", "24-13", 3), lrow("IRE", 14, 3, 0, "in", "13-24", 2), lrow("FRA", 13, 2, 1),
       lrow("SCO", 8, 1, 2, "post", "20-20"), lrow("WAL", 5, 1, 2, "post", "20-20"), lrow("ITA", 1, 0, 3)]
kit = lambda r: [(200, 200, 200)]  # noqa: E731
sc = tables.ladder_scenes(six, kit, ["England"], "rugby", 2.0)
check("Ladder in a live round: this round's games, then wins-losses, then bonus points (%d frames)" % len(sc),
      len(sc) == 3)


def lower_row(im, x0, x1):
    return any(im.getpixel((x, y)) != (0, 0, 0) for x in range(x0, x1) for y in range(25, 30))


live = tables.ladder_frame(six, kit, ["England"], "rugby", False, mode="live")
cw = 126 // 6
check("...the live frame: a lower row only for teams playing or finished (France and Italy blank)",
      lower_row(live, 1, 1 + cw - 2) and not lower_row(live, 1 + 2 * cw, 1 + 3 * cw - 2)
      and not lower_row(live, 1 + 5 * cw, 1 + 6 * cw - 2))
rec = tables.ladder_frame(six, kit, ["England"], "rugby", False)
check("...the wins-losses frame has every team", all(lower_row(rec, 1 + i * cw, 1 + (i + 1) * cw - 2) for i in range(6)))
eight = six + [lrow("ARG", 1, 0, 3, bp=1), lrow("RSA", 1, 0, 3, bp=1)]
bp = tables.ladder_frame(eight, kit, [], "rugby", True)
cw8 = 126 // 8
x_start = 1 + (126 - cw8 * 8) // 2
divider = {bp.getpixel((x_start + i * cw8 - 1, y))[:3] for i in range(1, 8) for y in range(25, 30)}
check("...bonus points at 8 teams don't run into each other: only the divider between columns (%s)" % divider,
      divider <= {design.c("RULE"), (0, 0, 0)} and design.font("label").width("BP1") <= cw8 - 1 - 3)

from scoreboard import cards  # noqa: E402
if PACK:  # (premium: What it means)
    from scoreboard import whatitmeans as wim  # noqa: E402
    wim.table_note = lambda ctx, lg, g_, t: "UP TO 2ND"
    ctx = SimpleNamespace(livetables=None, almanac=None)
    with_note = wim.mattered_lines(ctx, g, LEAGUES["prem"], "Saints", {}, note_shown=False)
    without = wim.mattered_lines(ctx, g, LEAGUES["prem"], "Saints", {}, note_shown=True)
    check("What it means doesn't repeat the full-time card's line (%r, then %r)" % (with_note[:1], without[:1]),
          with_note[:1] == ["UP TO 2ND"] and "UP TO 2ND" not in without)

need = {"head": "SAINTS", "place": "2ND", "lines": ["1 PT OFF TOP", "4 CLEAR OF 3RD"], "live": True}
card = tables.need_card(need, "PREM", [(0, 100, 60)], True)
im = card.draw(0.1)
ink = lambda y0, y1, x0=6, x1=126: any(im.getpixel((x, y)) != (0, 0, 0) for x in range(x0, x1) for y in range(y0, y1))  # noqa: E731
check("What You Need: one card, the smaller heading and both lines under it (%.0f s)" % card.duration,
      card.duration == 4.0 and ink(8, 15) and ink(16, 23) and ink(24, 31)
      and design.c("YOU") in {im.getpixel((x, y))[:3] for x in range(6, 60) for y in range(8, 15)})
three = tables.need_card(dict(need, lines=need["lines"] + ["WIN = 1ST"]), "PREM", [(0, 100, 60)], True)
check("...a third line goes on a second page under the same heading", three.duration == 7.0)


# the clock's NEXT line (25 Oct: MAN V BOU ran into TODAY 14:00, NOR V GLO into 31/10 17:30)
from datetime import datetime as _dt, timezone as _tz  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402
from scoreboard import everyday  # noqa: E402
from scoreboard.config import Clock  # noqa: E402
clk = Clock("Europe/London")
clk.freeze(_dt(2026, 10, 25, 8, 22, tzinfo=ZoneInfo("Europe/London")))
real_tr = everyday.text_right
drawn = []


def spy_tr(img, x, y, txt, role, col):
    if y == 22:
        drawn.append(x - design.font(role).width(txt) + 1)
    return real_tr(img, x, y, txt, role, col)


everyday.text_right = spy_tr
worst = []
for h, a, start in (("MAN", "BOU", _dt(2026, 10, 25, 14, 0, tzinfo=_tz.utc)), ("NOR", "GLO", _dt(2026, 10, 31, 17, 30, tzinfo=_tz.utc)),
                    ("NOR", "GLO", _dt(2026, 11, 7, 17, 30, tzinfo=_tz.utc)), ("HIBS", "FALK", _dt(2026, 10, 26, 19, 45, tzinfo=_tz.utc)),
                    ("WOLV", "MAN", _dt(2026, 10, 25, 16, 30, tzinfo=_tz.utc))):
    gm = Game(id="1", start=start, state="pre", detail="", clock="", period=0,
              home=Team(id="1", abbr=h, name=h), away=Team(id="2", abbr=a, name=a))
    everyday._next_games = lambda c, gm=gm: [(gm, "epl", LEAGUES["epl"], gm.home.name)]
    everyday._weather_line = lambda c: ""
    img = everyday.clock_scene(SimpleNamespace(ctx=SimpleNamespace(clock=clk, weather=None), width=128, height=32,
                                               h24=True, board_delay=10)).draw(0.1)
    cols = [any(img.getpixel((x, y)) != (0, 0, 0) for y in range(22, 30)) for x in range(128)]
    start = drawn[-1]                                # where the kick-off's first lit column is
    while start < 127 and not cols[start]:
        start += 1
    gap = 0
    while start - 1 - gap > 0 and not cols[start - 1 - gap]:
        gap += 1
    worst.append(gap)
everyday.text_right = real_tr
check("the clock's NEXT line: at least 3 clear columns between the teams and the kick-off (%s)" % worst,
      all(w >= 3 for w in worst))


# the full-time card's line: "LOST  DOWN TO 12TH" was cut to "LOST  DOWN TO" (25 Oct, MUN 0-3 BOU)
said = []
real_cf = cards.centre_fit
cards.centre_fit = lambda img, y, s_, col, roles=("data_bold",), **k: (said.append(s_), real_cf(img, y, s_, col, roles, **k))[1]
for note in ("DOWN TO 12TH", "UP TO 1ST", "STAYS 20TH"):
    cards.table_note = lambda ctx, lg, g_, t, note=note: note
    gm = Game(id="9", start=None, state="post", detail="FT", clock="FT", period=2,
              home=Team(id="a", abbr="MAN", name="Manchester United", score="0"),
              away=Team(id="b", abbr="BOU", name="Bournemouth", score="3"))
    cards.fulltime_card(SimpleNamespace(width=128, height=32, logos=SimpleNamespace(get=lambda *a, **k: None)),
                        gm, "epl", LEAGUES["epl"], "Manchester United", [])
cards.centre_fit = real_cf
lines = [x for x in said if "TO" in x or "STAYS" in x]
check("full-time card: the table move, whole and on its own (the score says the result) (%s)" % lines,
      lines == ["DOWN TO 12TH", "UP TO 1ST", "STAYS 20TH"])


# ---------------------------------------------------------------- 4. the acceptance check
import fitcheck  # noqa: E402
found = fitcheck.run_all()
for i in found[:12]:
    print("     %s %s %s %r" % (i["kind"], i["demo"], i["where"], i.get("text")))
check("every board the golden pictures cover: no word cut part-way, nothing off the panel, no text over text "
      "(%d found)" % len(found), not found)

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
