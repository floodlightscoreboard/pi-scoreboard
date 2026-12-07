# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""QR codes on the panel (for the watch-party predictor), drawn the way phones read them:
dark modules on a lit background, with a quiet margin round the code.

The encoder is segno (BSD 3-Clause), shipped in scoreboard/vendor because an update
can't install packages.
"""
from __future__ import annotations

import os
import socket
import sys
from typing import Optional, Tuple

from PIL import Image

_VENDOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")


def _segno():
    try:
        import segno                                   # an installed copy is fine too
        return segno
    except ImportError:
        if _VENDOR not in sys.path:
            sys.path.append(_VENDOR)
        import segno
        return segno


def matrix(text: str):
    """The code's modules (rows of 0/1) at the smallest version that holds the text,
    with the strongest error correction that version allows."""
    seg = _segno()
    q = seg.make(text, error="l", boost_error=True, micro=False)
    return [list(row) for row in q.matrix], q.version, q.error


def size(text: str, scale: int = 1, quiet: int = 2) -> int:
    rows, _v, _e = matrix(text)
    return (len(rows) + 2 * quiet) * scale


def image(text: str, scale: int = 1, quiet: int = 2, lit: Optional[Tuple[int, int, int]] = None,
          max_size: Optional[int] = None) -> Image.Image:
    """The code as a picture: `lit` background and quiet margin, black modules. If
    max_size is given, the margin shrinks (to 1 module at least) to fit."""
    rows, _v, _e = matrix(text)
    n = len(rows)
    if max_size is not None:
        while quiet > 1 and (n + 2 * quiet) * scale > max_size:
            quiet -= 1
    side = (n + 2 * quiet) * scale
    if lit is None:
        from .design import ident
        lit = ident("QR_LIT_DEFAULT")
    img = Image.new("RGB", (side, side), lit)
    px = img.load()
    for y, row in enumerate(rows):
        for x, on in enumerate(row):
            if on:
                for dy in range(scale):
                    for dx in range(scale):
                        px[(x + quiet) * scale + dx, (y + quiet) * scale + dy] = (0, 0, 0)
    return img


def terminal(text: str, quiet: int = 2) -> str:
    """The code drawn in a terminal with half-height blocks (dark modules as spaces on a light ground,
    so it scans on a dark terminal)."""
    rows, _v, _e = matrix(text)
    n = len(rows) + 2 * quiet
    grid = [[0] * n for _ in range(quiet)] + [[0] * quiet + list(r) + [0] * quiet for r in rows] + \
           [[0] * n for _ in range(quiet)]
    if len(grid) % 2:
        grid.append([0] * n)
    out = []
    for y in range(0, len(grid), 2):
        out.append("".join({(0, 0): "\u2588", (1, 0): "\u2584", (0, 1): "\u2580", (1, 1): " "}[(a, b)]
                           for a, b in zip(grid[y], grid[y + 1])))
    return "\n".join(out)


def lan_address() -> str:
    """This Pi's address on the home network (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()
