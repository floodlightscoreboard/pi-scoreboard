# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The calendar board (Dec 2026, wishlist W59): today's and tomorrow's events from your own
calendars, read from their private iCal links (Google: Settings › your calendar › Integrate
calendar › Secret address in iCal format; Apple and Outlook have the same).

- **The pages:** CALENDAR · TODAY, then TOMORROW, three events a page: a chip in the calendar's
  colour, the time (all-day events in gold, without one) and the title. Events that are over
  drop off; with nothing left today and nothing tomorrow the board steps aside.
- **Busy only:** with `busyOnly`, or for an event marked private, the title is BUSY.
- **A reminder:** `reminder` minutes before a timed event (30 by default; 0 = off), a banner
  through the alerts: "IN 30 MIN  DENTIST  15:00".
- **Fetching:** each calendar every 15 minutes, from the poller (never the panel's thread),
  waiting longer after a failure. The links are secrets: they're never logged or shown back in
  full, and the support report hides them.

Board settings: `calendars` ("Family = https://...ics", one a line), `days` (1 or 2),
`busyOnly`, `reminder`, `pageDelay`.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from .. import design, ics, render
from ..config import duration
from ..scenes import Scene, Static
from .base import Board

log = logging.getLogger(__name__)

FETCH_EVERY = 900.0          # seconds
RETRY_AFTER = 1800.0         # after a failure
HEALTH_NAME = "Your calendars"             # what Health calls them: the addresses are private
MAX_BYTES = 6 * 1024 * 1024
PER_PAGE = 3
CAL_COLOURS = ("CAL_1", "CAL_2", "CAL_3", "CAL_4", "CAL_5")


def feeds(raw) -> List[Tuple[str, str]]:
    """The `calendars` setting -> [(name, url)]: "Name = url" lines, or bare links."""
    out = []
    items = raw if isinstance(raw, list) else str(raw or "").replace(",", "\n").splitlines()
    for item in items:
        if isinstance(item, dict):
            name, url = str(item.get("name") or ""), str(item.get("url") or "")
        else:
            s = str(item).strip()
            if "=" in s and not s.lower().startswith(("http", "webcal")):
                name, _, url = s.partition("=")
            elif " = " in s:
                name, _, url = s.partition(" = ")
            else:
                name, url = "", s
        url = url.strip()
        if url.lower().startswith("webcal://"):
            url = "https://" + url[9:]
        if url.lower().startswith("https://"):
            out.append((name.strip() or "Calendar %d" % (len(out) + 1), url))
    return out[:5]


def hidden(url: str) -> str:
    """A link as it may be shown: the site only."""
    from urllib.parse import urlparse
    return urlparse(url).netloc or "a calendar"


class DiaryBoard(Board):
    kind = "calendar"

    def __init__(self, cfg: dict, ctx):
        super().__init__(cfg, ctx)
        self.name = cfg.get("name", "Calendar")
        self.feeds = feeds(cfg.get("calendars"))
        self.days = 2 if int(cfg.get("days", 2) or 2) >= 2 else 1
        self.busy_only = bool(cfg.get("busyOnly", False))
        self.reminder = max(0, min(240, int(cfg.get("reminder", 30) or 0)))
        self.page = duration(cfg.get("pageDelay"), 6.0)
        self._events: Dict[int, List[ics.Event]] = {}
        self._next_fetch: Dict[int, float] = {}
        self._lock = threading.Lock()
        self._reminded: Dict[str, float] = {}
        self.last_error = ""

    # ---------------------------------------------------------------- data
    def prefetch(self):
        self.fetch()

    def fetch(self, force: bool = False):
        now_m = time.monotonic()
        for i, (name, url) in enumerate(self.feeds):
            if not force and now_m < self._next_fetch.get(i, 0.0):
                continue
            self._next_fetch[i] = now_m + FETCH_EVERY
            try:
                text = self._get(url)
                tz = self.ctx.clock.now().tzinfo
                evs = ics.parse(text, tz, keep_after=self.ctx.clock.now() - timedelta(days=1))
                with self._lock:
                    before = self._events.get(i)
                    self._events[i] = evs
                self.last_error = ""
                if before is None or len(before) != len(evs):       # (every 15 minutes, it filled the log)
                    log.info("calendar %d: %d events kept", i + 1, len(evs))       # (not its name: often a person's)
            except Exception as e:
                self._next_fetch[i] = now_m + RETRY_AFTER
                self.last_error = "%s: %s" % (name, type(e).__name__)
                log.warning("calendar %d (%s): %s", i + 1, hidden(url), type(e).__name__)

    def _get(self, url: str) -> str:
        http = self.ctx.http
        if getattr(http, "override", None) is not None:
            data = http.override(url)
            if data is None:
                raise ConnectionError("offline")
            return data
        http.sent(url)

        def ask():
            r = http.session.get(url, timeout=(5, 20), stream=True)
            r.raise_for_status()
            body = r.raw.read(MAX_BYTES + 1, decode_content=True)
            if len(body) > MAX_BYTES:
                raise ValueError("calendar too big")
            return body.decode("utf-8", "replace")
        return http.heard(HEALTH_NAME, ask)          # (never the address: it's private)

    def upcoming(self, now: Optional[datetime] = None) -> List[Tuple[int, ics.Occurrence]]:
        """(calendar, event) from now to the end of tomorrow (or today), in order."""
        now = now or self.ctx.clock.now()
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=self.days)
        out = []
        with self._lock:
            cals = dict(self._events)
        for i, evs in cals.items():
            for o in ics.occurrences(evs, max(now, start), end):
                out.append((i, o))
        out.sort(key=lambda p: (p[1].start.date() if not p[1].all_day else p[1].start.date(),
                                not p[1].all_day, p[1].start))
        return out

    # ---------------------------------------------------------------- the reminder
    def tick(self, now: Optional[datetime] = None):
        """From the poller: fetch when due, and the reminder banner before a timed event."""
        self.fetch()
        if not self.reminder or not self.enabled:
            return
        now = now or self.ctx.clock.now()
        for i, o in self.upcoming(now):
            if o.all_day:
                continue
            lead = (o.start - now).total_seconds()
            key = "%s@%s" % (o.uid, o.start.isoformat())
            if 0 < lead <= self.reminder * 60 and key not in self._reminded:
                self._reminded[key] = time.monotonic()
                if lead < (self.reminder - 10) * 60:
                    continue                     # the board started late: no stale reminder
                al = getattr(self.ctx, "alerts", None)
                if al is not None:
                    title = "BUSY" if (self.busy_only or o.busy) else (o.title.upper() or "EVENT")
                    when = self.ctx.clock.local(o.start).strftime("%H:%M")
                    al.push_text("IN %d MIN" % self.reminder, title, self.colour(i), when)
        cutoff = time.monotonic() - 2 * 86400
        self._reminded = {k: v for k, v in self._reminded.items() if v > cutoff}

    # ---------------------------------------------------------------- drawing
    def colour(self, i: int):
        return design.ident(CAL_COLOURS[i % len(CAL_COLOURS)])

    def scenes(self) -> List[Scene]:
        now = self.ctx.clock.now()
        items = self.upcoming(now)
        if not items:
            return []
        today = now.date()
        days: Dict[int, list] = {0: [], 1: []}
        for i, o in items:
            d = self.ctx.clock.local(o.start).date() if not o.all_day else o.start.date()
            if o.all_day and o.start.date() < today:
                d = today                         # a holiday that began before today
            off = (d - today).days
            if off in days:
                days[off].append((i, o))
            if o.all_day and off == 0 and self.days > 1 and o.end.date() > today + timedelta(days=1):
                days[1].append((i, o))            # still on tomorrow
        out = []
        for off in range(self.days):
            rows = days[off]
            if not rows:
                continue
            pages = [rows[k:k + PER_PAGE] for k in range(0, len(rows), PER_PAGE)][:3]
            for n, page in enumerate(pages):
                title = "CALENDAR · TODAY" if off == 0 else "CALENDAR · TOMORROW"
                right = (now + timedelta(days=off)).strftime("%a").upper()
                if len(pages) > 1:
                    right = "%d/%d" % (n + 1, len(pages))
                out.append(Static(self.page_image(title, right, page), self.page))
        return out

    def page_image(self, title: str, right: str, rows):
        W, H = self.width, self.height
        img = render.canvas(W, H)
        c = design.c
        design.label(img, title, right, right_col=c("QUIET"))
        for k, (i, o) in enumerate(rows):
            y = design.row(k)
            design.chip(img, 1, y, self.colour(i), h=7)
            name = "BUSY" if (self.busy_only or o.busy) else (o.title.upper() or "EVENT")
            if o.all_day:
                design.text(img, 5, y, design.fit(name, "data", W - 6), "data", c("HONOUR"))
            else:
                when = self.ctx.clock.local(o.start).strftime("%H:%M")
                design.text(img, 5, y, when, "data", c("QUIET"))
                design.text(img, 37, y, design.fit(name, "data", W - 38), "data", c("INK"))
        return img
