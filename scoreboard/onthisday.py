# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""On this day in sport (Dec 2026, wishlist W65), off until switched on (Settings: `onThisDay`).

Once a day the board reads Wikipedia's "on this day" lists for today's date (events and births,
from the Wikimedia feed API) and picks a sporting moment and a sportsperson born today. Sport is
recognised from the linked articles' short descriptions ("English rugby union player", "2021
Formula One motor race"); your own sports (from your boards) and British and Irish subjects are
preferred. Most dates have only one or two sporting events, so the birthday fills the gap. Only the
two picks are kept (data/onthisday.json), never the lists.

Between boards, 08:30-22:00, at most every `every` (3h), the two take turns:
ON THIS DAY · 12 DEC / 2021 in gold / the event scrolling; BORN ON THIS DAY / the name / the sport
and the age today (or the year, for someone no longer living). Wikipedia's text is CC BY-SA:
credited WIKIPEDIA on the card and in the Guide.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import date, datetime
from typing import Dict, List, Optional

log = logging.getLogger(__name__)

URL = "https://api.wikimedia.org/feed/v1/wikipedia/en/onthisday/%s/%02d/%02d"
UA = "PiFloodlightScoreboard/%s (https://github.com/floodlightscoreboard/pi-scoreboard)"
MAX_BYTES = 3 * 1024 * 1024
HOURS = (8 * 60 + 30, 22 * 60)
SPORTS = {
    "rugby": r"rugby",
    "soccer": r"footballer|association football|football club|football manager|fa cup|premier league|world cup final",
    "cricket": r"cricket",
    "f1": r"racing driver|formula one|grand prix",
    "tennis": r"tennis",
    "golf": r"golfer|golf",
    "boxing": r"boxer|boxing",
    "athletics": r"athlete|sprinter|runner|marathon|hurdler|decathlete|long jumper|high jumper|olympic",
    "cycling": r"cyclist|tour de france",
    "racing": r"jockey|grand national|derby winner",
    "snooker": r"snooker|darts",
    "us": r"american football|basketball|baseball|ice hockey|super bowl|nba|nfl|nhl",
}
HOME = r"\b(english|british|scottish|welsh|northern irish|irish|england|scotland|wales|great britain)\b"
LABEL = {"rugby": "RUGBY", "soccer": "FOOTBALL", "cricket": "CRICKET", "f1": "FORMULA 1", "tennis": "TENNIS",
         "golf": "GOLF", "boxing": "BOXING", "athletics": "ATHLETICS", "cycling": "CYCLING", "racing": "RACING",
         "snooker": "SNOOKER", "us": "US SPORT"}


def _sport(text: str) -> Optional[str]:
    t = text.lower()
    for k, pat in SPORTS.items():
        if re.search(pat, t):
            return k
    return None


def _score(sport: Optional[str], text: str, yours: set, notable: bool) -> int:
    if sport is None:
        return -1
    return (3 if sport in yours else 1) + (2 if re.search(HOME, text.lower()) else 0) + (1 if notable else 0)


def pick_event(data: dict, yours: set) -> Optional[dict]:
    best, best_s = None, 0
    for e in (data or {}).get("events") or []:
        pages = e.get("pages") or []
        blob = " ".join([e.get("text", "")] + [str(p.get("description") or "") for p in pages])
        sp = _sport(blob)
        s = _score(sp, blob, yours, any(p.get("thumbnail") for p in pages))
        if sp and s > best_s and e.get("year"):
            best, best_s = {"kind": "event", "year": int(e["year"]), "text": str(e.get("text", "")).strip(),
                            "sport": sp}, s
    return best


_DIED = re.compile(r"\(\s*(?:born\s+)?[^()]*?\d{4}\s*[–-]\s*[^()]*?\d{4}\s*\)")


def pick_birth(data: dict, yours: set) -> Optional[dict]:
    best, best_s = None, 0
    for e in (data or {}).get("births") or []:
        pages = e.get("pages") or []
        if not pages or not e.get("year"):
            continue
        p = pages[0]
        desc = str(p.get("description") or "")
        sp = _sport(desc)
        s = _score(sp, desc, yours, bool(p.get("thumbnail")))
        if sp and s > best_s:
            title = str((p.get("titles") or {}).get("normalized") or p.get("title") or "").replace("_", " ")
            title = re.sub(r"\s*\(.*?\)$", "", title)              # "John Smith (rugby union)" -> "John Smith"
            alive = not _DIED.search(str(p.get("extract") or ""))
            best, best_s = {"kind": "birth", "year": int(e["year"]), "name": title, "sport": sp,
                            "desc": desc, "alive": alive}, s
    return best


def your_sports(cfg: dict) -> set:
    """The sports on your boards, as this module names them."""
    from .leagues import LEAGUES
    out = set()
    for b in cfg.get("boards") or []:
        if not isinstance(b, dict):
            continue
        for key in [b.get("league")] + list(b.get("leagues") or []):
            lg = LEAGUES.get(str(key or "").lower())
            if lg is None:
                continue
            sp = {"soccer": "soccer", "rugby": "rugby", "cricket": "cricket", "golf": "golf", "racing": "f1",
                  "football": "us", "basketball": "us", "hockey": "us", "baseball": "us"}.get(lg.sport)
            if sp:
                out.add(sp)
    return out or {"soccer", "rugby"}


