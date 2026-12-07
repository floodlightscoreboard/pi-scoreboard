# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Minimal cron-expression support for on/off schedules.

Same idea as the old sportsmatrix config: you give lists of cron strings for
"on" and "off" times, and whichever fired most recently decides the state.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable, List, Optional, Set

_RANGES = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 7)]


def _parse_field(text: str, lo: int, hi: int) -> Set[int]:
    out: Set[int] = set()
    for part in text.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/", 1)
            step = int(s)
        if part in ("*", ""):
            a, b = lo, hi
        elif "-" in part:
            a, b = (int(x) for x in part.split("-", 1))
        else:
            a = b = int(part)
        out.update(range(a, b + 1, step))
    return out


class Cron:
    def __init__(self, expr: str):
        fields = str(expr).split()
        if len(fields) != 5:
            raise ValueError("cron needs 5 fields (min hour day month weekday): %r" % expr)
        self.expr = expr
        self.minute, self.hour, self.dom, self.month, dow = (
            _parse_field(f, lo, hi) for f, (lo, hi) in zip(fields, _RANGES)
        )
        self.dow = {d % 7 for d in dow}  # 7 == Sunday == 0
        self.dom_any = fields[2] == "*"
        self.dow_any = fields[4] == "*"

    def matches(self, t: datetime) -> bool:
        if t.minute not in self.minute or t.hour not in self.hour or t.month not in self.month:
            return False
        dom_ok = t.day in self.dom
        dow_ok = ((t.weekday() + 1) % 7) in self.dow
        if self.dom_any and self.dow_any:
            return True
        if self.dom_any:
            return dow_ok
        if self.dow_any:
            return dom_ok
        return dom_ok or dow_ok  # standard cron OR rule

    def last_fire(self, now: datetime, horizon_minutes: int = 60 * 24 * 32) -> Optional[datetime]:
        t = now.replace(second=0, microsecond=0)
        for _ in range(horizon_minutes):
            if self.matches(t):
                return t
            t -= timedelta(minutes=1)
        return None


def _parse_all(exprs: Optional[Iterable[str]]) -> List[Cron]:
    return [Cron(e) for e in (exprs or []) if str(e).strip()]


class Schedule:
    """On/off schedule. With no crons at all it is always on."""

    def __init__(self, on_times=None, off_times=None):
        self.on = _parse_all(on_times)
        self.off = _parse_all(off_times)
        self._memo_key = None
        self._memo_val = True

    def active(self, now: datetime) -> bool:
        if not self.on and not self.off:
            return True
        key = now.replace(second=0, microsecond=0)
        if key == self._memo_key:
            return self._memo_val
        last_on = max((t for t in (c.last_fire(now) for c in self.on) if t), default=None)
        last_off = max((t for t in (c.last_fire(now) for c in self.off) if t), default=None)
        if last_on is None and last_off is None:
            val = True
        elif last_off is None:
            val = True
        elif last_on is None:
            val = False
        else:
            val = last_on >= last_off
        self._memo_key, self._memo_val = key, val
        return val
