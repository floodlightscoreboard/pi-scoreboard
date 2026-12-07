#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The Floodlight match feed (audit P1.1): your live game's events as still pages instead
of the scrolling ticker, the ticker kept as a setting, and the full-time report in pages.

Acceptance: by default nothing scrolls in your live game's loop (the old ticker's share
is 0%); with `matchDetail: {feed: scroll}` the ticker is back.

    python3 tests/feed_test.py
"""
import os
import sys
import tempfile
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
import live_demo as ld  # noqa: E402
from scoreboard import design, feed  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.scenes import HScroll, Static  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


design.set_style("floodlight")
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write(ld.CONFIG % (os.path.join(tmp, "_d"), "4s"))
app = App(cfg, preview=True)
app.ctx.http.override = ld.override
app.ctx.celebrations.enabled = False
from zoneinfo import ZoneInfo  # noqa: E402
app.ctx.clock.freeze(datetime(2026, 10, 24, 15, 40, tzinfo=ZoneInfo("Europe/London")))
prem, ucl = app.boards[1], app.boards[2]
design.set_style("floodlight")

# ---------------------------------------------------------------- your live game
ld.LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": [
    demo.event("777", "2026-10-24T14:00Z", "1068", "360", "1", "2", "in", "81'", "81'", sport="soccer")]}
ld.LIVE["epl"] = demo.EPL
ld.LIVE["prem"] = {"events": []}
sc = ucl.sticky_scenes()
kinds = [type(s).__name__ for s in sc]
check("by default nothing scrolls in your live game's loop (%s)" % ", ".join(kinds),
      not any(isinstance(s, HScroll) for s in sc) and any(isinstance(s, Static) for s in sc))
page = [s for s in sc if isinstance(s, Static)][-1].image
W, H = page.size
px = {page.getpixel((x, y))[:3] for x in range(W) for y in range(H)}
check("the feed page has your team's names in yellow and the minute in green top right",
      design.c("YOU") in px and any(page.getpixel((x, y))[:3] == design.c("LIVE") for x in range(100, 128) for y in range(7)))
plays = [{"kind": "goal", "team": "360", "player": "Bryan Mbeumo", "clock": "67'"},
         {"kind": "yellow", "team": "1068", "player": "Koke", "clock": "70'"},
         {"kind": "goal", "team": "1068", "player": "Antoine Griezmann", "clock": "40'"},
         {"kind": "red", "team": "1068", "player": "Jose Gimenez", "clock": "80'"}]
plays.sort(key=lambda p: int(p["clock"].rstrip("'")))
g = ucl._scoreboard().games[0]
from scoreboard.leagues import LEAGUES  # noqa: E402
ev = feed.events(g, plays)
check("events oldest first, all four kept", [p["player"] for p in ev] ==
      ["Antoine Griezmann", "Bryan Mbeumo", "Koke", "Jose Gimenez"])
rows = list(reversed(ev))[:feed.ROWS]
check("live: the last three, newest first (%s)" % ", ".join(p["clock"] for p in rows),
      [p["clock"] for p in rows] == ["80'", "70'", "67'"])
rugby = feed.events(g, [{"kind": "try", "team": "1"}, {"kind": "conversion", "team": "1"},
                        {"kind": "penalty", "team": "2"}])
check("conversions are left out (the try's line says enough)", [p["kind"] for p in rugby] == ["try", "penalty"])
check("nothing happened yet: no feed page (the live card alone)",
      feed.live_scene(app.ctx, g, LEAGUES["ucl"], [], ["Manchester United"], "", 6.0) is None)

three = feed.live_scene(app.ctx, g, LEAGUES["ucl"], plays, ["Manchester United"], "", 6.0, 85 * 60).image
row30 = [x for x in range(W) if three.getpixel((x, 30))[:3] != (0, 0, 0)]
check("three rows and the Rail's ticks don't touch: row 30 has only the ticks (%d)" % len(row30),
      row30 and all(three.getpixel((x, 31))[:3] == three.getpixel((x, 30))[:3] for x in row30))

# ---------------------------------------------------------------- the ticker as a choice
app.ctx.match_detail.feed = "scroll"
sc2 = ucl.sticky_scenes()
check("feed: scroll brings the ticker back (%s)" % ", ".join(type(s).__name__ for s in sc2),
      any(isinstance(s, HScroll) for s in sc2))
app.ctx.match_detail.feed = "pages"
design.set_style("classic")
check("the Classic style keeps the ticker", any(isinstance(s, HScroll) for s in ucl.sticky_scenes()))
design.set_style("floodlight")
from scoreboard.matchdetail import MatchDetail  # noqa: E402
check("the setting: pages by default, scroll (or ticker) for the old way",
      MatchDetail({}, []).feed == "pages" and MatchDetail({"feed": "scroll"}, []).feed == "scroll"
      and MatchDetail({"feed": "ticker"}, []).feed == "scroll")

# ---------------------------------------------------------------- full time
many = plays + [{"kind": "goal", "team": "360", "player": "Bruno Fernandes", "clock": "88'"},
                {"kind": "own_goal", "team": "1068", "player": "", "clock": "90'+2"}]
rep = feed.report_scenes(app.ctx, g, LEAGUES["ucl"], many, ["Manchester United"], "TNT SPORTS", 4.0)
check("full time: every event in order, three a page (%d pages)" % len(rep), len(rep) == 2)
first = rep[0].image
from scoreboard import render  # noqa: E402
want = render.canvas(W, H)
left, right = (g.home, g.away) if LEAGUES["ucl"].home_first else (g.away, g.home)
design.label(want, "UCL", "FT %s %s-%s %s" % (left.abbr, left.score or 0, right.score or 0, right.abbr),
             design.c("QUIET"), right_role="data")
check("...the score in the label line, no TV channel",
      all(first.getpixel((x, y))[:3] == want.getpixel((x, y))[:3] for x in range(W) for y in range(6)))
check("...your team's names in yellow there too",
      any(p[:3] == design.c("YOU") for p in (rep[0].image.getpixel((x, y)) for x in range(W) for y in range(8, 30))))
check("...still pages, never scrolling", all(isinstance(s, Static) for s in rep))

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
