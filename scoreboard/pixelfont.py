# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Hand-drawn capital fonts used by the redesigned boards.

The classic 4x6 BDF font is hard to read on the panels (its capitals are
squeezed and uneven). These are the same crisp letter shapes as the design
mock-ups: a 3x5 font for small labels and a 5x7 font for names and data,
each with a clear 1-LED gap between letters. Same interface as BDFFont.
"""
from __future__ import annotations

import unicodedata
from typing import Dict, Tuple

from PIL import Image

_F5 = {
    "A": ".###. #...# #...# ##### #...# #...# #...#", "B": "####. #...# #...# ####. #...# #...# ####.",
    "C": ".###. #...# #.... #.... #.... #...# .###.", "D": "####. #...# #...# #...# #...# #...# ####.",
    "E": "##### #.... #.... ####. #.... #.... #####", "F": "##### #.... #.... ####. #.... #.... #....",
    "G": ".###. #...# #.... #.### #...# #...# .####", "H": "#...# #...# #...# ##### #...# #...# #...#",
    "I": "### .#. .#. .#. .#. .#. ###", "J": "..### ...#. ...#. ...#. ...#. #..#. .##..",
    "K": "#...# #..#. #.#.. ##... #.#.. #..#. #...#", "L": "#.... #.... #.... #.... #.... #.... #####",
    "M": "#...# ##.## #.#.# #.#.# #...# #...# #...#", "N": "#...# #...# ##..# #.#.# #..## #...# #...#",
    "O": ".###. #...# #...# #...# #...# #...# .###.", "P": "####. #...# #...# ####. #.... #.... #....",
    "Q": ".###. #...# #...# #...# #.#.# #..#. .##.#", "R": "####. #...# #...# ####. #.#.. #..#. #...#",
    "S": ".#### #.... #.... .###. ....# ....# ####.", "T": "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    "U": "#...# #...# #...# #...# #...# #...# .###.", "V": "#...# #...# #...# #...# #...# .#.#. ..#..",
    "W": "#...# #...# #...# #.#.# #.#.# #.#.# .#.#.", "X": "#...# #...# .#.#. ..#.. .#.#. #...# #...#",
    "Y": "#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..", "Z": "##### ....# ...#. ..#.. .#... #.... #####",
    "0": ".###. #...# #..## #.#.# ##..# #...# .###.", "1": "..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.",
    "2": ".###. #...# ....# ...#. ..#.. .#... #####", "3": "####. ....# ....# .###. ....# ....# ####.",
    "4": "...#. ..##. .#.#. #..#. ##### ...#. ...#.", "5": "##### #.... ####. ....# ....# #...# .###.",
    "6": "..##. .#... #.... ####. #...# #...# .###.", "7": "##### ....# ...#. ..#.. .#... .#... .#...",
    "8": ".###. #...# #...# .###. #...# #...# .###.", "9": ".###. #...# #...# .#### ....# ...#. .##..",
    ":": ". # # . # # .", "-": "... ... ... ### ... ... ...", ".": ". . . . . . #", ",": ".. .. .. .. .. .# #.",
    "'": "# # . . . . .", "!": "# # # # # . #", "?": ".###. #...# ....# ...#. ..#.. ..... ..#..",
    "/": "....# ....# ...#. ..#.. .#... #.... #....", "+": "..... ..#.. ..#.. ##### ..#.. ..#.. .....",
    "%": "##..# ##..# ...#. ..#.. .#... #..## #..##", "&": ".##.. #..#. #.#.. .#... #.#.# #..#. .##.#",
    "°": ".#. #.# .#. ... ... ... ...", "·": ". . . # . . .", "(": ".# #. #. #. #. #. .#",
    ")": "#. .# .# .# .# .# #.", "#": ".#.#. .#.#. ##### .#.#. ##### .#.#. .#.#.", '"': "#.# #.# ... ... ... ... ...",
    "=": "... ... ### ... ### ... ...", "*": "..... #.#.# .###. ##### .###. #.#.# .....", "_": "... ... ... ... ... ... ###",
    "$": "..#.. .#### #.#.. .###. ..#.# ####. ..#..", "£": "..##. .#..# .#... ###.. .#... .#... #####",
    "@": ".###. #...# #.### #.#.# #.### #.... .####", ";": ". . # . # # .", "<": "...# ..#. .#.. #... .#.. ..#. ...#",
    ">": "#... .#.. ..#. ...# ..#. .#.. #...", "|": "# # # # # # #", "▲": "..... ..... ..#.. .###. ##### ..... .....",
    "▼": "..... ..... ##### .###. ..#.. ..... .....",
}
_F3 = {
    "A": "### #.# ### #.# #.#", "B": "##. #.# ##. #.# ##.", "C": "### #.. #.. #.. ###", "D": "##. #.# #.# #.# ##.",
    "E": "### #.. ##. #.. ###", "F": "### #.. ##. #.. #..", "G": "### #.. #.# #.# ###", "H": "#.# #.# ### #.# #.#",
    "I": "### .#. .#. .#. ###", "J": "..# ..# ..# #.# ###", "K": "#.# #.# ##. #.# #.#", "L": "#.. #.. #.. #.. ###",
    "M": "#...# ##.## #.#.# #...# #...#", "N": "#..# ##.# #.## #..# #..#", "O": "### #.# #.# #.# ###",
    "P": "### #.# ### #.. #..", "Q": "### #.# #.# ### ..#", "R": "### #.# ##. #.# #.#", "S": "### #.. ### ..# ###",
    "T": "### .#. .#. .#. .#.", "U": "#.# #.# #.# #.# ###", "V": "#.# #.# #.# #.# .#.", "W": "#...# #...# #.#.# ##.## #...#",
    "X": "#.# #.# .#. #.# #.#", "Y": "#.# #.# ### .#. .#.", "Z": "### ..# .#. #.. ###",
    "0": "### #.# #.# #.# ###", "1": ".#. ##. .#. .#. ###", "2": "### ..# ### #.. ###", "3": "### ..# ### ..# ###",
    "4": "#.# #.# ### ..# ..#", "5": "### #.. ### ..# ###", "6": "### #.. ### #.# ###", "7": "### ..# ..# ..# ..#",
    "8": "### #.# ### #.# ###", "9": "### #.# ### ..# ###",
    ":": ". # . # .", "-": "... ... ### ... ...", ".": ". . . . #", ",": ". . . # #", "'": "# # . . .",
    "/": "..# ..# .#. #.. #..", "+": "... .#. ### .#. ...", "%": "#.# ..# .#. #.. #.#", "°": "## ## .. .. ..",
    "▲": "... .#. ### ... ...", "▼": "... ### .#. ... ...", "!": "# # # . #", "·": ". . # . .", "&": ".#. #.# .#. #.# .##",
    "?": "### ..# .## ... .#.", "(": ".# #. #. #. .#", ")": "#. .# .# .# #.", "#": "#.# ### #.# ### #.#",
    "$": ".## ##. .#. .## ##.", "£": ".## .#. ### .#. ###", '"': "#.# #.# ... ... ...", "=": "... ### ... ### ...",
    "*": "#.# .#. #.# ... ...", "_": "... ... ... ... ###", ";": ". # . # #", "|": "# # # # #",
}


def _plain(text: str) -> str:
    """Upper case, accents removed (Ødegaard -> ODEGAARD), smart quotes straightened."""
    text = text.replace("’", "'").replace("‘", "'").replace("–", "-").replace("—", "-") \
        .replace("“", '"').replace("”", '"').replace("…", "...").replace("Ø", "O").replace("ø", "o") \
        .replace("ß", "SS").replace("Æ", "AE").replace("æ", "ae").replace("Ł", "L").replace("ł", "l")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return text.upper()


class PixelFont:
    """bold=True thickens every vertical stroke to 2 LEDs (reads far better on
    the panels); scale=2 doubles everything (big clock digits)."""

    def __init__(self, name: str, glyphs: Dict[str, str], ascent: int, descent: int, space: int,
                 bold: bool = False, scale: int = 1):
        self.name = name
        self.scale, self.bold = scale, bold
        self.ascent, self.descent = ascent * scale, descent * scale
        self.height = self.ascent + self.descent
        self.space = (space + (1 if bold else 0)) * scale
        self.gap = scale
        self._masks: Dict[str, Tuple[int, Image.Image]] = {}
        self._rows = {}
        for k, v in glyphs.items():
            rows = v.split(" ")
            if bold:
                rows = ["".join("#" if (c == "#" or (i and r[i - 1] == "#")) else "." for i, c in enumerate(r + "."))
                        for r in rows]
            self._rows[k] = rows

    def _glyph(self, ch: str):
        if ch == " ":
            return self.space, None
        if ch not in self._rows:
            ch = "?"
        g = self._masks.get(ch)
        if g is None:
            rows = self._rows[ch]
            w = len(rows[0])
            m = Image.new("L", (w, len(rows)), 0)
            for y, r in enumerate(rows):
                for x, c in enumerate(r):
                    if c == "#":
                        m.putpixel((x, y), 255)
            if self.scale > 1:
                m = m.resize((w * self.scale, len(rows) * self.scale), Image.NEAREST)
                w *= self.scale
            g = (w, m)
            self._masks[ch] = g
        return g

    def width(self, text: str, spacing: int = 0) -> int:
        text = _plain(text)
        if not text:
            return 0
        return sum(self._glyph(c)[0] for c in text) + (self.gap + spacing) * (len(text) - 1)

    def draw(self, img: Image.Image, xy, text: str, color, spacing: int = 0) -> int:
        """(x, y) is the top-left of the line box. Returns the x after the last letter."""
        text = _plain(text)
        color = tuple(color)
        if img.mode == "RGBA" and len(color) == 3:
            color = color + (255,)
        elif img.mode == "RGB" and len(color) == 4:
            color = color[:3]
        x, y = xy
        for i, ch in enumerate(text):
            w, m = self._glyph(ch)
            if m is not None:
                h = m.height
                img.paste(color, (x, y + self.ascent - h, x + w, y + self.ascent), m)
            x += w + self.gap + spacing
        return x - self.gap - spacing + 1 if text else x

    def render(self, text: str, color, spacing: int = 0, pad: int = 0) -> Image.Image:
        w = self.width(text, spacing) + pad * 2
        img = Image.new("RGBA", (max(1, w), self.height), (0, 0, 0, 0))
        self.draw(img, (pad, 0), text, color, spacing)
        return img


FONTS = {
    "pix3x5": PixelFont("pix3x5", _F3, 5, 1, 2),
    "pix5x7": PixelFont("pix5x7", _F5, 7, 1, 3),
    "pix5x7b": PixelFont("pix5x7b", _F5, 7, 1, 3, bold=True),     # bold
    "pix5x7x2": PixelFont("pix5x7x2", _F5, 7, 0, 3, scale=2),     # big chunky digits (clock)
}

from .pixelfont_extra import EXTRA  # noqa: E402

for _n, _v in EXTRA.items():
    FONTS[_n] = PixelFont(_n, _v["glyphs"], _v["asc"], _v["desc"], 3 if _n == "ps2p" else 2)
