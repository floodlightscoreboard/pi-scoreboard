#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The chaos check (code review, 16 Nov 2026): damaged answers from ESPN, the weather and the stocks
feed, fed through the real display loop on a simulated match day.

A Saints match day runs on a virtual clock - the match-day show, the live game, celebrations, every
board - while a share of the answers come back with fields missing, the wrong type, absurd numbers
or lists cut short. Nothing may end the display loop, hang it, or leave it drawing nothing: before
the review, 8 runs in 60 ended the board and 5 in 120 froze it.

    python3 tests/chaos_test.py            # 40 match days, about a minute
    python3 tests/chaos_test.py 200        # more
"""
import copy
import logging
import os
import random
import signal
import sys
import tempfile
import time
import traceback
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import replay  # noqa: E402
from scoreboard.app import App  # noqa: E402

import matchday_demo as md  # noqa: E402
import demo  # noqa: E402

PKG = os.path.dirname(HERE)

class Stop(BaseException):
    pass


def _dynamic_clocks():
    """Dataclass fields with default_factory=time.monotonic / time.time keep the real functions (bound
    when the class was made): point them at whatever time.monotonic / time.time are now, so the
    virtual clock reaches them (celebrations, alerts and events are stamped with it)."""
    import time
    from scoreboard import alerts, celebrate, events
    real = {id(time.monotonic): (lambda: time.monotonic()), id(time.time): (lambda: time.time())}
    for mod in (alerts, celebrate, events):
        for obj in vars(mod).values():
            init = getattr(obj, "__init__", None)
            for cell in getattr(init, "__closure__", None) or ():
                try:
                    fn = real.get(id(cell.cell_contents))
                except ValueError:
                    continue
                if fn is not None:
                    cell.cell_contents = fn


_dynamic_clocks()


class Runner:
    def __init__(self, config_text: str, override, start: datetime, tmp=None, poll_every=5.0):
        self.tmp = tmp or tempfile.mkdtemp(prefix="sbreview_")
        self.cfg_path = os.path.join(self.tmp, "config.yaml")
        with open(self.cfg_path, "w") as f:
            f.write(config_text % {"data": os.path.join(self.tmp, "data")})
        self.start = start
        self.vt = replay.VirtualTime(start.timestamp())
        self.override = override
        self.poll_every = poll_every
        self.guarded = []           # exceptions the poller thread would have logged and carried on from
        self.frames = 0
        self.shown = []             # (virtual time, app.current) at each play
        self.app = None

    # -- time
    def now(self) -> float:
        return self.vt.now

    def _clock(self):
        app = self.app
        tz = app.ctx.clock.tz
        dt = datetime.fromtimestamp(self.vt.now, timezone.utc)
        app.ctx.clock.freeze(dt.astimezone(tz) if tz else dt)

    def advance(self, secs: float):
        self.vt.now += max(0.0, secs)
        self._clock()
        if self.vt.now - self._polled >= self.poll_every:
            self._polled = self.vt.now
            self._poller()
        if self.vt.now >= self.end:
            raise Stop()

    def _poller(self):
        app = self.app
        for name, fn in (("events.poll", app.ctx.events.poll), ("recorder.poll", app.ctx.recorder.poll),
                         ("almanac.catch_up", app.ctx.almanac.catch_up), ("results.step", app.ctx.results.step)):
            try:
                fn()
            except Exception as e:
                self.guarded.append((name, repr(e), traceback.format_exc()))

    # -- the app
    def build(self):
        self.vt.__enter__()
        app = self.app = App(self.cfg_path, preview=True)
        app.ctx.recorder.enabled = False
        app.ctx.http.tap = None
        app.ctx.http.override = self.override
        self._polled = self.vt.now
        self._clock()
        app._watchdog = object()          # no threads: the harness does their work in step
        app.longrun = object()
        app._watcher = object()
        runner = self

        import threading
        import time as _t
        main = threading.current_thread()

        class Wake:
            """app.wake, on the virtual clock: waiting moves time on."""
            def __init__(self):
                self._set = False

            def is_set(self):
                return self._set

            def set(self):
                self._set = True

            def clear(self):
                self._set = False

            def wait(self, timeout=None):
                if self._set:
                    return True
                if threading.current_thread() is main:
                    runner.advance(max(timeout or 0.0, 0.0005))     # (never a step too small for the clock's precision)
                return self._set

        app.wake = Wake()
        self._real_sleep = _t.sleep

        def sleep(secs):
            if threading.current_thread() is main:
                runner.advance(max(secs, 0.0005))
            else:
                runner._real_sleep(min(max(secs, 0.0), 0.01))
        _t.sleep = sleep
        shown = app.display.show

        def show(img):
            runner.frames += 1
            return shown(img)
        app.display.show = show

        real_play = app.play

        def play(scenes, transition=False, why=None):
            runner.shown.append((runner.vt.now, app.current, why[0] if why else ""))
            return real_play(scenes, transition, why)
        app.play = play
        return app

    def run(self, seconds: float):
        """Run the display loop for this much virtual time. Returns None, or the exception that
        escaped it (a crash)."""
        self.end = self.vt.now + seconds
        try:
            self.app.run_forever()
        except Stop:
            return None
        except Exception as e:
            return e
        return None

    def close(self):
        try:
            import time as _t
            if getattr(self, "_real_sleep", None) is not None:
                _t.sleep = self._real_sleep
        except Exception:
            pass
        try:
            self.vt.__exit__(None, None, None)
        except Exception:
            pass


# ---------------------------------------------------------------- mutation fuzzing
WEIRD = [None, "", "abc", 0, -1, 10 ** 12, 3.5, [], {}, True, "é中\U0001F3C9" * 3, "x" * 400, "12:34", "1e9", "NaN"]


def _nodes(o, path=()):
    yield path, o
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _nodes(v, path + (k,))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _nodes(v, path + (i,))


def mutate(data, rng: random.Random, n: int = 1):
    """A deep copy of data with n random faults (a missing key, a wrong type, an empty list...)."""
    data = copy.deepcopy(data)
    for _ in range(n):
        nodes = [(p, o) for p, o in _nodes(data) if p]
        if not nodes:
            return rng.choice(WEIRD)
        path, node = rng.choice(nodes)
        parent = data
        for k in path[:-1]:
            parent = parent[k]
        last = path[-1]
        how = rng.random()
        try:
            if how < 0.25:
                del parent[last]
            elif how < 0.75:
                parent[last] = rng.choice(WEIRD)
            elif isinstance(node, list) and node:
                parent[last] = node[: rng.randrange(len(node))] if rng.random() < 0.5 else node * 3
            elif isinstance(node, str):
                parent[last] = rng.choice([node.upper(), node[:1], node + " " + node, "-" + node, node.replace(":", "")])
            elif isinstance(node, (int, float)) and not isinstance(node, bool):
                parent[last] = rng.choice([str(node), -node, node * 1000, None, float("nan")])
            else:
                parent[last] = rng.choice(WEIRD)
        except Exception:
            pass
    return data


def crash_sig(e: BaseException) -> str:
    tb = traceback.extract_tb(e.__traceback__)
    ours = [f for f in tb if "/scoreboard/" in f.filename]
    f = ours[-1] if ours else tb[-1]
    return "%s:%d %s in %s(): %s" % (os.path.basename(f.filename), f.lineno, type(e).__name__, f.name, str(e)[:90])



TZ = ZoneInfo("Europe/London")
KO = datetime(2026, 10, 27, 15, 0, tzinfo=TZ)          # md.game(): 2026-10-27T15:00Z = 15:00 GMT

CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %(data)s
webUI: {enabled: false}
fontSet: brochure
sportsDefaults:
  layout: pinned
  favoriteTeams: [Northampton Saints, Manchester United]
  favoriteSticky: true
  stickyDelay: "2m"
  previousDays: 1
  advanceDays: 3
  headlines: {enabled: true}
boards:
  - {type: clock, style: nextUp}
  - {type: fixtures, name: Coming up, days: 7}
  - {type: countdown, team: Northampton Saints, leagues: [prem], style: crests}
  - {type: league, league: prem, standings: {enabled: true}}
  - {type: league, league: epl, standings: {enabled: true}}
  - {type: league, league: nfl, previousDays: 0, advanceDays: 0}
  - {type: leaderboard, league: pga, layout: table}
  - {type: leaderboard, league: f1, layout: tower}
  - {type: stocks, symbols: [S&P500, NASDAQ, DOW], layout: cards}
  - {type: weather, latitude: 52.2, longitude: -0.9, label: Town}
  - {type: text, text: "Welcome|home", style: static}
matchDetail: {tv: {prem: TNT SPORTS}}
matchDay: {enabled: true}
alerts: {enabled: true, leagues: [epl, prem]}
almanac: {catchUpDays: 0}
"""


