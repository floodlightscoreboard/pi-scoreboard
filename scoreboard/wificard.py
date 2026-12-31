# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""What the panel shows while the board finds its way on to a Wi-Fi (W165, wifi.py):

    LOOKING FOR WI-FI     just started, nothing it knows has answered yet
    SET UP WI-FI          its own hotspot is up: a code that joins a phone to it, then the name and password
    PHONE JOINED          one has: a code that opens the page, for a phone that didn't open it itself
    JOINING               the network that was picked, by name
    CONNECTED             and then the control page's new address, with its code
    WRONG PASSWORD ...    what went wrong; the hotspot is on its way back

Drawn at 128x32 and up, with a compact version for a single 64x32 panel. Nothing here talks to the network.
"""
from __future__ import annotations

from typing import Optional

from PIL import Image

from . import design, qr, render
from .design import c, text, text_centre
from .scenes import Scene

QR_SECS, NAME_SECS = 16.0, 8.0            # the hotspot's code, then its name and password to type

# The Wi-Fi sign: the dot, then one arc at a time. A small one for a 64x32 panel, a bigger one beside words
_SMALL = ("....333333333....",
          "..3333.....3333..",
          ".33...........33.",
          "3....2222222....3",
          "...2222...2222...",
          "..22.........22..",
          "......11111......",
          ".....111.111.....",
          ".....1.....1.....",
          ".......000.......",
          ".......000.......",
          ".......000.......")
_BIG = (".......33333333333.......",
        "....33333333333333333....",
        "..3333333.......3333333..",
        ".3333...............3333.",
        "333...................333",
        ".3......222222222......3.",
        "......2222222222222......",
        "....22222.......22222....",
        "....222...........222....",
        ".....2.............2.....",
        ".........1111111.........",
        "........111111111........",
        ".......111.....111.......",
        "........1.......1........",
        "...........000...........",
        "..........00000..........",
        "..........00000..........",
        "...........000...........")

# What went wrong: (the big line, the line under it)
PROBLEMS = {
    "password": ("WRONG PASSWORD", "TRY AGAIN ON YOUR PHONE"),
    "refused": ("COULDN'T JOIN", "CHECK THE PASSWORD"),
    "gone": ("CAN'T SEE IT", "MOVE CLOSER, OR PICK ANOTHER"),
    "address": ("NO ANSWER", "THE ROUTER GAVE NO ADDRESS"),
    "failed": ("COULDN'T JOIN", "TRY AGAIN ON YOUR PHONE"),
}


def clean(name: str) -> str:
    """A network's name in letters the panel has."""
    s = "".join(ch if " " <= ch <= "~" else "?" for ch in str(name or "").upper()).strip()
    return s or "THAT WI-FI"


def sign(img, x: int, y: int, lit: int, col, dim=None, crossed: bool = False, big: bool = True):
    """The Wi-Fi sign with the dot and `lit` arcs on, the rest dim (or left out)."""
    px, dots = img.load(), _BIG if big else _SMALL
    for dy, line in enumerate(dots):
        for dx, ch in enumerate(line):
            if ch in ". ":
                continue
            on = int(ch) <= lit
            if (on or dim) and 0 <= x + dx < img.width and 0 <= y + dy < img.height:
                px[x + dx, y + dy] = col if on else dim
    if crossed:                                      # a red stroke across it, with a dark edge so it reads
        for i in range(len(dots)):
            for dx, cc in ((0, render.BLACK), (1, c("AGAINST")), (2, c("AGAINST")), (3, render.BLACK)):
                xx, yy = x + (len(dots[0]) - len(dots)) // 2 - 1 + dx + i, y + i
                if 0 <= xx < img.width and 0 <= yy < img.height:
                    px[xx, yy] = cc


def _words_x(W: int) -> int:
    """Where the words start beside the big sign."""
    return 4 + len(_BIG[0]) + 7


def _role(s: str, room: int, roles=("data_bold", "data", "label")) -> str:
    """The biggest of the lettering sizes that takes the whole of it."""
    return next((r for r in roles if design.font(r).width(s) <= room), roles[-1])


