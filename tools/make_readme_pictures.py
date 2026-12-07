#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The README's pictures (docs/images), drawn from test card P (the photo card) as LED dots.

Made-up clubs only (Harbour City, Ironbridge, Riverport Comets...), plain letter badges, no
real crest, name or data source. Run from the repository:

    python3 tools/make_readme_pictures.py

It runs the board offline (no network) on a 128x32 panel without the premium pack.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["SCOREBOARD_NO_PREMIUM"] = "1"
for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
    os.environ[k] = "http://127.0.0.1:9"          # nothing leaves this computer

from PIL import Image, ImageDraw  # noqa: E402

W, H, P = 128, 32, 5            # the panel, and 5 picture dots per LED
GAP, GAP_COLOUR, BACK = 14, (12, 12, 12), (8, 8, 10)

# card P's screens, in order
NAMES = ["scores", "live", "alert", "fulltime", "table", "nfl_scores", "nfl_live", "nfl_touchdown",
         "rugby_live", "rugby_try"]
SINGLES = ["scores", "live", "alert", "fulltime", "table", "nfl_live", "nfl_touchdown"]
SHEET = ["live", "alert", "fulltime", "table", "nfl_live", "nfl_touchdown"]

_dot = Image.new("L", (P, P), 0)
ImageDraw.Draw(_dot).ellipse([0, 0, P - 2, P - 2], fill=255)


def led(img):
    """A frame as the panel looks: round dots on a dark board."""
    mask = Image.new("L", (W * P, H * P), 0)
    for y in range(0, H * P, P):
        for x in range(0, W * P, P):
            mask.paste(_dot, (x, y))
    out = Image.new("RGB", (W * P, H * P), BACK)
    out.paste(img.convert("RGB").resize((W * P, H * P), Image.NEAREST), (0, 0), mask)
    return out


def frames():
    tmp = tempfile.mkdtemp()
    cfg = os.path.join(tmp, "config.yaml")
    with open(cfg, "w") as f:
        f.write("display: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nboards:\n  - {type: clock}\n"
                % os.path.join(tmp, "data"))
    from scoreboard.app import App
    from scoreboard import testcards
    app = App(cfg, preview=True)
    app.ctx.http.override = lambda key: None
    app.ctx.logos.get = lambda *a, **k: None       # plain letter badges, never a real crest
    shots = [img for img, _ in testcards.scene(app, "p").frames(W, H)]
    if len(shots) != len(NAMES):
        raise SystemExit("test card P drew %d screens, expected %d" % (len(shots), len(NAMES)))
    return dict(zip(NAMES, shots))


def main():
    out = os.path.join(ROOT, "docs", "images")
    os.makedirs(out, exist_ok=True)
    shots = {n: led(im) for n, im in frames().items()}
    for n in SINGLES:
        shots[n].save(os.path.join(out, n + ".png"), optimize=True)
    sheet = Image.new("RGB", (W * P, (H * P + GAP) * len(SHEET)), GAP_COLOUR)
    for i, n in enumerate(SHEET):
        sheet.paste(shots[n], (0, i * (H * P + GAP)))
    sheet.save(os.path.join(out, "sheet.png"), optimize=True)
    print("docs/images: %s and sheet.png (%s)" % (", ".join(n + ".png" for n in SINGLES), ", ".join(SHEET)))


if __name__ == "__main__":
    main()
