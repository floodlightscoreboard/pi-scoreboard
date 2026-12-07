#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Small-crest badges (scoreboard/badges.py): at 16 dots and below a club gets a shield in its
crest's colours with its initial; bigger sizes keep the real crest; a hand-drawn crest at that
size wins; smallCrests: crest puts the shrunk crest back; no crest at all gets a badge in the
team colour instead of a box.

    python3 tests/badges_test.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image, ImageDraw  # noqa: E402
from scoreboard import badges, style  # noqa: E402
from scoreboard.logos import LogoStore  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


GREEN, GOLD = (0, 120, 70), (220, 170, 40)
crest = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
d = ImageDraw.Draw(crest)
d.ellipse([5, 5, 115, 115], fill=GREEN + (255,))
d.rectangle([45, 20, 75, 100], fill=GOLD + (255,))

tmp = tempfile.mkdtemp()
store = LogoStore(None, os.path.join(tmp, "cache"), os.path.join(tmp, "override"), style="smooth")
store.source = lambda url, league="", abbr="", team_id="": crest if url else None

b = store.get("u", (14, 14), "rugby.prem", "NOR", "25907")
px = set(b.convert("RGBA").tobytes()[i:i + 4] for i in range(0, 14 * 14 * 4, 4))
check("14 dots: a badge, not the shrunk crest (%dx%d)" % b.size, b.size == (14, 14))
fill, key = badges.colours_of(style.logo_colours(crest))
check("...filled with the crest's main colour %s, keyline %s" % (fill, key), bytes(fill + (255,)) in px and bytes(key + (255,)) in px)
check("...with the initial on it", any(p in (bytes((0, 0, 0, 255)), bytes((255, 255, 255, 255))) for p in px))
check("...a shield: transparent corners at the bottom, the top edge solid",
      b.getpixel((0, 13))[3] == 0 and b.getpixel((13, 13))[3] == 0 and b.getpixel((7, 0))[3] == 255)
check("16 dots is still a badge", store.get("u", (16, 16), "rugby.prem", "NOR", "25907").getpixel((8, 0))[3] == 255
      and badges.wanted((16, 16), None))
big = store.get("u", (28, 28), "rugby.prem", "NOR", "25907")
cols = style.logo_colours(crest)
check("28 dots: the real crest as before", big is not None and not badges.wanted((28, 28), None)
      and big.tobytes() != badges.shield(big.size, cols, "NOR").tobytes())
lg = store.get("u", (14, 14), "league", "prem", "")
check("a league logo is never a badge", lg is not None and lg.tobytes() != badges.shield(lg.size, cols, "P").tobytes())
store.set_small("crest")
shrunk = store.get("u", (14, 14), "rugby.prem", "NOR", "25907")
check("smallCrests: crest puts the shrunk crest back", shrunk is not None and shrunk.tobytes() != b.tobytes())
store.set_small("badge")
os.makedirs(store.pixel_dir, exist_ok=True)
hand = Image.new("RGBA", (14, 14), (255, 0, 255, 255))
hand.save(store.pixel_path("rugby.prem", "NOR", "25907", 14, 14))
store.forget()
mine = store.get("u", (14, 14), "rugby.prem", "NOR", "25907")
check("a crest you drew by hand at 14 dots wins", mine.getpixel((7, 7))[:3] == (255, 0, 255))
check("no crest from ESPN: no badge from the store (the caller draws one in the team colour)",
      store.get(None, (14, 14), "rugby.prem", "XYZ", "1") is None)
box = style.logo_box(store, None, 14, 14, "rugby.prem", "XYZ", "1", fallback_text="XYZ", fallback_color=(200, 30, 30))
check("...logo_box draws that badge instead of the square box", box.getpixel((0, 13)) == (0, 0, 0)
      and box.getpixel((7, 2)) != (0, 0, 0))
check("smaller badges keep the shape (9-16 dots)", all(badges.shield((s, s), [GREEN], "N").size == (s, s) for s in range(6, 17)))
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
