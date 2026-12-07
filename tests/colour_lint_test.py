#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Colour lint (audit section 14, "visual consistency": target 0): colours come from design.py.

Every RGB value written into the board's code outside design.py fails the check. Use a token
for a meaning (design.c("LIVE")...) or, for a colour that is somebody's identity rather than a
meaning (a brand, a sport's convention, a kit, an icon), name it in design.IDENTITY and use
design.ident("NAME").

    python3 tests/colour_lint_test.py

Not checked: design.py itself, render.py and style.py (the Classic style's palette, kept as it
was), colours.py and celebrate.py (club colours and celebration themes: data, keyed by club),
the calibration test cards, the crest tools and crisp.py, and the vendored QR library. Black
(0, 0, 0) is the canvas, so it's always allowed.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKIP = ("scoreboard/vendor/", "scoreboard/design.py", "scoreboard/render.py", "scoreboard/style.py",
        "scoreboard/colours.py", "scoreboard/celebrate.py", "scoreboard/testcards.py", "scoreboard/crest_tools.py",
        "scoreboard/crisp.py", "premium/scoreboard/fullcelebrate.py")      # (the celebrations: club art)
RGB = re.compile(r"(?<![\w.])(range\s*)?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)")


def scan() -> list:
    found = []
    walks = [os.walk(os.path.join(ROOT, "scoreboard"))]
    if os.path.isdir(os.path.join(ROOT, "premium", "scoreboard")):        # the premium pack, when it's here
        walks.append(os.walk(os.path.join(ROOT, "premium", "scoreboard")))
    for root, _, files in (w for walk in walks for w in walk):
        for f in sorted(files):
            if not f.endswith(".py"):
                continue
            path = os.path.relpath(os.path.join(root, f), ROOT).replace(os.sep, "/")
            if path.startswith(SKIP):
                continue
            with open(os.path.join(root, f), encoding="utf-8") as fh:
                for n, line in enumerate(fh, 1):
                    code = line.split("#")[0]
                    for m in RGB.finditer(code):
                        if m.group(1):
                            continue                         # range(8, 30, 4) isn't a colour
                        v = tuple(int(x) for x in m.groups()[1:])
                        if max(v) > 255 or v == (0, 0, 0):
                            continue
                        found.append("%s:%d %s" % (path, n, v))
    return found


def main():
    got = scan()
    for k in got:
        print("FAIL colour outside design.py: %s - use a token, or name it in design.IDENTITY" % k)
    print(("ok   " if not got else "FAIL ") + "%d colour values outside design.py (target 0)" % len(got))
    print("all good" if not got else "PROBLEMS")
    return 0 if not got else 1


if __name__ == "__main__":
    sys.exit(main())
