# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Sunrise and sunset for the night palette (`display: nightMode: sunset`).

Worked out on the Pi from the weather board's latitude/longitude (metno.sun_times, the almanac
formula, right to a minute or two): no request to anyone, since 18 Nov 2026."""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Tuple

from . import metno


def coords(cfg: dict) -> Optional[Tuple[float, float]]:
    for b in cfg.get("boards") or []:
        if isinstance(b, dict) and str(b.get("type", "")).lower() == "weather":
            try:
                return float(b["latitude"]), float(b["longitude"])
            except (KeyError, TypeError, ValueError):
                continue
    return None


def times(ctx, cfg: dict) -> Optional[Tuple[datetime, datetime]]:
    """Today's (sunrise, sunset) as local datetimes, or None if unknown (no place set, or a polar day)."""
    ll = coords(cfg)
    if not ll:
        return None
    now = ctx.clock.now()
    rise, sset = metno.sun_times(now.date(), ll[0], ll[1])
    if rise is None or sset is None:
        return None
    tzinfo = now.tzinfo
    return rise.astimezone(tzinfo), sset.astimezone(tzinfo)
