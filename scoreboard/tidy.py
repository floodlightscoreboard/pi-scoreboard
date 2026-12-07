# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Small per-game memories, kept small (code review, 16 Nov 2026).

Many parts of the board remember a few things per game - a celebration already played, the
clock last shown, the roll in progress, whether the walk-out has run. Each adds a handful of
entries a match and nothing ever took them away. That's years before it matters, but a board
meant to run for months shouldn't grow without end. Once an hour (with the event engine's own
tidy) each is cut back to its most recent entries - far more than a day's games, so nothing
about a game that's on, or just finished, is ever forgotten.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

KEEP = 400         # entries kept per memory: a couple of weeks of every game the board follows


def trim(container, keep: int = KEEP):
    """The container cut back to its newest `keep` entries (dicts keep insertion order; sets are cut
    arbitrarily, so a set is only cut once it's well over). Returns the container to store back."""
    try:
        n = len(container)
    except TypeError:
        return container
    if isinstance(container, dict) and n > keep:
        return dict(list(container.items())[-keep:])
    if isinstance(container, set) and n > keep * 2:
        return set(list(container)[-keep:])
    return container


def run(app):
    """Trim every per-game memory the board keeps (hourly, from the live events thread)."""
    ctx = app.ctx
    places = [(getattr(ctx, "celebrations", None), "_seen"),
              (getattr(ctx, "director", None), "_shown"),
              (getattr(ctx, "matchday", None), "_card_seen"), (getattr(ctx, "matchday", None), "_clock_seen"),
              (getattr(ctx, "matchday", None), "_p1_end"), (getattr(ctx, "matchday", None), "_ended"),
              (getattr(ctx, "matchday", None), "_was_live"),
              (getattr(app, "walkout", None), "_done"),
              (getattr(ctx, "programme", None), "_picks"),
              (getattr(getattr(ctx, "espn", None), "clocks", None), "_seen")]
    for b in getattr(app, "boards", []) or []:
        places += [(b, "_scores"), (b, "_highlight"), (b, "_reported")]
    for obj, name in places:
        if obj is None:
            continue
        cur = obj.__dict__.get(name)
        if cur is None:
            continue
        new = trim(cur)
        if new is not cur:
            setattr(obj, name, new)
    from . import cards, moments
    for mod, name in ((cards, "_ROLLS"), (moments, "FLARE")):
        cur = getattr(mod, name, None)
        if isinstance(cur, dict) and len(cur) > KEEP:
            new = trim(cur)
            cur.clear()
            cur.update(new)          # (in place: other modules hold the same dict)
