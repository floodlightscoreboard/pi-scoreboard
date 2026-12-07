#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Run one demo with every piece of Floodlight text logged: (role, text, where it was drawn from).

    python3 tests/sofa_scan.py DEMO OUT_DIR LOG.jsonl     (used by sofa_text_test.py)
"""
import json
import os
import runpy
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ.setdefault("SCOREBOARD_STYLE", "floodlight")

from scoreboard import design  # noqa: E402

demo, out, log_path = sys.argv[1], sys.argv[2], sys.argv[3]
log = open(log_path, "w", encoding="utf-8")


def where():
    for fr in reversed(traceback.extract_stack()[:-2]):
        f = fr.filename.replace(os.sep, "/")
        if "/scoreboard/" in f and not f.endswith("/design.py"):
            return "%s:%s" % (f.split("/scoreboard/", 1)[1], fr.name)
    return "?"


def wrap(role):
    f = design.font(role)
    real = f.draw

    def logged(img, xy, s, *a, **k):
        if design.floodlight() and s and str(s).strip():
            log.write(json.dumps({"role": role, "s": str(s), "at": where(), "w": img.width, "h": img.height}) + "\n")
        return real(img, xy, s, *a, **k)
    f.draw = logged


seen = set()
for r in design.ROLES:
    if id(design.font(r)) not in seen:          # (a font shared by two roles is logged under the first)
        seen.add(id(design.font(r)))
        wrap(r)
_pack = os.path.join(ROOT, "premium", "tests", demo + ".py")
sys.argv = [_pack if os.path.exists(_pack) else os.path.join(HERE, demo + ".py"), out]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit:
    pass
log.close()
