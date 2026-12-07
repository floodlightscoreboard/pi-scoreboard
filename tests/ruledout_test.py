#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""RULED OUT (audit P1.5): a goal or try taken off by VAR or the TMO.

Acceptance (the audit): a replayed VAR overturn shows RULED OUT within one poll. The
Leicester v Saints recording is replayed with a made-up Saints try at 15:40 (3-12) that
ESPN takes back 40 s later (3-7): the board celebrates the try, then shows NO TRY in
AGAINST red within one read of ESPN's correction, and the rest of the match plays as on
the day. Then the parts on a made-up feed: the event, a swap (ESPN moving a score to the
other team) logged quietly, a celebration still waiting taken back, the next real goal
at the same score celebrated, football's NO GOAL, and the feed / Pulse never listing more
scores than the score.

    python3 tests/ruledout_test.py
"""
import copy
import os
import sys
import tempfile
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from zoneinfo import ZoneInfo  # noqa: E402

from scoreboard import design  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


L = ZoneInfo("Europe/London")


def at(hms):
    h, m, s = (int(x) for x in hms.split(":"))
    return datetime(2026, 10, 24, h, m, s, tzinfo=L).timestamp()


def hms(t):
    return datetime.fromtimestamp(t, L).strftime("%H:%M:%S")


# ---------------------------------------------------------------- 1. a VAR / TMO overturn, replayed
REC = os.path.join(HERE, "recordings", "20261024-1445_LEI-NOR.jsonl.gz")
if os.path.exists(REC):
    from scoreboard import recorder, replay
    from scoreboard.app import App
    rec = recorder.read(REC)
    GAME, T0, T1 = "604630", at("15:40:00"), at("15:40:40")
    answers, changed = list(rec["answers"]), 0
    last = {}
    for t, k, d in rec["answers"]:
        if t < T0 and "267979/scoreboard" in k:
            last[k] = d                               # what ESPN last said, per address
    for k, d in last.items():
        m = copy.deepcopy(d)
        for ev in m.get("events", []):
            if ev.get("id") == GAME:
                for c in ev["competitions"][0]["competitors"]:
                    if c["homeAway"] == "away":
                        c["score"] = "12"             # a Saints try ESPN shows...
                        changed += 1
        answers += [(T0, k, m), (T1, k, d)]           # ...and takes back 40 s later
    answers.sort(key=lambda a: a[0])
    reads = [T1]
    rec = dict(rec, answers=answers)
    app = App(replay.config_for(rec, tempfile.mkdtemp()), preview=True)
    banners = []
    real_push = app.ctx.alerts._push
    app.ctx.alerts._push = lambda a: (banners.append((p.t, a)), real_push(a))[1]
    with replay.Player(app, rec) as p:
        p.run(step=5)
    tl = [e for e in p.timeline if e.get("game") == GAME and e["kind"] in ("score", "ruled_out")]
    for e in tl[2:6]:
        print("     %s %-10s %s" % (hms(e["t"]), e["kind"], e["what"]))
    scored = next((e for e in tl if e["kind"] == "score" and e["what"].endswith("3-12 NOR")), None)
    ruled = next((e for e in tl if e["kind"] == "ruled_out"), None)
    first_real = reads[0]
    check("the made-up try is scored and celebrated (%s answers changed)" % changed,
          scored is not None and any(e["kind"] == "celebration" and e["t"] >= scored["t"] for e in p.timeline))
    check("ruled out within a poll of ESPN's correction being read twice (%s, ESPN at %s)"
          % (hms(ruled["t"]) if ruled else "never", hms(first_real)),
          ruled is not None and ruled["what"].endswith("3-7 NOR") and first_real <= ruled["t"] <= first_real + 15)
    nt = [(t, a) for t, a in banners if a.text == "NO TRY"]
    check("NO TRY on the panel in AGAINST red, with the score now (%s)"
          % ([(hms(t), a.text, a.who) for t, a in nt] or "none"),
          nt and nt[0][1].colour == design.c("AGAINST") and nt[0][1].who == "LEI 3-7 NOR"
          and nt[0][0] - first_real <= 15)
    rest = [e["what"].split(" ", 1)[1] for e in tl if e["kind"] == "score"]
    check("...and the rest of the match is as on the day (%s)" % ", ".join(rest),
          rest == ["LEI 0-5 NOR", "LEI 0-7 NOR", "LEI 3-7 NOR", "LEI 3-12 NOR", "LEI 8-7 NOR", "LEI 13-7 NOR",
                   "LEI 18-7 NOR", "LEI 21-7 NOR", "LEI 26-7 NOR", "LEI 28-7 NOR"])
else:
    print("skipped the replay: %s isn't here (it's kept out of packages)" % os.path.relpath(REC, ROOT))

# ---------------------------------------------------------------- 2. the parts
from scoreboard import events as evmod  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from types import SimpleNamespace  # noqa: E402


def game(hs, as_, gid="g", h="ARS", a="CHE", state="in"):
    return Game(id=gid, start=None, state=state, detail="60'", clock="60'", period=2,
                home=Team(id=h, abbr=h, name=h, score=hs), away=Team(id=a, abbr=a, name=a, score=as_))


class Tick:
    t = 1.8e9


real_time = evmod.time.time
evmod.time.time = lambda: Tick.t
eng = evmod.EventEngine(SimpleNamespace())


def feed_twice(key, lg, g):
    """ESPN's reading, then the same again 5 s later (a score going down counts when read twice)."""
    for _ in range(2):
        Tick.t += 5
        eng.feed(key, lg, [copy.deepcopy(g)])
