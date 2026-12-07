#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Run one of the offline demos at another panel size (for the golden pictures of the
compact family and for checking other sizes by eye).

    python3 tests/size_demo.py redesign_demo 64x32 out_dir [only...]
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
if os.path.isdir(os.path.join(os.path.dirname(HERE), "premium", "tests")):
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "premium", "tests"))     # the pack's demos

USUAL = "display: {rows: 32, cols: 128, chainLength: 1}"


def main():
    name, size, out = sys.argv[1], sys.argv[2], sys.argv[3]
    w, h = (int(v) for v in size.lower().split("x"))
    mod = importlib.import_module(name)
    if USUAL not in mod.CONFIG:
        raise SystemExit("%s has no panel size to change" % name)
    mod.CONFIG = mod.CONFIG.replace(USUAL, "display: {rows: %d, cols: %d, chainLength: 1}" % (h, w))
    sys.argv = [name, out] + sys.argv[4:]
    mod.main()


if __name__ == "__main__":
    main()
