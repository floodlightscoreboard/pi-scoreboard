# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Replay a match recording (recorder.py) through the whole board (audit P0.2).

The recording's ESPN answers are served back as they arrived, on a virtual clock,
to a real App: the live event engine polls, TV Sync delays, the Director ranks,
celebrations queue, boards draw - exactly as on the day, but in seconds. Tests use
it to check behaviour on real matches; tools/replay.py prints the timeline and
draws what the panel would have shown.

    rec = recorder.read("data/recordings/20261024-1450_NOR-BAT.jsonl.gz")
    app = App(replay.config_for(rec, folder), preview=True)
    with replay.Player(app, rec) as p:
        p.run(step=10)
    for line in p.timeline: ...

Time: time.time and time.monotonic are replaced process-wide while the player
runs (and put back afterwards), so caches, TV Sync, the Director and the event
engine all see the recording's time. Run it in its own process (a test or the
tool), never inside a running board.
"""
from __future__ import annotations

import bisect
import os
import time as _time
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

KINDS = ("kickoff", "score", "card", "halftime", "period", "final", "ruled_out", "correction")
MONO0 = 1_000_000.0


class VirtualTime:
    def __init__(self, start: float):
        self.now = start
        self.start = start
        self._orig = None

    def __enter__(self):
        self._orig = (_time.time, _time.monotonic)
        _time.time = lambda: self.now
        _time.monotonic = lambda: MONO0 + (self.now - self.start)
        return self

    def __exit__(self, *exc):
        _time.time, _time.monotonic = self._orig


def config_for(rec: dict, folder: str, extra: str = "") -> str:
    """A config.yaml for replaying: the recording's teams, rivals and competitions."""
    h = rec.get("header") or {}
    favs = [str(f) for f in h.get("favs") or []]
    rivals = [str(r) for r in h.get("rivals") or []]
    leagues = sorted((h.get("leagues") or {}).keys()) or ["prem"]
    from .leagues import LEAGUES
    leagues = [k for k in leagues if k in LEAGUES]
    lines = ["timezone: %s" % (h.get("timezone") or "Europe/London"),
             "display: {rows: 32, cols: 128, chainLength: 1}",
             "dataDir: %s" % os.path.join(folder, "data"),
             "webUI: {enabled: false}",
             "sportsDefaults:",
             "  favoriteTeams: [%s]" % ", ".join('"%s"' % f for f in favs),
             "  favoriteSticky: true",
             "occasions: {rivals: [%s]}" % ", ".join('"%s"' % r for r in rivals),
             "almanac: {catchUpDays: 0}",
             "boards:",
             "  - {type: clock, style: nextUp}"]
    lines += ["  - {type: league, league: %s, standings: {enabled: true}}" % k for k in leagues]
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "replay_config.yaml")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n" + extra)
    return path


def plain_key(key: str) -> str:
    """An answer's address without region / lang, so recordings made before or after the
    board started asking with a region (2026.10.21.4) replay either way."""
    url, _, q = key.partition("?")
    if not q:
        return key
    kept = [kv for kv in q.split("&") if kv.split("=", 1)[0] not in ("region", "lang")]
    return url + ("?" + "&".join(kept) if kept else "")