def phase(now: datetime):
    """ESPN's Premiership answer for the time: pre, first half, half time, second half, full time."""
    mins = (now - KO).total_seconds() / 60.0
    if mins < 0:
        return md.game("pre")
    if mins < 45:
        m = int(mins) + 1
        hs = 7 if mins > 7 else 0
        as_ = 7 if mins > 20 else 0
        hs += 3 if mins > 35 else 0
        return md.game("in", str(hs), str(as_), "%d'" % m, "%d'" % m, secs=mins * 60, period=1)
    if mins < 60:
        return md.game("in", "10", "7", "HT", "40'", secs=2400, period=1)
    if mins < 105:
        m = int(mins - 15) + 1
        hs = 10 + (7 if mins > 70 else 0)
        return md.game("in", str(hs), "7", "%d'" % m, "%d'" % m, secs=(mins - 15) * 60, period=2)
    return md.game("post", "17", "7", "FT", "80'", secs=4800, period=2)


class Feed:
    def __init__(self, runner_ref, rng=None, rate=0.0, faults=1):
        self.r, self.rng, self.rate, self.faults = runner_ref, rng, rate, faults
        self.n = 0
        self.mutated = 0

    def __call__(self, key):
        self.n += 1
        r = self.r[0]
        now = datetime.fromtimestamp(r.now(), TZ)
        if "/rugby/267979/scoreboard" in key:
            # only the match's own day has the game
            data = phase(now) if ("dates=20261027" in key or "dates=" not in key) else {"leagues": demo.PREM["leagues"], "events": []}
        else:
            md.STATE["prem"] = phase(now)
            data = md.override(key)
        if self.rng is not None and isinstance(data, (dict, list)) and self.rng.random() < self.rate:
            self.mutated += 1
            data = mutate(data, self.rng, self.faults)
        return data



