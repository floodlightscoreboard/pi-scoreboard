#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The cricket board's pages with made-up matches, for the reference pictures.

    python3 tests/cricket_demo.py [out_dir]
"""
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

import cricket_data as D  # noqa: E402
from scoreboard import cricket as K  # noqa: E402
from scoreboard import cricketcards as C  # noqa: E402
from scoreboard import design  # noqa: E402


def read(pair):
    return K.from_page(pair[1], K.from_list(pair[0], pair[0]["events"][0]))


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "cricket_demo_out"
    os.makedirs(out, exist_ok=True)
    design.set_style("floodlight")
    a, b = read(D.county()), read(D.t20())
    big = [dict(side=0, runs=480, wkts=7, overs=131.2, declared=True), dict(side=1, runs=247, wkts=10, overs=80.1), dict(side=0, runs=189, wkts=4, overs=101.4)]
    c = read(D.match(day=4, innings=big, batters=[("Longfellowe", 104, 150, 5, True), ("Cole", 3, 9, 8, False)], bowler=("Marsh", 3, 102),
                     balls=[D.ball(102, n, s, "Cole", 1, 0, 1, "Marsh", 3) for n, s in enumerate(("1", "WD", "NB", "6", "4", ".", "W"), 1)]))
    tea = read(D.match(status="TEA", day=4, innings=big, batters=[("Hart", 60, 80, 5, True), ("Cole", 3, 9, 8, False)]))
    only = K.from_list(*[D.t20()[0], D.t20()[0]["events"][0]])
    hund = read(D.match(form="hundred", sides=(D.HARB, D.IRON), tour="Coast Hundred", bpo=5, limit=20, batters=[("Hart", 60, 31, 1, True)], bowler=("Reid", 0, 21),
                        innings=[dict(side=0, runs=140, wkts=5, overs=20.0), dict(side=1, runs=118, wkts=5, overs=16.3, target=141)]))
    done = read(D.match(state="post", status="RESULT", winner=0, say="England won by an innings and 47 runs", innings=big[:2]))
    lost = read(D.t20(need=0, left=5, state="post", status="RESULT", winner=1, say="Harbour won by 6 wickets"))
    pre = K.from_list(*[D.match(state="pre", status="SCHEDULED")[0], D.match(state="pre", status="SCHEDULED")[0]["events"][0]])
    was = ("239", "5", "94", "12", "61", "5", "7")
    shots = [C.live(a), C.live(c), C.live(c, 4.5), C.live(tea, 0), C.live(tea, 3.5, "16:00"), C.live(b), C.chase(b), C.chase(only), C.live(only), C.chase(hund), C.live(hund),
             C.old_board(C.tins(a), C.tins(a)), C.old_board(was, C.tins(a), 0.2), C.old_board(was, C.tins(a), 0.5), C.old_board(C.tins(c), C.tins(c)),
             C.coming(pre, datetime(2027, 6, 30, 11, 0), "TODAY", "11:00"), C.coming(pre, datetime(2027, 6, 30, 11, 0), "TOMORROW", "11AM"), C.result(done, 0), C.result(lost, 0)]
    for i, im in enumerate(shots):
        im.save(os.path.join(out, "%02d.png" % i))
    print("wrote %s (%d frames)" % (out, len(shots)))


if __name__ == "__main__":
    main()
