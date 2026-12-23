# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The results, typed out (wishlist W15, 23 Dec 2026): Saturday's scores a letter at a time, as they used to come in
(`matchDay.typedResults`, off by default).

Once an afternoon, between boards, when a football or rugby league board's afternoon is over: three games or more
that kicked off between 11:00 and 17:00 today, all finished. Your team's league goes first. Each result takes two
lines, the paper rolling up as it fills; seven goals or more are spelt out, 7 (SEVEN), so nobody thinks it's a slip
of the keys. Your team is in yellow and a beaten side in grey. Then the classified results, three to a page.

Not during your live game or in Spoiler mode, and a game you're recording is left out. It reads the scores the board
already has.
"""
from __future__ import annotations

import time
from datetime import timedelta
from typing import List, Optional, Sequence, Tuple

from PIL import Image

from . import design, render
from .design import box, c, ident, text, text_right

FROM, TO = 11, 17                        # local hours of the kick-offs that make an afternoon (half past five is the evening)
LEAST = 3                                # games
STALE = 5 * 3600.0                       # after the last kick-off: it's not news any more
CPS, REST = 16.0, 1.1                    # letters a second, and the pause after each result
MOST = 12                                # results typed; the pages at the end have them all
PAGE = 3.6
WORDS = {7: "SEVEN", 8: "EIGHT", 9: "NINE", 10: "TEN", 11: "ELEVEN", 12: "TWELVE"}
ROW = 8

Result = Tuple[str, int, str, int, int]            # first side, its score, the other, its score, yours (0, 1 or -1)
Seq = List[Tuple[Image.Image, float]]


def _score(v: int, spell: bool) -> str:
    return "%d (%s)" % (v, WORDS[v]) if spell and v in WORDS else str(v)


def _ink(mine: bool, diff: int) -> tuple:
    return c("YOU") if mine else (c("INK") if diff >= 0 else c("QUIET"))


def _name(t, W: int, score: str = "0") -> str:
    """The longest of its names that leaves room for the score, 7 (SEVEN) and all."""
    room = W - 2 - 6 - design.font("data_bold").width(score) - 1
    names = [n.upper() for n in (t.name, t.short_name, t.abbr) if n]
    f = design.font("data")
    return next((n for n in names if f.width(n) <= room), names[-1] if names else "?")


# ================================================================== the typing
class Paper:
    def __init__(self, W: int, H: int, spell: bool = True):
        self.W, self.H, self.spell, self.done, self.out = W, H, spell, [], []

    def _frame(self, cur=None, n: int = 0, up: int = 0, cursor: bool = True) -> Image.Image:
        img = render.canvas(self.W, self.H)
        fd, fb = design.font("data"), design.font("data_bold")
        lines = self.done + ([cur] if cur is not None else [])
        for i, (name, score, col) in enumerate(lines):
            y = i * ROW - up
            if y <= -ROW:
                continue
            typed = i < len(self.done)
            m = len(name) + 1 + len(score) if typed else n
            text(img, 2, y, name[:m], "data", col)
            x = 2 + fd.width(name[:m]) + 1
            if m > len(name):
                x = 2 + fd.width(name) + 6
                text(img, x, y, score[:m - len(name) - 1], "data_bold", col)
                x += fb.width(score[:m - len(name) - 1]) + 1
            if not typed and cursor and x + 4 < self.W:
                box(img, x + 1, y, x + 4, y + 6, ident("TYPED_GREEN"))
        return img

    def line(self, name: str, score: str, col) -> None:
        if len(self.done) >= self.H // ROW:                   # the paper rolls up
            for up in range(2, 7, 2):
                self.out.append((self._frame(up=up), 0.04))
            self.done.pop(0)
        cur = (name, score, col)
        for n in range(1, len(name) + 2 + len(score)):
            self.out.append((self._frame(cur, n), 1 / CPS))
        self.done.append(cur)

    def result(self, r: Result, rest: float = REST) -> None:
        a, x, b, y, mine = r
        self.line(a, _score(x, self.spell), _ink(mine == 0, x - y))
        self.line(b, _score(y, self.spell), _ink(mine == 1, y - x))
        self.out.append((self._frame(cursor=False), rest))


def heading(day: str, when: str, W: int = 128, H: int = 32) -> Seq:
    """SATURDAY / RESULTS / 16:52, typed, with the cursor waiting after it."""
    out: Seq = []
    role = "display" if design.font("display").width("RESULTS") <= W - 4 else "data_bold"
    total = len(day) + 7 + len(when)

    def frame(n: int, cursor: bool) -> Image.Image:
        img = render.canvas(W, H)
        a, b, t = day[:n], "RESULTS"[:max(0, n - len(day))], when[:max(0, n - len(day) - 7)]
        text(img, 2, 1, a, "data", c("QUIET"))
        text(img, 2, 9, b, role, c("INK"))
        text(img, 2, 24, t, "data", ident("TYPED_GREEN"))
        if cursor:
            row = (t, 24, "data", 6) if t or n >= len(day) + 7 else ((b, 9, role, 11 if role == "display" else 6) if b else (a, 1, "data", 6))
            x = 2 + design.font(row[2]).width(row[0]) + (2 if row[0] else 0)
            box(img, x, row[1], x + 3, row[1] + row[3], ident("TYPED_GREEN"))
        return img
    for n in range(1, total + 1):
        out.append((frame(n, True), 1 / CPS))
    for k in range(4):
        out.append((frame(total, k % 2 == 1), 0.3))
    return out


# ================================================================== the classified results
def page(rows: Sequence[tuple], league: str, W: int = 128, H: int = 32) -> Image.Image:
    """Up to three results with the scores in one column: (result, its names, the other's), longest name first. The
    column goes where the most names fit whole; one that still doesn't is down to its three letters."""
    img = render.canvas(W, H)
    design.label(img, "CLASSIFIED" if W >= 128 else "RESULTS", league)
    fd, fb = design.font("data"), design.font("data_bold")
    scores = ["%d-%d" % (r[1], r[3]) for r, _, _ in rows]
    half = max(fb.width(s) for s in scores) // 2

    def room(cx: int) -> Tuple[int, int]:
        return cx - half - 4, W - 2 - (cx + half + 4)

    def short(cx: int) -> int:
        lr, rr = room(cx)
        return sum((fd.width(a[0]) > lr) + (fd.width(b[0]) > rr) for _, a, b in rows)
    cx = min(range(25 + half, W - 26 - half) if W >= 128 else [W // 2], key=lambda x: (short(x), abs(x - W // 2)))
    lr, rr = room(cx)
    for k, (r, a, b) in enumerate(rows):
        y, w = design.row(k), fb.width(scores[k])
        x = cx - w // 2
        a, b = (next((n for n in ns if fd.width(n) <= m), design.fit(ns[-1], "data", m)) for ns, m in ((a, lr), (b, rr)))
        text(img, x, y, scores[k], "data_bold", c("INK"))
        text_right(img, x - 3, y, a, "data", _ink(r[4] == 0, r[1] - r[3]))
        text(img, x + w + 3, y, b, "data", _ink(r[4] == 1, r[3] - r[1]))
    return img


def frames(results: Sequence[tuple], day: str, when: str, league: str, spell: bool = True,
           W: int = 128, H: int = 32) -> Seq:
    """The lot. `results` are (result, its names for the last pages, the other's)."""
    paper = Paper(W, H, spell)
    typed = list(results)[:MOST]
    for r, _, _ in typed:
        paper.result(r, REST if len(typed) <= 8 else 0.7)
    out = heading(day, when, W, H) + paper.out
    n = max(3, (H - 8) // 8) if H > 32 else 3
    for i in range(0, len(results), n):
        out.append((page(results[i:i + n], league, W, H), PAGE))
    return out


# ================================================================== when
def afternoon(games, today, local) -> list:
    """Today's afternoon games, when there are three or more and every one is over; [] until then."""
    todays = [g for g in games if g.start is not None and local(g.start).date() == today and FROM <= local(g.start).hour < TO]
    done = [g for g in todays if g.state == "post" and str(g.home.score).isdigit() and str(g.away.score).isdigit()]
    if any(g.state == "in" for g in todays) or any(g.state == "pre" and not _off(g) for g in todays):
        return []
    return sorted(done, key=lambda g: (g.start, g.home.name)) if len(done) >= LEAST else []


def _off(g) -> bool:
    d = str(getattr(g, "detail", "") or "").upper()
    return any(w in d for w in ("POSTP", "CANC", "ABAN", "PPD"))


def _names(t, W: int) -> List[str]:
    return [n.upper() for n in ([t.short_name or t.name, t.abbr] if W >= 128 else [t.abbr]) if n] or ["?"]


class TypedResults:
    def __init__(self, app):
        self.app = app
        self.enabled = False
        self._shown: set = set()                  # (league, day)
        self._at, self._next = -1e9, None

    def configure(self, cfg: Optional[dict]) -> None:
        self.enabled = (cfg or {}).get("typedResults", False) is True
        self._at = -1e9

    def due(self) -> Optional[tuple]:
        """(board, the games, the day) to type out now, or None. Looked at once a minute."""
        if not self.enabled:
            return None
        now = time.monotonic()
        if now - self._at >= 60:
            self._at, self._next = now, self._look()
        return self._next

    def _look(self) -> Optional[tuple]:
        ctx = self.app.ctx
        if ctx.spoiler():
            return None
        clock = ctx.clock
        local, best = clock.local(clock.now()), None
        today = local.date()
        if not 12 < local.hour < 23:                 # nobody's afternoon is over before one o'clock
            return None
        md = getattr(ctx, "matchday", None)
        hit = md.current() if md is not None else None
        if hit and hit[0] == "live":
            return None
        for b in self.app.boards:
            if not (b.enabled and b.kind == "league" and getattr(b, "lg", None) is not None and b.lg.sport in ("soccer", "rugby")):
                continue
            if (b.key, today) in self._shown:
                continue
            games = afternoon([g for g in b._scoreboard().games if not getattr(g, "hidden", False)], today, clock.local)
            if not games or (clock.now() - games[-1].start) > timedelta(seconds=STALE):
                continue
            favs = list(getattr(b, "favs", None) or [])
            yours = bool(favs) and any(g.involves(favs) for g in games)
            if best is None or yours and not best[0]:
                best = (yours, (b, games, today))
        return best[1] if best else None

    def take(self, W: int, H: int) -> Seq:
        """What's due, drawn, and not again today."""
        due, self._next = self._next, None
        if due is None:
            return []
        b, games, today = due
        self._shown = {k for k in self._shown if k[1] == today} | {(b.key, today)}
        self._at = -1e9
        clock, favs = self.app.ctx.clock, list(getattr(b, "favs", None) or [])
        rows = []
        for g in games:
            x, y = (g.home, g.away) if b.lg.home_first else (g.away, g.home)
            mine = 0 if favs and any(x.matches(f) for f in favs) else (1 if favs and any(y.matches(f) for f in favs) else -1)
            xs, ys = int(x.score), int(y.score)
            spell = b.lg.sport == "soccer"
            rows.append(((_name(x, W, _score(xs, spell)), xs, _name(y, W, _score(ys, spell)), ys, mine), _names(x, W), _names(y, W)))
        when = clock.local(clock.now())
        return frames(rows, when.strftime("%A").upper(), when.strftime("%H:%M"), b.lg.short.upper(), b.lg.sport == "soccer", W, H)
