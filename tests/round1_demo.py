#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline demo of the wishlist's first round (23 Dec 2026): the score in the corner, the results typed out and, with
the pack, the sin bin clock, the turning point, while you slept and deadline day. The Show me samples at set moments.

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
}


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
    for key, times in AT.items():
        if "matchDay." + key not in showme.keys(app):
            continue                                         # the free board without the pack
        at, want = 0.0, list(times)
        for img, secs in showme.frames(app, "matchDay." + key):
            at += secs
            while want and at > want[0]:
                want.pop(0)
                n += 1
                img.convert("RGB").save(os.path.join(out, "%02d_%s.png" % (n, key)))
        if want:
            raise SystemExit("%s: over before %s" % (key, want))


if __name__ == "__main__":
    main()
