# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""One game, two lists: the freshest reading stands (code review, 16 Nov 2026).

ESPN has more than one list with the same game in it, and one can run minutes behind another (the
NFL's list by date behind its list for the week: in Bills @ Jets the board was handed 9-10 after it
had shown 9-17). An older reading of a game never replaces a newer one, and full time is never taken
back; a score really taken off after a review (the clock where it was or further on) still shows.

Every board does this (espn.py). TV Sync (premium) uses the same rules for the games it delays.
Moved out of tvsync.py on 18 Nov 2026.
"""
from __future__ import annotations

import threading
import time
from typing import Dict

STALE_SLACK = 15.0        # seconds of game time a reading may be behind before it counts as an old one
FRONT_KEEP = 900.0        # the freshest reading is trusted this long without being read again
BEHIND_MAX = 600.0        # ...and if every reading has been "behind" it for this long, it was the odd one out


def show(g, old):
    """Give `g` the reading `old` had: score, clock, state, events, stats, the line score."""
    g.home.score, g.away.score = old.home.score, old.away.score
    g.home.winner, g.away.winner = old.home.winner, old.away.winner
    g.state, g.detail, g.clock, g.period = old.state, old.detail, old.clock, old.period
    g.completed, g.plays, g.clock_secs = old.completed, list(old.plays or []), old.clock_secs
    g.clock_est, g.called_off = getattr(old, "clock_est", False), getattr(old, "called_off", False)
    g.home.stats, g.away.stats = dict(old.home.stats or {}), dict(old.away.stats or {})
    g.situation = dict(getattr(old, "situation", None) or {})     # US: the down, the ball, the last play
    g.home.periods = list(getattr(old.home, "periods", None) or [])          # (the line score)
    g.away.periods = list(getattr(old.away, "periods", None) or [])


class Freshest:
    """The freshest reading of each game the board isn't delaying."""

    def __init__(self):
        self.lock = threading.Lock()
        self._front: Dict[str, tuple] = {}         # game id -> (when, the freshest reading)
        self._behind_since: Dict[str, float] = {}  # game id -> since when every reading has been behind it

    def apply(self, games: list, lg=None):
        mono = time.monotonic()
        with self.lock:
            for g in games:
                self._freshest(g, lg, mono)
            if len(self._front) > 500:
                self.tidy(mono)

    @staticmethod
    def _progress(g, lg):
        """How far the game has got: (period, seconds played), or None when the reading doesn't say."""
        try:
            per = int(getattr(g, "period", 0) or 0)
            sport = getattr(lg, "sport", "") if lg is not None else ""
            from . import ussports
            if ussports.is_us(sport):
                if sport == "baseball":
                    return None
                el = ussports.elapsed(g, sport, getattr(lg, "espn", ""))
                return None if el is None else (per, float(el))
            cs = getattr(g, "clock_secs", None)
            return None if cs is None or per <= 0 else (per, float(cs))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _scores(g):
        try:
            return int(float(g.home.score or 0)), int(float(g.away.score or 0))
        except (TypeError, ValueError):
            return None

    def _older(self, g, front, lg, mono: float) -> bool:
        """True when `g` is an older reading of the game than `front`, the freshest so far: full time
        going back to "live", or the game's clock further back - unless it has a score the freshest
        hasn't (that's news, whatever its clock says). A score taken off with the clock where it was
        or further on is a real change (a try ruled out) and isn't touched. (lock held)"""
        old = False
        if front.state == "post" and g.state == "in":
            old = True
        elif front.state == "in" and g.state == "in":
            a, b = self._progress(g, lg), self._progress(front, lg)
            sa, sb = self._scores(g), self._scores(front)
            known = sa is not None and sb is not None
            # with a score missing as well, any step back on the clock gives it away (Bills @ Jets: 9-10
            # at 8:07 of the 3rd, after 9-17 at 8:02); otherwise the clock gets a little slack
            slack = 0.0 if known and (sa[0] < sb[0] or sa[1] < sb[1]) else STALE_SLACK
            if a is not None and b is not None and (a[0] < b[0] or (a[0] == b[0] and a[1] < b[1] - slack)):
                old = not (known and (sa[0] > sb[0] or sa[1] > sb[1]))
        if not old:
            self._behind_since.pop(g.id, None)
            return False
        since = self._behind_since.setdefault(g.id, mono)
        if mono - since >= BEHIND_MAX:              # nothing fresher for ten minutes: the "freshest" was the odd one out
            self._behind_since.pop(g.id, None)
            return False
        return True

    def _freshest(self, g, lg, mono: float):
        """A game that isn't being delayed: if this reading is an older one than the board has already
        had (from another of ESPN's lists), give it the freshest one's score, clock and state. (lock held)"""
        if g.state not in ("in", "post"):
            return
        f = self._front.get(g.id)
        if f is not None and mono - f[0] <= FRONT_KEEP and f[1] is not g and self._older(g, f[1], lg, mono):
            show(g, f[1])
            return
        if g.state == "in" or f is not None:
            self._front[g.id] = (mono, g)

    def tidy(self, mono: float):
        for gid in [k for k, v in self._front.items() if mono - v[0] > FRONT_KEEP]:
            self._front.pop(gid, None)
            self._behind_since.pop(gid, None)
