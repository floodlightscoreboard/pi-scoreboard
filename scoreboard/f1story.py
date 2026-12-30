# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The race, told afterwards: about 45 seconds on how it was won (agreed 30 Dec 2026).

    chart     the top eight lap by lap, the winner's line kept bright, and who leads as the laps go by
    leaders   who led and for how long
    passed    the pass that won it, when it was one on the track rather than in the pits
    climb     whoever gained the most places from the grid
    fastest   the fastest lap, driven round the real circuit

`tell()` works it all out from the finishing order, everybody's place on every lap, and the pit stops, which f1weekend.py gets
from Jolpica (so this is free, and stays free). `scenes()` is the show. Nothing here asks anybody for anything.

Drawn for 128 by 32 and centred on a bigger panel."""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from PIL import Image

from . import design, f1draw, render
from .design import box, c, ident, text, text_right
from .f1draw import H0, W0, Big, car, dot, ease, kerb, mix, nth, sc

TOP, X1 = 8, 89                    # how many places the chart has room for, and where it ends
RUN = 14.0                         # the race takes this long to draw


@dataclass(eq=False)
class Car:
    code: str
    name: str
    colour: tuple
    grid: int
    finish: int                    # 0 when it didn't
    at: Dict[int, int] = field(default_factory=dict)       # lap -> place; lap 0 is the grid

    @property
    def last(self) -> int:
        return max(self.at)


@dataclass(eq=False)
class Story:
    laps: int
    cars: List[Car]                # in finishing order
    leads: List[Tuple[Car, int, int]] = field(default_factory=list)
    passed: Optional[Tuple[int, Car, Car]] = None           # lap, who was leading, who isn't behind any more
    climber: Optional[Car] = None
    fastest: Optional[Tuple[Car, int, float]] = None         # who, on which lap, how many seconds
    circuit: str = ""

    @property
    def winner(self) -> Car:
        return self.cars[0]


# ================================================================== working it out
def _int(v, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def seconds(s: str) -> float:
    """1:27.335 -> 87.335"""
    try:
        m, _, rest = str(s).rpartition(":")
        return (int(m) if m else 0) * 60 + float(rest)
    except ValueError:
        return 0.0


def tell(results: Sequence[dict], laps: Sequence[dict], pits: Sequence[dict], colour: Callable, plain: Callable, circuit: str = "") -> Optional[Story]:
    """The story of a race, or None when it doesn't add up (somebody's laps missing, or a race that never got going)."""
    cars, by = [], {}
    for i, r in enumerate(results):
        d = r.get("Driver") or {}
        name = plain(d.get("familyName") or "?")
        grid = _int(r.get("grid"))
        done = str(r.get("positionText") or r.get("position") or "").isdigit()
        x = Car((d.get("code") or name[:3]).upper(), name, colour((r.get("Constructor") or {}).get("name")), grid or len(results), i + 1 if done else 0, {0: grid or len(results)})
        cars.append(x)
        by[str(d.get("driverId") or "")] = x
    for lap in laps:
        n = _int(lap.get("number"))
        for t in lap.get("Timings") or []:
            x = by.get(str(t.get("driverId")))
            if x is not None and n > 0 and _int(t.get("position")):
                x.at[n] = _int(t.get("position"))
    if not cars or not cars[0].finish:
        return None
    total = cars[0].last
    if total < 3 or cars[0].at.get(total) != 1 and total < _int(results[0].get("laps")):
        return None
    leads: List[Tuple[Car, int, int]] = []
    for n in range(1, total + 1):
        first = next((x for x in cars if x.at.get(n) == 1), None)
        if first is None:
            return None
        if leads and leads[-1][0] is first:
            leads[-1] = (first, leads[-1][1], n)
        else:
            leads.append((first, n, n))
    out = Story(total, cars, leads, circuit=circuit)
    stops = {(str(p.get("driverId")), _int(p.get("lap"))) for p in pits}
    ids = {id(x): k for k, x in by.items()}
    if pits and len(leads) > 1 and leads[-1][0] is out.winner:
        n, new, old = leads[-1][1], leads[-1][0], leads[-2][0]
        fair = not any((ids[id(x)], q) in stops for x in (old, new) for q in (n - 1, n))
        if fair and old.at.get(n, 99) <= 3 and new.at.get(n - 1, 99) <= 3:         # both still racing, nose to tail
            out.passed = (n, old, new)
    up = sorted((x for x in cars if x.finish and x.grid - x.finish >= 3), key=lambda x: (x.finish - x.grid, x.finish))
    out.climber = up[0] if up else None
    for r, x in zip(results, cars):
        f = r.get("FastestLap") or {}
        took = seconds((f.get("Time") or {}).get("time") or "")
        if str(f.get("rank")) == "1" and took > 0:
            out.fastest = (x, _int(f.get("lap")), took)
    return out


def shades(cars: Sequence[Car]) -> Dict[int, tuple]:
    """A colour each: the second car from a team is a paler one."""
    out, seen = {}, set()
    for x in cars:
        out[id(x)] = mix(x.colour, ident("WHITE"), 0.45) if x.colour in seen else x.colour
        seen.add(x.colour)
    return out


def _new() -> Image.Image:
    return render.canvas(W0, H0).convert("RGB")


# ================================================================== the pictures
def _x(s: Story, lap: float) -> float:
    return 1 + lap * (X1 - 1) / s.laps


def _y(place: float) -> float:
    return 2 + (place - 1) * 28.5 / (TOP - 1)


def _place(x: Car, lap: float) -> Optional[float]:
    a = int(lap)
    if a not in x.at:
        return None
    return x.at[a] + (x.at.get(a + 1, x.at[a]) - x.at[a]) * f1draw.smooth(lap - a)


@lru_cache(maxsize=2)
def _lines(s: Story) -> Image.Image:
    """The whole chart: everybody's line, the winner's last and brightest."""
    big = Big()
    big.box(X1 + 0.6, 0, X1 + 1.4, H0, ident("TRACK_DASH"))
    for x in sorted(s.cars[1:], key=lambda x: -x.grid) + [s.winner]:
        if min(x.at.values()) > TOP:
            continue
        star = x is s.winner
        pts = []
        for n in range(x.last * 5 + 1):
            p = _place(x, n / 5.0)
            if p is not None:
                pts.append((_x(s, n / 5.0), _y(min(p, TOP + 2.5))))
        big.line(pts, x.colour if star else sc(x.colour, 0.5), 2.1 if star else 1.2)
    return big.out()


def chart(s: Story, t: float) -> Image.Image:
    lap = min(float(s.laps), max(0.0, t - 0.6) / RUN * s.laps)
    img, over = _new(), t > RUN + 0.9
    x = W0 if over else int(_x(s, lap)) + 1
    img.paste(_lines(s).crop((0, 0, x, H0)), (0, 0))
    box(img, X1 + 3, 0, W0 - 1, H0 - 1, (0, 0, 0))
    for q in ([s.winner] if over else s.cars[::-1]):
        p = _place(q, lap)
        if p is not None and p <= TOP + 0.3:
            star = q is s.winner
            dot(img, _x(s, lap) + 0.5, _y(p), 1.4 if star else 0.9, ident("WHITE") if star else q.colour)
    x0 = X1 + 8
    if over:
        w = s.winner
        text(img, x0, 0, w.code, "data_bold", c("INK"))
        text(img, x0, 8, "WON", "data_bold", c("HONOUR"))
        text(img, x0, 16, "FROM", "data", c("QUIET"))
        text(img, x0, 24, "POLE" if w.grid == 1 else nth(w.grid), "data_bold", c("INK"))
        return img
    n = max(1, min(s.laps, int(lap) + (0 if lap >= s.laps else 1)))
    first = next(x for x, a, b in s.leads if a <= n <= b)
    text(img, x0, 0, "LAP", "data", c("QUIET"))
    text(img, x0, 8, str(n), "data_bold", c("INK"))
    text(img, x0, 16, first.code, "data_bold", first.colour)
    text(img, x0, 24, "LEADS", "data", c("QUIET"))
    return img


def leaders(s: Story, t: float) -> Image.Image:
    img, who = _new(), []
    for x, _, _ in s.leads:
        if x not in who:
            who.append(x)
    col, lap = shades(sorted(who, key=lambda x: x is not s.winner)), min(float(s.laps), t / 3.2 * s.laps)
    at = lambda n: int(round(1 + n * (W0 - 2) / s.laps))                       # noqa: E731
    for i, (x, a, b) in enumerate(s.leads):
        if lap > a - 1:
            left = at(a - 1) + (1 if i and x.colour == s.leads[i - 1][0].colour else 0)
            box(img, left, 10, max(left, at(min(lap, b)) - 1), 19, col[id(x)])
    w = design.font("data_bold").width
    last, a, _ = s.leads[-1]
    if len(who) == 1:
        text(img, 1, 0, "%s LED EVERY LAP" % last.code, "data_bold", c("INK"))
        return img
    text(img, 1, 0, "%d LEADERS" % len(who), "data_bold", c("INK"))
    room = W0 - 1
    if lap >= s.laps:                                            # the one who had it at the end, and since when
        mid = (at(a - 1) + at(s.laps)) // 2
        x0 = min(W0 - 1 - w(last.code), max(0, mid - w(last.code) // 2))
        text(img, x0, 22, last.code, "data_bold", col[id(last)])
        text_right(img, W0 - 1, 0, "LAP %d" % a, "data", col[id(last)])
        room = x0 - 3
    for x, a, b in s.leads[:-1]:
        x0, x1 = at(a - 1), at(b)
        left = (x0 + x1 - w(x.code)) // 2
        if lap > b and x1 - x0 >= w(x.code) and left + w(x.code) <= room:
            text(img, left, 22, x.code, "data_bold", col[id(x)])
    return img


def passed(s: Story, t: float) -> Image.Image:
    """One car goes by another."""
    n, old, new = s.passed
    col = shades([new, old])
    big = Big(base=ident("TRACK_TAR"))
    slip = t * 95
    kerb(big, 0, 1.6, slip)
    x = -(slip % 20) - 1
    while x < W0:
        big.box(x, 11.2, x + 9, 11.9, ident("TRACK_DASH"))
        x += 20
    k = ease((t - 0.6) / 2.2)
    a, b = 54 - k * 20, 22 + k * 70
    for q in range(9):
        big.box(b - 11.6 - q * 3, 15.0, b - 8.5 - q * 3, 17.4, mix(col[id(new)], ident("TRACK_TAR"), 0.35 + q * 0.07))
    car(big, a, 6.4, 0, col[id(old)], 1.05)
    car(big, b, 16.2, 0, col[id(new)], 1.05)
    img = big.out()
    box(img, 0, 22, W0 - 1, H0 - 1, (0, 0, 0))
    text(img, 1, 24, "LAP %d" % n, "data_bold", c("YOU"))
    if t > 1.6:
        text_right(img, W0 - 1, 24, "%s LEADS" % new.code, "data_bold", c("INK"))
    return img


def climb(s: Story, t: float) -> Image.Image:
    """A car goes up a flight of steps, one for each place it made (eight at most)."""
    x = s.climber
    n = min(8, x.grid - x.finish)
    k = n * ease((t - 0.6) / 1.7)
    big, x0, wide, high = Big(), 76.0, 42.0 / n, 20.0 / n
    for j in range(n + 1):
        left, top = x0 + j * wide, 30.4 - j * high
        big.box(left, top - 1, W0 if j == n else left + wide + 0.2, H0, ident("STEP_SIDE"))
        big.box(left, top - 1, W0 if j == n else left + wide + 0.2, top, ident("STEP_TOP"))
    car(big, x0 + 3 + k * wide * 0.96, 29.4 - k * high - 4, -0.44 if 0 < k < n - 0.03 else 0, x.colour, 0.78)
    img = big.out()
    say = "BIGGEST CLIMB"
    box(img, 0, 0, max(74, 1 + design.font("data").width(say)), 7, (0, 0, 0))
    text(img, 1, 0, say, "data", c("INK"))
    text(img, 1, 10, design.fit(x.name, "data_bold", 74), "data_bold", c("INK"))
    if t > 2.2:
        text(img, 1, 21, "%s TO %s" % (nth(x.grid), nth(x.finish)), "data", c("YOU"))
    return img


@lru_cache(maxsize=2)
def _road(cid: str):
    pts, _, _ = f1draw.fit(f1draw.lying(cid), 3, 3, 70, 29)
    big = Big()
    big.road(pts, ident("TRACK_DIM"), 2.4, closed=True)
    return pts, big.out()


def fastest(s: Story, t: float, secs: float = 6.0) -> Image.Image:
    who, lap, took = s.fastest
    pts, road = _road(s.circuit)
    k = min(1.0, t / secs)
    img = road
    if k > 0.005:
        big = Big(72, H0)
        big.im.paste(road.crop((0, 0, 72, H0)).resize(big.im.size, 0), (0, 0))
        big.road(f1draw.part(pts, 0, k), ident("FASTEST_LAP"), 2.4)
        img = _new()
        img.paste(big.out(), (0, 0))
    img = img.copy()
    if k < 1:
        x, y = f1draw.part(pts, 0, k)[-1]
        box(img, int(round(x)) - 1, int(round(y)) - 1, int(round(x)), int(round(y)), ident("WHITE"))
    m, sec = divmod(took * k, 60)
    text(img, 76, 0, "FASTEST", "data", c("QUIET"))
    text(img, 76, 10, who.code, "data_bold", who.colour)
    text_right(img, W0 - 1, 10, "L%d" % lap, "data", c("INK"))
    text(img, 76, 22, "%d:%06.3f" % (m, sec) if k >= 1 else "%d:%04.1f" % (m, int(sec * 10) / 10.0), "data_bold", ident("FASTEST_LAP") if k >= 1 else c("INK"))
    return img


# ================================================================== the show
def pages(s: Story) -> List[Tuple[Callable[[float], Image.Image], float, float]]:
    """(what to draw, for how long, how often), in order; what this race doesn't have is left out."""
    out = [(lambda t: chart(s, t), RUN + 4.4, 0.1), (lambda t: leaders(s, t), 6.5, 0.1)]
    if s.passed:
        out.append((lambda t: passed(s, t), 4.4, 0.05))
    if s.climber:
        out.append((lambda t: climb(s, t), 5.0, 0.05))
    if s.fastest and f1draw.line(s.circuit):
        out.append((lambda t: fastest(s, t), 9.0, 0.08))
    return out


