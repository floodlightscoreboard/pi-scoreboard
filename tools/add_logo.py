#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Add (or replace) a logo for a competition or team.

    python3 tools/add_logo.py championscup "https://example.com/logo.png"
    python3 tools/add_logo.py championscup ~/Downloads/logo.png
    python3 tools/add_logo.py --team NOR ~/Downloads/saints.png

The first word is the league name used in config.yaml (prem, urc, championscup,
sixnations, epl...). With --team, it's a team abbreviation as shown on the board.

How to get an image address: find the logo in a web browser, right-click it,
choose "Copy image address", and paste it inside quotes as above. PNG or JPG
images work best (SVG files can't be used). A plain white or black background
is removed automatically so the logo sits cleanly on the LEDs.

The running scoreboard picks the new logo up within a minute or so.
"""
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import requests  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from scoreboard.leagues import LEADERBOARDS, LEAGUES  # noqa: E402

OUT_DIR = os.path.join(ROOT, "logos", "override")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux aarch64) pi-scoreboard/1.0"}


def load(src: str) -> Image.Image:
    src = os.path.expanduser(src.strip().strip('"').strip("'"))
    if src.lower().startswith(("http://", "https://")):
        r = requests.get(src, headers=UA, timeout=20)
        r.raise_for_status()
        data = r.content
    else:
        with open(src, "rb") as f:
            data = f.read()
    if data.lstrip()[:5].lower() in (b"<?xml", b"<svg ") or b"<svg" in data[:300].lower():
        sys.exit("That's an SVG image, which can't be used. Look for a PNG or JPG version of the logo.")
    if data.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        sys.exit("That address is a web page, not an image. Right-click the logo itself and choose "
                 "'Copy image address'.")
    try:
        return Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:
        sys.exit("Couldn't read that as an image. Try a PNG or JPG version of the logo.")


def remove_background(img: Image.Image) -> Image.Image:
    """If the logo sits on a solid white/black background, make it transparent."""
    w, h = img.size
    corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    px = img.load()
    for c in corners:
        r, g, b, a = px[c]
        if a < 200:
            continue  # already transparent there
        light = min(r, g, b) > 225
        dark = max(r, g, b) < 30
        if light or dark:
            ImageDraw.floodfill(img, c, (0, 0, 0, 0), thresh=40)
    return img


def main():
    args = sys.argv[1:]
    team = False
    if args and args[0] == "--team":
        team, args = True, args[1:]
    if len(args) != 2 or args[0] in ("-h", "--help"):
        print(__doc__)
        print("League names: " + ", ".join(sorted(list(LEAGUES) + list(LEADERBOARDS))))
        sys.exit(1)
    name, src = args
    if team:
        fname = name.upper() + ".png"
    else:
        key = name.lower()
        if key not in LEAGUES and key not in LEADERBOARDS:
            print("Note: '%s' isn't a built-in league name; saving it anyway (fine for custom leagues "
                  "where the name is the ESPN id)." % key)
        fname = "league_%s.png" % key
    img = remove_background(load(src))
    bbox = img.getbbox()
    if not bbox:
        sys.exit("The image came out empty after removing its background - try a different logo image.")
    img = img.crop(bbox)
    if img.height > 256:  # plenty of detail for a 32-pixel-high panel
        img = img.resize((max(1, img.width * 256 // img.height), 256), getattr(Image, "Resampling", Image).LANCZOS)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, fname)
    img.save(path)
    os.utime(OUT_DIR, None)  # tell the running board to reload logos
    print("Saved %s (%dx%d). The board will use it within a minute." % (path, img.width, img.height))


if __name__ == "__main__":
    main()
