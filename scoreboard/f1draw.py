# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""What the F1 pictures share: a picture drawn five times the size and shrunk, a racing car from above, and the circuits.

The circuits' outlines are F1DB's (https://github.com/f1db/f1db, CC BY 4.0), boiled down by tools/make_f1_circuits.py: 160 points
round each one the way the cars go, starting on its longest straight. `circuit(lat, long)` finds one by where it is.

Plain Pillow. Nothing here asks anybody for anything."""
from __future__ import annotations

import json
import logging
import math
import os
import re
from functools import lru_cache
from typing import List, Sequence, Tuple

from PIL import Image, ImageDraw

from .design import ident

log = logging.getLogger(__name__)
S = 5
W0, H0 = 128, 32
P = Tuple[float, float]
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "art", "circuits.json")


def sc(col, k: float) -> Tuple[int, int, int]:
    return tuple(max(0, min(255, int(v * k))) for v in col)


def mix(a, b, k: float) -> Tuple[int, int, int]:
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def nth(n: int) -> str:
    return "%d%s" % (n, "TH" if 10 <= n % 100 <= 20 else {1: "ST", 2: "ND", 3: "RD"}.get(n % 10, "TH"))


def ease(k: float) -> float:
    k = max(0.0, min(1.0, k))
    return 1 - (1 - k) ** 3


def smooth(k: float) -> float:
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


class Big:
    """A picture `w` by `h` dots, drawn S times the size."""

    def __init__(self, w: int = W0, h: int = H0, base=(0, 0, 0)):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w * S, h * S), base)
        self.d = ImageDraw.Draw(self.im)

    def poly(self, pts: Sequence[P], col) -> None:
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=col)

    def box(self, x0: float, y0: float, x1: float, y1: float, col) -> None:
        """From one edge to the other: 0 to 2 is two dots."""
        if x1 > x0 and y1 > y0:
            self.d.rectangle([x0 * S, y0 * S, x1 * S - 1, y1 * S - 1], fill=col)

    def disc(self, x: float, y: float, r: float, col) -> None:
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=col)

    def line(self, pts: Sequence[P], col, w: float) -> None:
        if len(pts) > 1:
            self.d.line([(x * S, y * S) for x, y in pts], fill=col, width=max(1, int(round(w * S))), joint="curve")

    def road(self, pts: Sequence[P], col, w: float, closed: bool = False) -> None:
        """A wide line with clean edges, however close together its points are."""
        n = len(pts)
        if n < 2:
            return
        left, right = [], []
        for i in range(n):
            a = pts[i - 1] if i or closed else pts[0]
            b = pts[(i + 1) % n] if i < n - 1 or closed else pts[-1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            q = w * S / 2 / (math.hypot(dx, dy) or 1.0)
            x, y = pts[i][0] * S, pts[i][1] * S
            left.append((x + dy * q, y - dx * q))
            right.append((x - dy * q, y + dx * q))
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            self.d.polygon([left[i], left[j], right[j], right[i]], fill=col)

    def out(self) -> Image.Image:
        return self.im.reduce(S)


# ================================================================== a car
def car(big: Big, x: float, y: float, way: float, col, k: float = 1.0) -> None:
    """A racing car from above, its nose pointing along `way`; k = 1 is about fifteen dots long."""
    ca, sa = math.cos(way), math.sin(way)
    dark, wheel = ident("CAR_SEAT"), ident("CAR_WHEEL")

    def at(*pts):
        return [(x + (u * ca - v * sa) * k, y + (u * sa + v * ca) * k) for u, v in pts]

    def rect(u0, v0, u1, v1):
        return at((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    for u, h in ((3.6, 2.0), (-4.6, 2.3)):
        for side in (-1, 1):
            big.poly(rect(u - 1.5, side * 2.0, u + 1.5, side * (2.0 + h * 0.75)), wheel)
            big.poly(rect(u - 1.1, side * 2.2, u + 1.1, side * (1.8 + h * 0.75)), dark)
    big.poly(rect(6.3, -3.2, 7.6, 3.2), col)
    big.poly(rect(-7.6, -2.9, -6.1, 2.9), col)
    big.poly(at((7.2, -0.55), (2.5, -1.0), (0.6, -2.3), (-4.0, -2.2), (-6.6, -0.9), (-6.6, 0.9), (-4.0, 2.2), (0.6, 2.3), (2.5, 1.0), (7.2, 0.55)), col)
    big.poly(at((1.6, -0.75), (-0.6, -0.85), (-0.6, 0.85), (1.6, 0.75)), dark)
    big.poly(at((0.9, -0.5), (-0.3, -0.5), (-0.3, 0.5), (0.9, 0.5)), ident("CAR_HELMET"))
    big.poly(rect(-5.8, -0.3, -1.2, 0.3), sc(col, 0.45))


def kerb(big: Big, y: float, h: float, slip: float, block: float = 8.0) -> None:
    """A straight kerb across the picture, slid along by `slip` dots."""
    x = -(slip % (2 * block)) - block
    red = True
    while x < big.w:
        big.box(x, y, x + block, y + h, ident("KERB_RED" if red else "KERB_WHITE"))
        x, red = x + block, not red


# ================================================================== the circuits
@lru_cache(maxsize=1)
def circuits() -> dict:
    try:
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)["circuits"]
    except (OSError, ValueError, KeyError) as e:
        log.warning("circuits.json: %s", e)
        return {}


def circuit(lat, lng) -> str:
    """The circuit that's here (within about eight miles), or ""."""
    try:
        lat, lng = float(lat), float(lng)
    except (TypeError, ValueError):
        return ""
    far = lambda c: math.hypot(c["at"][0] - lat, (c["at"][1] - lng) * math.cos(math.radians(lat)))          # noqa: E731
    best = min(circuits().items(), key=lambda kv: far(kv[1]), default=None)
    return best[0] if best is not None and far(best[1]) < 0.12 else ""


@lru_cache(maxsize=8)
def line(cid: str, per: int = 1) -> Tuple[P, ...]:
    """Round the circuit once, `per` points to each one that's kept, curved through them."""
    c = circuits().get(cid)
    if c is None:
        return ()
    v = c["line"]
    p = list(zip(v[::2], v[1::2]))
    if per <= 1:
        return tuple((float(x), float(y)) for x, y in p)
    n, out = len(p), []
    for i in range(n):
        a, b, d, e = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        for j in range(per):
            t = j / per
            out.append(tuple(0.5 * (2 * b[k] + (d[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * d[k] - e[k]) * t * t + (3 * b[k] - a[k] - 3 * d[k] + e[k]) * t ** 3)
                             for k in (0, 1)))
    return tuple(out)


@lru_cache(maxsize=8)
def lying(cid: str, per: int = 1) -> Tuple[P, ...]:
    """`line`, on its side when the circuit's taller than it's wide: the panel's only 32 dots high."""
    p = line(cid, per)
    if not p or max(y for _, y in p) - min(y for _, y in p) <= 1.05 * (max(x for x, _ in p) - min(x for x, _ in p)):
        return p
    return tuple((-y, x) for x, y in p)


def fit(pts: Sequence[P], x0: float, y0: float, x1: float, y1: float) -> Tuple[List[P], float, P]:
    """The points in this box, as big as they'll go: (points, the scale, where 0,0 went)."""
    ax, bx = min(p[0] for p in pts), max(p[0] for p in pts)
    ay, by = min(p[1] for p in pts), max(p[1] for p in pts)
    k = min((x1 - x0) / ((bx - ax) or 1.0), (y1 - y0) / ((by - ay) or 1.0))
    ox, oy = (x0 + x1) / 2 - (ax + bx) / 2 * k, (y0 + y1) / 2 - (ay + by) / 2 * k
    return [(x * k + ox, y * k + oy) for x, y in pts], k, (ox, oy)


def part(ring: Sequence[P], a: float, b: float) -> List[P]:
    """The road from `a` to `b`, each a share of the way round."""
    n = len(ring)
    at = lambda u: tuple(ring[int(u) % n][k] * (1 - u % 1) + ring[(int(u) + 1) % n][k] * (u % 1) for k in (0, 1))       # noqa: E731
    i, j = a * n, b * n
    return [at(i)] + [ring[m % n] for m in range(int(i) + 1, int(math.ceil(j)))] + [at(j)] if j > i else [at(i)]


OTHER_NAMES = {"losail": "lusail", "villeneuve": "gilles"}        # how else ESPN spells one


def where(name: str) -> str:
    """A circuit by what it's called, for ESPN, which doesn't say where it is: "" unless exactly one fits."""
    from unicodedata import combining, normalize
    dull = {"circuit", "circuito", "international", "internacional", "internazionale", "grand", "prix", "street", "autodromo", "autodrome", "autodrom", "racing", "course", "city", "race",
            "track", "park", "nazionale", "the", "del"}

    def words(*said) -> set:
        s = "".join(ch for ch in normalize("NFKD", " ".join(said)) if not combining(ch)).lower()
        got = {w for w in re.findall(r"[a-z]+", s) if len(w) > 2 and w not in dull}
        return got | {OTHER_NAMES[w] for w in got if w in OTHER_NAMES}
    want = words(str(name or ""))
    got = [cid for cid, c in circuits().items() if want & words(c["name"], c["full"], c["place"])]
    return got[0] if len(got) == 1 else ""


def dot(img, x: float, y: float, r: float, col) -> None:
    """A round, its edge softened, straight on to the picture."""
    p = img.load()
    for j in range(max(0, int(y - r) - 1), min(img.height, int(y + r) + 2)):
        for i in range(max(0, int(x - r) - 1), min(img.width, int(x + r) + 2)):
            k = r + 0.5 - math.hypot(i + 0.5 - x, j + 0.5 - y)
            if k > 0:
                p[i, j] = mix(p[i, j], col, min(1.0, k))
