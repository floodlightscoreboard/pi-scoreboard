# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Tiny BDF bitmap-font renderer.

LED panels look best with pixel fonts, so rather than relying on Pillow's
font handling (which changed a lot between versions) we parse the classic
X11 .bdf fonts ourselves and stamp glyphs pixel-by-pixel. Works the same on
the old Pillow that ships with Raspberry Pi OS Bullseye and on new ones.
"""
from __future__ import annotations

import os
import threading
from typing import Dict, Optional, Tuple

from PIL import Image

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")

# Characters ESPN data commonly uses that the small fonts may lack.
_REPLACEMENTS = {
    "’": "'", "‘": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "…": "...", " ": " ",
}


class Glyph:
    __slots__ = ("dwidth", "w", "h", "xoff", "yoff", "rows", "mask")

    def __init__(self, dwidth, w, h, xoff, yoff, rows):
        self.dwidth = dwidth
        self.w, self.h, self.xoff, self.yoff = w, h, xoff, yoff
        self.rows = rows
        self.mask = None  # built lazily


class BDFFont:
    def __init__(self, path: str, max_codepoint: int = 0x2FFF):
        self.name = os.path.splitext(os.path.basename(path))[0]
        self.glyphs: Dict[int, Glyph] = {}
        self.ascent = 0
        self.descent = 0
        self._parse(path, max_codepoint)
        self.height = self.ascent + self.descent

    def _parse(self, path, max_cp):
        enc = None
        dwidth = 0
        bbx = (0, 0, 0, 0)
        rows = None
        with open(path, "r", encoding="latin-1") as f:
            for line in f:
                if rows is not None:
                    if line.startswith("ENDCHAR"):
                        if enc is not None and 0 <= enc <= max_cp:
                            w, h, xo, yo = bbx
                            self.glyphs[enc] = Glyph(dwidth, w, h, xo, yo, rows)
                        rows = None
                        enc = None
                    else:
                        rows.append(int(line.strip() or "0", 16))
                    continue
                if line.startswith("FONT_ASCENT"):
                    self.ascent = int(line.split()[1])
                elif line.startswith("FONT_DESCENT"):
                    self.descent = int(line.split()[1])
                elif line.startswith("ENCODING"):
                    enc = int(line.split()[1])
                elif line.startswith("DWIDTH"):
                    dwidth = int(line.split()[1])
                elif line.startswith("BBX"):
                    p = line.split()
                    bbx = (int(p[1]), int(p[2]), int(p[3]), int(p[4]))
                elif line.startswith("BITMAP"):
                    rows = []

    def _glyph(self, ch: str) -> Optional[Glyph]:
        g = self.glyphs.get(ord(ch))
        if g is None:
            rep = _REPLACEMENTS.get(ch)
            if rep and len(rep) == 1:
                g = self.glyphs.get(ord(rep))
        if g is None:
            g = self.glyphs.get(ord("?"))
        return g

    def _clean(self, text: str) -> str:
        for k, v in _REPLACEMENTS.items():
            if k in text and len(v) > 1:
                text = text.replace(k, v)
        return text

    def width(self, text: str, spacing: int = 0) -> int:
        text = self._clean(text)
        total = 0
        for ch in text:
            g = self._glyph(ch)
            if g:
                total += g.dwidth + spacing
        return max(0, total - spacing) if text else 0

    def _mask(self, g: Glyph) -> Image.Image:
        if g.mask is None:
            m = Image.new("L", (max(1, g.w), max(1, g.h)), 0)
            px = m.load()
            nbytes = (g.w + 7) // 8
            for y, row in enumerate(g.rows[: g.h]):
                for x in range(g.w):
                    if row & (1 << (nbytes * 8 - 1 - x)):
                        px[x, y] = 255
            g.mask = m
        return g.mask

    def draw(self, img: Image.Image, xy: Tuple[int, int], text: str, color, spacing: int = 0) -> int:
        """Draw text with (x, y) as the TOP-LEFT of the line box. Returns end x."""
        text = self._clean(text)
        color = tuple(color)
        if img.mode == "RGBA" and len(color) == 3:
            color = color + (255,)
        elif img.mode == "RGB" and len(color) == 4:
            color = color[:3]
        x, y = xy
        baseline = y + self.ascent
        for ch in text:
            g = self._glyph(ch)
            if not g:
                continue
            if g.w and g.h:
                gx = x + g.xoff
                gy = baseline - g.yoff - g.h
                img.paste(color, (gx, gy, gx + g.w, gy + g.h), self._mask(g))
            x += g.dwidth + spacing
        return x

    def render(self, text: str, color, spacing: int = 0, pad: int = 0) -> Image.Image:
        """Render text onto its own transparent RGBA strip."""
        w = self.width(text, spacing) + pad * 2
        img = Image.new("RGBA", (max(1, w), self.height), (0, 0, 0, 0))
        self.draw(img, (pad, 0), text, color, spacing)
        return img


_cache: Dict[str, BDFFont] = {}
_lock = threading.Lock()


def font(name: str) -> BDFFont:
    """Load a font by name (e.g. '6x10'), cached. 'pix3x5' / 'pix5x7' are the
    hand-drawn fonts of the redesigned boards (see pixelfont.py)."""
    from .pixelfont import FONTS
    if name in FONTS:
        return FONTS[name]
    with _lock:
        f = _cache.get(name)
        if f is None:
            path = name if name.endswith(".bdf") else os.path.join(FONT_DIR, name + ".bdf")
            f = BDFFont(path)
            _cache[name] = f
        return f


def fit(text: str, max_width: int, candidates=("9x18B", "7x13B", "6x10", "5x7", "4x6")) -> BDFFont:
    """Largest font from candidates in which text fits max_width."""
    for name in candidates:
        f = font(name)
        if f.width(text) <= max_width:
            return f
    return font(candidates[-1])