got = []
eng.subscribe(lambda e: got.append((e.kind, e.side, e.delta)), ("score", "ruled_out", "correction"))
epl = LEAGUES["epl"]
for s in (("1", "0"), ("2", "0"), ("1", "0"), ("2", "0")):
    feed_twice("epl", epl, game(*s))
check("2-0 then 1-0: a ruled_out event for the home side (then the next goal is a goal again): %s" % got,
      got == [("score", "home", 1), ("ruled_out", "home", 1), ("score", "home", 1)])
got.clear()
prem = LEAGUES["prem"]
for s in (("0", "0"), ("3", "0"), ("0", "3")):
    feed_twice("prem", prem, game(*s, gid="r", h="NOR", a="BAT"))
got_swap = list(got)
got.clear()
for s in (("0", "0"), ("7", "0")):
    feed_twice("prem", prem, game(*s, gid="q", h="NOR", a="BAT"))
Tick.t += 5
eng.feed("prem", prem, [game("0", "0", gid="q", h="NOR", a="BAT")])
Tick.t += 5
eng.feed("prem", prem, [game("7", "0", gid="q", h="NOR", a="BAT")])
check("one wrong reading from ESPN (7-0, 0-0, 7-0): nothing more fires", got == [("score", "home", 7)])
got[:] = got_swap
evmod.time.time = real_time
check("a penalty moved to the other team (3-0 then 0-3): logged as a correction, not RULED OUT: %s" % got,
      ("correction", "home", 3) in got and not any(k == "ruled_out" for k, _, _ in got))

# celebrations: taken back while waiting; the next real goal at the same score still celebrates
from scoreboard.celebrate import Celebrations  # noqa: E402
cel = Celebrations.__new__(Celebrations)
import threading  # noqa: E402
from collections import deque  # noqa: E402
cel.lock, cel.queue, cel._seen, cel._pending_conv = threading.Lock(), deque(), set(), {}
cel.ctx = SimpleNamespace(spoiler=lambda: False)
ev = SimpleNamespace(kind="score", what="GOAL", tag="SAKA 60'", created=0, key=())
cel._push(ev, ("g", "2", "0"))
cel.ruled_out(game("1", "0"), True)
check("a celebration still waiting is taken back when its goal is ruled out", not cel.queue)
ev2 = SimpleNamespace(kind="score", what="GOAL", tag="SAKA 70'", created=0, key=())
cel._push(ev2, ("g", "2", "0"))
check("...and the next real goal at 2-0 celebrates", len(cel.queue) == 1)

