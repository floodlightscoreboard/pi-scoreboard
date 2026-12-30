#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""How the race was won, with a made-up race, and the weekend a page a day, for the reference pictures.

    python3 tests/f1_demo.py [out_dir]
"""
import os
import sys
from datetime import datetime, timezone
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

from scoreboard import design, f1story, f1weekend            # noqa: E402


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "f1_demo_out"
    os.makedirs(out, exist_ok=True)
    design.set_style("floodlight")
    s = f1story.sample()
    shots = [draw(t) for (draw, _, _), at in zip(f1story.pages(s), ((3.0, 9.0, 17.0), (1.4, 5.0), (0.9, 3.5), (1.2, 4.0), (2.0, 7.0))) for t in at]
    z = lambda d, h, m=0: {"date": "2027-07-%02d" % d, "time": "%02d:%02d:00Z" % (h, m)}                 # noqa: E731
    race = dict(z(4, 14), raceName="British Grand Prix", FirstPractice=z(2, 11, 30), Qualifying=z(3, 15))
    for more, now in ((dict(SprintQualifying=z(2, 15, 30), Sprint=z(3, 11)), (2, 12)), (dict(SecondPractice=z(2, 15), ThirdPractice=z(3, 10, 30)), (3, 14))):
        at = datetime(2027, 7, *now, tzinfo=timezone.utc)
        wk = f1weekend.F1Weekend(NS(clock=NS(now=lambda t=at: t, local=lambda t: t), http=NS()))
        shots += wk.session_frames(dict(race, **more))
    for i, im in enumerate(shots):
        im.convert("RGB").save(os.path.join(out, "%02d.png" % i))
    print("wrote %s (%d frames)" % (out, len(shots)))


if __name__ == "__main__":
    main()
