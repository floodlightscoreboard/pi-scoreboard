# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Base class every board builds on."""
from __future__ import annotations

import logging
from typing import List

from ..config import duration
from ..cron import Schedule
from ..scenes import Scene

log = logging.getLogger(__name__)


ROTATION_DEFAULTS = {"weatherWhenItMatters": True, "newsEvery": 2, "tablesEvery": 2, "fplWeekends": True,
                     "stocksMarketHours": True, "reportTimes": 2, "fplLeaguesTakeTurns": True}


def rotation_opt(ctx, name: str):
    """A `rotation:` setting (strategy step 1.6, a calmer rotation)."""
    cfg = getattr(ctx, "rotation_cfg", None) or {}
    return cfg.get(name, ROTATION_DEFAULTS[name])


class Board:
    kind = "board"

    def __init__(self, cfg: dict, ctx):
        self.cfg = cfg
        self.ctx = ctx
        self.enabled = bool(cfg.get("enabled", True))
        self.name = str(cfg.get("name") or cfg.get("league") or cfg.get("type") or self.kind)
        self.schedule = Schedule(cfg.get("onTimes"), cfg.get("offTimes"))
        self.show_between = bool(cfg.get("showBetween", False))
        self.board_delay = duration(cfg.get("boardDelay"), 10.0)
        self.scroll_mode = bool(cfg.get("scrollMode", False))
        self.scroll_delay = duration(cfg.get("scrollDelay"), 0.05)
        self.padding = int(cfg.get("tightScrollPadding", 10))
        # redesigned boards: how long each game / page / card holds still
        self.scroll_pause = duration(cfg.get("scrollPause"), 2.5)
        self.layout = str(cfg.get("layout") or "").lower()

    @property
    def width(self) -> int:
        return self.ctx.width

    @property
    def height(self) -> int:
        return self.ctx.height

    def active(self) -> bool:
        return self.enabled and self.schedule.active(self.ctx.clock.now())

    def prefetch(self) -> None:
        """Warm data caches in the background before this board is shown."""

    def scenes(self) -> List[Scene]:
        raise NotImplementedError

    def sticky_scenes(self) -> List[Scene]:
        """Scenes that should take over the display (e.g. a favourite's live game)."""
        return []

    def safe_scenes(self) -> List[Scene]:
        try:
            return self.fresh(self._look_scenes)
        except Exception:
            log.exception("board %s failed to draw", self.name)
            return []

    def _look_scenes(self) -> List[Scene]:
        """The retro look's own pages for this board (looks.py, W47/W48), else the board's own."""
        from .. import looks
        alt = looks.board_scenes(self) if looks.on() else None
        return self.scenes() if alt is None else alt

    def fresh(self, make, what: str = "") -> List[Scene]:
        """make() (this board's scenes, its live game, its live scores) under the freshness
        check: out-of-date data shows its age and a grey Rail (freshness.py, audit P0.4)."""
        from .. import freshness
        with freshness.watch(self.ctx) as rec:
            scenes = make()
        self.data_age = freshness.data_age(rec)                          # for the flight recorder
        return freshness.mark(self.ctx, scenes, rec, "board %s%s" % (self.name, what))

    def __repr__(self):
        return "<%s %s>" % (self.__class__.__name__, self.name)
