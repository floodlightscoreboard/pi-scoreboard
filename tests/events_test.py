#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The live event engine on a made-up feed (no network): one event per change
however many places see it, the pace following what's on, alerts and
celebrations from the same events, ESPN glitches ignored.

    python3 tests/events_test.py
"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scoreboard import events as evmod  # noqa: E402
from scoreboard.espn import Game, Scoreboard, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True
NOW = datetime(2026, 10, 24, 14, 30, tzinfo=timezone.utc)


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def game(gid, h, a, hs, as_, state="in", detail="50'", period=2, plays=None, start=None):
    return Game(id=gid, start=start or NOW, state=state, detail=detail, clock=detail, period=period,
                home=Team(id=h, abbr=h, name=h, score=str(hs)), away=Team(id=a, abbr=a, name=a, score=str(as_)),
                completed=state == "post", plays=plays or [])


class Clock:
    def now(self):
        return NOW


class FakeESPN:
    feed = {}

    def day(self, lg, day, ttl):
        sb = Scoreboard(ok=True)
        sb.games = list(self.feed.get(lg.espn, [])) if day == NOW.date() else []
        return sb

    def summary(self, lg, gid, ttl=10):
        return {}


class Ctx:
    pass


ctx = Ctx()
ctx.espn, ctx.clock, ctx.boards = FakeESPN(), Clock(), []
eng = evmod.EventEngine(ctx)
ctx.events = eng
eng.favs = ["NOR"]
got = []
eng.subscribe(lambda e: got.append((e.kind, e.key, e.side, e.delta, e.mine)), [k for k in evmod.KINDS if k != "reading"])
readings = []
eng.subscribe(lambda e: readings.append(e.game.id), ("reading",))
prem, epl = LEAGUES["prem"], LEAGUES["epl"]
eng.watch("prem", prem, "board")
eng.watch("epl", epl, "alerts")


def step(prem_games, epl_games=()):
    got.clear()
    FakeESPN.feed = {prem.espn: prem_games, epl.espn: list(epl_games)}
    eng.poll(force=True)
    return list(got)


step([game("1", "NOR", "BAT", "", "", "pre", "", 0, start=NOW + timedelta(minutes=10))],
     [game("9", "ARS", "CHE", "", "", "pre", "", 0, start=NOW + timedelta(hours=3))])
check("first sighting: nothing fires", got == [])
paces = {k: c["pace"] for k, c in eng._comps.items()}
check("pace: your kick-off in 10 minutes -> every 10 s; nothing on -> every 10 minutes",
      paces == {"prem": evmod.FAST, "epl": evmod.IDLE})
out = step([game("1", "NOR", "BAT", 0, 0, "in", "1'", 1)], [game("9", "ARS", "CHE", 0, 0, "in", "1'", 1)])
check("kick-off fires once per game", sorted(x[0] for x in out) == ["kickoff", "kickoff"])
check("pace: other live games in an alert league -> every 30 s", eng._comps["epl"]["pace"] == evmod.LIVE)
eng.watch("laliga", LEAGUES["laliga"], "board")
FakeESPN.feed[LEAGUES["laliga"].espn] = [game("50", "RMA", "BAR", 0, 0, "in")]
eng.poll(force=True)
check("pace: live games in a league that isn't an alert league -> stays every 10 minutes",
      eng._comps["laliga"]["pace"] == evmod.IDLE)
with eng.lock:
    del eng._comps["laliga"]
out = step([game("1", "NOR", "BAT", 7, 0, "in", "12'", 1)])
check("your try: one score event, +7, yours", out == [("score", "prem", "home", 7, True)])
# a board saw the same reading: no second event
got.clear()
eng.feed("prem", prem, [game("1", "NOR", "BAT", 7, 0, "in", "13'", 1)])
check("the same score seen by a board: nothing more", got == [])
out = step([game("1", "NOR", "BAT", 0, 0, "in", "14'", 1)])
out += step([game("1", "NOR", "BAT", 7, 0, "in", "15'", 1)])
check("ESPN glitch (score drops then comes back): nothing fires", out == [])
card = {"kind": "yellow", "team": "BAT", "clock": "20'"}
out = step([game("1", "NOR", "BAT", 7, 3, "in", "20'", 1, [card])])
check("card and Bath's penalty in one reading", sorted(x[0] for x in out) == ["card", "score"])
out = step([game("1", "NOR", "BAT", 7, 3, "in", "HT", 1, [card])])
check("half time", [x[0] for x in out] == ["halftime"])
out = step([game("1", "NOR", "BAT", 7, 3, "in", "41'", 2, [card])])
check("second half: period change", [x[0] for x in out] == ["period"])
out = step([game("1", "NOR", "BAT", 14, 3, "post", "FT", 2, [card])])
check("a late try and full time in the same reading", sorted(x[0] for x in out) == ["final", "score"])
check("readings for live games (for the Pulse and conversions)", readings.count("1") >= 6)

# alerts from the same events: other games only, in their leagues
from scoreboard.alerts import Alerts  # noqa: E402
al = Alerts(ctx)
al.configure({"enabled": True, "leagues": ["epl"], "fullTime": True}, [], ["NOR"])
eng.subscribe(al.on_event, ("score", "final"))
step([], [game("9", "ARS", "CHE", 1, 0, "in", "23'", 1,
                [{"kind": "goal", "team": "ARS", "clock": "23'", "player": "Bukayo Saka"}])])
check("alert from the score event (other league, not yours)", len(al.queue) == 1 and al.queue[0].who == "SAKA")
step([], [game("9", "ARS", "CHE", 1, 0, "post", "FT", 2)])
check("full-time alert", len(al.queue) == 2 and al.queue[-1].kind == "FT")
al.queue.clear()
FakeESPN.feed = {prem.espn: [game("2", "NOR", "LEI", 5, 0, "in")]}
eng.poll(force=True)
eng.poll(force=True)
FakeESPN.feed = {prem.espn: [game("2", "NOR", "LEI", 10, 0, "in")]}
eng.poll(force=True)
check("no alert for your own team (celebrations instead), prem not an alert league", len(al.queue) == 0)

# celebrations subscriber: scored() gets the event once
calls = []


class Cel:
    def remember(self, *a):
        pass

    def check_conversions(self, *a):
        pass

    def scored(self, g, key, sport, home_first, fav_home, scorer_home, delta, summary=None):
        calls.append(("scored", g.home.abbr, scorer_home, delta))

    def finished(self, g, *a):
        calls.append(("finished", g.home.abbr))


ctx.celebrations = Cel()
eng.subscribe(evmod.celebrations(ctx), ("reading", "score", "final"))
FakeESPN.feed = {prem.espn: [game("3", "SAR", "NOR", 0, 0, "in")]}
eng.poll(force=True)
FakeESPN.feed = {prem.espn: [game("3", "SAR", "NOR", 0, 5, "in")]}
eng.poll(force=True)
eng.feed("prem", prem, [game("3", "SAR", "NOR", 0, 5, "in")])
FakeESPN.feed = {prem.espn: [game("3", "SAR", "NOR", 0, 5, "post", "FT")]}
eng.poll(force=True)
check("celebration once for Saints' away try, and the win at full time",
      calls == [("scored", "SAR", False, 5), ("finished", "SAR")])
info = eng.info()
check("Health page: competitions with their pace, recent events", len(info["competitions"]) == 2 and info["events"])
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
