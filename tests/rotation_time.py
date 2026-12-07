#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""How long one time round the boards takes, with the calmer rotation (strategy
step 1.6) and without it, on the redesign demo's boards.

    python3 tests/rotation_time.py [out_dir]

Averages four rotations (news and tables take turns), on a Saturday afternoon
and a Wednesday evening.
"""
import os
import sys
import tempfile
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import redesign_demo as rd  # noqa: E402
from scoreboard.app import App  # noqa: E402

ALL = "rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, fplWeekends: false, stocksMarketHours: false, reportTimes: 0, fplLeaguesTakeTurns: false}"


def seconds(app, rotations=4):
    import scoreboard.scenes as scn
    scn.time = rd.FakeTime
    W, H = app.display.width, app.display.height
    total = 0.0
    per = {}
    for r in range(rotations):
        app.ctx.rotation = r
        for b in app.boards:
            if b.kind == "spotify" or not b.active():
                continue
            t = 0.0
            for sc in b.safe_scenes():
                for _img, d in sc.frames(W, H):
                    t += d
                    rd.FakeTime.t += d
            per[b.name] = per.get(b.name, 0.0) + t / rotations
            total += t
    return total / rotations, per


def run(cfg_text, when):
    out = tempfile.mkdtemp()
    cfg = os.path.join(out, "_cfg.yaml")
    with open(cfg, "w") as f:
        f.write(cfg_text % os.path.join(out, "_data"))
    app = App(cfg, preview=True)
    app.ctx.http.override = rd.override
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(when.replace(tzinfo=ZoneInfo("Europe/London")))
    return seconds(app)


def main():
    calm_cfg = rd.CONFIG.replace(ALL, "# rotation: defaults (the calmer rotation)")
    assert calm_cfg != rd.CONFIG
    for label, when in (("Saturday 12:40", datetime(2026, 10, 24, 12, 40)),
                        ("Wednesday 19:30", datetime(2026, 10, 28, 19, 30))):
        before, pb = run(rd.CONFIG, when)
        after, pa = run(calm_cfg, when)
        print("%s: %.0f s before, %.0f s after (%.0f%% shorter)" % (label, before, after, 100 * (1 - after / before)))
        for name in pb:
            print("   %-24s %5.1f -> %5.1f" % (name, pb[name], pa.get(name, 0.0)))


if __name__ == "__main__":
    main()
