#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""A competition ESPN has taken down (the owner's log, 24 Dec 2026).

Around 23:15 on 22 Dec 2026 ESPN stopped carrying the Nations Championship: every day's scores answer 400 ("Failed to
get events endpoint"), the news 400, the teams 404 ("League not found") and the table comes back empty. The board asked
for every day of it again every five minutes, filled Recent problems with a warning that didn't say which competition,
and marked the clock and Coming up as two days out of date from the copies it still held.

This plays those same answers back for three hours of a quiet evening, on a clock that's moved by hand.

    python3 tests/takendown_test.py
"""
import json
import logging
import os
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import requests  # noqa: E402

from scoreboard import freshness, health, net  # noqa: E402
from scoreboard.boards.fixtures import FixturesBoard  # noqa: E402
from scoreboard.config import Clock  # noqa: E402
from scoreboard.espn import ESPN  # noqa: E402
from scoreboard.events import EventEngine  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ------------------------------------------------------------------ a clock moved by hand
NOW = datetime(2026, 12, 24, 20, 51, tzinfo=timezone.utc)
shift = [0.0]
real_mono, base = time.monotonic, NOW.timestamp()
start_mono = real_mono() + 1e6
time.monotonic = lambda: start_mono + shift[0]
time.time = lambda: base + shift[0]

# ------------------------------------------------------------------ ESPN, as it answered that evening
NATIONS, TESTS, EPL = LEAGUES["nationschamp"], LEAGUES["tests"], LEAGUES["epl"]
DOWN = {NATIONS.espn}           # the competitions it has taken down
OFFLINE = set()                 # the ones it doesn't answer for at all
ASKED = []                      # (seconds in, address, params)
GAMES = {}                      # (league, yyyymmdd) -> [events]


def event(gid, when, home, away, state="pre", hs="", as_=""):
    def side(ha, n, s):
        return {"homeAway": ha, "score": s, "team": {"id": str(abs(hash(n)) % 9999), "displayName": n, "shortDisplayName": n,
                                                     "abbreviation": n[:3].upper()}}
    return {"id": gid, "date": when.strftime("%Y-%m-%dT%H:%MZ"), "name": "%s v %s" % (home, away),
            "competitions": [{"competitors": [side("home", home, hs), side("away", away, as_)],
                              "status": {"type": {"state": state, "name": "STATUS_SCHEDULED"}}}]}


class Reply:
    def __init__(self, code, body):
        self.status_code, self.headers, self.content = code, {}, json.dumps(body).encode()

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError("%d Client Error" % self.status_code, response=self)

    def json(self):
        return json.loads(self.content)


def answer(url, params=None, **_):
    params = params or {}
    ASKED.append((shift[0], url, dict(params)))
    shift[0] += 0.05                            # (an answer takes a moment)
    bits = urlparse(url).path.strip("/").split("/")
    what, lg = bits[-1], bits[-2]
    if lg in OFFLINE:
        raise requests.exceptions.ConnectionError("no answer")
    if lg in DOWN:
        if what == "standings":
            return Reply(200, {"children": [], "seasons": {}})
        if what == "teams":
            return Reply(404, {"code": 404, "message": '404 NOT_FOUND "League not found"'})
        return Reply(400, {"code": 400, "message": "Failed to get events endpoint."})
    if what == "scoreboard":
        return Reply(200, {"leagues": [{"name": lg}], "events": GAMES.get((lg, params.get("dates")), [])})
    return Reply(200, {"articles": [], "children": []})


# ------------------------------------------------------------------ a board, as far as this needs one
class Lines(logging.Handler):
    def __init__(self):
        super().__init__(logging.INFO)
        self.said = []

    def emit(self, r):
        self.said.append((r.levelname, r.getMessage()))


def board(folder):
    clock = Clock("Europe/London")
    clock.now = lambda: datetime.fromtimestamp(time.time(), timezone.utc)
    http = net.Http()
    http.set_disk(folder)
    http.session.get = answer
    espn = ESPN(http, clock)
    ctx = NS(http=http, espn=espn, clock=clock, width=128, height=32, stale_after=300.0, countdowns=[], kickoffs=None)
    # Coming up, for England: the competitions the board gives a national side
    ctx.countdowns = [NS(team="England", leagues=[("nationschamp", NATIONS), ("tests", TESTS), ("epl", EPL)])]
    return ctx


def coming_up(ctx):
    b = FixturesBoard.__new__(FixturesBoard)
    b.ctx, b._teams, b.days = ctx, [], 7
    with freshness.watch(ctx) as rec:
        games = b._games()
    return games, freshness.stale_age(ctx, rec)


def evening(ctx, hours, every=60.0):
    """The board going round: the live events poll, Coming up, the league board and Home's week."""
    marked, end = [], shift[0] + hours * 3600.0
    n = 0
    while shift[0] < end:
        today = ctx.clock.now().date()
        for lg in (NATIONS, TESTS, EPL):
            for d in (-1, 0):
                ctx.espn.day(lg, today + timedelta(days=d), 120.0)
        if n % 4 == 0:
            marked.append(coming_up(ctx)[1])
            for lg in (NATIONS, EPL):
                ctx.espn.scoreboard(lg, 1, 7)
                ctx.espn.headlines(lg)
                ctx.espn.standings(lg)
        n += 1
        shift[0] += every
    return marked


def nations(since=0.0):
    return [a for a in ASKED if NATIONS.espn in a[1] and a[0] >= since]


