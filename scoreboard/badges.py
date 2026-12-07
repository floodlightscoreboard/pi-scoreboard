# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Small-crest badges (audit section 8.5): at 16 dots and below a real crest shrunk down is a
smudge, so the board draws a badge instead - one shield shape for every club, in the club's
own colours (taken from its crest, or its team colour when ESPN has no crest), with the
club's initial on it.

    the shield    flat top, straight sides, a point at the bottom
    fill          the crest's main colour, lifted so dark kits still show on LEDs
    keyline       1 dot round the edge in the second colour (or a lighter shade of the first)
    initial       the club code's first letter, black or white, whichever reads on the fill

A crest you've drawn by hand at that size (Crests page) still wins, and Setup › Panel look ›
Small crests can put the shrunk crests back (`smallCrests: crest`).
"""
from __future__ import annotations

from typing import Optional, Sequence, Tuple

from PIL import Image, ImageDraw

from . import design, fonts, render

SMALL = 16            # this size and below gets the badge
RGB = Tuple[int, int, int]


def _lum(c: RGB) -> float:
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def outline(s: int) -> list:
    """The shield's corner points for an s x s badge (inside a 1-dot margin at the sides)."""
    L, R = 1, s - 2
    shoulder = round(s * 0.52)              # where the sides start to come in
    mid = (s - 1) / 2.0
    return [(L, 0), (R, 0), (R, shoulder), (R - round(s * 0.16), round(s * 0.80)), (mid + 0.5, s - 1),
            (mid - 0.5, s - 1), (L + round(s * 0.16), round(s * 0.80)), (L, shoulder)]


def colours_of(cols: Sequence[RGB]) -> Tuple[RGB, RGB]:
    """(fill, keyline) from a club's colours: the more colourful one fills; a second colour
    that's too close to the first, or missing, becomes a lighter shade of it."""
    cs = [tuple(int(v) for v in c[:3]) for c in cols if c]
    if not cs:
        cs = [design.c("QUIET")]
    fill = render.brighten(cs[0], 90)
    key = render.brighten(cs[1], 90) if len(cs) > 1 else None
    if key is None or sum(abs(a - b) for a, b in zip(key, fill)) < 90:
        key = tuple(min(255, int(v * 0.5 + 128)) for v in fill)
    return tuple(fill), tuple(key)


def shield(size: Tuple[int, int], cols: Sequence[RGB], code: str = "") -> Image.Image:
    """The badge, RGBA, fitted in size (square, the smaller side)."""
    s = max(6, min(size))
    fill, key = colours_of(cols)
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = outline(s)
    d.polygon(pts, fill=fill + (255,), outline=key + (255,))
    letter = (code or "").strip()[:1].upper()
    if letter and s >= 9:
        f = fonts.font("pix5x7b" if s >= 12 else "pix3x5")
        ink = (0, 0, 0) if _lum(fill) > 140 else design.ident("WHITE")
        w = f.width(letter)
        x = (s - w) // 2
        y = max(1, round(s * 0.42 - f.height / 2.0))
        tmp = Image.new("RGB", (s, s))
        f.draw(tmp, (x, y), letter, design.ident("WHITE"))     # a mask: lit where the letter is
        px = tmp.load()
        out = img.load()
        for yy in range(s):
            for xx in range(s):
                if px[xx, yy] != (0, 0, 0):
                    out[xx, yy] = ink + (255,)
    if size != (s, s):
        box = Image.new("RGBA", size, (0, 0, 0, 0))
        box.paste(img, ((size[0] - s) // 2, (size[1] - s) // 2))
        return box
    return img


def wanted(size: Tuple[int, int], setting: Optional[str]) -> bool:
    return max(size) <= SMALL and str(setting or "badge").lower() != "crest"
