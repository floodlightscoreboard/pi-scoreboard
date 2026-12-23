# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Scenes are what boards hand to the engine: each one yields frames.

A frame is (PIL RGB image the size of the panel, seconds to show it).
"""
from __future__ import annotations

import time
from typing import Callable, Iterator, Optional, Tuple

from PIL import Image

from . import render

Frame = Tuple[Image.Image, float]


class Scene:
    def frames(self, w: int, h: int) -> Iterator[Frame]:
        raise NotImplementedError


class Static(Scene):
    def __init__(self, image: Image.Image, duration: float):
        self.image, self.duration = image, duration

    def frames(self, w, h):
        yield self.image, self.duration


class HScroll(Scene):
    """Scroll a wide strip from right to left across the panel."""

    def __init__(self, strip: Image.Image, delay: float, pause_start: float = 0.0):
        self.strip, self.delay, self.pause_start = strip, max(0.005, delay), pause_start

    def frames(self, w, h):
        s = self.strip
        padded = render.canvas(s.width + 2 * w, h)
        padded.paste(s, (w, (h - s.height) // 2))
        total = s.width + w
        for off in range(0, total + 1):
            yield padded.crop((off, 0, off + w, h)), self.delay


class TextScroll(HScroll):
    """Scroll a strip but if it fits on screen, just show it still."""

    def __init__(self, strip, delay, duration):
        super().__init__(strip, delay)
        self.duration = duration

    def frames(self, w, h):
        if self.strip.width <= w:
            img = render.canvas(w, h)
            img.paste(self.strip, ((w - self.strip.width) // 2, (h - self.strip.height) // 2))
            yield img, self.duration
        else:
            yield from super().frames(w, h)


class VScroll(Scene):
    """Show the top of a tall image, scroll it up, hold at the bottom."""

    def __init__(self, tall: Image.Image, delay: float, hold: float = 2.0, duration: float = 10.0):
        self.tall, self.delay, self.hold, self.duration = tall, max(0.005, delay), hold, duration

    def frames(self, w, h):
        t = self.tall
        if t.height <= h:
            img = render.canvas(w, h)
            img.paste(t, (0, 0))
            yield img, self.duration
            return
        yield t.crop((0, 0, w, h)), self.hold
        for y in range(1, t.height - h + 1):
            yield t.crop((0, y, w, y + h)), self.delay
        yield t.crop((0, t.height - h, w, t.height)), self.hold


class Drawn:
    """(image, seconds) pairs drawn as they're shown, not all at once: `make` gives them, and it can be gone through again."""

    def __init__(self, make):
        self.make = make

    def __iter__(self):
        return iter(self.make())


class Live(Scene):
    """Calls a function to draw each frame (for clocks, Spotify progress etc.)."""

    def __init__(self, draw: Callable[[float], Image.Image], duration: float, delay: float = 1.0):
        self.draw, self.duration, self.delay = draw, duration, max(0.01, delay)

    def frames(self, w, h):
        start = time.monotonic()
        while True:
            elapsed = time.monotonic() - start
            if elapsed >= self.duration - 0.005:
                return
            yield self.draw(elapsed), min(self.delay, self.duration - elapsed)


# --------------------------------------------------------------------------
# Stop-and-go scenes for the redesigned boards: the content slides into a box
# on the panel, holds still for `pause` so it can be read, then moves on, while
# whatever is outside the box (league tag, header band) stays put.
# --------------------------------------------------------------------------

Box = Tuple[int, int, int, int]   # x, y, w, h on the panel


def _base_frame(w, h, base):
    if base is None:
        return render.canvas(w, h)
    return base.copy()


class StopGo(Scene):
    """Slide `strip` through `box` in steps, holding at each offset in `stops`.

    axis "x" pages sideways (one game per page), "y" pages upwards (table rows).
    `overlay(img, index)` draws the fixed parts each frame (e.g. a "2/5" counter).
    With wrap=True the last page slides on into the first again before ending,
    so a board loops smoothly when shown back-to-back.
    """

    def __init__(self, strip: Image.Image, stops, delay: float, pause: float, axis: str = "x",
                 box: Optional[Box] = None, base: Optional[Image.Image] = None,
                 overlay: Optional[Callable[[Image.Image, int], None]] = None, wrap: bool = False,
                 pauses: Optional[list] = None):
        self.strip, self.stops = strip, sorted(set(int(s) for s in stops)) or [0]
        self.pauses = list(pauses) if pauses else None          # a hold per stop (the Director's airtime)
        self.delay, self.pause = max(0.005, delay), max(0.0, pause)
        self.axis, self.box, self.base, self.overlay, self.wrap = axis, box, base, overlay, wrap

    def _frame(self, w, h, off: int, idx: int) -> Image.Image:
        x, y, bw, bh = self.box or (0, 0, w, h)
        img = _base_frame(w, h, self.base)
        s = self.strip
        L = s.width if self.axis == "x" else s.height
        off = off % max(1, L)
        win = render.canvas(bw, bh)
        # draw the strip twice so a wrapping scroll never shows a gap
        for k in ((0, 1) if off else (0,)):
            if self.axis == "x":
                win.paste(s, (k * L - off, 0))
            else:
                win.paste(s, (0, k * L - off))
        img.paste(win, (x, y))
        if self.overlay is not None:
            self.overlay(img, idx)
        return img

    def first_frame(self, w, h) -> Image.Image:
        return self._frame(w, h, self.stops[0], 0)

    def frames(self, w, h):
        s = self.strip
        L = s.width if self.axis == "x" else s.height
        stops = self.stops
        for i, st in enumerate(stops):
            yield self._frame(w, h, st, i), (self.pauses[i] if self.pauses and i < len(self.pauses) else self.pause)
            if i + 1 < len(stops):
                nxt = stops[i + 1]
            elif self.wrap and len(stops) > 1:
                nxt = stops[0] + L
            else:
                break
            for off in range(st + 1, nxt):
                yield self._frame(w, h, off, i if off - st < (nxt - st) / 2 else i + 1), self.delay