# the banner: NO GOAL for football, in an alerts league or your own game
from scoreboard.alerts import Alerts  # noqa: E402
al = Alerts.__new__(Alerts)
al.ctx = SimpleNamespace(spoiler=lambda: False)
al.enabled, al.leagues, al.favs, al.rivals, al.rival_watch = True, [("epl", epl)], [], [], True
out = []
al._push = out.append
al.on_event(evmod.Event("ruled_out", game("1", "1"), "epl", epl, side="home", delta=1))
check("football: NO GOAL ARS 1-1 CHE (%s)" % [(a.text, a.who) for a in out],
      [(a.text, a.who) for a in out] == [("NO GOAL", "ARS 1-1 CHE")])
out.clear()
al.leagues = []
al.favs = ["ARS"]
al.on_event(evmod.Event("ruled_out", game("1", "1"), "epl", epl, side="home", delta=1, mine=True))
check("...shown in your own game too, alerts league or not", len(out) == 1)
out.clear()
al.ctx.spoiler = lambda: True
al.on_event(evmod.Event("ruled_out", game("1", "1"), "epl", epl, side="home", delta=1, mine=True))
check("...but not in Spoiler mode", not out)

# over your own live game the Director turns other games' banners into a corner badge - but NO GOAL
# about your own game still shows (found 25 Oct: it was cleared with the rest)
import live_demo as ld  # noqa: E402
from scoreboard.app import App  # noqa: E402
tmp = tempfile.mkdtemp()
cfgp = os.path.join(tmp, "c.yaml")
open(cfgp, "w").write(ld.CONFIG % (os.path.join(tmp, "_d"), "4s"))
app2 = App(cfgp, preview=True)
app2.ctx.director.on = lambda: True
app2._now = ("live", "")
al2 = app2.ctx.alerts
al2.queue.clear()
other = Alerts.__new__(Alerts)
from scoreboard.alerts import Alert, text_alert  # noqa: E402
al2._push(Alert("EPL", "GOAL", Team(abbr="LIV"), Team(abbr="EVE"), "1", "0", "left"))
mine_a = text_alert("PREM", "NO TRY", design.c("AGAINST"), "LEI 3-7 NOR")
mine_a.mine = True
al2._push(mine_a)
on = app2._banner_on()
check("over your live game: another game's goal banner dropped (the Director's badge instead), your NO TRY shown",
      on and al2._now is not None and al2._now["a"].text == "NO TRY" and not al2.queue)

# Settings "Other games while yours is on": every banner, as usual (no corner badge)
al2.clear()
al2.configure({"duringYourGame": "banners", "leagues": ["epl"]}, ["epl"], [])
al2._push(Alert("EPL", "GOAL", Team(abbr="LIV"), Team(abbr="EVE"), "2", "0", "left"))
check("with 'Every banner, as usual', another game's goal slides over your live game",
      app2._banner_on() and al2._now is not None and al2._now["a"].kind == "GOAL")
al2.configure({}, ["epl"], [])
check("...and the corner badge is the default", al2.during_yours == "corner")

# feed and Pulse: never more scores than the score
from scoreboard import feed  # noqa: E402
plays = [{"kind": "goal", "team": "ARS", "player": "Saka", "clock": "20'", "secs": 1170},
         {"kind": "goal", "team": "ARS", "player": "Havertz", "clock": "58'", "secs": 3450}]
check("the match feed lists only the goals the score allows (Havertz's taken off: 1-0)",
      [p["player"] for p in feed.events(game("1", "0"), plays)] == ["Saka"])

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