class Player:
    """Serves a recording to an App on a virtual clock and notes what the board did."""

    def __init__(self, app, rec: dict, tvsync: Optional[tuple] = None):
        self.app = app
        self.rec = rec
        self.answers = rec.get("answers") or []
        if not self.answers:
            raise ValueError("the recording has no ESPN answers")
        self.by_key: Dict[str, tuple] = {}
        for t, k, d in self.answers:
            ts, ds = self.by_key.setdefault(plain_key(k), ([], []))
            ts.append(t)
            ds.append(d)
        self.first = self.answers[0][0]
        self.last = self.answers[-1][0]
        self.t = self.first
        self.timeline: List[dict] = []
        self.misses: Dict[str, int] = {}
        self.stalls: List[tuple] = []                # (from, to): ESPN doesn't answer (release scenario 5)
        self._vt: Optional[VirtualTime] = None
        ctx = app.ctx
        ctx.recorder.enabled = False                 # never record the replay itself
        ctx.http.override = self.serve
        ctx.http.tap = None
        if tvsync:
            ctx.tvsync.set(tvsync[0], tvsync[1])
        ctx.events.subscribe(self._on_event, KINDS)

    # ------------------------------------------------------------- serving
    def stall(self, start: float, seconds: float):
        """ESPN stops answering from `start` for `seconds` (audit P0.4: a frozen feed must show its age)."""
        self.stalls.append((start, start + seconds))

    def serve(self, key: str):
        if any(a <= self.t < b for a, b in self.stalls):
            raise ConnectionError("ESPN not answering (a stall in the replay)")
        hit = self.by_key.get(plain_key(key))
        if hit is None:
            self.misses[key] = self.misses.get(key, 0) + 1
            raise ConnectionError("not in the recording")
        ts, ds = hit
        i = bisect.bisect_right(ts, self.t) - 1
        if i < 0:
            raise ConnectionError("not in the recording yet")
        return ds[i]

    def arrived(self, key_part: str, after: float = 0.0) -> List[float]:
        """When answers whose key contains key_part arrived (for checking delays)."""
        return [t for t, k, _ in self.answers if key_part in k and t >= after]

    # ------------------------------------------------------------- running
    def __enter__(self):
        self._vt = VirtualTime(self.first).__enter__()
        self._set_clock()
        return self

    def __exit__(self, *exc):
        if self._vt is not None:
            self._vt.__exit__(*exc)
            self._vt = None

    def _set_clock(self):
        tz = self.app.ctx.clock.tz
        self.app.ctx.clock.freeze(datetime.fromtimestamp(self.t, timezone.utc).astimezone(tz) if tz
                                  else datetime.fromtimestamp(self.t, timezone.utc))

    def _note(self, kind: str, what: str, **extra):
        rec = {"t": self.t, "at": self.app.ctx.clock.now().strftime("%H:%M:%S"), "kind": kind, "what": what}
        rec.update(extra)
        self.timeline.append(rec)

    def _on_event(self, ev):
        g = ev.game
        self._note(ev.kind, "%s %s %s-%s %s" % (ev.key, g.home.abbr, g.home.score or 0, g.away.score or 0, g.away.abbr),
                   game=str(g.id), side=ev.side or "", mine=bool(ev.mine))

    def step_to(self, t: float, on_step: Optional[Callable[["Player"], None]] = None):
        self.t = t
        if self._vt is not None:
            self._vt.now = t
        self._set_clock()
        ctx = self.app.ctx
        ctx.events.poll()
        cel = ctx.celebrations
        with cel.lock:
            queued, cel.queue = list(cel.queue), type(cel.queue)()
        for e in queued:
            self._note("celebration", "%s %s %s-%s %s" % (e.what, e.left.abbr, e.lscore, e.rscore, e.right.abbr),
                       created=e.created)
        if on_step is not None:
            on_step(self)

    def run(self, step: float = 10.0, start: Optional[float] = None, until: Optional[float] = None,
            on_step: Optional[Callable[["Player"], None]] = None):
        t = self.first if start is None else start
        end = self.last + 60 if until is None else until
        while t <= end:
            self.step_to(t, on_step)
            t += step

    # ------------------------------------------------------------- what the panel showed
    def live_frames(self):
        """(board, game, first frame of the live card) for each of your games on now, as the panel
        shows it (with its age when ESPN's data is out of date)."""
        out = []
        W, H = self.app.display.width, self.app.display.height
        for b in self.app.boards:
            if not getattr(b, "fav_sticky", False):
                continue
            try:
                games = b.fav_live()
                scenes = b.fresh(b.sticky_scenes)
            except Exception:
                continue
            if games and scenes:
                frames = iter(scenes[0].frames(W, H))
                img = next(frames)[0]
                # the card as it settles, not the first frame of a score rolling in: a picture taken once
                # a minute at the scene's first instant showed the score before the last one for ever
                # (the US recording, 16 Nov 2026: 24-12 on the sheet when the board had 31-12)
                vt = self._vt
                if vt is not None:
                    was = vt.now
                    try:
                        vt.now = was + 2.0
                        img = next(frames, (img, 0))[0]
                    finally:
                        vt.now = was
                out.append((b, games[0], img))
        return out
