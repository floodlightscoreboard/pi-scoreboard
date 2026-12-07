# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""No internet: one plain card instead of a board full of ages (code review, 16 Nov 2026).

When nothing the board fetches has answered for a few minutes, every board still shows its last data
with its age and a grey Rail - correct, but it reads as "something's wrong with every board". This
says what is actually wrong, once in a while between boards:

    NO INTERNET                  47 MIN  (label line)
    CHECKING                             (big, quiet grey)
    LAST UPDATE 14:32                    (data line)
    grey Rail

The boards carry on as before in between (the clock, the countdowns and your last scores are still
worth having). The card stops as soon as anything answers again.
"""
from __future__ import annotations

import time
from typing import Optional

OFFLINE_AFTER = 300.0      # nothing has answered for this long, and it has been asked since
EVERY = 600.0              # the card at most this often


def last_ok(http) -> Optional[float]:
    """When anything the board fetches last answered (wall clock), or None if nothing ever has."""
    oks = [s.get("ok_at") for s in list((getattr(http, "status", None) or {}).values()) if s.get("ok_at")]
    return max(oks) if oks else None


def offline_since(http, now: Optional[float] = None) -> Optional[float]:
    """The last good answer's time when the board looks offline (nothing has answered for
    OFFLINE_AFTER and something has failed since), else None."""
    now = time.time() if now is None else now
    st = list((getattr(http, "status", None) or {}).values())
    if not st:
        return None
    ok = max((s.get("ok_at") or 0.0) for s in st)
    failed = max((s.get("fail_at") or 0.0) for s in st)
    if not ok:                                   # nothing has ever answered: only once the board has been
        from .health import STARTED              # trying for as long (a start with no internet)
        ok_since = STARTED
    else:
        ok_since = ok
    if failed > ok and now - ok_since >= OFFLINE_AFTER and now - failed < OFFLINE_AFTER:
        return ok or 0.0
    return None


class Offline:
    def __init__(self, ctx):
        self.ctx = ctx
        self._shown = -1e9

    def due(self) -> bool:
        if offline_since(self.ctx.http) is None:
            return False
        return time.monotonic() - self._shown >= EVERY

    def scene(self, w: int, h: int):
        from . import design, render
        from .scenes import Static
        since = offline_since(self.ctx.http)
        if since is None:
            return None
        img = render.canvas(w, h)
        if since:
            mins = int((time.time() - since) // 60)
            at = self.ctx.clock.local(_dt(since)).strftime("%H:%M")
            ago = ("%d MIN" % mins) if mins < 120 else ("%d H" % (mins // 60))
            line = ("LAST UPDATE %s" if w >= 96 else "LAST %s") % at
        else:
            ago, line = "", "NOTHING YET"
        design.label(img, "NO INTERNET" if w >= 96 else "OFFLINE", ago)    # (one 64x32 panel: shorter words)
        design.text_centre(img, 0, w - 1, 9, "CHECKING", "display_xl" if w >= 96 else "data_bold", design.c("QUIET"))
        design.text_centre(img, 0, w - 1, 24 if h >= 32 else h - 8, line, "data", design.c("QUIET"))
        design.rail(img, 0.0, design.c("RULE"))
        self._shown = time.monotonic()
        return Static(img, 6.0)


def _dt(ts: float):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, timezone.utc)
