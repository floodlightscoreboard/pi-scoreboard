#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Sofa-critical text at 7 px caps or more (audit section 14, the quality standard).

Every demo board is drawn with each piece of Floodlight text logged (tests/sofa_scan.py). Scores,
minutes and positions are the text that has to be read from the sofa; the 3x5 label face (5 px caps)
is meant for labels. This prints the share of sofa-critical text drawn at 7 px or more and where the
rest is, and fails if sofa-critical text turns up at 5 px anywhere new.

Known places (16 Nov 2026, 79% at 7 px or more): see KNOWN below. Each is a design decision to take,
not an accident: fix one and take it off the list.

    python3 tests/sofa_text_test.py
"""
import collections
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from golden import DEMOS, PACK  # noqa: E402  (the free board's demos; the pack's too when it's installed)
SCORE = re.compile(r"^[+-]?\d{1,3}(\s*[-–]\s*\d{1,3})?$")
MINUTE = re.compile(r"^(\d{1,3}'(\+\d+'?)?|HT|FT|HALF TIME|FULL TIME|[QP]\d \d{1,2}:\d\d|\d{1,2}:\d\d|OT.*|END Q\d)$")
POSITION = re.compile(r"^\d{1,2}(ST|ND|RD|TH)$")
# numbers that aren't scores or match time: shirt numbers, Spotify's track time, the forecast
NOT_SPORT = {"matchcards.py:lineup_page", "others.py:draw", "others.py:weather_days", "others.py:weather_now",
             "showme.py:_corner"}
KNOWN = {
    "tables.py:ladder_frame": "the Ladder's lower row (live margins, W-L) and team codes: allowed on a P4 panel "
                              "(the audit's pitch-aware rule), to change for P3",
    "pulse.py:pulse_frame": "the Pulse's title (FULL TIME) on the label line: a heading, not a reading",
    "pulse.py:draw_caption": "the minutes inside a Pulse caption (\"LEICESTER AHEAD 44'-FT\"): part of the sentence; "
                             "in 5x7 the club names had to shrink to codes (tried 18 Nov 2026)",
    "usshow.py:last_five": "the score under each of the last five NFL results (27-20 in a 23 px column) and the season's "
                           "record in the heading: the big W or L is the reading (23 Dec 2026)",
    **{k: "HALF TIME or FULL TIME on the label line: a heading, not a reading" for k in (
        "story.py:goals_page", "usshow.py:scoring_pages", "usshow.py:drives_page", "usshow.py:race",
        "usshow.py:quarters_page", "highlights.py:results_page", "sweepstake.py:meeting")},
    "rydercup.py:_middle": "the hole each pair has reached, after how they stand (2 UP), which is the reading (23 Dec 2026)",
    "corner.py:strip": "the minute beside your score in the corner: the score is the reading, and the corner has to be small "
                       "enough to find room (23 Dec 2026)",
    # moved to 5x7 on 18 Nov 2026: the live card's bottom line (the words shorten, never the minute), FT on the
    # full-time card, the feed's minute, the Pulse's score, the split screen's minutes and
    # the prediction league's predicted scores
}


def kind(s: str):
    s = s.strip().upper()
    return "score" if SCORE.match(s) else "minute" if MINUTE.match(s) else "position" if POSITION.match(s) else None


def scan(tmp):
    def one(d):
        log = os.path.join(tmp, d + ".jsonl")
        env = dict(os.environ, SCOREBOARD_STYLE="floodlight")
        subprocess.run([sys.executable, os.path.join(HERE, "sofa_scan.py"), d, os.path.join(tmp, d), log],
                       capture_output=True, timeout=900, env=env)
        rows = []
        if os.path.exists(log):
            with open(log, encoding="utf-8") as f:
                for line in f:
                    r = json.loads(line)
                    r["demo"] = d
                    rows.append(r)
        return rows
    with ThreadPoolExecutor(max_workers=4) as ex:
        return [r for rows in ex.map(one, DEMOS) for r in rows]


def main():
    rows = [r for r in scan(tempfile.mkdtemp(prefix="sofa_")) if r["w"] == 128 and r["h"] == 32]
    seen, tot, small = set(), collections.Counter(), collections.Counter()
    where = collections.defaultdict(set)
    for r in rows:
        if r["at"] in NOT_SPORT:
            continue
        k = kind(r["s"])
        if not k:
            continue
        key = (r["demo"], r["at"], r["s"].strip().upper(), r["role"])
        if key in seen:                         # (once per board, not once per animation frame)
            continue
        seen.add(key)
        tot[k] += 1
        if r["role"] == "label":
            small[k] += 1
            where[r["at"]].add(r["s"].strip())
    T, S = sum(tot.values()), sum(small.values())
    ok = T > (200 if PACK else 150)
    print("%d sofa-critical items (scores %d, minutes %d, positions %d): %.1f%% at 7 px or more" % (
        T, tot["score"], tot["minute"], tot["position"], 100.0 * (T - S) / max(1, T)))
    for at, ss in sorted(where.items(), key=lambda x: -len(x[1])):
        new = at not in KNOWN
        ok &= not new
        print("  %s %-28s %3d  %s%s" % ("NEW " if new else "    ", at, len(ss), ", ".join(sorted(ss)[:6]),
                                         "" if new else "  (" + KNOWN[at] + ")"))
    print("all good" if ok else "PROBLEMS")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
