# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""F1 lights out (wishlist W101; agreed 19 Dec 2026 after two rounds of mock-ups). In Premium at first; free since
24 Dec 2026, with the rest of the board's F1 (f1weekend.py says why).

At the start of each Grand Prix: FORMATION LAP with the front of the grid, then the gantry's five red
lights coming on one a second, a held breath, all five out, LIGHTS OUT as pixel F1 cars streak past in
made-up liveries; then, about two and a half minutes later, LAP 1: the top three with the places they
gained or lost at the start, and the best start in the field.

ESPN doesn't send the moment the lights go out, so the board works it out: the race's start time
(Jolpica's timetable, the same one the F1 weekend card reads) plus `matchDay.lightsOutAfter` (150 s by
default: the formation lap), plus your TV Sync delay when you've set one. It can be a few seconds off
the TV; the setting moves it. The lap 1 card compares ESPN's running order with the qualifying order.

Drawn at 128x32 and centred on bigger panels. Plain Pillow.
"""
from __future__ import annotations

import logging
import random
from typing import List, Optional, Tuple

from PIL import ImageDraw

from . import design, render
from .design import box, c, ident, text, text_centre, text_right

log = logging.getLogger(__name__)

W0, H0 = 128, 32
FPS = 25.0
LAP1_AFTER = 150.0            # seconds after lights out for the lap 1 card
FORMATION_CARD = 8.0          # the formation-lap card's seconds before the lights

# a side-on F1 car, 20x7: L livery, A accent, K tyre, G grey (hub, halo), D cockpit
CAR = ["AAA.................",
       ".L.......GG.........",
       ".L...LL.GDDG........",
       ".LLLLLLLLLLLLLLLA...",
       "KKKKLLLLLLLLKKKKLLLA",
       "KGGK........KGGK.AAA",
       ".KK..........KK....."]
LIVERIES = [("CAR_BLUE", "CAR_WHITE"), ("CAR_ORANGE", "CAR_BLACK"), ("CAR_RED", "CAR_WHITE"),
            ("CAR_GREEN", "CAR_WHITE")]


def _sc(col, k):
    return tuple(max(0, min(255, int(v * k))) for v in col)


def _add(img, x, y, col):
    if 0 <= x < img.width and 0 <= y < img.height:
        o = img.getpixel((x, y))
        img.putpixel((x, y), tuple(min(255, o[i] + col[i]) for i in range(3)))


def _disc(img, cx, cy, r, col):
    ImageDraw.Draw(img).ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)


def car(img, x, y, livery, accent):
    pal = {"L": livery, "A": accent, "K": ident("CAR_TYRE"), "G": ident("CAR_HUB"), "D": ident("CAR_COCKPIT")}
    for j, row in enumerate(CAR):
        for i, ch in enumerate(row):
            if ch != "." and 0 <= x + i < img.width and 0 <= y + j < img.height:
                img.putpixel((x + i, y + j), pal[ch])


def gantry(n_lit: int):
    img = render.canvas(W0, H0).convert("RGB")
    box(img, 4, 3, 123, 28, ident("GANTRY"))
    box(img, 4, 3, 123, 3, ident("GANTRY_TOP"))
    for i in range(5):
        x = 16 + i * 24
        box(img, x - 7, 5, x + 7, 26, ident("GANTRY_PANEL"))
        for y in (10, 20):
            if i < n_lit:
                _disc(img, x, y, 4, _sc(c("AGAINST"), 0.35))
                _disc(img, x, y, 3, c("AGAINST"))
                _disc(img, x - 1, y - 1, 0, ident("LIGHT_GLINT"))
            else:
                _disc(img, x, y, 3, ident("LIGHT_UNLIT"))
    return img


def formation(race: str, front: List[str], delay: str = "") -> object:
    img = render.canvas(W0, H0).convert("RGB")
    design.label(img, design.fit(race, "label", 88), delay, right_col=c("QUIET"))
    text_centre(img, 0, W0 - 1, 9, "FORMATION LAP", "data_bold", c("INK"))
    if front:
        text_centre(img, 0, W0 - 1, 20, design.fit("GRID: " + " · ".join(front[:5]), "label", W0 - 4), "label",
                    c("QUIET"))
    return img


def start_frames(race: str, front: List[str], hold: float, delay: str = "", formation_secs: float = FORMATION_CARD,
                 seed: Optional[int] = None) -> List[Tuple[object, float]]:
    """The start, as (frame, delay) pairs: formation card, five lights, the hold, out, the cars away.
    The lights go out `formation_secs + 5 + hold` seconds after the first frame."""
    out = [(formation(race, front, delay), formation_secs)]
    out.append((gantry(0), 0.6))
    for n in range(1, 6):
        out.append((gantry(n), 1.0 if n < 5 else 0.0))
    out[-1] = (out[-1][0], hold)
    out.append((render.canvas(W0, H0).convert("RGB"), 0.3))
    rnd = random.Random(seed)
    order = list(LIVERIES)
    rnd.shuffle(order)
    cars = [(ident(lv), ident(ac), lag, y, spd) for (lv, ac), lag, y, spd in
            zip(order, (0.0, 0.22, 0.45, 0.66), (18, 25, 18, 25), (1.0, 0.98, 0.96, 0.95))]
    for f in range(int(2.9 * FPS)):
        t = f / FPS
        img = render.canvas(W0, H0).convert("RGB")
        if t < 1.9:
            text_centre(img, 0, W0 - 1, 3, "LIGHTS OUT", "display_xl", c("INK"))
        for lv, acc, lag, y, spd in cars:
            u = max(0.0, t - lag)
            x = int(-22 + 60 * spd * u + 26 * u * u)
            for k in range(1, 16):
                sx = x - k
                if 0 <= sx < W0:
                    _add(img, sx, y + 3, _sc(lv, 0.5 * (1 - k / 16)))
                    if k % 3 == 0:
                        _add(img, sx, y + 5, _sc(ident("CAR_HUB"), 0.4 * (1 - k / 16)))
            car(img, x, y, lv, acc)
        out.append((img, 1 / FPS))
    return out


def lights_out_at(frames: List[Tuple[object, float]]) -> float:
    """Seconds from the first frame to the lights going out."""
    total = 0.0
    for k, (_, d) in enumerate(frames):
        if k == 7:                                    # 0 formation, 1 unlit, 2-6 five lights, 7 dark
            return total
        total += d
    return total


def lap1_frames(rows: List[dict], best: Optional[dict], laps: str = "") -> List[Tuple[object, float]]:
    """LAP 1: the top three, each with places gained (+, green, up), lost (-, red, down) or the same (=),
    and the best start. rows: [{'pos', 'code', 'colour', 'change'}]; best: {'code', 'change', 'from', 'to'}."""
    def draw(t: float):
        img = render.canvas(W0, H0).convert("RGB")
        design.label(img, "LAP 1 · AFTER THE START", laps, right_col=c("INK"))
        for k, r in enumerate(rows[:3]):
            if k * 0.25 > t:
                continue
            y = design.row(k)
            text_right(img, 8, y, str(r["pos"]), "data_bold", c("INK"))
            box(img, 11, y, 12, y + 6, r["colour"])
            text(img, 15, y, r["code"][:3], "data_bold", c("INK"))
            d = r.get("change", 0) or 0
            cc = c("LIVE") if d > 0 else c("AGAINST") if d < 0 else c("QUIET")
            dr = ImageDraw.Draw(img)
            if d > 0:
                dr.polygon([(40, y + 5), (46, y + 5), (43, y + 1)], fill=cc)
            elif d < 0:
                dr.polygon([(40, y + 1), (46, y + 1), (43, y + 5)], fill=cc)
            text(img, 49, y, ("+%d" % d) if d > 0 else (str(d) if d < 0 else "="), "data", cc)
        if best and t >= 1:
            text_right(img, W0 - 2, 9, "BEST START", "label", c("QUIET"))
            text_right(img, W0 - 2, 16, "%s +%d" % (best["code"][:3], best["change"]), "data_bold", c("LIVE"))
            text_right(img, W0 - 2, 25, "P%d FROM P%d" % (best["to"], best["from"]), "label", c("QUIET"))
        return img
    out = [(draw(f / FPS), 1 / FPS) for f in range(int(0.8 * FPS))]
    out.append((draw(1.0), 6.0))
    return out


def fit(frames, w: int, h: int):
    """Centred on a bigger panel; [] on one too small."""
    if w < W0 or h < H0:
        return []
    if (w, h) == (W0, H0):
        return frames
    out = []
    for im, d in frames:
        big = render.canvas(w, h).convert("RGB")
        big.paste(im, ((w - W0) // 2, (h - H0) // 2))
        out.append((big, d))
    return out


def gains(order: List[Tuple[str, int]], grid: dict) -> Tuple[List[dict], Optional[dict]]:
    """From ESPN's running order [(code, position)] and the grid {code: start position}: the top three's
    changes and the best start (most places gained, at least 2)."""
    rows, best = [], None
    for code, pos in sorted(order, key=lambda x: x[1]):
        start = grid.get(code)
        ch = (start - pos) if start else 0
        if len(rows) < 3:
            rows.append({"pos": pos, "code": code, "change": ch})
        if start and ch >= 2 and (best is None or ch > best["change"]):
            best = {"code": code, "change": ch, "from": start, "to": pos}
    return rows, best
