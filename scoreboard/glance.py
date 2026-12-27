# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The glance language (audit P3, #18): how your game is going, from across the room.

While one of your teams is playing, the panel's two edge columns (x 0 and the last
one, full height) glow in one colour with one meaning, over every scene - the
break, the Programme, a celebration, anything:

    green (LIVE)      your team is winning
    red (AGAINST)     losing
    dim grey (QUIET)  level
    gold dots (HONOUR) top and bottom of the edge: a big day (derby, final, decider)

Two of your games at once: the left edge is the earlier kick-off, the right edge
the other. It follows the score as the board shows it - after TV Sync's delay,
never ESPN's live one - so it can't give a goal away before your TV. Off in Spoiler
mode and for a game you're recording, and when a score isn't known yet ("?" after a
restart). After full time it holds the result's colour through the full-time show
(`matchDay: keepAfter`, 20 minutes), then goes.

By day the edges are drawn at 60% of the colour so they glow rather than shout; at
night the night palette's lifted colours are used in full, so they don't vanish at
the Ember clock's 10%. `glance: enabled` (on). Test card G shows every state at day,
night and Ember brightness. Floodlight style only.

Working it out only when it can matter (Dec 2026): the state is worked out once a second
while one of your games is in its window - live, its full-time show on, or kicking off
within 5 minutes - and once a minute otherwise. A kick-off, score or full time of yours
from the live event engine wakes it at once. All day with nothing on it used to walk every
league board's scores once a second: 25-45 s of CPU every 10 minutes by day and about 50 at
night (the 10-minute report, 30 Nov), holding Python's lock while the display waited.

...and only what can have changed (Dec 2026): during your game each pass still read every league
board's scores, and the corner score (corner.py) read them all again. That was 55 s of CPU every 10
minutes, and with it 4% of scrolling frames were late (the 72-hour run, 24-27 Dec: failed at 96.3%).
Now the competition your game is in is read every second and the others every 15, once, and the
corner is given what was read.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Dict, List, Optional, Tuple

from . import design
from .design import c

log = logging.getLogger(__name__)

DAY_LEVEL = 0.6
EVERY = 1.0                 # the state is worked out at most once a second while a game of yours is on...
IDLE_EVERY = 60.0           # ...and once a minute otherwise (a kick-off, score or full time of yours wakes it)
ELSEWHERE = 15.0            # a competition none of your games is on in: read this often in between
SOON = 300.0                # "on" from 5 minutes before kick-off
RGB = Tuple[int, int, int]


def _int(v) -> Optional[int]:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def colour_for(state: str) -> RGB:
    col = c({"win": "LIVE", "lose": "AGAINST", "level": "QUIET"}[state])
    if design.mode() == "night":
        return col
    return tuple(int(round(v * DAY_LEVEL)) for v in col)


def draw(img, left: Optional[Tuple[str, bool]], right: Optional[Tuple[str, bool]]):
    """The edges on a copy of the frame: each side (state, big day) or None."""
    if left is None and right is None:
        return img
    img = img.convert("RGB").copy()
    W, H = img.size
    px = img.load()
    for x, side in ((0, left), (W - 1, right)):
        if side is None:
            continue
        state, big = side
        col = colour_for(state)
        for y in range(H):
            px[x, y] = col
        if big:
            gold = c("HONOUR")
            for y in (0, 1, H - 2, H - 1):
                px[x, y] = gold
    return img


