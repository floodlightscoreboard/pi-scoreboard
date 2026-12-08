# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Christmas and New Year (Dec 2026, wishlist W49).

Snow: from 1 December to 6 January, snow falls on the quiet boards - the clock, the
weather and Coming up - never on live cards, tables or celebrations. About 60 flakes on a
128x32 panel (more on bigger ones), at two depths: far ones dim and slow, near ones brighter,
faster and swaying further. A fixed, uneven bank of snow lies along the bottom edge, one or
two dots high (left off a board that uses its bottom rows for the Rail). Everything is drawn
under the board: a flake shows only where the board's own frame is black, so the time and the
words stay crisp.

Kept cheap for the Pi: the snow is drawn once, for the panel's size, as a 64-frame loop
(about 5 seconds, wrapping seamlessly). While a quiet board is up, the board shows the next
frame of the loop every 80 ms by laying it under the frame (a few whole-image operations in
Pillow, no per-flake work), the same way a banner slides over a held frame.

New Year's Eve: from 30 seconds before midnight a countdown cuts in - NEW YEAR IN 0:30, then
the last ten seconds in big digits - and at midnight HAPPY NEW YEAR with the year in gold and
fireworks for about 20 seconds. The fireworks are drawn before midnight, while the countdown
starts. Not on a dark screen, and not while your own game is live.

Settings: `seasonal: {snow: true, newYear: true}`.
"""
from __future__ import annotations

import math
import random
from datetime import date, datetime, timedelta
from typing import Dict, Iterator, List, Optional, Tuple

from PIL import Image, ImageChops

from . import design, render

LOOP = 64                  # frames in the snow loop
TICK = 0.08                # seconds a snow frame
FLAKES = 60                # on a 128x32 panel ("proper snowfall", 5 Dec)
QUIET_KINDS = ("clock", "weather", "fixtures")
FIRST, LAST = (12, 1), (1, 6)     # 1 December to 6 January
_BLACK = [255] + [0] * 255         # L-mode lookup: 255 where the frame is black


def snow_season(day: date) -> bool:
    return (day.month, day.day) >= FIRST or (day.month, day.day) <= LAST


def quiet_board(board) -> bool:
    return getattr(board, "kind", "") in QUIET_KINDS


class Snow:
    """The snow loop for a panel size, laid under a frame."""

    def __init__(self, w: int, h: int, seed: int = 5):
        self.w, self.h = w, h
        self.frames: List[Tuple[Image.Image, Image.Image]] = []          # with the bank
        self.bare: List[Tuple[Image.Image, Image.Image]] = []            # without it (a board using its Rail)
        self._draw(seed)

    def _draw(self, seed: int):
        w, h = self.w, self.h
        rnd = random.Random(seed)
        n = max(10, round(FLAKES * (w * h) / (128 * 32)))
        flakes = []
        for _ in range(n):
            near = rnd.random() < 0.35
            flakes.append((rnd.uniform(0, w), rnd.uniform(0, h),
                           1.0 if near else 0.5,                                   # dots a frame: 2 or 1 laps a loop
                           rnd.uniform(1.0, 2.5) if near else rnd.uniform(0.5, 1.2),  # sway
                           rnd.uniform(0, 2 * math.pi),
                           rnd.choice((150, 190)) if near else rnd.choice((60, 85))))
        bank = self._bank(rnd)
        for f in range(LOOP):
            img = Image.new("RGB", (w, h))
            px = img.load()
            for x0, y0, speed, sway, phase, v in flakes:
                y = int((y0 + speed * f) % h)
                x = int((x0 + sway * math.sin(2 * math.pi * f / LOOP + phase)) % w)
                px[x, y] = (v, v, min(255, v + 25))
            self.bare.append((img.copy(), img.convert("L").point(lambda v: 255 if v else 0)))
            for (x, y), col in bank:
                px[x, y] = col
            self.frames.append((img, img.convert("L").point(lambda v: 255 if v else 0)))

    def _bank(self, rnd) -> List[Tuple[Tuple[int, int], Tuple[int, int, int]]]:
        """An uneven bank along the bottom, one or two dots high, the top edge a little brighter."""
        out, hgt = [], 1.5
        for x in range(self.w):
            hgt = max(1.0, min(2.0, hgt + rnd.uniform(-0.45, 0.45)))
            top = self.h - int(round(hgt))
            for y in range(top, self.h):
                v = 120 if y == top else 90
                out.append(((x, y), (v, v, min(255, v + 20))))
        return out

    def under(self, img: Image.Image, i: int) -> Image.Image:
        """The frame with snow frame i under it: snow only where the frame is black. A board using
        its bottom rows (the Rail, page marks) keeps them clear: no bank there, so the Rail still
        reads (grey = out-of-date data)."""
        if img.size != (self.w, self.h):
            return img
        rail = img.crop((0, self.h - 2, self.w, self.h)).getbbox() is not None
        snow, mask = (self.bare if rail else self.frames)[i % LOOP]
        black = img.convert("L").point(_BLACK)
        out = img.convert("RGB").copy()
        out.paste(snow, (0, 0), ImageChops.multiply(black, mask))
        return out


class Seasonal:
    """What the board asks: is it snowing on this board now, and is it New Year's Eve."""

    def __init__(self, clock):
        self.clock = clock
        self.snow_enabled = True
        self.new_year = True
        self._snow: Dict[Tuple[int, int], Snow] = {}
        self._new_year_done: Optional[int] = None

    def configure(self, cfg: Optional[dict]):
        cfg = cfg or {}
        self.snow_enabled = cfg.get("snow", True) is not False
        self.new_year = cfg.get("newYear", True) is not False

    def _today(self) -> date:
        return self.clock.local(self.clock.now()).date()

    def snowing(self, board) -> bool:
        return self.snow_enabled and quiet_board(board) and snow_season(self._today())

    def snow(self, w: int, h: int) -> Snow:
        s = self._snow.get((w, h))
        if s is None:
            s = self._snow[(w, h)] = Snow(w, h)
        return s

    # ------------------------------------------------------------- New Year's Eve
    def new_year_due(self, now: Optional[datetime] = None) -> Optional[datetime]:
        """Local midnight, when it's 30 seconds away or less (once a year)."""
        if not self.new_year:
            return None
        local = self.clock.local(now or self.clock.now())
        if not (local.month == 12 and local.day == 31):
            return None
        midnight = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        left = (midnight - local).total_seconds()
        if left > 30 or left <= 0 or self._new_year_done == midnight.year:
            return None
        self._new_year_done = midnight.year
        return midnight