def _small_sign(img, W: int, top: int, *a, **k):
    sign(img, (W - len(_SMALL[0])) // 2, top + 2, *a, big=False, **k)


def looking(W: int, H: int, step: int = 0, words=("LOOKING FOR", "WI-FI")) -> Image.Image:
    img = render.canvas(W, H)
    top = (H - 32) // 2
    lit = step % 4
    if W >= 128:
        sign(img, 4, top + 7, lit, c("INK"), c("RULE"))
        text(img, _words_x(W), top + 7, words[0], "label", c("QUIET"))
        room = W - _words_x(W) - 1
        role = _role(words[1], room)
        text(img, _words_x(W), top + (18 if role == "label" else 16), design.fit(words[1], role, room), role, c("INK"))
    else:
        _small_sign(img, W, top, lit, c("INK"), c("RULE"))
        text_centre(img, 0, W - 1, top + 17, words[0], "label", c("QUIET"))
        text_centre(img, 0, W - 1, top + 25, design.fit(words[1], "label", W - 2), "label", c("INK"))
    return img


def _beside(W: int, H: int, link: str, title: str, line: str, foot: str, col: str = "YOU") -> Optional[Image.Image]:
    """A code on the left, three lines beside it. None when the code doesn't fit."""
    q = qr.image(link, 1, 2, max_size=H)
    if q.height > H:
        return None
    img = render.canvas(W, H)
    img.paste(q, (0 if q.width > 27 else 2, (H - q.height) // 2))
    x, top = max(q.width, 31) + 5, (H - 32) // 2
    room = W - x - 1
    if W >= 128:
        role = _role(title, room, ("display", "data_bold", "data", "label"))
        text(img, x, top + (1 if role == "display" else 4), design.fit(title, role, room), role, c(col))
        role = _role(line, room, ("data", "label"))
        text(img, x, top + (16 if role == "label" else 15), design.fit(line, role, room), role, c("INK"))
        text(img, x, top + 25, design.fit(foot, "label", room), "label", c("QUIET"))
    else:
        for i, word in enumerate(title.split(" ")[:1] + line.split(" ")[:2]):
            text(img, x - 2, top + 3 + 8 * i, design.fit(word, "label", W - x + 1), "label", c(col if i == 0 else "INK"))
    return img


def join(W: int, H: int, link: str) -> Optional[Image.Image]:
    """The code that joins a phone to the board's hotspot."""
    if W < 128:
        return _beside(W, H, link, "SCAN", "TO JOIN", "")
    return _beside(W, H, link, "SET UP WI-FI", "SCAN TO START", "WITH YOUR PHONE CAMERA")


def by_hand(W: int, H: int, name: str, password: str) -> Image.Image:
    """The hotspot's name and password, for a phone that won't scan."""
    img = render.canvas(W, H)
    top = (H - 32) // 2
    pw = " ".join(password[i:i + 4] for i in range(0, len(password), 4))
    if W >= 128:
        text_centre(img, 0, W - 1, top, "OR JOIN THIS WI-FI", "label", c("QUIET"))
        text_centre(img, 0, W - 1, top + 7, design.fit(name.upper(), "data_bold", W - 2), "data_bold", c("YOU"))
        text_centre(img, 0, W - 1, top + 17, "PASSWORD, NO SPACES", "label", c("QUIET"))
        text_centre(img, 0, W - 1, top + 24, pw, "data_bold", c("INK"))
    else:
        text_centre(img, 0, W - 1, top + 1, "OR JOIN", "label", c("QUIET"))
        text_centre(img, 0, W - 1, top + 8, design.fit(name.upper(), "label", W - 2), "label", c("YOU"))
        text_centre(img, 0, W - 1, top + 17, "PASSWORD", "label", c("QUIET"))
        text_centre(img, 0, W - 1, top + 24, pw, "label", c("INK"))
    return img


def phone_here(W: int, H: int, page: str, step: int = 0) -> Optional[Image.Image]:
    """A phone is on the hotspot. An iPhone opens the page by itself; Android does, or asks to sign in; and for a
    phone that does neither there's the code."""
    if W < 128:
        return _beside(W, H, page, "OPEN", "THE PAGE", "", "LIVE")
    return _beside(W, H, page, "PHONE JOINED", "PICK THE WI-FI",
                   ("NO PAGE? TAP SIGN IN", "OR SCAN THIS")[step % 2], "LIVE")


def joining(W: int, H: int, name: str, step: int = 0) -> Image.Image:
    return looking(W, H, step, ("JOINING", clean(name)))


def connected(W: int, H: int, name: str) -> Image.Image:
    img = render.canvas(W, H)
    top = (H - 32) // 2
    if W >= 128:
        sign(img, 4, top + 7, 3, c("LIVE"))
        text(img, _words_x(W), top + 7, "CONNECTED", "display", c("LIVE"))
        text(img, _words_x(W), top + 22, design.fit(clean(name), "label", W - _words_x(W) - 1), "label", c("INK"))
    else:
        _small_sign(img, W, top, 3, c("LIVE"))
        text_centre(img, 0, W - 1, top + 17, "CONNECTED", "label", c("LIVE"))
        text_centre(img, 0, W - 1, top + 25, design.fit(clean(name), "label", W - 2), "label", c("INK"))
    return img


def address(W: int, H: int, name: str, addr: str, port: int = 80, code: str = "") -> Image.Image:
    """Where the control page is now, on a network the board hasn't been on before. `code` goes in the square but not
    in the words: it lets the phone that scans it straight in (wifi.py, new_pass)."""
    shown = addr if int(port or 80) == 80 else "%s:%d" % (addr, int(port))
    img = _beside(W, H, "HTTP://%s%s" % (shown, "/W/" + code if code else ""), "MY NEW ADDRESS", shown, "ON " + clean(name)) if W >= 128 else None
    if img is None:
        img = render.canvas(W, H)
        top = (H - 32) // 2
        text_centre(img, 0, W - 1, top + 2, "I'M AT", "label", c("YOU"))
        a, _, b = shown.rpartition(".")
        if design.font("label").width(shown) <= W - 2:
            text_centre(img, 0, W - 1, top + 13, shown, "label", c("INK"))
        else:
            text_centre(img, 0, W - 1, top + 10, a + ".", "label", c("INK"))
            text_centre(img, 0, W - 1, top + 17, b, "label", c("INK"))
        text_centre(img, 0, W - 1, top + 25, design.fit("ON " + clean(name), "label", W - 2), "label", c("QUIET"))
    return img


def problem(W: int, H: int, why: str) -> Image.Image:
    big, small = PROBLEMS.get(why) or PROBLEMS["failed"]
    img = render.canvas(W, H)
    top = (H - 32) // 2
    if W >= 128:
        sign(img, 4, top + 7, 3, c("QUIET"), crossed=True)
        x = _words_x(W)
        role = _role(big, W - x - 1)
        text(img, x, top + 8, design.fit(big, role, W - x - 1), role, c("AGAINST"))
        line = small if design.font("label").width(small) <= W - x - 1 else ""
        if line:
            text(img, x, top + 19, line, "label", c("QUIET"))
        else:                                        # on two lines
            words, first = small.split(" "), ""
            while words and design.font("label").width((first + " " + words[0]).strip()) <= W - x - 1:
                first = (first + " " + words.pop(0)).strip()
            text(img, x, top + 18, first, "label", c("QUIET"))
            text(img, x, top + 25, design.fit(" ".join(words), "label", W - x - 1), "label", c("QUIET"))
    else:
        _small_sign(img, W, top, 3, c("QUIET"), crossed=True)
        a, _, b = big.partition(" ")
        text_centre(img, 0, W - 1, top + 17, a, "label", c("AGAINST"))
        text_centre(img, 0, W - 1, top + 25, b, "label", c("AGAINST"))
    return img


class WifiScene(Scene):
    """Whatever the Wi-Fi is up to, for as long as there's something to say. `wifi` is wifi.Wifi."""
    direct = True

    def __init__(self, wifi, port: int = 80):
        self.wifi, self.port, self.code = wifi, port, ""

    def picture(self, s: dict, W: int, H: int, step: int):
        """(the picture, how long before asking again) for wifi.state()."""
        phase = s["phase"]
        if phase == "looking":
            return looking(W, H, step), 0.4
        if phase == "joining":
            return joining(W, H, s["target"], step), 0.4
        if phase == "connected":
            return connected(W, H, s["ssid"]), 0.5
        if phase == "problem":
            return problem(W, H, s["why"]), 0.5
        if phase == "address":
            self.code = self.code or self.wifi.new_pass()
            return address(W, H, s["ssid"], s["address"], self.port, self.code), 0.5
        if s["phone"]:
            img = phone_here(W, H, self.wifi.page_link(), int(s["since"] // 4))
            return (img or by_hand(W, H, s["name"], s["password"])), 0.5
        turn = s["since"] % (QR_SECS + NAME_SECS)
        img = join(W, H, self.wifi.join_link()) if turn < QR_SECS else None
        return (img or by_hand(W, H, s["name"], s["password"])), 0.5

    def frames(self, w, h):
        step = 0
        while True:
            s = self.wifi.state()
            if not s["phase"]:
                return
            yield self.picture(s, w, h, step)
            step += 1