class Glance:
    def __init__(self, app):
        self.app = app
        self.enabled = True
        self._at = -1e9
        self._state: Tuple[Optional[tuple], Optional[tuple]] = (None, None)
        self._want: Optional[threading.Event] = None     # the worker that keeps it fresh (overlay)
        self._window = False                              # one of your games is in its window
        self._read: Dict[int, tuple] = {}                 # board -> (when, your live games on it, worth reading every second)
        self._on: Optional[List[tuple]] = None            # what live() found this time round
        self._again = False                               # something's happened in a game of yours: read them all
        self._subscribed = False

    def configure(self, cfg: Optional[dict]):
        self.enabled = (cfg or {}).get("enabled", True) is not False
        self._at = -1e9
        self._subscribe()

    def _subscribe(self):
        """A kick-off, score or full time of yours wakes the edges at once (they are worked out
        only once a minute when none of your games is on)."""
        if self._subscribed:
            return
        ev = getattr(getattr(self.app, "ctx", None), "events", None)
        if ev is None or not hasattr(ev, "subscribe"):
            return
        try:
            ev.subscribe(self._on_event, ("kickoff", "score", "final"))
            self._subscribed = True
        except Exception as e:
            log.debug("glance: %s", e)

    def _on_event(self, e):
        if getattr(e, "mine", False):
            self._window = self._again = True
            self._at = -1e9

    def busy(self) -> bool:
        """Worth working out every second: an edge is lit, or one of your games is in its window."""
        return self._state != (None, None) or self._window

    def _in_window(self) -> bool:
        """Your game today is live, its full-time show is on, or it kicks off within 5 minutes
        (the match day's answer, cached for 30 s and asked between every board anyway)."""
        try:
            hit = self.app.ctx.matchday.current()
        except Exception:
            return False
        if not hit:
            return False
        if hit[0] in ("live", "post"):
            return True
        g = getattr(hit[1], "game", None)
        start = getattr(g, "start", None)
        if start is None:
            return False
        try:
            return (start - self.app.ctx.clock.now()).total_seconds() <= SOON
        except Exception:
            return False

    # ------------------------------------------------------------- the state
    def live(self, fresh: bool = False) -> List[tuple]:
        """(board, game) for each game of yours that's on. A competition with one on, or one about to start or just
        over, is read every second; the others every 15, one at a time so they never come in a burst. All of them now
        when it's `fresh`, when a game of yours has just kicked off, scored or ended, and in the once-a-minute check."""
        now, out, seen, read, spare = time.monotonic(), [], set(), {}, 1
        fresh, self._again = fresh or self._again or not self.busy(), False
        for b in self.app._sticky_boards():
            if not (getattr(b, "live_favs", None) and b.active()):
                continue
            at, games, close = self._read.get(id(b), (-1e9, [], True))
            due = fresh or now < at or now - at >= (EVERY / 2 if close else ELSEWHERE)
            if due and not (fresh or close):
                due, spare = spare > 0, spare - 1
            if due:
                try:
                    mine = [g for g in b._scoreboard().games if g.involves(b.live_favs)]
                except Exception:
                    mine, games = [], []
                was, games = games, [g for g in mine if g.live]
                at, close = now, bool(games or was) or any(self._near(g) for g in mine)
            read[id(b)] = (at, games, close)
            for g in games:
                if g.id not in seen:
                    seen.add(g.id)
                    out.append((b, g))
        self._read, self._on = read, out
        return out

    def _near(self, g) -> bool:
        """About to kick off, or due to have (ESPN can be slow to say so)."""
        if g.state != "pre" or getattr(g, "start", None) is None:
            return False
        try:
            return -3 * SOON <= (g.start - self.app.ctx.clock.now()).total_seconds() <= SOON
        except Exception:
            return False

    def games(self) -> List[tuple]:
        """Your games to show: (game, team) live now, else the one whose full-time show is on."""
        ctx = self.app.ctx
        favs = list(getattr(ctx.director, "favs", []) or [])
        out = [(g, next((f for f in favs if g.home.matches(f) or g.away.matches(f)), "")) for _, g in self.live()]
        if not out:
            try:
                hit = ctx.matchday.current()
            except Exception:
                hit = None
            if hit and hit[0] == "post":
                out.append((hit[1].game, hit[1].team))
        out.sort(key=lambda x: (x[0].start.timestamp() if x[0].start else 0, x[0].id))
        return out[:2]

    def side(self, g, team: str) -> Optional[tuple]:
        if getattr(g, "hidden", False) or not team:
            return None
        mine = g.home if g.home.matches(team) else (g.away if g.away.matches(team) else None)
        if mine is None:
            return None
        other = g.away if mine is g.home else g.home
        ms, os_ = _int(mine.score), _int(other.score)
        if ms is None or os_ is None or (mine.score in ("", "?") or other.score in ("", "?")):
            return None
        state = "win" if ms > os_ else ("lose" if ms < os_ else "level")
        big = False
        occ = getattr(self.app.ctx, "occasions", None)
        try:
            big = occ is not None and any(g.id in {x.id for x in o.games} for o in occ.active_all(cached=True))
        except Exception:
            big = False
        return state, big

    def state(self, wait: bool = True) -> Tuple[Optional[tuple], Optional[tuple]]:
        """The edges' state, worked out at most once a second while a game of yours is on, and
        once a minute otherwise. wait=False (the display, every frame): the last one at once,
        with a fresh one worked out on the glance thread. Working it out reads every league
        board's scores, and fetches any that are due from ESPN; on the display thread that made
        3% of scrolling frames late on the Pi, and some by up to a second (the 72-hour run,
        8-11 Nov)."""
        now = time.monotonic()
        if now - self._at < (EVERY if self.busy() else IDLE_EVERY):
            return self._state
        self._at = now
        if not wait:
            if self._want is None:
                self._want = threading.Event()
                threading.Thread(target=self._keep_fresh, daemon=True, name="glance").start()
            self._want.set()
            return self._state
        return self._work_out()

    def _keep_fresh(self):
        while True:
            self._want.wait()
            self._want.clear()
            try:
                self._work_out()
            except Exception as e:
                log.debug("glance: %s", e)

    def _work_out(self) -> Tuple[Optional[tuple], Optional[tuple]]:
        st: Tuple[Optional[tuple], Optional[tuple]] = (None, None)
        window, self._on = False, None
        self._subscribe()
        try:
            if self.enabled and design.floodlight() and not self.app.ctx.spoiler():
                window = self._in_window()
                sides = [self.side(g, t) for g, t in self.games()]
                sides = [s for s in sides if s is not None]
                if len(sides) == 1:
                    st = (sides[0], sides[0])
                elif len(sides) >= 2:
                    st = (sides[0], sides[1])
        except Exception as e:
            log.debug("glance: %s", e)
        self._state = st
        corner = getattr(self.app, "corner", None)       # your score in the corner reads the same games (W144)
        guests = getattr(self.app.ctx, "guests", None)
        if corner is not None and (corner.enabled or (guests is not None and guests.rows)):
            window = window or self._in_window()
            try:
                corner.read(self._on if self._on is not None else self.live())       # (what games() has just read)
            except Exception as e:
                log.debug("corner: %s", e)
        self._window = window
        design.set_edges(st != (None, None))
        return st

    def overlay(self, img):
        left, right = self.state(wait=False)
        return draw(img, left, right)


