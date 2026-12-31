# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The cricket board (W27, 27 Dec 2026): your county, England, or both.

While your match is on: the live board (the total, both batters, the bowler, this over), what's needed when somebody's
chasing, and the old scoreboard, whose tins turn over as the overs go by. Before it, today's match; after it, the result until
the next evening. With Premium, a Test or a county match gets its own pages too (cricketshow.py). Nothing on: it steps aside."""
from __future__ import annotations

import logging
from typing import List

from .. import cricketcards as cards
from .. import fonts, premium, render
from ..config import duration
from ..cricket import Match
from ..scenes import HScroll, Live, Scene, Static
from .base import Board

log = logging.getLogger(__name__)


class CricketBoard(Board):
    kind = "cricket"

    def __init__(self, cfg: dict, ctx):
        super().__init__(cfg, ctx)
        self.name = cfg.get("name", "Cricket")
        self.keys: List[str] = (["England"] if cfg.get("england", True) is not False else []) + \
            (["England Women"] if cfg.get("englandWomen", True) is not False else []) + \
            [str(x).strip() for x in [cfg.get("county")] + list(cfg.get("teams") or []) if str(x or "").strip()]
        self.page = duration(cfg.get("pageDelay"), 10.0)
        self.h24 = bool(cfg.get("enable24Hour", True))
        self.old = cfg.get("oldScoreboard", True) is not False
        self.pages = cfg.get("matchPages", True) is not False
        self.history = cfg.get("history", True) is not False
        self.moments = cfg.get("moments", True) is not False
        self.boundaries = cfg.get("boundaries", True) is not False

    # ---------------------------------------------------------------- data
    @property
    def service(self):
        return self.ctx.cricket

    def prefetch(self):
        self.service.look(self.keys)

    def matches(self) -> List[Match]:
        self.service.look(self.keys)                    # (on the panel's own thread this never waits: net.py)
        return self.service.view(self.keys)

    def live_now(self) -> bool:
        return any(m.playing for m in self.service.view(self.keys))

    # ---------------------------------------------------------------- scenes
    def _hidden(self) -> bool:
        sp = getattr(self.ctx, "spoiler", None)
        return bool(sp()) if callable(sp) else False

    def scenes(self) -> List[Scene]:
        if self._hidden():
            return []
        out: List[Scene] = []
        for m in self.matches():
            out += self.scenes_for(m)
        return out

    def scenes_for(self, m: Match) -> List[Scene]:
        if self.width < 128:
            return [HScroll(render.text_strip(cards.strip(m), fonts.font("7x13B"), self.height, gap=8), self.scroll_delay)]
        base = self._live(m) if m.live and m.innings else [self._still(self._before(m) if m.state != "post" else cards.result(m, m.side_of(self.keys)))]
        show = premium.module("cricketshow") if self.pages else None
        if show is None:
            return base
        try:
            return show.pages(self, m, base)
        except Exception as e:                          # the pages are extras: the score always goes up
            log.warning("cricket pages: %s: %s", type(e).__name__, e, exc_info=True)
            return base

    def _still(self, img) -> Scene:
        from ..room import fit
        return Static(fit(img, self.width, self.height), min(self.page, 7.0))

    def _before(self, m: Match):
        at, now = self.ctx.clock.local(m.start), self.ctx.clock.local(self.ctx.clock.now())
        days = (at.date() - now.date()).days
        return cards.coming(m, at, "TODAY" if days == 0 else "TOMORROW" if days == 1 else at.strftime("%a").upper(), self.clock(at))

    def clock(self, at) -> str:
        """11:00, or 11AM where the board's clocks are twelve-hour ones."""
        if self.h24:
            return at.strftime("%H:%M")
        return at.strftime("%I:%M%p").lstrip("0").replace(":00", "")

    def _live(self, m: Match) -> List[Scene]:
        from ..room import fit
        svc, mid = self.service, m.id

        def now_() -> Match:
            x = svc.shown(mid)
            return x if x is not None and x.live and x.innings else m

        def on(draw):
            return lambda t: fit(draw(t), self.width, self.height)

        def board(t):
            x = now_()
            at = x.back(self.ctx.clock.now()) if x.word else None
            return cards.live(x, t, self.clock(self.ctx.clock.local(at)) if at else "")

        out: List[Scene] = []
        if m.chasing:
            out.append(Live(on(lambda t: cards.chase(now_(), t) if now_().chasing else board(t)), self.page * 0.7, 0.5))
        out.append(Live(on(board), self.page, 0.5))
        if self.old and m.form != "hundred" and m.batters:
            said = cards.tins(m)
            was = svc.tins.get(mid)
            if was != said:
                svc.tins[mid] = said
                blank = ("", "", "", "", "", said[5], said[6])
                out.append(Live(on(lambda t: cards.old_board(was or blank, said, t - 0.8)), 4.5, 0.06))
        return out
