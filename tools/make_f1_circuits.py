# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Boils F1DB's circuit outlines down to scoreboard/art/circuits.json, on a computer: the board only draws them.

    git clone --depth 1 https://github.com/f1db/f1db /somewhere/f1db
    python3 tools/make_f1_circuits.py /somewhere/f1db          # needs pyyaml and svgelements

Every circuit raced on since 2018 or on a calendar already in F1DB, in its latest layout: 160 points at equal distances the way the
cars go, from a little way down the longest straight. Circuits are found by where they are (Jolpica gives a latitude and longitude
too), so nobody has to keep a list of what each site calls them.

F1DB (https://github.com/f1db/f1db) is CC BY 4.0. It's changed here: resampled, scaled and turned the way the cars go."""
import glob
import json
import math
import os
import re
import sys

import yaml
from svgelements import Path

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scoreboard", "art", "circuits.json")
N, SINCE = 160, 2018
CREDIT = "Circuits: F1DB (https://github.com/f1db/f1db), CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Resampled and scaled."
CROSSES = {"suzuka"}                # a figure of eight has no inside, so its direction is checked by eye


def ground(c) -> str:
    """What's beside the road: a town, sand or grass."""
    if c["type"] == "STREET":
        return "street"
    return "sand" if c["countryId"] in ("bahrain", "qatar", "saudi-arabia", "united-arab-emirates") else "grass"


def read(p):
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def outline(svg: str):
    """The path as many points, evenly spaced."""
    with open(svg, encoding="utf-8") as f:
        p = Path(re.search(r' d="([^"]+)"', f.read()).group(1))
    raw = [p.point(i / 1500.0) for i in range(1500)]
    return even([(q.x, q.y) for q in raw], 640)


def even(pts, n):
    ring = pts + pts[:1]
    at = [0.0]
    for a, b in zip(ring, ring[1:]):
        at.append(at[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    out, k = [], 0
    for i in range(n):
        d = at[-1] * i / n
        while at[k + 1] < d:
            k += 1
        f = (d - at[k]) / ((at[k + 1] - at[k]) or 1.0)
        out.append((ring[k][0] + (ring[k + 1][0] - ring[k][0]) * f, ring[k][1] + (ring[k + 1][1] - ring[k][1]) * f))
    return out


def area(pts):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


def straight(pts):
    """Where the longest straight starts, and how long it is, in points."""
    n = len(pts)
    way = [math.atan2(pts[(i + 4) % n][1] - pts[i][1], pts[(i + 4) % n][0] - pts[i][0]) for i in range(n)]
    best = (0, 0)
    for i in range(n):
        k = 1
        while k < n // 2 and abs(math.remainder(way[(i + k) % n] - way[i], math.tau)) < 0.12:
            k += 1
        best = max(best, (k, -i))
    return -best[1], best[0]


def main(f1db):
    data = os.path.join(f1db, "src", "data")
    used = {}
    for p in sorted(glob.glob(os.path.join(data, "seasons", "*", "races", "*", "race.yml"))):
        if int(p.split(os.sep)[-4]) >= SINCE:
            r = read(p)
            used[r["circuitId"]] = r["circuitLayoutId"]         # the latest one wins
    out = {}
    for cid, layout in sorted(used.items()):
        c = read(os.path.join(data, "circuits", cid + ".yml"))
        svg = os.path.join(f1db, "src", "assets", "circuits", "white", layout + ".svg")
        if not os.path.exists(svg):
            print("no outline for", layout)
            continue
        pts = outline(svg)
        clockwise = c["direction"] == "CLOCKWISE"
        turn = (area(pts) > 0) != clockwise                    # (down the screen is up the numbers, so clockwise is positive)
        if cid in CROSSES:
            turn = False
        if turn:
            pts.reverse()
        i, k = straight(pts)
        i = (i + k // 4) % len(pts)
        pts = even(pts[i:] + pts[:i], N)
        x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
        s = 1000.0 / max(max(p[0] for p in pts) - x0, max(p[1] for p in pts) - y0)
        out[cid] = {"name": c["name"], "full": c["fullName"], "place": c["placeName"], "country": c["countryId"], "at": [round(float(c["latitude"]), 3), round(float(c["longitude"]), 3)],
                    "ground": ground(c), "km": next((float(x["length"]) for x in c["layouts"] if x["id"] == layout), float(c["length"])), "line": [v for p in pts for v in (round((p[0] - x0) * s), round((p[1] - y0) * s))]}
    with open(OUT, "w", encoding="utf-8") as f:
        f.write('{"credit": %s, "circuits": {\n' % json.dumps(CREDIT))
        f.write(",\n".join("%s: %s" % (json.dumps(k), json.dumps(v, ensure_ascii=False, separators=(",", ":"))) for k, v in out.items()))
        f.write("\n}}\n")
    print("%d circuits, %d KB" % (len(out), os.path.getsize(OUT) // 1024))


if __name__ == "__main__":
    main(sys.argv[1])
