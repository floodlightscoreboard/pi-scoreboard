# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Config loading helpers."""
from __future__ import annotations

import copy
import re
from datetime import datetime, timezone
from typing import Any, Dict

import yaml

try:
    from zoneinfo import ZoneInfo  # Python 3.9+
except ImportError:  # pragma: no cover
    ZoneInfo = None

_DUR = re.compile(r"^\s*([\d.]+)\s*(ms|s|m|h|d)?\s*$")


def duration(value, default: float = 0.0) -> float:
    """'50ms' / '10s' / '5m' / '1h' / 3 -> seconds."""
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    m = _DUR.match(str(value))
    if not m:
        raise ValueError("Can't understand duration %r (use e.g. 50ms, 10s, 5m, 1h)" % value)
    n = float(m.group(1))
    unit = m.group(2) or "s"
    return n * {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}[unit]


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError("Config file should be a YAML mapping")
    from .yourteams import effective
    return effective(data)          # Your teams (P1.3): the old team settings filled in from the list


class Clock:
    """Single source of 'now' in the configured timezone (handy for tests)."""

    def __init__(self, tz_name: str = ""):
        self.tz = None
        if tz_name and ZoneInfo is not None:
            self.tz = ZoneInfo(tz_name)
        self._fixed = None

    def now(self) -> datetime:
        if self._fixed is not None:
            return self._fixed
        if self.tz is not None:
            return datetime.now(self.tz)
        return datetime.now().astimezone()

    def local(self, utc_dt: datetime) -> datetime:
        if utc_dt.tzinfo is None:
            utc_dt = utc_dt.replace(tzinfo=timezone.utc)
        return utc_dt.astimezone(self.tz) if self.tz else utc_dt.astimezone()

    def freeze(self, dt: datetime):
        self._fixed = dt
