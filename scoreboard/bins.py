# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Bin night (Dec 2026, wishlist W59): "BINS TONIGHT" the evening before collection, with each
bin in its own colour, and "BIN DAY" the next morning until someone taps Bins out.

Councils rarely publish a calendar the board could read, so the bins are typed in once, in
Setup › Bins (config.yaml `bins`):

    bins:
      enabled: true
      evening: "18:00"          # BINS TONIGHT from (until 23:00)
      outBy: "06:30"            # the council's time; BIN DAY shows until 09:00
      list:
        - name: Recycling
          colour: blue
          every: 2              # weeks
          next: 2026-12-15      # any collection date: the others follow from it
        - name: General waste
          colour: black         # shown dark grey: LEDs can't show black
          every: 2
          next: 2026-12-22
          changes:              # a new pattern from a date (the April 2027 three-weekly change)
            - {from: 2027-04-12, every: 3, next: 2027-04-20}
          moved:                # one-off moves (Christmas, bank holidays); to: blank = skipped
            - {from: 2026-12-25, to: 2026-12-28}

A change with no `next` yet is waiting for the council's new dates: that bin isn't shown from
the change's date until one is added, and the Bins page says so.

The collections are worked out on the Pi from these rules: nothing is fetched.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

log = logging.getLogger(__name__)

COLOURS = ("blue", "brown", "black", "grey", "green", "purple", "red", "yellow")
TOKENS = {"blue": "BIN_BLUE", "brown": "BIN_BROWN", "black": "BIN_DARK", "grey": "BIN_GREY",
          "green": "BIN_GREEN", "purple": "BIN_PURPLE", "red": "BIN_RED", "yellow": "BIN_YELLOW"}
EVERY = 600.0              # seconds between showings while it's due
UNTIL_NIGHT = 23 * 60      # BINS TONIGHT until 23:00
MORNING = (6 * 60, 9 * 60)  # BIN DAY from 06:00 until 09:00
LOOK_AHEAD = 70            # days of collections worked out for the Bins page


def _date(v) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v).strip()[:10])
    except ValueError:
        return None


def _minutes(v, default: int) -> int:
    try:
        h, m = str(v).strip().split(":")[:2]
        return max(0, min(24 * 60 - 1, int(h) * 60 + int(m)))
    except (ValueError, AttributeError):
        return default


def clock_text(m: int) -> str:
    """06:30 -> 6:30AM, 18:00 -> 6PM (as the council's leaflets put it)."""
    h, mm = divmod(m, 60)
    ap = "AM" if h < 12 else "PM"
    h = h % 12 or 12
    return ("%d:%02d%s" % (h, mm, ap)) if mm else ("%d%s" % (h, ap))


