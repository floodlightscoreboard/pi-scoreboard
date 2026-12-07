#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The NHL match day (us-sports-design.md, decided 12 Nov 2026): every goal celebrated with the red
goal light (PP GOAL! on a power play), the power play counting down on the live card, the last goal
otherwise, the shootout shot by shot; places by points; NO GOAL only when ESPN keeps a goal off.

The rules on made-up cases, then two of the 11 Nov games replayed (tests/recordings/us/, never
packaged): Penguins @ Sharks (a shootout) and Lightning @ Sabres (a power-play goal, and a goal
ESPN took off for 17 s and put back).

    python3 tests/nhl_test.py
"""
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import cards, design, events, recorder, replay, ussports, uscards  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
from scoreboard.espn import ESPN, Game, Team, _us_hockey  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


design.set_style("floodlight")
NHL = LEAGUES["nhl"]


def game(period, clock, hs="1", as_="1", detail=None, state="in", hp=None, ap=None):
    return Game(id="g1", start=None, state=state, detail=detail or "%s - %s" % (clock, period), clock=clock,
                period=period, home=Team(id="18", abbr="SJ", name="San Jose Sharks", score=hs, periods=hp or []),
                away=Team(id="16", abbr="PIT", name="Pittsburgh Penguins", score=as_, periods=ap or []))


# ------------------------------------------------------------------ the clock
check("the clock: %s" % [ussports.clock_text(game(*a), "hockey") for a in ((2, "10:08"), (2, "0:00"), (4, "3:12"))],
      [ussports.clock_text(game(*a), "hockey") for a in ((2, "10:08"), (2, "0:00"), (4, "3:12"))]
      == ["P2 10:08", "END P2", "OT 3:12"])
check("...the shootout, and how it ended", ussports.clock_text(game(5, "0:00", detail="In SO"), "hockey") == "SHOOTOUT"
      and ussports.clock_text(game(5, "0:00", detail="Final/SO", state="post"), "hockey") == "FINAL/SO"
      and ussports.clock_text(game(4, "0:00", detail="Final/OT", state="post"), "hockey") == "FINAL/OT")
check("the match page counts up in a period, the TV clock down: 3:28 into the 3rd is %s"
      % ussports.tv_clock(3, "3:28"), ussports.tv_clock(3, "3:28") == "P3 16:32" and ussports._at(3, "3:28") == 2608
      and ussports.tv_clock(4, "1:00") == "OT 4:00")

# ------------------------------------------------------------------ the power play


def pen(team, period, clock, mins=2, ptype="Minor"):
    return {"id": "%s%s%s" % (team, period, clock), "team": team, "player": "X", "what": "Tripping", "minutes": mins,
            "ptype": ptype, "period": period, "clock": clock}


def goal(team, period, clock, h, a, strength="PP"):
    return {"id": "goal%s%s" % (period, clock), "team": team, "player": "Ben Kindel", "period": period, "clock": clock,
            "strength": strength, "home": h, "away": a}


ussports._SEEN.clear()
summ = {"us_hockey": {"penalties": [pen("18", 2, "5:00")], "goals": [], "shootout": []}}
pp = ussports.power_play(game(2, "14:00"), summ)                    # 6:00 into the 2nd
check("a Sharks minor at 5:00 of the 2nd, a minute later: %s" % pp,
      pp and pp["team"] == "16" and pp["left"] == 60 and pp["label"] == "PP")
check("...over at 7:00", ussports.power_play(game(2, "13:00"), summ) is None)
summ["us_hockey"]["goals"] = [goal("16", 2, "5:40", 0, 1)]
check("...ended early by the Penguins scoring on it",
      ussports.power_play(game(2, "14:00", hs="0", as_="1"), summ) is None)
summ = {"us_hockey": {"penalties": [pen("18", 2, "5:00", 5, "Major")], "goals": [goal("16", 2, "5:40", 0, 1)]}}
check("...but a major runs its five minutes: %s" % ussports.power_play(game(2, "14:00", hs="0", as_="1"), summ),
      ussports.power_play(game(2, "14:00", hs="0", as_="1"), summ)["left"] == 240)
summ = {"us_hockey": {"penalties": [pen("18", 2, "5:00"), pen("18", 2, "5:30")]}}
check("two Sharks minors: 5 ON 3 for the Penguins", ussports.power_play(game(2, "14:20"), summ)["label"] == "5 ON 3")
summ = {"us_hockey": {"penalties": [pen("18", 2, "5:00"), pen("16", 2, "5:00")]}}
check("one each: 4 ON 4", ussports.power_play(game(2, "14:20"), summ) == {"team": "", "left": 80, "extra": 0,
                                                                        "label": "4 ON 4"})
summ = {"us_hockey": {"penalties": [pen("18", 2, "5:00", 10, "Misconduct")]}}
check("a misconduct isn't a power play", ussports.power_play(game(2, "14:20"), summ) is None)
summ = {"us_hockey": {"penalties": [pen("18", 2, "9:00")]}}
check("never a penalty after the card's (TV Sync) clock", ussports.power_play(game(2, "14:20"), summ) is None)
g = game(2, "14:00")
g.situation = {"lastPlay": {"id": "p1", "type": "Penalty Shot Infraction", "team": "16", "minutes": "2", "ptype": "Minor",
                            "text": "Kris Letang Minor"}}
ussports.observe(g)
check("a penalty the scoreboard shows (ESPN's scoreboard calls every one a 'Penalty Shot Infraction'), timed by "
      "the clock: %s" % ussports.power_play(game(2, "13:40"), {}),
      ussports.power_play(game(2, "13:40"), {}) == {"team": "18", "left": 100, "extra": 1, "label": "PP"})
ussports._SEEN.clear()

# ------------------------------------------------------------------ the live card
cards.hourglass = lambda img, ctx, g: None
held = {}
ctx = NS(espn=NS(summary_held=lambda lg, gid: held.get(gid, {})), logos=NS(get=lambda *a, **k: None, small="badge"),
         tvsync=None, recording=None, spoiler=lambda: False)
mday = NS(W=128, H=32, ctx=ctx)


def lit(img, x0, y0, x1, y1, col=None):
    px = img.load()
    return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if px[x, y] != (0, 0, 0)
            and (col is None or px[x, y] == col)]


held["g1"] = {"us_hockey": {"penalties": [pen("18", 2, "5:00")], "goals": [], "shootout": []}}
img = uscards.live_card(mday, game(2, "14:00"), "x", NHL, ["San Jose Sharks"])
check("the live card's bottom line: PP PIT 1:00, the time in green", lit(img, 50, 23, 95, 30, design.c("LIVE")))
held["g1"] = {"us_hockey": {"penalties": [], "goals": [goal("16", 3, "3:28", 0, 1)], "shootout": []}}
img2 = uscards.live_card(mday, game(3, "10:00", hs="0", as_="1"), "x", NHL, ["San Jose Sharks"])
check("...else the last goal (no green)", lit(img2, 32, 23, 95, 30) and not lit(img2, 32, 23, 95, 30, design.c("LIVE")))
held["g1"] = {"us_hockey": {"shootout": [{"team": "16", "scored": True}, {"team": "18", "scored": False},
                                         {"team": "16", "scored": False}]}}
img3 = uscards.live_card(mday, game(5, "0:00", detail="In SO", hs="2", as_="2"), "x", NHL, ["San Jose Sharks"])
check("...in a shootout, a dot an attempt: Penguins 1 of 2 (green, grey), Sharks 0 of 1",
      len(lit(img3, 40, 25, 57, 27, design.c("LIVE"))) == 9 and len(lit(img3, 40, 25, 57, 27, design.c("QUIET"))) == 9
      and len(lit(img3, 68, 25, 90, 27, design.c("QUIET"))) == 9)
hp, ap = [0, 0, 2, 0, 0], [1, 0, 1, 0, 1]
if PACK:  # (premium)
    from scoreboard import tall as _tall
    tall = _tall.tall_card(mday, game(5, "0:00", detail="Final/SO", state="post", hs="2", as_="3", hp=hp, ap=ap),
                             "x", NHL, ["San Jose Sharks"])
    check("128x64: the line score by period, overtime and the shootout apart: %s" %
          (ussports.line_score(game(5, "0:00", hs="2", as_="3", hp=hp, ap=ap), 3, 2),),
          ussports.line_score(game(5, "0:00", hs="2", as_="3", hp=hp, ap=ap), 3, 2) == ([0, 0, 2, 0, 0], [1, 0, 1, 0, 1])
          and lit(tall, 40, 42, 126, 59))

# ------------------------------------------------------------------ standings, stats, leaders
summ = {"us_division": [{"name": "PACIFIC", "rows": [{"id": "22", "w": 14, "l": 3, "t": 3, "pts": 31},
                                                     {"id": "18", "w": 8, "l": 11, "t": 2, "pts": 18},
                                                     {"id": "26", "w": 7, "l": 10, "t": 3, "pts": 17}]}]}
sj = Team(id="18", abbr="SJ", record="8-11-3")
check("places by points (OT losses one each): %s" % ussports.standing_line(summ, sj),
      ussports.standing_line(summ, sj) == "8-11-3 · 2ND PACIFIC")
espn = ESPN.__new__(ESPN)
espn.results = None


def e(tid, w, l, otl, seed):
    return {"team": {"id": tid, "abbreviation": tid}, "stats": [
        {"name": "wins", "displayValue": str(w)}, {"name": "losses", "displayValue": str(l)},
        {"name": "otLosses", "displayValue": str(otl)}, {"name": "playoffSeed", "displayValue": str(seed)}]}


west = espn._standings(NHL, {"children": [{"name": "Western Conference", "standings": {"entries": [
    e("22", 20, 5, 3, 1), e("18", 12, 13, 4, 11)]}}]})
_wim = _premium.module("whatitmeans")   # (What it means: premium)
if _wim is not None:  # (premium)
    check("the conference place, the record with its OT losses: %s"
          % _wim.conference_line(west, Team(id="18", record="12-13-4"), "nhl"),
          _wim.conference_line(west, Team(id="18", record="12-13-4"), "nhl") == "11TH IN THE WEST")
from scoreboard.espn import _US_BOX  # noqa: E402
_US_BOX["g1"] = {"18": {"shotsTotal": "31", "powerPlayGoals": "1", "powerPlayOpportunities": "3", "faceoffPercent": "52.1",
                        "hits": "20", "blockedShots": "12", "penaltyMinutes": "6"},
                 "16": {"shotsTotal": "25", "powerPlayGoals": "0", "powerPlayOpportunities": "2", "faceoffPercent": "47.9",
                        "hits": "18", "blockedShots": "15", "penaltyMinutes": "8"}}
if PACK:  # (premium)
    from scoreboard import stats
    rows = stats.rows_for(game(2, "0:00", detail="End of 2nd"), NHL, [])
    check("the stats card's NHL rows: %s" % [(r[0], r[3], r[4]) for r in rows],
          [r[0] for r in rows] == ["SHOTS", "POWER PLAY", "FACEOFFS", "HITS", "BLOCKED", "PENALTY MINS"] and rows[1][4] == "1/3")
if _wim is not None:  # (premium)
    check("What it means names the top points scorer: %s" % _wim.leader_lines("hockey", "18", {"us_leaders": {"18": {
        "goals": ["Macklin Celebrini", "1"], "assists": ["Macklin Celebrini", "1"], "points": ["Macklin Celebrini", "2"]}}}),
          _wim.leader_lines("hockey", "18", {"us_leaders": {"18": {"goals": ["Macklin Celebrini", "1"],
                                                                      "assists": ["Macklin Celebrini", "1"],
                                                                      "points": ["Macklin Celebrini", "2"]}}}) == ["CELEBRINI 1G 1A"])
check("a dropped NHL goal waits %d s before it's NO GOAL (football and rugby: %d s)"
      % (events.CONFIRM_SPORT["hockey"], events.CONFIRM), events.CONFIRM_SPORT["hockey"] >= 120)
# the match page's shootout: ESPN leaves the team off a "failed shot attempt"; it's the other side's turn
so = _us_hockey({"header": {"competitions": [{"competitors": [{"id": "18", "team": {"id": "18"}},
                                                               {"id": "16", "team": {"id": "16"}}]}]},
                 "plays": [{"sequenceNumber": "1", "period": {"number": 5}, "shootingPlay": True, "scoringPlay": True,
                            "team": {"id": "16"}, "type": {"text": "Goal"}},
                           {"sequenceNumber": "2", "period": {"number": 5}, "shootingPlay": True, "team": {"id": "18"},
                            "type": {"text": "Missed"}},
                           {"sequenceNumber": "3", "period": {"number": 5}, "shootingPlay": True,
                            "type": {"text": "failed shot attempt"}}]})["shootout"]
check("the shootout read in order, the unnamed attempt given to the side whose turn it was: %s"
      % [(x["team"], x["scored"]) for x in so], [(x["team"], x["scored"]) for x in so] == [("16", True), ("18", False),
                                                                                          ("16", False)])

# ------------------------------------------------------------------ the 11 Nov games, replayed
REC = os.path.join(HERE, "recordings", "us", "20261111-2310_US.jsonl.gz")
if not os.path.exists(REC):
    print("skipped the replays: tests/recordings/us isn't here (it's kept out of packages)")
    print("all good" if good else "PROBLEMS")
    sys.exit(0 if good else 1)
from scoreboard.app import App  # noqa: E402


def load(gid):
    def trim(k, d):
        if "/scoreboard" not in k or not isinstance(d, dict):
            return d
        return dict(d, events=[x for x in d.get("events") or [] if str(x.get("id")) == gid])
    return recorder.read_filtered(REC, lambda k: "/hockey/nhl/" in k and ("/summary" not in k or "event=%s" % gid in k), trim)


def run(rec, fav, gid):
    rec = dict(rec, header=dict(rec["header"], favs=[fav], leagues={"nhl": "nhl"}, tvsync={}))
    tmp = tempfile.mkdtemp()
    try:
        app = App(replay.config_for(rec, tmp), preview=True)
        cel = app.ctx.celebrations
        pushed, alerts = [], []
        orig, oa = cel._push, app.ctx.alerts._push

        def push(ev, key):
            n = len(cel.queue)
            orig(ev, key)
            if len(cel.queue) > n:
                pushed.append(ev)
        cel._push = push
        app.ctx.alerts._push = lambda a: (alerts.append(a), oa(a))
        with replay.Player(app, rec) as p:
            p.run(step=10.0)
            lg = LEAGUES["nhl"]
            summ = app.ctx.espn.summary(lg, gid, ttl=0)
            g = next(x for x in app.ctx.espn.scoreboard(lg, 1, 1).games if x.id == gid)
            got = [(e.kind, e.what, e.tag, e.scorer or ((e.lookup() or ("",))[0] if e.lookup else "")) for e in pushed]
            return p, got, alerts, g, summ
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


ussports._SEEN.clear()
p, got, alerts, g, summ = run(load("401892695"), "San Jose Sharks", "401892695")
print("     Sharks:", got)
check("Penguins @ Sharks: two goals against, then Celebrini and Marchment, each named: %s" % [x[3] for x in got],
      [(x[0], x[1]) for x in got] == [("conceded", "GOAL"), ("conceded", "GOAL"), ("score", "GOAL"), ("score", "GOAL")]
      and [x[3] for x in got] == ["Samuel Girard", "Ben Kindel", "Macklin Celebrini", "Mason Marchment"])
check("...tagged with the TV clock: %s" % got[2][2], got[2][2] == "GOAL! P3 8:28")
check("...no celebration for the shootout's winning point, and a %s at the end" % ussports.clock_text(g, "hockey"),
      len(got) == 4 and ussports.clock_text(g, "hockey") == "FINAL/SO")
so = ussports.shootout(g, summ)
check("...the shootout: Penguins 1 of 3, Sharks 0 of 3: %s" % [(x["team"], x["scored"]) for x in so],
      sum(1 for x in so if x["team"] == "16") == 3 and sum(1 for x in so if x["team"] == "16" and x["scored"]) == 1
      and sum(1 for x in so if x["team"] == "18") == 3 and not any(x["scored"] for x in so if x["team"] == "18"))
del p
ussports._SEEN.clear()
p, got, alerts, g, summ = run(load("401892690"), "Buffalo Sabres", "401892690")
print("     Sabres:", [(x[0], x[1], x[3]) for x in got])
check("Lightning @ Sabres: Doan's power-play goal is PP GOAL!: %s" % [x[2] for x in got if x[0] == "score"][:1],
      [x for x in got if x[0] == "score"][0][1] == "PPG" and [x for x in got if x[0] == "score"][0][3] == "Josh Doan")
check("...Thompson's goal (ESPN took it off for 17 s, then put it back) celebrated once, and no NO GOAL",
      sum(1 for x in got if x[3] == "Tage Thompson") == 1 and not alerts
      and not [e for e in p.timeline if e["kind"] == "ruled_out"])
check("...all 11 goals, the right way round: %d for, %d against" % (sum(1 for x in got if x[0] == "score"),
                                                                    sum(1 for x in got if x[0] == "conceded")),
      sum(1 for x in got if x[0] == "score") == 3 and sum(1 for x in got if x[0] == "conceded") == 8)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