tmp = tempfile.mkdtemp(prefix="sbdown_")
lines = Lines()
root = logging.getLogger("scoreboard")
root.setLevel(logging.INFO)
root.addHandler(lines)
root.addHandler(health.BUFFER)
health.BUFFER.lines.clear()

# the 22nd: everything answers, and the copies go to disk
DOWN.clear()
shift[0] = -45.6 * 3600.0
ctx = board(tmp)
coming_up(ctx)
ctx.espn.scoreboard(NATIONS, 1, 14)
check("while ESPN carries it, it's asked for like any other", len(nations(-1e9)) > 8)

# the 24th: ESPN has taken it down, and the board starts
DOWN.add(NATIONS.espn)
shift[0] = 0.0
ASKED.clear()
lines.said.clear()
health.BUFFER.lines.clear()
ctx = board(tmp)
marked = evening(ctx, 3.0)
asked = nations()
warned = [m for _, lv, _, m in health.BUFFER.lines if lv == "WARNING"]
print("     asked for it %d times in 3 hours, %d warnings, Coming up marked old %d times of %d"
      % (len(asked), len(warned), sum(1 for m in marked if m), len(marked)))
check("taken down: the board all but stops asking for it", len(asked) <= 30)
check("...and doesn't fill Recent problems", len(warned) <= 1)
said = [m for _, _, _, m in health.BUFFER.lines if "Nations Championship" in m]
check("...it says so once, by name: %s" % (said or ["(nothing)"])[0], len(said) == 1)
check("Coming up isn't marked out of date for it", not any(marked[1:]))
check("Home's week doesn't count it as missing", ctx.espn.week(NATIONS, ctx.clock.now().date(), pace=0)[1] == 0)
poll = EventEngine.__new__(EventEngine)
poll.ctx, poll.lock, poll.recent = ctx, threading.Lock(), []
poll._comps = {lg.short: {"lg": lg, "last": time.time() - 5, "pace": 600.0, "why": ()} for lg in (NATIONS, EPL)}
seen = {c["league"]: c["state"] for c in poll.info()["competitions"]}
check("Health's status doesn't warn about it: %s" % seen, seen == {"NATIONS": "off", "EPL": "ok"})
OFFLINE.add(LEAGUES["urc"].espn)
check("a competition that just didn't answer still counts as missing",
      ctx.espn.week(LEAGUES["urc"], ctx.clock.now().date(), pace=0)[1] == 7)
OFFLINE.clear()
shift[0] += 60.0

# another competition is untouched
epl = [a for a in ASKED if EPL.espn in a[1]]
check("the others are asked for as before (%d)" % len(epl), len(epl) > 60)

# it comes back
DOWN.clear()
day = (ctx.clock.now() + timedelta(days=2)).strftime("%Y%m%d")
GAMES[(NATIONS.espn, day)] = [event("9001", ctx.clock.now() + timedelta(days=2), "England", "France")]
lines.said.clear()
evening(ctx, 1.5)
games, _ = coming_up(ctx)
check("back on ESPN: its fixtures show within the hour and a half", any(g.id == "9001" for g, *_ in games))
check("...and the log says it's back", any("Nations Championship" in m for _, m in lines.said))

# ------------------------------------------------------------------ a competition with a game coming is never left alone
DOWN.add(NATIONS.espn)
lines.said.clear()
health.BUFFER.lines.clear()
since = shift[0]
marked = evening(ctx, 1.0)
check("England play in two days and ESPN refuses it: the board keeps trying (%d)" % len(nations(since)), len(nations(since)) > 60)
check("...Coming up says its fixtures are old", any(marked[-3:]))
warned = [m for _, lv, _, m in health.BUFFER.lines if lv == "WARNING"]
check("...and it's a warning, by name, once for each page: %s" % warned,
      len(warned) == len(set(warned)) == 2 and all("Nations Championship" in w for w in warned))

# ------------------------------------------------------------------ ESPN itself in trouble: nothing is given up on
tmp2 = tempfile.mkdtemp(prefix="sbdown_")
GAMES.clear()
DOWN.clear()
ctx = board(tmp2)
evening(ctx, 0.2)
DOWN.update(lg.espn for lg in LEAGUES.values())
since = shift[0]
evening(ctx, 1.0)
check("ESPN refusing everything isn't a competition taken down: still trying (%d)" % len(nations(since)), len(nations(since)) > 60)
DOWN.clear()
since = shift[0]
evening(ctx, 0.2)
check("...and all of it is asked for again as soon as ESPN is back", len({a[2].get("dates") for a in nations(since)}) >= 9)

# ------------------------------------------------------------------ one address that's wrong, in one that's fine
ctx = board(tempfile.mkdtemp(prefix="sbdown_"))
health.BUFFER.lines.clear()
bad = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/summary"
ok_answer = answer


def one_bad(url, params=None, **k):
    if url == bad:
        ASKED.append((shift[0], url, dict(params or {})))
        return Reply(404, {})
    return ok_answer(url, params, **k)


ctx.http.session.get = one_bad
for _ in range(60):
    ctx.http.get_json(bad, ttl=60.0, params={"event": "1"})
    ctx.espn.day(EPL, ctx.clock.now().date(), 120.0)
    shift[0] += 60.0
warned = [m for _, lv, _, m in health.BUFFER.lines if lv == "WARNING"]
check("one address ESPN hasn't got: a warning, by name, not one every five minutes: %s" % warned,
      len(warned) == 1 and "Premier League" in warned[0])

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