def pages(total: int, page: int) -> list:
    """Stop offsets for paging `total` pixels of content `page` pixels at a time."""
    if total <= page:
        return [0]
    out = list(range(0, total - page, page))
    out.append(total - page)          # last page sits flush with the bottom
    return out


class BoxScroll(Scene):
    """Continuous ticker inside a box, everything else on the panel held still."""

    def __init__(self, strip: Image.Image, delay: float, box: Box, base: Optional[Image.Image] = None,
                 lead_in: bool = True, min_time: float = 0.0):
        self.strip, self.delay, self.box, self.base = strip, max(0.005, delay), box, base
        self.lead_in, self.min_time = lead_in, min_time

    def first_frame(self, w, h):
        return next(iter(self.frames(w, h)))[0]

    def frames(self, w, h):
        x, y, bw, bh = self.box
        s = self.strip
        start = bw if self.lead_in else 0
        padded = render.canvas(s.width + start + bw, bh)
        padded.paste(s, (start, (bh - s.height) // 2))
        total = s.width + start
        n = 0
        while True:
            for off in range(0, total + 1):
                img = _base_frame(w, h, self.base)
                img.paste(padded.crop((off, 0, off + bw, bh)), (x, y))
                yield img, self.delay
                n += 1
            if n * self.delay >= self.min_time:
                return


class SlideUp(Scene):
    """Short transition: one picture slides up and the next comes in from below."""

    def __init__(self, top: Image.Image, bottom: Image.Image, delay: float = 0.02):
        self.top, self.bottom, self.delay = top, bottom, delay

    def frames(self, w, h):
        for off in range(2, h, 2):
            img = render.canvas(w, h)
            img.paste(self.top, (0, -off))
            img.paste(self.bottom, (0, h - off))
            yield img, self.delay


def age_text(secs: float) -> str:
    m = int(secs // 60)
    if m < 60:
        return "%dM" % max(1, m)
    h = m // 60
    return "%dH" % h if h < 48 else "%dD" % (h // 24)


class Stale(Scene):
    """A board drawn from data that couldn't be refreshed: its age in small grey
    letters top right (on a black patch) and, in the Floodlight style, the Rail
    turned grey."""

    def __init__(self, inner: Scene, age: float):
        self.inner, self.age = inner, age
        self.spot = None

    @staticmethod
    def find_spot(img, w: int):
        """Where the tag covers nothing (audit P1.2: it used to sit on the clock's date and cut into
        crests): top right if that's dark, else the middle of the widest dark stretch along the top
        line or the bottom line above the Rail (away from other words, so "3H" never reads as part
        of them); top right on a black patch if the board is full."""
        W, H = img.width, img.height
        px = img.load()

        def dark(x0, y0):
            for y in range(y0, min(H - 1, y0 + 7)):
                for x in range(max(0, x0 - 3), min(W, x0 + w + 3)):
                    p = px[x, y]
                    if max(p[:3]) > 40:
                        return False
            return True
        if dark(W - w - 1, 0):
            return W - w - 1, 0
        for y0 in (0, H - 8):
            runs, run = [], 0                            # (length, last x) of each dark stretch
            for x0 in range(1, W - w):
                if dark(x0, y0):
                    run += 1
                else:
                    if run:
                        runs.append((run, x0 - 1))
                    run = 0
            if run:
                runs.append((run, W - w - 1))
            if runs:
                run, end = runs[-1]                      # the rightmost: nearest where the tag usually is
                # a wide stretch: in its middle, clear of the words either side; a narrow one: at its right
                return (end - run // 2 if run > w else end), y0
        return None

    def _mark(self, img):
        from . import design
        img = img.convert("RGB").copy()
        txt = age_text(self.age)
        f = design.font("label")
        w = f.width(txt)
        W = img.width
        if self.spot is None:
            self.spot = self.find_spot(img, w) or (W - w - 1, -1)      # one place for the whole scene
        x0, y0 = self.spot
        if y0 < 0:
            img.paste((0, 0, 0), (W - w - 3, 0, W, 7))
            y0 = 0
        f.draw(img, (x0, y0), txt, design.c("QUIET"))
        if design.floodlight():
            img.paste(design.c("RULE"), (1, img.height - 1, W - 1, img.height))
        return img

    def first_frame(self, w, h):
        ff = getattr(self.inner, "first_frame", None)
        return self._mark(ff(w, h) if ff else next(iter(self.inner.frames(w, h)))[0])

    def frames(self, w, h):
        for img, d in self.inner.frames(w, h):
            yield self._mark(img), d
