# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Colour calibration for the LED panel, and the team colours used in tables.

Panel calibration (display: in config.yaml, or the control page's Colours page):
    gamma: 1.0        # 1.0 = as before; ~1.6-2.2 deepens mid-tones (claret, navy, brown)
    redLevel: 100     # white balance, % per colour - lower blue if white looks blue
    greenLevel: 100
    blueLevel: 100

It's applied as the very last step before the LEDs, so every board, crest and
GIF gets the same correction; the control page's live view shows the colours as
designed. Team colours that are still wrong for a club can be set exactly on the
Colours page (saved under teamColours in config.yaml).
"""
from __future__ import annotations

import json
import os
import threading
from typing import Dict, List, Optional

from PIL import Image

from . import render, style
from .scenes import Static

# swatches for the test card: colours that LEDs commonly get wrong
SWATCHES = [("CLA", (122, 38, 58)), ("NAV", (19, 34, 87)), ("SKY", (108, 171, 221)), ("GLD", (230, 180, 30)),
            ("ORG", (255, 120, 0)), ("BRN", (120, 70, 30)), ("GRN", (0, 110, 50)), ("PUR", (110, 40, 160))]


def lut(gamma: float = 1.0, red: int = 100, green: int = 100, blue: int = 100,
        lift: float = 1.0) -> Optional[List[int]]:
    """A 768-entry table for Image.point, or None when nothing changes.

    `lift` below 1.0 is the night lift: it raises dim values (labels, rules, grey
    text) so they don't sink out of sight at night brightness. Black stays black."""
    gamma = max(0.5, min(3.0, float(gamma or 1.0)))
    lift = max(0.5, min(1.0, float(lift or 1.0)))
    levels = [max(10, min(100, int(v or 100))) / 100.0 for v in (red, green, blue)]
    exp = gamma * lift
    if abs(exp - 1.0) < 0.01 and all(v >= 0.999 for v in levels):
        return None
    out: List[int] = []
    for k in levels:
        out += [int(round(255 * ((i / 255.0) ** exp) * k)) for i in range(256)]
    return out


def settings_from(hw: dict) -> dict:
    def num(key, default, cast):
        try:
            return cast(hw.get(key, default))
        except (TypeError, ValueError):
            return default
    return {"gamma": num("gamma", 1.0, float), "red": num("redLevel", 100, int),
            "green": num("greenLevel", 100, int), "blue": num("blueLevel", 100, int)}


def test_card(W: int, H: int) -> Image.Image:
    """Grey steps (should look evenly spaced, the darkest just visible), pure
    colours (white should look white, not blue or pink), and kit colours LEDs
    often get wrong."""
    img = render.canvas(W, H)
    n = 8
    sw = W // n
    for i in range(n):
        v = int(round(255 * (i + 1) / n))
        img.paste((v, v, v), (i * sw, 0, (i + 1) * sw - 1, 9))
    bars = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (0, 255, 255), (255, 0, 255), (255, 255, 0), (255, 255, 255),
            (255, 255, 255)]
    for i, c in enumerate(bars):
        img.paste(c, (i * sw, 11, (i + 1) * sw - 1, 17))
    fl = style.label_font()
    for i, (name, c) in enumerate(SWATCHES):
        img.paste(c, (i * sw, 19, (i + 1) * sw - 1, 25))
        render.text_centered(img, 26, name, fl, render.GREY, i * sw, (i + 1) * sw)
    return img


def test_scene(W: int, H: int, seconds: float = 60.0):
    return Static(test_card(W, H), seconds)


def kit_card(W: int, H: int, name: str, cols, league: str = "") -> Image.Image:
    """A club's colours as they'll look: a table row, plus big stripes."""
    img = render.canvas(W, H)
    fl, fd = style.label_font(), style.data_font()
    style.band(img, 0, 7, style.AMBER, 0.35)
    fl.draw(img, (2, 1), (league or "TABLE").upper(), render.WHITE)
    render.text_right(img, 1, "COLOUR CHECK", fl, render.WHITE, W - 2)
    style.colour_bar(img, 12, 9, 7, cols)
    render.text_right(img, 9, "1", fl, render.GREY, 10)
    fd.draw(img, (17, 9), style.clip(name.upper(), fd, 80), render.WHITE)
    render.text_right(img, 9, "24", fl, render.WHITE, W - 2)
    x = 2
    w = (W - 4) // max(1, len(cols))
    for c in cols:
        img.paste(c, (x, 18, x + w - 2, H - 1))
        x += w
    return img


class KitRegistry:
    """The clubs seen in league tables, with the colours used and where they came
    from - for the Colours page."""

    def __init__(self, data_dir: str):
        self.path = os.path.join(data_dir, "kits_seen.json")
        self.lock = threading.Lock()
        self.seen: Dict[str, dict] = {}
        from . import statefile as sf
        self.seen = sf.dicts(sf.read(self.path))

    def note(self, sport: str, league: str, full: str, name: str, abbr: str, cols, src: str):
        key = "%s|%s" % (sport, full)
        entry = {"sport": sport, "league": league, "full": full, "name": name, "abbr": abbr,
                 "colours": ["#%02x%02x%02x" % tuple(c) for c in cols], "source": src}
        with self.lock:
            if self.seen.get(key) == entry:
                return
            self.seen[key] = entry
            try:
                tmp = self.path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self.seen, f)
                os.replace(tmp, self.path)
            except OSError:
                pass

    def listing(self) -> List[dict]:
        with self.lock:
            items = [dict(v, key=k) for k, v in self.seen.items()]
        items.sort(key=lambda e: (e["sport"], e["league"], e["full"]))
        for e in items:
            e["shirt"] = style.shirt_for(e.get("full", "")) or ""
        return items


def smoothness_scene(W: int, H: int, seconds: float = 30.0):
    """A test for flicker and smooth movement: text gliding one dot at a time, a
    bar sweeping across, and a fine checkerboard that shows shimmer or ghosting.
    Steady movement with no jumps = the Pi keeps up; banding or shimmer in a phone
    photo = try the Steady or Phone photos panel mode."""
    from .scenes import Live
    fd = style.data_font()
    msg = "SMOOTHNESS TEST  ·  STEADY MOVEMENT, NO JUMPS  ·  "
    strip = render.text_strip([(msg, render.WHITE)], fd, 9)
    sw = strip.width
    checker = render.canvas(24, 12)
    px = checker.load()
    for y in range(12):
        for x in range(24):
            if (x + y) % 2 == 0:
                px[x, y] = (255, 255, 255)

    def draw(t):
        img = render.canvas(W, H)
        off = int(t * 40) % sw                     # 40 dots a second, one dot per step
        for k in (0, 1):
            img.paste(strip, (k * sw - off, 1))
        x = int(t * 40) % (W + 8) - 4              # a bar sweeping across
        img.paste(style.AMBER, (max(0, x), 12, max(0, min(W, x + 3)), 19))
        img.paste(checker, (2, 20))
        for i in range(8):                         # grey steps for shimmer in dark shades
            v = 8 + i * 12
            img.paste((v, v, v), (30 + i * 12, 22, 41 + i * 12, 30))
        render.text_right(img, 22, "%2ds" % max(0, int(seconds - t)), style.label_font(), render.GREY, W - 2)
        return img
    return Live(draw, seconds, 0.025)
