# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Big events ahead (W151, 16 Dec 2026): countdowns to the big days in the sports on your boards.

Between boards, every few hours from 08:30 to 22:00: a card for each of the next three events (the name,
where, the date, and the days to go ticking over), then COMING UP: the next three as countdown bars,
nearest first. Settings › Around the house › Big events ahead (`bigEvents`, off by default).

Only the sports you follow: an event shows when one of your boards is for that sport (a rugby board
brings the Six Nations and the Rugby World Cup; an NFL board the Super Bowl; a golf leaderboard the
Masters). The dates are fixed ones, checked with the organisers and kept in EVENTS below, updated in
board releases. Nothing is fetched.
"""
from __future__ import annotations

import logging
import time
from datetime import date
from typing import List, Optional, Sequence, Tuple

from PIL import Image

from . import design, render
from .config import duration
from .design import c, text, text_right
from .scenes import Scene

log = logging.getLogger(__name__)

HOURS = (8 * 60 + 30, 22 * 60)
AHEAD = 190                        # days: about six months
CARDS = 3                          # event cards each time, then the bars

# (date, sport, name on its card (11 letters at most), short name for the bars (10), where / what)
# Checked 16 Dec 2026 with the organisers (dates as announced; Super Bowl and the Prem final from the
# finals research of 7 Dec).
EVENTS: List[Tuple[date, str, str, str, str]] = [
    (date(2027, 2, 5), "rugby", "SIX NATIONS", "6 NATIONS", "IRELAND v ENGLAND"),
    (date(2027, 2, 14), "nfl", "SUPER BOWL", "SUPER BOWL", "SUPER BOWL LXI"),
    (date(2027, 3, 14), "f1", "F1 IS BACK", "F1 SEASON", "BAHRAIN GP"),
    (date(2027, 4, 8), "golf", "THE MASTERS", "MASTERS", "AUGUSTA"),
    (date(2027, 5, 22), "soccer", "FA CUP FINAL", "FA CUP", "WEMBLEY"),
    (date(2027, 5, 22), "rugby", "EUROPE FINAL", "CHAMP CUP", "CHAMPIONS CUP, LYON"),
    (date(2027, 6, 5), "soccer", "UCL FINAL", "UCL FINAL", "MADRID"),
    (date(2027, 6, 18), "cricket", "THE ASHES", "THE ASHES", "TRENT BRIDGE"),
    (date(2027, 6, 19), "rugby", "PREM FINAL", "PREM FINAL", "TWICKENHAM"),
    (date(2027, 6, 24), "soccer", "WOMEN'S WC", "WOMEN'S WC", "BRAZIL"),
    (date(2027, 6, 28), "tennis", "WIMBLEDON", "WIMBLEDON", "THE CHAMPIONSHIPS"),
    (date(2027, 10, 1), "rugby", "RUGBY WC", "RUGBY WC", "AUSTRALIA"),
]


def your_sports(cfg: dict) -> set:
    """The sports of the boards you have on: soccer, rugby, nfl, f1, golf, tennis, cricket."""
    from .leagues import LEAGUES
    out = set()
    for b in cfg.get("boards") or []:
        if not isinstance(b, dict) or b.get("enabled") is False:
            continue
        kind = str(b.get("type") or "")
        if kind in ("tennis", "cricket"):
            out.add(kind)
        for key in [b.get("league")] + list(b.get("leagues") or []):
            lg = LEAGUES.get(str(key or "").lower())
            if lg is None:
                continue
            if lg.sport in ("soccer", "rugby", "golf"):
                out.add(lg.sport)
            elif lg.sport == "racing":
                out.add("f1")
            elif lg.espn == "nfl":
                out.add("nfl")
    return out


def ahead(today: date, sports: set, events: Sequence = EVENTS) -> List[Tuple[date, str, str, str, str]]:
    """The events still to come within about six months, in the sports you follow, nearest first."""
    out = [e for e in events if e[1] in sports and 0 <= (e[0] - today).days <= AHEAD]
    return sorted(out, key=lambda e: e[0])


def _days_text(n: int) -> Tuple[str, str]:
    if n == 0:
        return "", "TODAY"
    return str(n), "DAY" if n == 1 else "DAYS"


def card(ev, today: date, W: int = 128, H: int = 32, roll: Optional[float] = None) -> Image.Image:
    """One event: the name in yellow, where underneath, the date top right, the days big on the right.
    roll 0..1 ticks the days over from the day before."""
    when, _, name, _, where = ev
    n = (when - today).days
    img = render.canvas(W, H)
    from .datefmt import wdm
    design.label(img, "BIG EVENTS AHEAD", wdm(when, zero=False).upper(), right_col=c("INK"))
    big, unit = _days_text(n)
    f = design.font("display_xl")
    if not big:                                         # the day itself
        text(img, 1, 9, design.fit(name, "data_bold", W - 2), "data_bold", c("YOU"))
        text(img, 1, 20, design.fit(where, "label", 60), "label", c("QUIET"))
        text_right(img, W - 2, 18, unit, "data_bold", c("LIVE"))
        return img
    right = 22                                          # room for DAYS
    x = W - 2 - f.width(big) - right
    room = max(20, x - 3)
    if design.font("data_bold").width(name) > room:          # THE MASTERS beside 113: MASTERS
        name = ev[3]
    text(img, 1, 9, design.fit(name, "data_bold", room), "data_bold", c("YOU"))
    text(img, 1, 19, design.fit(where, "label", room), "label", c("QUIET"))
    if roll is None or roll >= 1:
        f.draw(img, (x, 9), big, c("INK"))
    else:
        prev = str(n + 1)
        xp = W - 2 - f.width(prev) - right
        band = render.canvas(W, 32)
        f.draw(band, (xp, 0), prev, c("INK"))
        f.draw(band, (x, 16), big, c("INK"))
        sh = int(round((1 - (1 - roll) ** 2) * 16))
        x0 = min(x, xp)
        img.paste(band.crop((x0, sh, W - right - 1, sh + 15)), (x0, 9))
    text(img, W - right + 1, 17, unit, "label", c("QUIET"))
    return img


def bars(events, today: date, W: int = 128, H: int = 32) -> Image.Image:
    """COMING UP: the next three, nearest first, each with a bar as long as its wait and the days to go."""
    img = render.canvas(W, H)
    design.label(img, "COMING UP", "DAYS")
    shown = list(events)[:3 if H >= 32 else 2]
    if not shown:
        return img
    far = max(1, max((e[0] - today).days for e in shown))
    palette = (c("LIVE"), c("HONOUR"), c("RIVAL"))
    name_w = 62 if W >= 128 else 0
    for k, ev in enumerate(shown):
        y = design.row(k)
        n = (ev[0] - today).days
        if name_w:
            text(img, 1, y, design.fit(ev[3], "data", name_w), "data", c("INK") if k == 0 else c("QUIET"))
        num = str(n) if n else "NOW"
        nx = W - 2 - design.font("data").width(num)
        x0, x1 = name_w + 3, nx - 4
        if x1 - x0 >= 6:
            length = max(2, int(round((x1 - x0) * n / far)))
            design.box(img, x0, y + 2, x0 + length, y + 4, palette[k % len(palette)])
        text_right(img, W - 2, y, num, "data", c("YOU") if k == 0 else c("INK"))
    return img


def frames(events, today: date, W: int = 128, H: int = 32) -> List[Tuple[Image.Image, float]]:
    """The spot: a card for each of the next three (the days ticking over), then the bars."""
    out: List[Tuple[Image.Image, float]] = []
    for ev in list(events)[:CARDS]:
        if (ev[0] - today).days > 0:
            for i in range(1, 8):
                out.append((card(ev, today, W, H, i / 8), 0.05))
        out.append((card(ev, today, W, H), 1.8))
    if len(events) > 1:
        out.append((bars(events, today, W, H), 3.5))
    return out


class BigEvents:
    def __init__(self, ctx):
        self.ctx = ctx
        self.enabled = False
        self.every = 3 * 3600.0
        self._last = -1e9                       # (so the first one can come round straight away)
        self._sports: set = set()

    def configure(self, cfg: Optional[dict], app_cfg: Optional[dict] = None) -> None:
        cfg = cfg or {}
        self.enabled = bool(cfg.get("enabled", False))
        self.every = max(1800.0, duration(cfg.get("every"), 3 * 3600.0))
        self._sports = your_sports(app_cfg or {})

    def coming(self) -> list:
        return ahead(self.ctx.clock.local(self.ctx.clock.now()).date(), self._sports)

    def due(self, mono: float) -> bool:
        if not self.enabled or mono - self._last < self.every:
            return False
        now = self.ctx.clock.local(self.ctx.clock.now())
        m = now.hour * 60 + now.minute
        return HOURS[0] <= m < HOURS[1] and bool(self.coming())

    def next_frames(self, W: int = 128, H: int = 32) -> list:
        evs = self.coming()
        if not evs:
            return []
        self._last = time.monotonic()
        return frames(evs, self.ctx.clock.local(self.ctx.clock.now()).date(), W, H)


class Frames(Scene):
    def __init__(self, seq):
        self.seq = seq

    def frames(self, w, h):
        yield from self.seq
