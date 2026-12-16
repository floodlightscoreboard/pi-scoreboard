# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Crest spins and the score glint (W148, 16 Dec 2026): small touches of depth on the live card.

    spun(crest, angle)        the crest turned about its upright: squeezed by |cos|, its back darker,
                              a bright edge when side-on and a sheen as it turns
    glint(img, box, pos)      a diagonal band of light across the lit pixels in box, pos 0..1
    kickoff_angle(t) / goal_angle(t) / glint_pos(t)     where they are t seconds in (None = done)

On the live card (cards.live_card): at kick-off both crests spin in; on a goal the scorer's crest spins
and the glint runs across the rolling score. Settings › Look › "Crest spins and score glints"
(`display.motion`, off by default). The Showcase reel turns it on for itself (`forced`).
"""
from __future__ import annotations

import contextlib
import math
from typing import Optional, Tuple

from PIL import Image

ON = False                 # display.motion
_forced = 0
SPIN_TIME = 1.1            # seconds
KICKOFF_TURNS = 3          # half-turns
GOAL_TURNS = 4
GLINT = (0.25, 1.0)        # the glint's run, seconds after the goal


def configure(display_cfg: Optional[dict]) -> None:
    global ON
    ON = bool((display_cfg or {}).get("motion", False))


def on() -> bool:
    return ON or _forced > 0


@contextlib.contextmanager
def forced():
    """On for the length of a with-block, whatever the setting (showcase.py)."""
    global _forced
    _forced += 1
    try:
        yield
    finally:
        _forced -= 1


def _ease_out(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def kickoff_angle(t: float) -> Optional[float]:
    if t >= SPIN_TIME:
        return None
    return _ease_out(t / SPIN_TIME) * math.pi * KICKOFF_TURNS


def goal_angle(t: float) -> Optional[float]:
    if t >= SPIN_TIME:
        return None
    return _ease_out(t / SPIN_TIME) * math.pi * GOAL_TURNS


def glint_pos(t: float) -> Optional[float]:
    a, b = GLINT
    if not a <= t <= b:
        return None
    return (t - a) / (b - a)


def spun(crest: Image.Image, angle: float) -> Image.Image:
    from . import design
    s_w, s_h = crest.size
    crest = crest.convert("RGB")
    k = math.cos(angle)
    w = max(1, int(round(s_w * abs(k))))
    out = Image.new("RGB", (s_w, s_h), (0, 0, 0))
    if w <= 2:                                            # side-on: a bright edge
        x = s_w // 2
        ink = design.c("INK")
        edge = tuple(int(v * 0.6) for v in ink)
        design.box(out, x, 3, x, s_h - 4, edge)
        return out
    face = crest if k >= 0 else crest.transpose(Image.FLIP_LEFT_RIGHT).point(lambda v: int(v * 0.45))
    sq = face.resize((w, s_h), Image.BILINEAR)
    sheen = int(max(0.0, math.sin(angle * 2)) * 70)
    if sheen:
        src = sq.load()
        for y in range(s_h):
            for x in range(w):
                r, g, b = src[x, y]
                if max(r, g, b) > 30:
                    src[x, y] = (min(255, r + sheen), min(255, g + sheen), min(255, b + sheen))
    out.paste(sq, ((s_w - w) // 2, 0))
    return out


def glint(img: Image.Image, box: Tuple[int, int, int, int], pos: float) -> Image.Image:
    """box = (x0, y0, x1, y1), inclusive-exclusive; brightens lit pixels near the moving band."""
    x0, y0, x1, y1 = box
    out = img.convert("RGB")
    px = out.load()
    band = x0 + pos * (x1 - x0 + 24) - 12
    for y in range(max(0, y0), min(out.height, y1)):
        for x in range(max(0, x0), min(out.width, x1)):
            r, g, b = px[x, y]
            if max(r, g, b) <= 40:
                continue
            d = abs((x - (y - y0) * 0.5) - band)
            k = max(0.0, 1 - d / 4.0) * 0.85
            if k:
                px[x, y] = (int(r + (255 - r) * k), int(g + (255 - g) * k), int(b + (255 - b) * k))
    return out
