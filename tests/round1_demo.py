#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline demo of the wishlist's first two rounds (23 Dec 2026): the score in the corner, the results typed out and,
with the pack, the sin bin clock, the turning point, while you slept, deadline day, when you watch, I was there and the
season chart: the Show me samples at set moments. Then What if?, played out with made-up tables.

    python3 tests/round1_demo.py out_dir
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from scoreboard import design, showme  # noqa: E402
from scoreboard.app import App  # noqa: E402

CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
webUI: {enabled: false}
almanac: {catchUpDays: 0}
dataDir: %s
boards:
  - {type: clock}
"""
AT = {
    "cornerScore": (1.0, 2.05, 3.25, 5.5, 6.5, 8.5), "typedResults": (0.8, 2.4, 3.6, 5.5, 8.5, 11.5, 13.0),
    "sinBinClock": (0.2, 2.5, 5.2, 8.5), "turningPoint": (0.6, 2.5, 5.5), "whileYouSlept": (0.5, 2.2, 3.2, 5.0, 8.0),
    "deadlineDay": (1.0, 2.7, 5.0, 6.2, 9.0, 10.5, 12.6, 15.0),
    "whenYouWatch": (0.8, 4.5, 6.5, 9.0, 11.8), "iWasThere": (0.3, 3.0, 4.6, 9.0, 12.5, 14.5, 17.0),
    "seasonChart": (1.0, 3.0, 6.5, 8.5, 11.0, 15.0, 18.0),
}


def what_if():
    """[(name, frames, moments)]: the last four rounds won, the last four lost, and rugby's top four."""
    from scoreboard import premium, showcase
    wf = premium.module("whatif")
    if wf is None:
        return []
    from scoreboard.leagues import LEAGUES
    teams = showcase._world()["teams"][:6]
    ids = [t.abbr for t in teams]

    def table(key, first, points, played, total):
        rows = [{"id": t.abbr, "abbr": t.abbr, "name": t.short_name, "full_name": t.name, "color": t.color, "rank": i + 1, "played": played,
                 "points": p, "won": p // 4, "diff": 30 - 5 * i, "pf": 60} for i, (t, p) in enumerate(zip(teams, points))]
        left = []
        for rd in range(4):
            ring = ids[:1] + [ids[1:][(i + rd) % 5] for i in range(5)]
            left += [{"id": "%d-%d" % (rd, i), "t": first + rd * 604800 + i, "home": ring[i], "away": ring[5 - i]} for i in range(3)]
        return wf.Table(LEAGUES[key], key, teams[1].name, rows, left, total)
    a, b = table("epl", 1.8e9, (84, 78, 76, 60, 50, 40), 34, 38), table("prem", 1.8e9, (60, 52, 50, 48, 47, 30), 14, 18)
    rest = lambda t, v, mine: dict({g["id"]: v for g in t.games}, **mine)                 # noqa: E731
    lost = {k: "A" if v == "H" else "H" for k, v in a.we_win().items()}
    return [("whatIf", wf.frames(a, rest(a, "D", a.we_win())), (0.4, 2.5, 4.6, 6.0, 8.5, 10.0)),
            ("whatIfTakes", wf.frames(a, a.we_win()), (10.0,)), ("whatIfLost", wf.frames(a, rest(a, "D", lost)), (6.0, 10.0)),
            ("whatIfRugby", wf.frames(b, rest(b, "Hh", {})), (6.0, 10.0, 14.0))]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_round1")
    os.makedirs(out, exist_ok=True)
    if (os.environ.get("SCOREBOARD_STYLE") or "floodlight") != "floodlight":
        return                                               # Floodlight pages: Classic has none of them
    cfg = os.path.join(tempfile.mkdtemp(), "c.yaml")
    with open(cfg, "w") as f:
        f.write(CONFIG % os.path.join(os.path.dirname(cfg), "d"))
    app = App(cfg, preview=True)
    app.ctx.recorder.enabled = False
    app.ctx.http.override = lambda k: {}
    design.set_style("floodlight")
    n = 0
    have = showme.keys(app)                                  # fewer on the free board without the pack
    shows = [(k, showme.frames(app, "matchDay." + k), times) for k, times in AT.items() if "matchDay." + k in have] + what_if()
    for key, seq, times in shows:
        at, want = 0.0, list(times)
        for img, secs in seq:
            at += secs
            while want and at > want[0]:
                want.pop(0)
                n += 1
                img.convert("RGB").save(os.path.join(out, "%02d_%s.png" % (n, key)))
        if want:
            raise SystemExit("%s: over before %s" % (key, want))


if __name__ == "__main__":
    main()