def scenes(s: Story, W: int = W0, H: int = H0) -> list:
    from .room import fit
    from .scenes import Live
    _lines(s)                                       # (drawn now, not as the first page comes up)
    return [Live(lambda t, d=draw: fit(d(t), W, H), secs, step) for draw, secs, step in pages(s)]


# ================================================================== a made-up race (test card T16)
def sample_race(seed: int = 43) -> Tuple[List[dict], List[dict], List[dict]]:
    """A race that never happened, as Jolpica would tell it: (results, laps, pit stops)."""
    rnd = random.Random(seed)
    names = ["Halloway", "Moretti", "Sands", "Ortega", "Lindqvist", "Brandt", "Kennedy", "Duval", "Ito", "Pryce", "Novak", "Reyes"]
    teams = ["Mercedes", "McLaren", "Ferrari", "Red Bull", "Williams", "Alpine"]
    pace = {n: 90.0 + i * 0.045 + rnd.uniform(-0.1, 0.12) for i, n in enumerate(names)}
    grid = sorted(names, key=lambda n: pace[n] + rnd.gauss(0, 0.16))
    gone, total = {n: i * 0.9 for i, n in enumerate(grid)}, 52
    stop = {n: sorted(rnd.sample(range(13, 40), rnd.choice([1, 1, 2]))) for n in names}
    new_tyres, laps, quick = {n: 0 for n in names}, [], {}
    for lap in range(1, total + 1):
        for n in names:
            took = pace[n] + 0.035 * (lap - new_tyres[n]) + rnd.gauss(0, 0.16)
            if lap in stop[n]:
                took, new_tyres[n] = took + 17, lap
            elif lap > 1:
                quick[n] = min(quick.get(n, (999.0, 0)), (took, lap))
            gone[n] += took
        order = sorted(names, key=lambda n: gone[n])
        laps.append({"number": str(lap), "Timings": [{"driverId": n.lower(), "position": str(i + 1), "time": "1:30.000"} for i, n in enumerate(order)]})
    rank = sorted(names, key=lambda n: quick[n])
    clock = lambda v: "%d:%06.3f" % divmod(v, 60)                                # noqa: E731
    results = [{"number": str(10 + names.index(n)), "position": str(i + 1), "positionText": str(i + 1), "grid": str(grid.index(n) + 1), "laps": str(total),
                "Driver": {"driverId": n.lower(), "code": n[:3].upper(), "familyName": n}, "Constructor": {"name": teams[names.index(n) // 2]},
                "FastestLap": {"rank": str(rank.index(n) + 1), "lap": str(quick[n][1]), "Time": {"time": clock(quick[n][0])}}} for i, n in enumerate(order)]
    return results, laps, [{"driverId": n.lower(), "lap": str(q), "stop": str(i + 1)} for n in names for i, q in enumerate(stop[n])]


def sample() -> Optional[Story]:
    from .boards.leaderboard import _match_team, _plain
    return tell(*sample_race(), colour=lambda t: _match_team(t) or render.GREY, plain=_plain, circuit="silverstone")
