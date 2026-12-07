# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Redraw every sport's LED player into a folder (the footballer, soccer.json, is kept as drawn in step 5).

    python3 tools/players/draw_all.py scoreboard/static/players
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
for sport in ("rugby", "football", "basketball", "hockey", "baseball", "golf", "racing"):
    subprocess.check_call([sys.executable, os.path.join(HERE, sport + ".py"), os.path.join(out, sport)],
                          cwd=HERE, env=dict(os.environ, NO_PREVIEW=os.environ.get("NO_PREVIEW", "1")))
    print(sport)