class Hang(BaseException):
    pass


def one(seed: int, rate: float = 0.4):
    starts = [KO - timedelta(minutes=100), KO - timedelta(minutes=5), KO + timedelta(minutes=30),
              KO + timedelta(minutes=44), KO + timedelta(minutes=62), KO + timedelta(minutes=100)]
    ref = [None]
    feed = Feed(ref, random.Random(seed), rate, 1 + seed % 3)
    r = Runner(CONFIG, feed, starts[seed % len(starts)])
    ref[0] = r
    err = None

    def alarm(*_):
        raise Hang()
    old = signal.signal(signal.SIGALRM, alarm)
    signal.alarm(60)
    t0 = time.time()
    try:
        r.build()
        err = r.run(12 * 60)
    except Hang:
        err = "hung: no progress in 60 s of real time"
    except Exception as e:
        err = e
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)
        r.close()
    return r, err, time.time() - t0, feed


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    logging.disable(logging.CRITICAL)
    _dynamic_clocks()
    bad = []
    frames = 0
    for seed in range(n):
        r, err, took, feed = one(seed)
        frames += r.frames
        if err is not None:
            bad.append((seed, err if isinstance(err, str) else crash_sig(err)))
        elif r.frames < 50:
            bad.append((seed, "drew only %d frames in 12 minutes" % r.frames))
    print("%d damaged match days, %d frames drawn" % (n, frames))
    for seed, what in bad:
        print("FAIL seed %d: %s" % (seed, what))
    print("all good" if not bad else "PROBLEMS")
    os._exit(0 if not bad else 1)


if __name__ == "__main__":
    main()