class NewYear:
    """The countdown to midnight, then HAPPY NEW YEAR and fireworks (a scene)."""

    FIREWORKS = 20.0

    def __init__(self, clock, midnight: datetime, w: int, h: int, seed: int = 2027):
        self.clock, self.midnight = clock, midnight
        self.w, self.h = w, h
        self.show = self._fireworks(seed)                 # drawn now, before midnight

    def _left(self) -> float:
        return (self.midnight - self.clock.local(self.clock.now())).total_seconds()

    def frames(self, w, h) -> Iterator[Tuple[Image.Image, float]]:
        while True:
            left = self._left()
            if left <= 0:
                break
            secs = int(math.ceil(left))
            img = render.canvas(w, h)
            if secs > 10:
                design.text_centre(img, 0, w - 1, 4, "NEW YEAR IN", "label", design.c("QUIET"))
                design.text_centre(img, 0, w - 1, 13, "0:%02d" % secs, "display_xl", design.c("INK"))
            else:
                design.text_centre(img, 0, w - 1, (h - 14) // 2, str(secs), "display_xl", design.c("HONOUR"))
            yield img, max(0.05, left - (secs - 1))            # until the next whole second
        for img in self.show:
            yield img, TICK

    def _title(self) -> Image.Image:
        img = render.canvas(self.w, self.h)
        design.text_centre(img, 0, self.w - 1, 3, "HAPPY NEW YEAR", "data_bold", design.c("INK"))
        design.text_centre(img, 0, self.w - 1, 13, str(self.midnight.year), "display_xl", design.c("HONOUR"))
        return img

    def _fireworks(self, seed: int) -> List[Image.Image]:
        """Bursts behind the words: each a ring of sparks flying out, falling and fading."""
        rnd = random.Random(seed)
        w, h = self.w, self.h
        n = int(self.FIREWORKS / TICK)
        cols = [design.c("HONOUR"), design.c("LIVE"), design.c("INK"), design.ident("FIREWORK_RED"),
                design.ident("FIREWORK_BLUE"), design.ident("FIREWORK_PINK")]
        bursts = []
        t = 0
        while t < n - 12:
            bursts.append((t, rnd.uniform(6, w - 7), rnd.uniform(4, h * 0.6), rnd.choice(cols),
                           rnd.randint(10, 16), rnd.uniform(0.9, 1.4)))
            t += rnd.randint(3, 8)
        title = self._title()
        words = title.convert("L").point(lambda v: 255 if v else 0)
        out = []
        for f in range(n):
            img = render.canvas(w, h)
            px = img.load()
            for start, cx, cy, col, sparks, speed in bursts:
                age = f - start
                if age < 0 or age > 14:
                    continue
                fade = 1.0 - age / 15.0
                c = tuple(int(v * fade) for v in col)
                for k in range(sparks):
                    a = 2 * math.pi * k / sparks
                    r = speed * age
                    x = int(cx + r * math.cos(a))
                    y = int(cy + r * math.sin(a) + 0.04 * age * age)
                    if 0 <= x < w and 0 <= y < h:
                        px[x, y] = c
            img.paste(title, (0, 0), words)                    # the words on top
            out.append(img)
        return out
