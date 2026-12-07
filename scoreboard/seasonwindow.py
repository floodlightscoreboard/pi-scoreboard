# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""When a competition is on (ESPN's calendar): a league board can show only around its tournament
(`seasonOnly`, on by default for the Six Nations and the World Cup). Moved out of sixnations.py on
18 Nov 2026 so the free board has it."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from .espn import SITE, parse_time
from .leagues import League

log = logging.getLogger(__name__)


def _dates(data: dict) -> List[datetime]:
    lg = ((data or {}).get("leagues") or [{}])[0]
    out = []
    for c in lg.get("calendar") or []:
        if isinstance(c, str):
            t = parse_time(c)
        elif isinstance(c, dict):
            t = parse_time(c.get("startDate") or c.get("value") or c.get("date"))
        else:
            t = None
        if t:
            out.append(t)
    for ev in (data or {}).get("events") or []:
        t = parse_time(ev.get("date"))
        if t:
            out.append(t)
    if not out:
        season = lg.get("season") or {}
        for k in ("startDate", "endDate"):
            t = parse_time(season.get(k))
            if t:
                out.append(t)
    return sorted(out)


class Season:
    """When a competition is on, from ESPN's calendar (cached for 6 hours)."""

    def __init__(self, ctx, lg: League, before: float, after: float):
        self.ctx, self.lg, self.before, self.after = ctx, lg, before, after
        self._cache: Tuple[float, Optional[tuple]] = (-1e9, None)
        self.match_days: List = []          # ESPN's match days for this edition
        self.fixed: Optional[Tuple[datetime, datetime]] = None   # known dates (the World Cup)

    def span(self) -> Optional[Tuple[datetime, datetime, bool]]:
        """(first match day, last match day, estimated?) for the current or next edition."""
        mono = time.monotonic()
        at, hit = self._cache
        if mono - at < 600 and hit is not None:
            return hit
        if self.fixed is not None:
            hit = (self.fixed[0], self.fixed[1], False)
            self._cache = (mono, hit)
            return hit
        url = SITE.format(sport=self.lg.sport, league=self.lg.espn, resource="scoreboard")
        try:
            espn = getattr(self.ctx, "espn", None)
            data = self.ctx.http.get_json(url, ttl=6 * 3600, params=espn.q() if espn is not None else None) or {}
        except Exception as e:
            log.debug("season dates %s: %s", self.lg.espn, e)
            data = {}
        ds = _dates(data)
        now = self.ctx.clock.now()
        if ds:
            first, last = ds[0], ds[-1]
            est = False
            self.match_days = sorted({d.date() for d in ds})
            while now - timedelta(seconds=self.after) > last + timedelta(days=1):
                first, last, est = first + timedelta(weeks=52), last + timedelta(weeks=52), True
            hit = (first, last, est)
        else:
            hit = None
        self._cache = (mono, hit)
        return hit

    def on(self) -> bool:
        sp = self.span()
        if sp is None:
            # no dates from ESPN: Six Nations-style default, late January to late March
            now = self.ctx.clock.now()
            return (now.month == 1 and now.day >= 20) or now.month == 2 or (now.month == 3 and now.day <= 28)
        first, last, _ = sp
        now = self.ctx.clock.now()
        start = first - timedelta(seconds=self.before)
        end = last + timedelta(days=1) + timedelta(seconds=self.after)
        return start <= now <= end

    def phase(self) -> str:
        """before | during | after"""
        sp = self.span()
        if sp is None:
            return "during"
        first, last, _ = sp
        now = self.ctx.clock.now()
        if now < first:
            return "before"
        if now > last + timedelta(days=1):
            return "after"
        return "during"


# ----------------------------------------------------------- the data
