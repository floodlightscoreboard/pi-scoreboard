# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your score in the corner (wishlist W144, 23 Dec 2026): while your team's game is on, whatever else is on the
panel carries the score, as TV does (`matchDay.cornerScore`, off by default).

It changes nothing about what's shown or for how long: your live game still has the panel, and this goes on the
boards shown at half time, in a break from the game, or because you asked for one.

- **A board with a clear corner** keeps it there: both codes in club colours, the score and the minute on one line,
  or stacked when only a small corner is free. It moves if the board draws where it was.
- **A full board** gets it along the bottom for three seconds, a second after it comes on and every 20 seconds.
- **A goal** makes it flash. When the celebration's due, the corner grows into it, and shrinks back afterwards.

Not on your live game, the match-day show or a celebration, nor a board of the same competition (the score's on it
already). Nothing in Spoiler mode or for a game you're recording, and TV Sync's time throughout: it draws the same
scores the edges do (glance.py), which that thread reads, so the display never waits for them.
"""
from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Tuple

from PIL import Image

from . import design, render
from .design import box, c, text, text_right

log = logging.getLogger(__name__)

SOURCES = {"rotation", "other_live", "live_round", "director", "between", "message", "show_now", "hold", "onthisday",
           "warnings", "bins", "programme", "almanac", "bigevents", "quiz", "room", "sweep", "guests"}
FIRST, UP, EVERY, SLIDE = 1.0, 3.0, 20.0, 0.3          # the bottom strip: seconds in, up for, how often, sliding
FLASH = 1.4
GROW = 0.42
MARGIN = 2
LIT, SPECKS = 40, 3                                     # a dot this bright is something; this many are snow

Rect = Tuple[int, int, int, int]                        # x, y, w, h


# ================================================================== drawing it
def _on(col) -> tuple:
    """White or black, whichever reads on the club's colour."""
    return (0, 0, 0) if 0.3 * col[0] + 0.59 * col[1] + 0.11 * col[2] > 150 else design.ident("WHITE")


def _slab(img, x: int, y: int, code: str, col, lit: bool = False) -> int:
    w = design.font("label").width(code) + 2
    bg = c("INK") if lit else col
    box(img, x, y, x + w - 1, y + 6, bg)
    text(img, x + 1, y + 1, code, "label", _on(bg))
    return w


def strip(b: dict, lit: str = "") -> Image.Image:
    """HAR 2-1 IRO 52', seven dots high. `lit` is the side that has just scored, on a flash."""
    score, f = "%s-%s" % (b["ls"], b["rs"]), design.font("label")
    w = f.width(b["left"]) + f.width(b["right"]) + 4 + design.font("data_bold").width(score) + 4 + 3 + f.width(b["clock"])
    img = render.canvas(w, 7)
    x = _slab(img, 0, 0, b["left"], b["lc"], lit == "left") + 2
    text(img, x, 0, score, "data_bold", c("INK"))
    x += design.font("data_bold").width(score) + 2
    x += _slab(img, x, 0, b["right"], b["rc"], lit == "right") + 3
    text(img, x, 1, b["clock"], "label", c("LIVE"))
    return img


def stack(b: dict, lit: str = "") -> Image.Image:
    f, fb = design.font("label"), design.font("data_bold")
    code = max(f.width(b["left"]), f.width(b["right"])) + 2
    w = max(code + 2 + max(fb.width(b["ls"]), fb.width(b["rs"])), f.width(b["clock"]) + 1)
    img = render.canvas(w, 21)
    for y, side, n in ((0, "left", "ls"), (8, "right", "rs")):
        _slab(img, 0, y, b[side], b["lc" if side == "left" else "rc"], lit == side)
        text_right(img, w - 1, y, b[n], "data_bold", c("INK"))
    text(img, 1, 16, b["clock"], "label", c("LIVE"))
    return img


def lower(img: Image.Image, b: dict, k: float, lit: str = "") -> Image.Image:
    """The strip along the bottom of a full board, `k` of the way up (nine dots)."""
    h = int(round(9 * max(0.0, min(1.0, k))))
    if h <= 0:
        return img
    W, H = img.size
    bar = render.canvas(W, 9)
    box(bar, 0, 0, W - 1, 0, c("RULE"))
    s = strip(b, lit)
    bar.paste(s, (2, 1))
    room = W - s.width - 10
    if b.get("last") and room >= 24:
        text_right(bar, W - 3, 1, design.fit(b["last"], "data", room), "data", c("QUIET"))
    out = img.copy()
    out.paste(bar.crop((0, 0, W, h)), (0, H - h))
    return out


# ================================================================== where it goes
def clear(mask: Image.Image, r: Rect) -> bool:
    """Nothing there but a snowflake or two, with a dot or two of air round it."""
    x, y, w, h = r
    area = mask.crop((max(0, x - MARGIN), max(0, y - 1), min(mask.width, x + w + MARGIN), min(mask.height, y + h + 1)))
    return area.histogram()[255] <= SPECKS


