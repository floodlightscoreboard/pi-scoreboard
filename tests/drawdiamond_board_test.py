#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The cup draw reveal (W153), the MLB diamond (W34) and F1 lights out (W101) on the free board (19 Dec 2026):
the Premium switches under Setup › Match day, off by default; ESPN's batter, pitcher, hits and errors; MLB match
pages trimmed; baseball runs said as runs (never GOAL); the cup draw's spot between boards. The drawings are
tested in the pack (premium/tests/drawdiamond_test.py).

    python3 tests/drawdiamond_board_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import espn, premium, settings, slim  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.celebrate import Celebrations  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.matchday import MatchDay  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


FEATS = {"cupDraw": ("cupdraw", "cup_draw"), "diamond": ("diamond", "diamond"), "lightsOut": ("lightsout", "lights_out")}
src = open(os.path.join(os.path.dirname(HERE), "scoreboard", "settings.py")).read()
for k, (feat, _) in FEATS.items():
    check("Settings › Match day: %s, Premium" % k, ("(('matchDay', '%s')" % k) in src
          and settings.premium_of(("matchDay", k)) == feat)
    f = next((x for x in premium.FEATURES if x["key"] == feat), None)
    check("...a Premium feature with its module", f is not None and f["modules"] == [feat])
check("F1: lights out after the start time, 150 s", "(('matchDay', 'lightsOutAfter')" in src
      and settings.premium_of(("matchDay", "lightsOutAfter")) == "lightsout")

tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
open(cfg, "w").write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
                     "boards:\n  - {type: clock}\n" % os.path.join(tmp, "d"))
app = App(cfg, preview=True)
md = MatchDay(app.ctx)
md.configure({})
check("all off by default", not any(getattr(md, a) for _, a in FEATS.values()) and md.lights_after == 150.0)
md.configure({k: True for k in FEATS})
check("switched on: on with the pack, off without it",
      all(getattr(md, a) == (premium.module(m) is not None) for m, a in FEATS.values()))
app.ctx.matchday.configure({})
check("the cup draw's spot: not due when it's off", app._cupdraw_due() is False and app._cupdraw_spot() is False)
check("...and it comes before the other extras between boards", app.BETWEEN.index("cupdraw") < app.BETWEEN.index("ident"))
app._lights_out()                                            # off: does nothing, raises nothing
check("lights out: nothing when it's off", not app.__dict__.get("_lights"))

# ESPN: who's up and who's pitching, hits and errors
sit = espn._situation({"situation": {"balls": 2, "strikes": 1, "outs": 1, "onFirst": True,
                                     "batter": {"athlete": {"displayName": "Sam Okafor"}},
                                     "pitcher": {"athlete": {"shortName": "J. Marsh"}}}})
check("the batter and the pitcher from the scoreboard", sit.get("batter") == "Sam Okafor" and sit.get("pitcher") == "J. Marsh"
      and sit.get("onFirst") is True and sit.get("balls") == 2)
t = espn._team({"team": {"id": "1", "abbreviation": "LKP"}, "score": "4", "hits": 9, "errors": 0})
check("hits and errors for the line score", t.stats.get("hits") == "9" and t.stats.get("errors") == "0")

# MLB match pages: only the last 120 plays are kept
page = {"plays": [{"id": str(i), "atBatId": str(i // 4), "pitchCoordinate": {"x": 1, "y": 1}} for i in range(900)]}
slim._summary(page)
check("an MLB match page keeps its last 120 plays", len(page["plays"]) == slim.MLB_KEEP and page["plays"][-1]["id"] == "899")
nfl = {"plays": [{"id": str(i), "type": {"text": "Rush"}} for i in range(300)]}
slim._summary(nfl)
check("...and other sports keep every play", len(nfl["plays"]) == 300)


# baseball runs: RUN SCORES / HOME RUN, never GOAL


cel = Celebrations(app.ctx)
cel.configure({})
pushed = []
cel._push = lambda ev, key: pushed.append(ev)
home, away = Team(id="2", abbr="LKP", name="Lakeport", score="2"), Team(id="1", abbr="GRC", name="Granite City", score="3")
g = Game(id="b1", start=None, state="in", detail="Top 3rd", clock="", period=3, home=home, away=away)
g.situation = {"lastPlay": {"id": "9", "type": "Single", "player": "Joe Bell", "text": "Bell singled to left."}}
home.score = "3"
cel.scored(g, "mlb", "baseball", False, True, True, 1)
check("a run that isn't a homer: RUN SCORES", pushed and pushed[-1].what == "RUN SCORES" and "GOAL" not in pushed[-1].tag)
g.situation = {"lastPlay": {"id": "10", "type": "Home Run", "player": "Sam Okafor",
                            "text": "Okafor homered to center (412 feet). Bell scored."}}
home.score = "5"
cel.scored(g, "mlb", "baseball", False, True, True, 2)
ev = pushed[-1]
check("a two-run homer: HOME RUN, with the hitter, the runs and the distance", ev.what == "HOME RUN"
      and ev.scorer == "Sam Okafor" and ev.extra.get("runs") == 2 and ev.extra.get("distance") == 412)
home.score = "9"
cel.scored(g, "mlb", "baseball", False, True, True, 4)
check("four runs on a homer: GRAND SLAM", pushed[-1].what == "GRAND SLAM")
g2 = Game(id="b2", start=None, state="post", detail="Final", clock="", period=9,
          home=Team(id="2", abbr="LKP", name="Lakeport", score="4"), away=Team(id="1", abbr="GRC", score="3"))
g2.situation = {"lastPlay": {"id": "11", "type": "Home Run", "player": "Sam Okafor", "text": "Okafor homered."}}
cel.scored(g2, "mlb", "baseball", False, True, True, 1)
check("a homer that wins it in the 9th: WALK-OFF", pushed[-1].what == "WALK-OFF")
app_src = open(os.path.join(os.path.dirname(HERE), "scoreboard", "app.py")).read()
check("the celebration artist is told when the diamond is on", "cel.artist.diamond = bool(self.ctx.matchday.diamond" in app_src)

# Top scorers (20 Dec): ESPN has them for football only, so only football league boards offer it
cfg2 = {"boards": [{"type": "league", "league": "epl"}, {"type": "league", "league": "prem"},
                   {"type": "league", "league": "nfl"}]}
d = settings.describe(cfg2)
labels = [[f["label"] for f in b["fields"]] for b in d["boards"]]
check("Top scorers, so called, on a football league board", "Top scorers" in labels[0]
      and not any("Football: top scorers" in x for x in labels))
check("...and not on rugby or NFL boards", "Top scorers" not in labels[1] and "Top scorers" not in labels[2])
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
