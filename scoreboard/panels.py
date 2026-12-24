# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Panels bigger than the board's 128x32 design (sizes step 2).

The boards are drawn for 128x32 (or 64x32). On a bigger panel they keep a 128x32 "main" area:

    128x32, 64x32, 160x32 ...   no change: the boards fill the panel
    192x32                      main 128x32 + a 64x32 side slot
    256x32                      main + one 128x32 slot
    128x64 (2x2)                main on top + one 128x32 strip below
    64x64                       main 64x32 on top + a compact 64x32 strip below
    256x64                      main + three 128x32 slots

The rest of the panel gets companions (live scores, the clock, your next fixtures) and some boards
have full-height designs: both are in the premium pack (zones.py, tall.py). Without the pack the main
area is centred on the panel and the rest stays dark.

`wrap(display, cfg)` returns the panel's Display unchanged when there's no room for a companion, so
the usual 128x32 board is drawn exactly as before.
"""

import logging
import threading
import time
from typing import List, Optional, Tuple

from PIL import Image

from . import premium

log = logging.getLogger(__name__)

Rect = Tuple[int, int, int, int]          # x, y, width, height
MODES = ("auto", "live", "clock", "fixtures", "off")
KINDS = ("live", "clock", "fixtures")


# ===================================================================== layout
def layout(W: int, H: int, mode: str = "auto", side: str = "after") -> dict:
    """{'main': rect, 'slots': [rect, ...]} for a W x H panel. Slots come in the order
    they're filled: beside the main board first, then the strip below."""
    if W < 64 or H < 32 or (W < 192 and H < 64):
        return {"main": (0, 0, W, H), "slots": []}
    mw, mh = (128 if W >= 128 else 64), 32
    if mode == "off":
        return {"main": ((W - mw) // 2, (H - mh) // 2, mw, mh), "slots": []}
    slots: List[Rect] = []

    def tile(x0, y0, w, h):
        for row in range(h // 32):
            x, y = x0, y0 + row * 32
            while x + 128 <= x0 + w:
                slots.append((x, y, 128, 32))
                x += 128
            if x + 64 <= x0 + w:
                slots.append((x, y, 64, 32))

    tile(mw, 0, W - mw, 32)              # beside the main board
    tile(0, 32, W, H - 32)               # the strip(s) below
    main = (0, 0, mw, mh)
    if side == "before":                 # main board bottom right, companions above / to the left
        flip = lambda r: (W - r[0] - r[2], H - r[1] - r[3], r[2], r[3])     # noqa: E731
        main, slots = flip(main), [flip(s) for s in slots]
    return {"main": main, "slots": slots}


def describe(W: int, H: int, mode: str = "auto") -> str:
    """One line for Health and Setup: what goes where on this panel."""
    lay = layout(W, H, mode)
    mx, my, mw, mh = lay["main"]
    if (mw, mh) == (W, H):
        return "%dx%d, the boards fill it" % (W, H)
    if not lay["slots"]:
        return "%dx%d, the boards in the middle (%dx%d), companions off" % (W, H, mw, mh)
    n = len(lay["slots"])
    return "%dx%d: the boards %dx%d, plus %d companion %s (%s)" % (
        W, H, mw, mh, n, "area" if n == 1 else "areas", ", ".join("%dx%d" % s[2:] for s in lay["slots"]))


def short(W: int, H: int) -> str:
    """A few words for the Setup layout cards."""
    lay = layout(W, H)
    n = len(lay["slots"])
    if n:
        what = "live scores or the clock" if n == 1 else "live scores, clock, next games"
        where = "below" if H >= 64 and W < 192 else ("beside" if H < 64 else "around")
        return "boards + %s %s" % (what, where)
    return "boards fill it" if W >= 128 else "compact boards, one game a frame"


# ===================================================================== the compositor
class Compositor:
    """Looks like a Display whose size is the main area, so every board, card and test
    keeps drawing at 128x32. It pastes what the boards show, plus the companions,
    into the whole panel. An image already the size of the whole panel (the panel
    test) goes straight through."""

    def __init__(self, inner, mode: str = "auto", side: str = "after"):
        self.inner = inner
        self.full_width, self.full_height = inner.width, inner.height
        self.mode, self.side = mode, side
        lay = layout(inner.width, inner.height, mode, side)
        self.main: Rect = lay["main"]
        self.slots: List[Rect] = lay["slots"]
        self.width, self.height = self.main[2], self.main[3]
        self.last_frame: Image.Image = Image.new("RGB", (self.width, self.height))
        self.takeover = False             # a celebration: echo it across the whole panel
        self._comp = {}
        self._full = False                # a whole-panel picture is up (the panel test)
        self._blank = False
        self._lock = threading.RLock()

    def __getattr__(self, name):          # brightness, calibration, night, matrix, rows, cols...
        return getattr(self.inner, name)

    @property
    def full_frame(self) -> Image.Image:
        return self.inner.last_frame

    @property
    def showing_full(self) -> bool:
        return self._full

    def show(self, img: Image.Image):
        if img.size == (self.full_width, self.full_height):
            with self._lock:
                self._full, self._blank = True, False
                x, y, w, h = self.main
                self.last_frame = img.convert("RGB").crop((x, y, x + w, y + h))
                self.inner.show(img)
            return
        if img.size != (self.width, self.height):
            img = img.crop((0, 0, self.width, self.height))
        if img.mode != "RGB":
            img = img.convert("RGB")
        with self._lock:
            self.last_frame = img
            self._full = self._blank = False
            self._push()

    def _push(self):
        canvas = Image.new("RGB", (self.full_width, self.full_height))
        x, y, w, h = self.main
        main = self.last_frame
        canvas.paste(main, (x, y))
        for i, (sx, sy, sw, sh) in enumerate(self.slots):
            if self.takeover:
                part = main if sw >= w else main.crop(((w - sw) // 2, 0, (w - sw) // 2 + sw, sh))
            else:
                part = self._comp.get(i)
            if part is not None:
                canvas.paste(part.crop((0, 0, sw, sh)), (sx, sy))
        self.inner.show(canvas)

    def set_companion(self, i: int, img: Optional[Image.Image]):
        with self._lock:
            old = self._comp.get(i)
            self._comp[i] = img
            if self._full or self._blank or self.takeover:
                return
            if old is not None and img is not None and old.tobytes() == img.tobytes():
                return
            self._push()

    def set_takeover(self, on: bool):
        with self._lock:
            if self.takeover != bool(on):
                self.takeover = bool(on)
                if not (self._full or self._blank):
                    self._push()

    def blank(self, stopping: bool = False):
        with self._lock:
            self._blank, self._full = True, False
            self.last_frame = Image.new("RGB", (self.width, self.height))
            self.inner.blank(stopping)


def wrap(display, cfg: dict):
    """The panel's Display, or a Compositor around it when there's room for companions."""
    hw = cfg.get("display") or {}
    mode = str(hw.get("companion") or "auto").lower()
    mode = mode if mode in MODES else "auto"
    if not premium.installed():
        mode = "off"                      # companions are in the premium pack: the main area, centred
    side = "before" if str(hw.get("companionSide") or "after").lower() == "before" else "after"
    lay = layout(display.width, display.height, mode, side)
    if lay["main"] == (0, 0, display.width, display.height):
        return display
    log.info("panel %s", describe(display.width, display.height, mode))
    return Compositor(display, mode, side)