# ------------------------------------------------------------- test card G
def card_g(app, each: float = 20.0):
    """G: the edges in every state around a normal board, at day brightness, then night, then
    the Ember clock's 10% - the night test and the visitor glance test (audit P3)."""
    from . import render
    from .design import text_centre
    from .scenes import Live, Scene
    W, H = app.display.width, app.display.height
    hw = app.cfg.get("display") or {}
    night = int(hw.get("nightBrightness") or 35)
    ember = int((app.cfg.get("ember") or {}).get("brightness", 10))
    try:
        lift = float(hw.get("nightLift", 0.85))
    except (TypeError, ValueError):
        lift = 0.85
    states = [("WINNING", ("win", False), ("win", False)), ("LOSING", ("lose", False), ("lose", False)),
              ("LEVEL", ("level", False), ("level", False)), ("DERBY, WINNING", ("win", True), ("win", True)),
              ("TWO GAMES", ("win", False), ("lose", False))]

    def frame(level: str, i: int):
        name, left, right = states[i % len(states)]
        img = render.canvas(W, H)
        text_centre(img, 0, W - 1, 0, "G · GLANCE · " + level, "label", c("QUIET"))
        text_centre(img, 0, W - 1, 10, "COMING UP", "data_bold", c("INK"))
        text_centre(img, 0, W - 1, 24, name, "label", c("QUIET"))
        return draw(img, left, right)

    class _G(Scene):
        def frames(self, w, h):
            keep = design.mode()
            try:
                for mode, bright, label in (("day", None, "DAY"), ("night", night, "%d%%" % night),
                                            ("night", ember, "%d%%" % ember)):
                    design.set_mode(mode)
                    if bright is not None:
                        app.display.set_night(True, lift)
                        app.display.set_brightness(bright)
                    start = time.monotonic()
                    yield from Live(lambda t, lb=label, s=start: frame(lb, int((time.monotonic() - s) // 4)),
                                    each, 1.0).frames(w, h)
            finally:
                design.set_mode(keep)
                app._auto_bright = None
                app._auto_period = None
                app._apply_brightness()
    return _G()
