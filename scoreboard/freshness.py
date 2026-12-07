# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Is the data on screen up to date? (strategy step 1.5, audit P0.4)

Every board's turn has long been checked (`Board.safe_scenes`): drawn from data that
couldn't be refreshed for `staleAfter` (5 minutes) past its refresh time, it shows its
age top right and a grey Rail. P0.4 applies the same check everywhere live scores are
drawn outside a board's turn - your live game, the live round, the break from your
game and the Director's spots - and is stricter with live data: a live score, a match
page or the event engine's reading is out of date a minute after it was due (or sooner
if `staleAfter` is shorter), because a score frozen for three minutes mid-match looks
live but isn't.

    with freshness.watch(ctx) as rec:
        scenes = make_scenes()
    scenes = freshness.mark(ctx, scenes, rec, "your live game")
"""
from __future__ import annotations

import contextlib
import logging
from typing import Callable, List

log = logging.getLogger(__name__)

LIVE_LIMIT = 60.0        # live data: out of date this long after it was due


def _blank() -> dict:
    return {"late": 0.0, "age": 0.0, "live_late": 0.0, "live_age": 0.0, "missed": 0}


def limits(ctx) -> tuple:
    """(any data, live data): seconds past due before data counts as out of date (0 = never)."""
    normal = float(getattr(ctx, "stale_after", 300.0) or 0.0)
    return normal, (min(LIVE_LIMIT, normal) if normal else 0.0)


def stale_age(ctx, rec: dict) -> float:
    """The age to show (seconds) if the data used is out of date, else 0."""
    normal, live = limits(ctx)
    age = 0.0
    if normal and rec.get("late", 0) > normal:
        age = rec["age"]
    if live and rec.get("live_late", 0) > live:
        age = max(age, rec["live_age"])
    return age


def data_age(rec: dict) -> int:
    """How old the stalest data past its refresh time was (0 if none): for the flight recorder."""
    ages = [rec[a] for a, l in (("age", "late"), ("live_age", "live_late")) if rec.get(l, 0) > 0]
    return round(max(ages)) if ages else 0


@contextlib.contextmanager
def watch(ctx):
    """Time the data used inside the block (a dummy record when there's no HTTP client)."""
    http = getattr(ctx, "http", None)
    if http is None or not hasattr(http, "collect"):
        yield _blank()
        return
    with http.collect() as rec:
        yield rec


def mark(ctx, scenes: List, rec: dict, what: str = "") -> List:
    """The scenes, each marked with the data's age if it is out of date."""
    age = stale_age(ctx, rec)
    if not scenes or not age:
        return scenes
    from .scenes import Stale
    log.info("%s: data is %d minutes old", what or "scenes", age // 60)
    return [s if isinstance(s, Stale) else Stale(s, age) for s in scenes]


def checked(ctx, make: Callable[[], List], what: str = "") -> List:
    """make() under the freshness check."""
    with watch(ctx) as rec:
        scenes = make()
    return mark(ctx, scenes, rec, what)
