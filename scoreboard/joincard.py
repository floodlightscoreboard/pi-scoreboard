# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The code that lets another phone join in: a square to scan, what it's for, and who's here so far."""
from __future__ import annotations

import time

from . import design, qr, render
from .design import c, text
from .scenes import Scene


def card(room, title: str = "", line: str = "SCAN TO PLAY", w: int = 128, h: int = 32, foot: str = ""):
    img = render.canvas(w, h)
    q = qr.image(room.url(), 1, 1, max_size=h)
    if q is None:                                    # (no square fits: the address instead)
        design.text_centre(img, 0, w - 1, 2, title or "JOIN IN", "data_bold", c("YOU"))
        design.text_centre(img, 0, w - 1, h - 9, room.url().split("//")[1].lower(), "label", c("INK"))
        return img
    img.paste(q, (0, (h - q.height) // 2))
    x, y, room_ = q.width + 5, (h - 32) // 2, w - q.width - 6
    title = title.upper() or "JOIN IN"
    role = next((r for r in ("display", "data_bold", "data") if design.font(r).width(title) <= room_), "label")
    text(img, x, y + 1, design.fit(title, role, room_), role, c("YOU"))
    text(img, x, y + 14, design.fit(line, "data", room_), "data", c("INK"))
    foot = foot or ", ".join(n.upper() for n in room.seated())
    text(img, x, y + 25, design.fit(foot, "label", room_), "label", c("LIVE"))
    return img


class JoinCard(Scene):
    """Up for a while, the names filling in as phones join."""
    direct = True

    def __init__(self, room, title: str = "", secs: float = 25.0, line: str = "SCAN TO PLAY"):
        self.room, self.title, self.secs, self.line = room, title, secs, line

    def frames(self, w, h):
        end = time.monotonic() + self.secs
        while time.monotonic() < end:
            yield card(self.room, self.title, self.line, w, h), 0.5
