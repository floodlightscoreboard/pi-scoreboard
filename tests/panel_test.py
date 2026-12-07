#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Panel setup (sizes step 1), no panel needed: the picture size for each layout (pixel
mappers and rotation included), the Setup page's Your panel step, the panel test card,
and every board drawing at other sizes without falling over.

    python3 tests/panel_test.py [--quick]      (--quick skips the full board run)
"""
import glob
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from scoreboard import design, setup, testcards  # noqa: E402
from scoreboard.display import Display, PRESETS, apply_preset, logical_size, preset_of  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ---------------------------------------------------------------- sizes
cases = [({"rows": 32, "cols": 128, "chainLength": 1}, (128, 32), "your board: one 128-wide setting"),
         ({"rows": 32, "cols": 64, "chainLength": 2}, (128, 32), "two side by side"),
         ({"rows": 32, "cols": 64, "chainLength": 4, "pixelMapperConfig": "U-mapper"}, (128, 64), "2x2 square"),
         ({"rows": 32, "cols": 64, "chainLength": 2, "pixelMapperConfig": "U-mapper;Rotate:180"}, (64, 64),
          "two stacked, upside down"),
         ({"rows": 64, "cols": 64, "chainLength": 2}, (128, 64), "two 64x64"),
         ({"rows": 32, "cols": 64, "chainLength": 2, "parallel": 2}, (128, 64), "two parallel chains"),
         ({"rows": 32, "cols": 64, "chainLength": 2, "pixelMapperConfig": "Rotate:90"}, (32, 128), "on its side")]
for hw, want, what in cases:
    check("size, %s: %dx%d" % (what, *want), logical_size(hw) == want)
d = Display({"rows": 32, "cols": 64, "chainLength": 4, "pixelMapperConfig": "U-mapper"}, preview_only=True)
check("the display (and the control page's live view) uses the mapped size: 128x64",
      (d.width, d.height) == (128, 64) and d.last_frame.size == (128, 64))
for key, p in PRESETS.items():
    hw = apply_preset({}, key)
    check("preset %s round trip" % key, preset_of(hw) == key)

# ---------------------------------------------------------------- Setup: Your panel
mine = {"display": {"rows": 32, "cols": 128, "chainLength": 1, "hardwareMapping": "adafruit-hat", "gpioSlowdown": 4,
                    "pitchMm": 4}}
st = setup.panel_state(mine)
check("your config is recognised as two side by side, Pi 4, P4", st["preset"] == "2x64x32" and st["pi"] == "pi4" and
      st["pitch"] == 4.0 and st["size"] == "128x32")
check("saving it unchanged writes nothing", setup.panel_changes(mine, {"preset": "2x64x32", "hat": "adafruit-hat",
                                                                       "pi": "pi4", "pitch": 4, "upside": False}) == [])
ch = dict(setup.panel_changes(mine, {"preset": "4x64x32sq", "hat": "adafruit-hat-pwm", "pi": "pi3", "pitch": 3,
                                     "upside": True}))
check("a 2x2 square, upside down, PWM HAT, Pi 3, P3",
      ch[("display", "chainLength")] == 4 and ch[("display", "pixelMapperConfig")] == "U-mapper;Rotate:180" and
      ch[("display", "hardwareMapping")] == "adafruit-hat-pwm" and ch[("display", "gpioSlowdown")] == 2 and
      ch[("display", "pitchMm")] == 3.0)
custom = {"display": {"rows": 16, "cols": 32, "chainLength": 3, "pixelMapperConfig": "Mirror:H"}}
check("a layout of your own is kept; upside down just adds Rotate:180",
      setup.panel_state(custom)["preset"] == "" and
      setup.panel_changes(custom, {"preset": "", "upside": True}) == [(("display", "pixelMapperConfig"),
                                                                       "Mirror:H;Rotate:180")])
for bad in ({"preset": "9x9"}, {"preset": "", "hat": "toaster"}, {"preset": "", "pi": "pi5"},
            {"preset": "", "pitch": 7}):
    try:
        setup.panel_changes(mine, bad)
        check("refused %s" % bad, False)
    except ValueError as e:
        check("refused: %s" % e, True)

# ---------------------------------------------------------------- the panel test card
design.set_style("floodlight")
for (w, h, ph) in ((128, 32, 32), (128, 64, 32), (64, 64, 32), (256, 32, 32)):
    img = testcards.panel_card(w, h, 64, ph)
    n = (w // 64) * (h // ph)
    corners = [img.getpixel((x * 64 + 1, y * ph + 1)) for y in range(h // ph) for x in range(w // 64)]
    check("panel test %dx%d: %d panels, each outlined in its own colour" % (w, h, n),
          img.size == (w, h) and len(set(corners[1:] + [img.getpixel((63, ph - 1))])) >= min(n, 2))

# ---------------------------------------------------------------- every board at other sizes
if "--quick" not in sys.argv:
    run = os.path.join(tempfile.mkdtemp(), "run.py")
    with open(run, "w") as f:
        f.write("import os, sys\nsys.path.insert(0, %r); sys.path.insert(0, %r)\n"
                "os.environ.setdefault('SCOREBOARD_STYLE', 'floodlight')\nimport redesign_demo as rd\n"
                "w, h, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]\n"
                "rd.CONFIG = rd.CONFIG.replace('display: {rows: 32, cols: 128, chainLength: 1}', "
                "'display: {rows: %%d, cols: %%d, chainLength: 1}' %% (h, w))\nsys.argv = ['x', out]\nrd.main()\n"
                % (HERE, ROOT))
    for w, h in ((64, 32), (128, 64)):
        out = tempfile.mkdtemp()
        r = subprocess.run([sys.executable, run, str(w), str(h), out], capture_output=True, text=True, timeout=900)
        boards = len(re.findall(r"frames", r.stdout))
        pngs = glob.glob(os.path.join(out, "*_k0.png"))
        sizes = {Image.open(p).size for p in pngs}
        check("every board draws at %dx%d (%d boards, no errors)" % (w, h, boards),
              r.returncode == 0 and "Traceback" not in r.stderr and boards >= 10)
        bw, bh = (w, h) if h == 32 else (w, 32)          # 128x64: the boards keep 128x32 (zones.py)...
        ok_sizes = {(bw * 4, bh * 4), (w * 4, h * 4)}      # ...or use the whole panel (tall.py)
        check("...at the right size (%dx%d%s)" % (bw, bh, "" if h == 32 else " or %dx%d" % (w, h)),
              all(sz in ok_sizes for sz in sizes))
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