def lit_mask(img: Image.Image) -> Image.Image:
    return img.convert("L").point(lambda v: 255 if v > LIT else 0)


def spot(img: Image.Image, w: int, h: int) -> Optional[Rect]:
    """The lowest clear place up the right-hand side, then the left; two dots in, clear of the lit edges."""
    mask = lit_mask(img)
    for x in (img.width - 2 - w, 2):
        for y in range(img.height - 1 - h, 0, -1):
            if clear(mask, (x, y, w, h)):
                return x, y, w, h
    return None


class Corner:
    def __init__(self, app):
        self.app = app
        self.enabled = False
        self.games: List[tuple] = []                   # [(game, league, key)], from the glance thread
        self.theirs: List[tuple] = []                  # a guest's, while one of yours is on: it goes over yours (W164)
        self.source = ""                                # what's playing (flight.py's word for it)
        self._mode, self._rect, self._misses = "", None, 0
        self._from = 0.0
        self._was: Dict[str, tuple] = {}               # game -> the score it last drew
        self._flash: Tuple[str, float] = ("", -1e9)
        self._seen: Optional[Tuple[float, Rect, tuple]] = None        # when and where it was last on the panel
        self._shrink = -1e9

    def configure(self, cfg: Optional[dict]):
        self.enabled = (cfg or {}).get("cornerScore", False) is True
        if not self.enabled:
            self.games = []

    # ------------------------------------------------------------ the score (on the glance thread)
    def read(self) -> None:
        """Your games that are on now. Called by glance.py's worker, which has just read the same scoreboards."""
        out, theirs = [], []
        guests = getattr(self.app.ctx, "guests", None)
        aside = guests is not None and guests.aside()
        if (self.enabled or aside) and design.floodlight() and not self.app.ctx.spoiler():
            seen = set()
            for b in self.app._sticky_boards():
                if not (getattr(b, "live_favs", None) and b.active()):
                    continue
                for g in b._scoreboard().games:
                    if g.live and not getattr(g, "hidden", False) and g.involves(b.live_favs) and g.id not in seen:
                        seen.add(g.id)
                        guest = aside and guests.theirs(g) is not None
                        (theirs if guest else out).append((g, b.lg, b.key))
            for q in (out, theirs):
                q.sort(key=lambda q: (q[0].start.timestamp() if q[0].start else 0, q[0].id))
        self.games, self.theirs = out if self.enabled else [], theirs

    def _mine(self) -> List[tuple]:
        """The games it can draw over what's on now: a guest's over your live game, yours over anything else."""
        return self.theirs if self.source == "live" else self.games

    def _picture(self) -> Optional[dict]:
        """What to draw: two games of yours at once take turns, ten seconds each."""
        games = self._mine()
        if not games:
            return None
        g, lg, key = games[int(time.monotonic() / 10) % len(games)]
        left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
        ls, rs = str(left.score or "0"), str(right.score or "0")
        if not (ls.isdigit() and rs.isdigit()):
            return None
        from .cards import club_colour, is_half_time, surname
        from . import ussports
        if lg.sport in ("soccer", "rugby"):
            clock = "HT" if is_half_time(g) else (g.clock or g.detail or "").upper().replace(" ", "")
        else:
            clock = ussports.clock_text(g, lg.sport)
        last = ""
        scored = [p for p in g.plays or [] if p.get("kind") in ("goal", "try", "own_goal") and p.get("player")]
        if scored and lg.sport in ("soccer", "rugby"):
            last = "%s %s" % (surname(scored[-1]["player"]), (scored[-1].get("clock") or "").replace(" ", ""))
        return {"id": g.id, "key": key, "left": left.abbr.upper()[:4], "right": right.abbr.upper()[:4], "ls": ls, "rs": rs,
                "lc": club_colour(left, lg.sport), "rc": club_colour(right, lg.sport), "clock": clock[:9], "last": last}

    def _here(self, b: dict) -> bool:
        """Does what's playing carry it?"""
        app = self.app
        if self.source == "room" and app._room_quiet():
            return False                                        # (a game of reactions has the panel to itself)
        if (self.source not in SOURCES and not (self.source == "live" and self.theirs)) or getattr(app, "current", "") == "preview" or getattr(app, "_celebrating", False):
            return False
        now = getattr(app, "_now", None)
        board = now[1] if now and now[0] == "board" else None
        return getattr(board, "key", None) != b["key"] or self.source in ("message", "between")

    # ------------------------------------------------------------ on the panel (the display thread)
    def begin(self, source: str = "") -> None:
        """A new scene: look for a corner again."""
        if source:
            self.source = source
        self._mode, self._rect, self._misses, self._from = "", None, 0, time.monotonic()

    def _lit(self, b: dict, now: float) -> str:
        """The side that has just scored, on the bright half of its flash."""
        pair, was = (b["ls"], b["rs"]), self._was.get(b["id"])
        if was is not None and was != pair and all(int(a) >= int(z) for a, z in zip(pair, was)):
            self._flash = ("left" if pair[0] != was[0] else "right", now)
        if len(self._was) > 40:
            self._was.clear()
        self._was[b["id"]] = pair
        side, at = self._flash
        return side if now - at < FLASH and int((now - at) * 5) % 2 == 0 else ""

    def _slide(self, now: float) -> float:
        """How far up the bottom strip is."""
        t = now - self._from - FIRST
        if t < 0:
            return 0.0
        t %= EVERY
        return min(1.0, t / SLIDE, max(0.0, (UP + 2 * SLIDE - t) / SLIDE))

    def overlay(self, img: Image.Image) -> Image.Image:
        if not self._mine() or img.width < 128 or img.height < 32:
            return img
        b = self._picture()
        if b is None or not self._here(b):
            return img
        now = time.monotonic()
        img = img if img.mode == "RGB" else img.convert("RGB")
        lit = self._lit(b, now)
        shrink = 1 - (now - self._shrink) / GROW
        if self._mode != "full":
            draw = {"strip": strip, "stack": stack}
            r = None
            if self._mode:                              # where it was, if that's still clear
                pic = draw[self._mode](b, lit)
                r = (img.width - 2 - pic.width if self._rect[0] > 2 else 2, self._rect[1], pic.width, pic.height)
                if not clear(lit_mask(img), r):
                    r = None
                    self._misses += 1
            if r is None and self._misses < 3:
                for mode in ("strip", "stack"):
                    pic = draw[mode](b, lit)
                    r = spot(img, pic.width, pic.height)
                    if r is not None:
                        self._mode = mode
                        break
            if r is not None:
                self._rect = r
                out = img.copy()
                if shrink > 0:
                    return grown(img, r, shrink, self._colour(b))
                x, y, w, h = r
                box(out, x - 1, y - 1, min(img.width - 1, x + w), min(img.height - 1, y + h), (0, 0, 0))
                out.paste(pic, (x, y))
                self._seen = (now, r, self._colour(b))
                return out
            self._mode, self._from = "full", now
        k = self._slide(now)
        if shrink > 0:
            return grown(img, (2, img.height - 8, img.width - 4, 7), shrink, self._colour(b))
        if k > 0:
            self._seen = (now, (2, img.height - 8, img.width - 4, 7), self._colour(b))
        return lower(img, b, k, lit)

    def _colour(self, b: dict) -> tuple:
        """Yours: the side the celebration will be for."""
        g = next((q[0] for q in self.games + self.theirs if q[0].id == b["id"]), None)
        favs = list(getattr(self.app.ctx.director, "favs", []) or [])
        if g is None:
            return b["lc"]
        left = b["left"] == (g.home.abbr or "").upper()[:4]
        home = any(g.home.matches(f) for f in favs)
        return b["lc"] if home == left else b["rc"]

    def tick(self) -> Tuple:
        """Changes when what it draws has: a board that holds still is drawn again then."""
        try:
            return self._tick() if self._mine() else ()
        except Exception as e:
            log.debug("corner: %s", e)                  # (the display loop asks: overlay() has said what's wrong)
            return ()

    def _tick(self) -> Tuple:
        b = self._picture()
        if b is None or not self._here(b):
            return ()
        now = time.monotonic()
        moving = now - self._flash[1] < FLASH or now - self._shrink < GROW
        slide = int(round(9 * self._slide(now))) if self._mode == "full" else 0
        return (b["id"], b["ls"], b["rs"], b["clock"], slide, int(now * 20) if moving else 0)

    def moving(self) -> bool:
        """Sliding, flashing or shrinking now: worth drawing 20 times a second."""
        if not self._mine():
            return False
        now = time.monotonic()
        return now - self._flash[1] < FLASH or now - self._shrink < GROW or (self._mode == "full" and 0 < self._slide(now) < 1)

    # ------------------------------------------------------------ into the celebration, and back
    def grow(self, img: Optional[Image.Image]) -> List[Image.Image]:
        """The corner growing over the last frame, if it was on it; the celebration takes it from there."""
        if img is None or self._seen is None or time.monotonic() - self._seen[0] > 0.8:
            return []
        self._shrink = -1e9
        return [grown(img.convert("RGB"), self._seen[1], i / 7.0, self._seen[2]) for i in range(1, 8)]

    def grew(self) -> None:
        """The celebration's over: shrink back on the next frame that carries it."""
        self._shrink = time.monotonic()


def grown(img: Image.Image, r: Rect, k: float, col) -> Image.Image:
    """The rectangle `k` of the way from the corner to the whole panel."""
    k = 1 - (1 - max(0.0, min(1.0, k))) ** 3
    x, y, w, h = r
    a, z = (x - 1, y - 1, x + w, y + h), (0, 0, img.width - 1, img.height - 1)
    x0, y0, x1, y1 = (int(round(p + (q - p) * k)) for p, q in zip(a, z))
    out = img.copy()
    box(out, max(0, x0), max(0, y0), min(img.width - 1, x1), min(img.height - 1, y1), col)
    return out