class Bin:
    def __init__(self, raw: dict):
        self.name = str(raw.get("name") or "Bin").strip()[:24]
        self.colour = str(raw.get("colour") or "grey").lower()
        if self.colour not in COLOURS:
            self.colour = "grey"
        # the rules in date order: (from, every weeks, anchor or None = waiting for dates)
        self.rules: List[Tuple[date, int, Optional[date]]] = []
        first = _date(raw.get("next"))
        self.rules.append((date.min, _every(raw.get("every")), first))
        for ch in raw.get("changes") or []:
            if isinstance(ch, dict) and _date(ch.get("from")):
                self.rules.append((_date(ch.get("from")), _every(ch.get("every")), _date(ch.get("next"))))
        self.rules.sort(key=lambda r: r[0])
        self.moved: Dict[date, Optional[date]] = {}
        for mv in raw.get("moved") or []:
            if isinstance(mv, dict) and _date(mv.get("from")):
                self.moved[_date(mv.get("from"))] = _date(mv.get("to"))

    def waiting(self, today: date) -> Optional[date]:
        """The date of a change that has no collection date yet (the council's new dates), if one is
        coming or has started."""
        for frm, _, anchor in self.rules[1:]:
            if anchor is None:
                return frm
        return None

    def every_at(self, d: date) -> int:
        return next((every for frm, every, _ in reversed(self.rules) if frm <= d), 1)

    def _raw(self, start: date, end: date) -> List[date]:
        """The rules' collection dates from start to end, before any one-off moves."""
        out = []
        for i, (frm, every, anchor) in enumerate(self.rules):
            to = self.rules[i + 1][0] - timedelta(days=1) if i + 1 < len(self.rules) else end
            lo, hi = max(start, frm), min(end, to)
            if anchor is None or lo > hi:
                continue
            step = every * 7
            d = anchor + timedelta(days=((lo - anchor).days // step) * step)
            while d <= hi:
                if d >= lo:
                    out.append(d)
                d += timedelta(days=step)
        return out

    def dates(self, start: date, end: date) -> List[date]:
        """Every collection from start to end, inclusive, with the one-off moves applied (a move
        can bring a collection in from just outside the range, or skip one)."""
        out = set()
        for d in self._raw(start - timedelta(days=14), end + timedelta(days=14)):
            to = self.moved.get(d, d) if d in self.moved else d
            if to is not None:
                out.add(to)
        return sorted(d for d in out if start <= d <= end)


def _every(v) -> int:
    try:
        return max(1, min(8, int(v)))
    except (TypeError, ValueError):
        return 1


class Bins:
    def __init__(self, ctx, path: str):
        self.ctx, self.path = ctx, path
        self.enabled = False
        self.bins: List[Bin] = []
        self.evening, self.out_by = 18 * 60, 6 * 60 + 30
        self._lock = threading.Lock()
        self._last_shown = 0.0
        try:
            with open(path) as f:
                self._state = json.load(f)
            if not isinstance(self._state, dict):
                self._state = {}
        except (OSError, ValueError):
            self._state = {}

    def configure(self, cfg: Optional[dict]):
        cfg = cfg or {}
        self.bins = [Bin(b) for b in (cfg.get("list") or []) if isinstance(b, dict)]
        self.enabled = bool(cfg.get("enabled", True)) and bool(self.bins)
        self.evening = _minutes(cfg.get("evening"), 18 * 60)
        self.out_by = _minutes(cfg.get("outBy"), 6 * 60 + 30)

    # ---- what's collected when
    def collections(self, start: date, days: int = LOOK_AHEAD) -> List[Tuple[date, List[Bin]]]:
        end = start + timedelta(days=days)
        by: Dict[date, List[Bin]] = {}
        for b in self.bins:
            for d in b.dates(start, end):
                by.setdefault(d, []).append(b)
        # the rarer bin first (general waste every 3 weeks before food every week)
        return [(d, sorted(by[d], key=lambda b: -b.every_at(d))) for d in sorted(by)]

    def next_collection(self, today: date) -> Optional[Tuple[date, List[Bin]]]:
        c = self.collections(today, 21)
        return c[0] if c else None

    def due(self, now: datetime) -> Optional[Tuple[str, date, List[Bin]]]:
        """("tonight" | "today", the collection date, its bins), or None."""
        if not self.enabled:
            return None
        today, m = now.date(), now.hour * 60 + now.minute
        nxt = self.next_collection(today)
        if nxt is None:
            return None
        d, bins = nxt
        if self._state.get("out") == d.isoformat():
            return None
        if d == today + timedelta(days=1) and self.evening <= m < UNTIL_NIGHT:
            return "tonight", d, bins
        if d == today and MORNING[0] <= m < MORNING[1]:
            return "today", d, bins
        return None

    def spot_due(self, now: datetime, mono: float) -> bool:
        return self.due(now) is not None and mono - self._last_shown >= EVERY

    def shown(self, mono: float):
        self._last_shown = mono

    def out(self, d: Optional[date] = None, now: Optional[datetime] = None):
        """Bins out (from the phone): no more reminders for this collection."""
        if d is None:
            now = now or self.ctx.clock.local(self.ctx.clock.now())
            nxt = self.next_collection(now.date())
            if nxt is None:
                return None
            d = nxt[0]
        with self._lock:
            self._state["out"] = d.isoformat()
            tmp = self.path + ".tmp"
            try:
                with open(tmp, "w") as f:
                    json.dump(self._state, f)
                os.replace(tmp, self.path)
            except OSError as e:
                log.debug("bins: %s", e)
        return d

    def status(self, now: datetime) -> dict:
        """For the Bins page and the Home page."""
        today = now.date()
        due = self.due(now)
        cols = self.collections(today)
        return {
            "enabled": self.enabled,
            "due": None if due is None else {"when": due[0], "date": due[1].isoformat(),
                                             "bins": [b.name for b in due[2]]},
            "out": self._state.get("out"),
            "next": [{"date": d.isoformat(), "bins": [{"name": b.name, "colour": b.colour} for b in bs]}
                     for d, bs in cols[:12]],
            "waiting": [{"name": b.name, "from": b.waiting(today).isoformat()} for b in self.bins
                        if b.waiting(today) is not None],
        }


# ---------------------------------------------------------------- drawing
def colour(name: str):
    from . import design
    return design.ident(TOKENS.get(name, "BIN_GREY"))


def dim(col, f: float):
    return tuple(int(v * f) for v in col)


def bin_icon(img, x: int, y: int, col):
    """A wheelie bin 12 wide and 18 tall: the lid and its handle, a body narrowing to the bottom
    with ribs, a wheel."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    lid = dim(col, 0.65)
    d.rectangle([x, y, x + 11, y + 2], fill=lid)
    d.rectangle([x + 10, y - 1, x + 12, y], fill=lid)
    d.polygon([(x, y + 3), (x + 11, y + 3), (x + 10, y + 15), (x + 1, y + 15)], fill=col)
    for yy in (y + 6, y + 9, y + 12):
        d.line([(x + 2, yy), (x + 9, yy)], fill=dim(col, 0.75))
    from . import design
    d.ellipse([x + 7, y + 13, x + 11, y + 17], fill=design.ident("BIN_WHEEL"))
    d.point((x + 9, y + 15), fill=design.c("QUIET"))


def frames(when: str, d: date, bins: List[Bin], out_by: int, W: int = 128, H: int = 32) -> list:
    """The card: up to three bins bobbing, then held. [(image, seconds)]."""
    from . import design, render
    c = design.c
    shown = bins[:3]
    x_text = 3 + 15 * len(shown) + 2
    room = W - x_text - 1
    first, rest = shown[0], bins[1:]
    left = "BINS TONIGHT" if when == "tonight" else "BIN DAY"
    right = "OUT BY " + clock_text(out_by)
    out = []
    for k in range(5):
        img = render.canvas(W, H)
        design.label(img, left, right, right_col=c("HONOUR") if when == "today" else c("QUIET"))
        for i, b in enumerate(shown):
            bob = (1 if (k + i) % 2 else 0) if k < 4 else 0
            bin_icon(img, 3 + 15 * i, 11 - bob, colour(b.colour))
        top = c("INK") if first.colour in ("black", "grey") else colour(first.colour)
        design.text(img, x_text, 10, design.fit(first.name.upper(), "data_bold", room), "data_bold", top)
        if rest:
            line = "+ " + " + ".join(b.name.upper() for b in rest)
            col = c("INK") if rest[0].colour in ("black", "grey") else colour(rest[0].colour)
            design.text(img, x_text, 21, design.fit(line, "data", room), "data", col)
        design.rail(img, 0.0, colour(first.colour))
        out.append((img, 0.5 if k < 4 else 4.0))
    return out


from .scenes import Scene  # noqa: E402


class Frames(Scene):
    """A list of (image, seconds) as a scene."""

    def __init__(self, seq):
        self.seq = seq

    def frames(self, w, h):
        yield from self.seq
