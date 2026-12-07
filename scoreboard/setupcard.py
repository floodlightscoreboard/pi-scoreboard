# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The set-up card (30 Nov 2026): what a brand-new board shows until Setup is finished, instead of the
starter boards (a rugby table nobody chose, and nothing to say where to go next - the Trixie install test).

Two pages, in turn: a QR code that opens Setup on a phone, with SET ME UP and the board's address beside
it; then the address on its own, big, for anyone who'd rather type it. Before the Pi has an address on
the home network, CONNECTING TO WI-FI. A compact version for a single 64x32 panel.

The QR code holds HTTP://<ADDRESS>/SETUP in capitals (QR's alphanumeric mode keeps it to 29 rows, so it
fits a 32-row panel at one dot a module, as the watch party's does); the control page answers /SETUP too.
"""
from __future__ import annotations

from typing import Optional

from . import design, qr, render
from .design import c, text, text_centre
from .scenes import Scene, Static

QR_SECS, BIG_SECS, WAIT_SECS = 12.0, 8.0, 5.0


def address() -> Optional[str]:
    """The board's address on the home network, or None before it has one."""
    a = qr.lan_address()
    return None if not a or a.startswith("127.") or a.startswith("0.") else a


def shown_address(addr: str, port: int = 80) -> str:
    return addr if int(port or 80) == 80 else "%s:%d" % (addr, int(port))


def url(addr: str, port: int = 80) -> str:
    return "HTTP://%s/SETUP" % shown_address(addr, port)


def _qr_page(W: int, H: int, addr: str, port: int):
    img = render.canvas(W, H)
    q = qr.image(url(addr, port))
    if q.size[1] > H:                                   # (a long address with a port: no room, the big page only)
        return None
    img.paste(q, (1, (H - q.size[1]) // 2))
    x = q.size[0] + 4
    shown = shown_address(addr, port)
    if W >= 128:
        text(img, x, 1, "SET ME UP", "data_bold", c("YOU"))
        text(img, x, 12, "SCAN, OR OPEN", "label", c("QUIET"))
        text(img, x, 19, design.fit(shown, "label", W - x - 1), "label", c("INK"))
        text(img, x, 26, "ON YOUR PHONE", "label", c("QUIET"))
    else:                                               # one 64x32 panel: 31 dots beside the code
        for y, word, col in ((2, "SCAN", "YOU"), (10, "TO", "QUIET"), (17, "SET", "QUIET"), (24, "UP", "QUIET")):
            text(img, x, y, word, "label", c(col))
    return img


def _big_page(W: int, H: int, addr: str, port: int):
    img = render.canvas(W, H)
    shown = shown_address(addr, port)
    if W >= 128:
        text_centre(img, 0, W - 1, 2, "SET ME UP", "data_bold", c("YOU"))
        text_centre(img, 0, W - 1, 14, "ON YOUR PHONE, OPEN", "label", c("QUIET"))
        role = "data_bold" if design.font("data_bold").width(shown) <= W - 2 else "label"
        text_centre(img, 0, W - 1, 22, shown, role, c("INK"))
    else:
        text_centre(img, 0, W - 1, 1, "SET ME UP", "label", c("YOU"))
        text_centre(img, 0, W - 1, 10, "ON A PHONE:", "label", c("QUIET"))
        if design.font("label").width(shown) <= W - 2:
            text_centre(img, 0, W - 1, 20, shown, "label", c("INK"))
        else:                                           # 192.168.100.143:8080: on two lines
            a, _, b = shown.rpartition(".")
            text_centre(img, 0, W - 1, 18, a + ".", "label", c("INK"))
            text_centre(img, 0, W - 1, 25, b, "label", c("INK"))
    return img


def _waiting(W: int, H: int):
    img = render.canvas(W, H)
    if W >= 128:
        text_centre(img, 0, W - 1, 4, "HELLO", "data_bold", c("YOU"))
        text_centre(img, 0, W - 1, 18, "CONNECTING TO WI-FI", "label", c("QUIET"))
    else:
        text_centre(img, 0, W - 1, 6, "HELLO", "label", c("YOU"))
        text_centre(img, 0, W - 1, 16, "CONNECTING", "label", c("QUIET"))
        text_centre(img, 0, W - 1, 23, "TO WI-FI", "label", c("QUIET"))
    return img


class SetupCard(Scene):
    """The two pages (or CONNECTING TO WI-FI), drawn at whatever size the board is."""

    def __init__(self, addr: Optional[str], port: int = 80):
        self.addr, self.port = addr, port

    def frames(self, w, h):
        if not self.addr:
            yield from Static(_waiting(w, h), WAIT_SECS).frames(w, h)
            return
        page = _qr_page(w, h, self.addr, self.port)
        if page is not None:
            yield from Static(page, QR_SECS).frames(w, h)
        yield from Static(_big_page(w, h, self.addr, self.port), BIG_SECS).frames(w, h)


def needed(cfg: dict) -> bool:
    """A new board: Setup hasn't been finished (the starter settings say setupDone: false)."""
    return (cfg or {}).get("setupDone", True) is False