class OnThisDay:
    def __init__(self, ctx, path: str):
        self.ctx, self.path = ctx, path
        self.enabled = False
        self.every = 3 * 3600.0
        self._picks: Dict = {}
        self._last = 0.0
        self._turn = 0
        self._next_try = 0.0
        self._cfg: dict = {}
        try:
            with open(path) as f:
                self._picks = json.load(f)
        except (OSError, ValueError):
            self._picks = {}

    def configure(self, cfg: Optional[dict], app_cfg: Optional[dict] = None):
        from .config import duration
        cfg = cfg or {}
        self.enabled = bool(cfg.get("enabled", False))
        self.every = max(1800.0, duration(cfg.get("every"), 3 * 3600.0))
        self._cfg = app_cfg or {}

    def tick(self):
        """From the poller: the day's picks, once a day."""
        if not self.enabled:
            return
        today = self.ctx.clock.now().date()
        if self._picks.get("date") == today.isoformat() or time.monotonic() < self._next_try:
            return
        self._next_try = time.monotonic() + 1800
        try:
            yours = your_sports(self._cfg)
            ev = pick_event(self._get(URL % ("events", today.month, today.day)), yours)
            bi = pick_birth(self._get(URL % ("births", today.month, today.day)), yours)
        except Exception as e:
            log.info("on this day: %s", type(e).__name__)
            return
        self._picks = {"date": today.isoformat(), "event": ev, "birth": bi}
        log.info("on this day: %s; %s", ev and ev["year"], bi and bi["name"])
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w") as f:
                json.dump(self._picks, f)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def _get(self, url: str) -> dict:
        http = self.ctx.http
        if getattr(http, "override", None) is not None:
            data = http.override(url)
            if data is None:
                raise ConnectionError("offline")
            return data
        from .version import version
        http.sent(url)

        def ask():
            r = http.session.get(url, timeout=(5, 20), stream=True, headers={"User-Agent": UA % version()})
            r.raise_for_status()
            body = r.raw.read(MAX_BYTES + 1, decode_content=True)
            if len(body) > MAX_BYTES:
                raise ValueError("too big")
            return json.loads(body)
        return http.heard(url, ask)

    def picks(self) -> List[dict]:
        if self._picks.get("date") != self.ctx.clock.now().date().isoformat():
            return []
        return [p for p in (self._picks.get("event"), self._picks.get("birth")) if p]

    def due(self, mono: float) -> bool:
        if not self.enabled or mono - self._last < self.every:
            return False
        now = self.ctx.clock.now()
        m = now.hour * 60 + now.minute
        return HOURS[0] <= m < HOURS[1] and bool(self.picks())

    def next_frames(self, W: int = 128, H: int = 32) -> list:
        ps = self.picks()
        if not ps:
            return []
        p = ps[self._turn % len(ps)]
        self._turn += 1
        self._last = time.monotonic()
        return frames(p, self.ctx.clock.now().date(), W, H)


def _plain(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.replace("–", "-").replace("—", "-").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"[^\x20-\x7e]", "", s).upper().rstrip(".")


def frames(p: dict, today: date, W: int = 128, H: int = 32) -> list:
    from . import design, render
    c = design.c
    gold = c("HONOUR")
    if p["kind"] == "birth":
        img = render.canvas(W, H)
        design.label(img, "BORN ON THIS DAY", "WIKIPEDIA", right_col=c("QUIET"))
        name = _plain(p["name"])
        role = "display" if design.font("display").width(name) <= W - 4 else "data_bold"
        design.text(img, 2, 8 if role == "display" else 10, design.fit(name, role, W - 4), role, c("INK"))
        tail = ("%d TODAY" % (today.year - p["year"])) if p.get("alive") else "BORN %d" % p["year"]
        line = "%s · %s" % (LABEL.get(p["sport"], "SPORT"), tail)
        design.text(img, 2, 23, design.fit(line, "data", W - 4), "data", gold)
        design.rail(img, 0.0, gold)
        return [(img, 5.0)]
    base = render.canvas(W, H)
    design.label(base, "ON THIS DAY · " + today.strftime("%-d %b").upper(), "WIKIPEDIA", right_col=c("QUIET"))
    design.text(base, 2, 9, str(p["year"]), "display", gold)
    design.text(base, 34, 11, LABEL.get(p["sport"], "SPORT"), "data", c("QUIET"))
    design.rail(base, 0.0, gold)
    fnt = design.font("data_bold")
    text = _plain(p["text"])
    room = W - 4
    w = fnt.width(text)
    if w <= room:
        img = base.copy()
        fnt.draw(img, (2, 23), text, c("INK"))
        return [(img, 5.0)]
    strip = render.canvas(w + 2, fnt.height + 1)
    fnt.draw(strip, (0, 0), text, c("INK"))
    out = []
    for o in [0] * 20 + list(range(0, w - room + 1, 2)) + [w - room] * 25:
        img = base.copy()
        img.paste(strip.crop((o, 0, o + room, fnt.height + 1)), (2, 23))
        out.append((img, 0.05))
    return out
