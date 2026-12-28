# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""On a call (W61, 28 Dec 2026): a light for the study door.

A studio's sign fills the panel: ON A CALL (or your own words), when you're free and how long that is. It turns amber,
NEARLY, for the last two minutes, and green, COME IN, for a minute afterwards. It goes over everything, your live game
included. Goals of yours wait: they're shown once when you've finished, WHILE ON YOUR CALL.

**It comes on** from Home › On a call (15 or 30 minutes, an hour, or until you stop it), from a Shortcut or an iPhone
Focus (`POST /api/oncall?minutes=30`, `?until=11:30`, or neither: until `?off=1`), or, once ticked, for the meetings in
the calendars the Calendar board reads: a timed one that isn't marked as free. Meetings that run straight on from each
other count as one. Stopping a meeting's sign stops it for that meeting.

One that you start lights the panel even when it's off for the night, and it goes off again afterwards; a meeting
doesn't. One that's left on goes off by itself after eight hours.

Settings: `onCall: {words, meetings, calendars, comeIn, holdGoals}`. What's on is kept in data/oncall.json, so a
restart during a call brings the sign straight back.
"""
from __future__ import annotations

import json
import logging
import math
import os
import threading
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageChops

from . import design, render
from .design import box, c, ident, text, text_right
from .scenes import Scene

log = logging.getLogger(__name__)

WORDS = "ON A CALL"
MOST_WORDS = 28
LONGEST = 8 * 3600.0                    # "until I stop", forgotten about
NEARLY = 120.0                          # seconds before the end: amber
COME_IN = 60.0                          # seconds of green afterwards
QUICK = 10.0                            # ...when your team's playing: straight back to the game
MISSED = 8.0                            # seconds for each game you missed
SNAP = 15.0                             # meetings that end this close to the next one run on


def clean_words(s) -> str:
    """What the sign says: capitals, one line, no longer than it can show."""
    s = " ".join(str(s or "").replace("|", " ").split()).upper()
    return s[:MOST_WORDS].strip()


# ================================================================== the sign
@lru_cache(maxsize=4)
def _glass(W: int, bottom: int) -> Tuple[Image.Image, Image.Image, Image.Image]:
    """(the light around it, the metal frame, the glass) of a sign W dots wide whose lower edge is at `bottom`, as masks."""
    N = 3
    x0, y0, x1, y1 = 5.0, 3.0, W - 6.0, float(bottom)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    glow, rim, glass = bytearray(W * 32), bytearray(W * 32), bytearray(W * 32)
    for y in range(32):
        for x in range((W + 1) // 2):                      # (it's the same both ways)
            g = r = i = 0.0
            for q in range(N * N):
                X, Y = x + (q % N + 0.5) / N, y + (q // N + 0.5) / N
                dx, dy = max(x0 + 3 - X, X - (x1 - 3), 0.0), max(y0 + 3 - Y, Y - (y1 - 3), 0.0)
                d = math.hypot(dx, dy) - 3
                if d > 0:
                    g += math.exp(-d / 3.6)
                elif d >= -1.3:
                    r += 1.0
                else:
                    i += min(1.1, max(0.25, 1.10 - ((X - cx) / (W * 0.61)) ** 2 - ((Y - cy) / 15) ** 2 * 0.8))
            for a, v, k in ((glow, g, 255), (rim, r, 255), (glass, i, 230)):
                b = min(255, int(v / (N * N) * k))
                a[y * W + x] = a[y * W + W - 1 - x] = b
    return tuple(Image.frombytes("L", (W, 32), bytes(m)) for m in (glow, rim, glass))     # type: ignore


def _tint(mask: Image.Image, col, k: float, plus=(0, 0, 0)) -> Image.Image:
    """A mask in a colour, k as bright."""
    return Image.merge("RGB", [mask.point([min(255, int(v / 255.0 * (col[n] * k + plus[n]))) for v in range(256)]) for n in range(3)])


def _mix(a, b, k: float) -> tuple:
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def _put(img: Image.Image, words: Image.Image, x: int, y: int, edge) -> None:
    m = words.convert("L").point([0] * 9 + [255] * 247)
    for a, b in ((1, 1), (1, 0), (0, 1)):
        img.paste(Image.new("RGB", words.size, edge), (x + a, y + b), m)
    img.paste(words, (x, y), m)


def _line(s: str, role: str, col, times: int = 1) -> Image.Image:
    f = design.font(role)
    im = render.canvas(max(1, f.width(s)), f.height + 1).convert("RGB")
    text(im, 0, 0, s, role, col)
    im = im.crop(im.getbbox() or (0, 0, 1, 1))
    return im if times == 1 else im.resize((im.width * times, im.height * times), Image.NEAREST)


def _halves(s: str) -> List[str]:
    """Two lines, as even as they go."""
    w = s.split()
    f = design.font("data_bold")
    return min(([" ".join(w[:i]), " ".join(w[i:])] for i in range(1, len(w))),
               key=lambda p: max(f.width(p[0]), f.width(p[1]))) if len(w) > 1 else [s]


def _lettering(s: str, room: int, col) -> List[Image.Image]:
    """The words as big as they'll go: one line, or two small ones."""
    if design.font("data_bold").width(s) * 2 <= room:
        return [_line(s, "data_bold", col, 2)]
    if design.font("display_xl").width(s) <= room:
        return [_line(s, "display_xl", col)]
    if design.font("data_bold").width(s) <= room and " " not in s:
        return [_line(s, "data_bold", col)]
    two = _halves(s)
    if all(design.font("data_bold").width(p) <= room for p in two):
        return [_line(p, "data_bold", col) for p in two]
    return [_line(design.fit(p, "data", room), "data", col) for p in two]


def sign(words: str, colour: str, lit: float = 1.0, left: str = "", right: str = "", W: int = 128) -> Image.Image:
    """The studio light: a glass sign, lit from inside, with a line underneath."""
    col = ident(colour)
    bottom = 21 if left or right else 28
    glow, rim, glass = _glass(W, bottom)
    img = ImageChops.add(ImageChops.add(_tint(glow, col, 0.62 * lit), _tint(rim, col, 0.25 * lit, ident("CALL_FRAME"))),
                         _tint(glass, col, (0.10 + 0.84 * lit) * 255 / 230.0))
    rows = _lettering(words, W - 18, _mix(ident("CALL_DARK"), ident("CALL_LIT"), lit))
    edge = _mix(ident("CALL_EDGE"), tuple(int(v * 0.33) for v in col), lit)
    tall = sum(r.height for r in rows) + 2 * (len(rows) - 1)
    y = int(round((3 + bottom) / 2.0 - tall / 2.0 + 0.4))
    for r in rows:
        _put(img, r, int(round(W / 2.0 - r.width / 2.0)), y, edge)
        y += r.height + 2
    if right:
        text_right(img, W - 6, 25, right, "data_bold", c("INK"))
    if left and design.font("data").width(left) + design.font("data_bold").width(right) + 16 <= W:
        text(img, 6, 25, left, "data", c("QUIET"))
    return img


def spell(seconds: float) -> str:
    """How long it's been: 2:41, or 1:02:41."""
    s = max(0, int(seconds))
    return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)


def left_text(seconds: float) -> str:
    m = max(1, int(math.ceil(seconds / 60.0)))
    return "%d MIN" % m if m < 100 else "%dH %02d" % (m // 60, m % 60)


def _centre(img: Image.Image, W: int, H: int) -> Image.Image:
    if img.size == (W, H):
        return img
    out = render.canvas(W, H).convert("RGB")
    out.paste(img, ((W - img.width) // 2, (H - img.height) // 2))
    return out


FLICKER = ((0.0, .30), (.8, .06), (.1, .08), (.9, .05), (.25, .1), (1.0, 0.0))


class Sign(Scene):
    """The sign for as long as it's on: `state()` says what's on, asked before every picture; None ends it."""

    def __init__(self, state: Callable[[], Optional[dict]], local: Callable[[datetime], datetime], flicker: bool = True):
        self.state, self.local, self.flicker = state, local, flicker

    def picture(self, s: dict, lit: float, W: int) -> Image.Image:
        if s["phase"] == "in":
            return sign("COME IN", "CALL_GREEN", lit, W=W)
        if s["phase"] == "nearly":
            return sign("NEARLY", "CALL_AMBER", lit, "FREE IN", left_text(s["left"]), W=W)
        if s["until"] is None:
            return sign(s["words"], "CALL_RED", lit, "QUIET PLEASE", spell(s["for"]), W=W)
        return sign(s["words"], "CALL_RED", lit, "FREE AT " + self.local(s["until"]).strftime("%H:%M"), left_text(s["left"]), W=W)

    def frames(self, W, H):
        w, was = max(64, min(128, W)), ""
        while True:
            s = self.state()
            if s is None:
                return
            if self.flicker and s["phase"] != was and (was or s["for"] < 5):
                for lit, d in (FLICKER if not was else FLICKER[2:]):
                    if d:
                        yield _centre(self.picture(s, lit, w), W, H), d
            was = s["phase"]
            yield _centre(self.picture(s, 1.0, w), W, H), (1.0 if s["until"] is None else 0.5 if s["left"] is not None and s["left"] < 3 else 1.0)


# ================================================================== what you missed
def _scorers(g, team, since: float) -> str:
    """HART 58', COLE 71': this side's goals, the latest first, as many as fit."""
    out = []
    for p in reversed(g.plays or []):
        if p.get("team") != team.id or p.get("kind") in ("yellow", "red", "shootout", "sub"):
            continue
        name = str(p.get("player") or "").split(" ")[-1].upper()
        when = str(p.get("clock") or "").replace(" ", "")
        if name:
            out.append((name + " " + when).strip())
    return out[0] if out else ""


def missed_card(ev_key: str, lg, g, mine_home: bool, W: int = 128) -> Image.Image:
    """WHILE ON YOUR CALL: the score as it stands now, and who's scored."""
    from .cards import club_colour
    img = render.canvas(W, 32).convert("RGB")
    white, ink = ident("WHITE"), c("INK")
    text(img, 1, 0, "WHILE ON YOUR CALL" if W >= 100 else "MISSED", "data", c("QUIET"))
    over = g.state == "post"
    tag = "FT" if over else str(g.detail or g.clock or "").upper()
    f = design.font("data")
    if f.width(tag) < 34:
        text_right(img, W - 2, 0, tag, "data", c("HONOUR") if over else c("LIVE"))
    top, low = (g.home, g.away) if lg.home_first else (g.away, g.home)
    score = "%s-%s" % (top.score or "0", low.score or "0")
    sw = design.font("display_xl").width(score)
    text_right(img, W - 2, 8, score, "display_xl", white)
    for y, t in ((8, top), (17, low)):
        mine = (t is g.home) == mine_home
        role = "data_bold" if mine else "data"
        box(img, 0, y, 4, y + 6, club_colour(t, lg.sport))
        text(img, 8, y, design.fit((t.short_name or t.name or t.abbr).upper(), role, W - 14 - sw), role, white if mine else ink)
    a, b = _scorers(g, top, 0), _scorers(g, low, 0)
    if lg.sport in ("basketball", "football"):
        a = b = ""
    half = W // 2 - 3
    if a:
        text(img, 1, 25, design.fit(a, "data", half if b else W - 3), "data", c("HONOUR"))
    if b:
        text_right(img, W - 2, 25, design.fit(b, "data", half if a else W - 3), "data", c("HONOUR"))
    return img


# ================================================================== what's on
class OnCall:
    def __init__(self, ctx, path: Optional[str] = None, calendars: Optional[Callable[[], list]] = None):
        self.ctx, self.path = ctx, path
        self.calendars = calendars or (lambda: [])
        self.lock = threading.RLock()
        self.on: Optional[dict] = None              # {"since", "until", "words", "by", "key"}: times as datetimes
        self.green: Optional[Tuple[datetime, float]] = None      # (when it ended, how long COME IN has)
        self.done: Dict[str, float] = {}            # meetings that were stopped: key -> when they'd have ended
        self._lit = False                           # the one that's just finished lit the panel
        self.dark = False                           # Screen off was tapped during it
        self.missed: Dict[str, object] = {}         # game id -> the event with its latest reading
        self.words, self.meetings, self.come_in, self.hold = WORDS, False, True, True
        self.which: List[str] = []
        self._load()

    def configure(self, cfg: Optional[dict]):
        cfg = cfg or {}
        self.words = clean_words(cfg.get("words")) or WORDS
        self.meetings = cfg.get("meetings", False) is True
        self.which = [str(x) for x in cfg.get("calendars") or [] if str(x).strip()]
        self.come_in = cfg.get("comeIn", True) is not False
        self.hold = cfg.get("holdGoals", True) is not False
        if not self.meetings and self.on is not None and self.on["by"] == "meeting":
            self.on = None

    def now(self) -> datetime:
        return self.ctx.clock.now()

    # ---- kept through a restart
    def _load(self):
        if not self.path:
            return
        from . import statefile as sf
        d = sf.dict_of(sf.read(self.path))
        on = sf.dict_of(d.get("on"))
        self.done = {str(k): sf.number(v) for k, v in sf.dict_of(d.get("done")).items()}
        try:
            if on.get("since"):
                self.on = {"since": datetime.fromisoformat(on["since"]), "words": clean_words(on.get("words")),
                           "until": datetime.fromisoformat(on["until"]) if on.get("until") else None,
                           "by": str(on.get("by") or "phone"), "key": str(on.get("key") or "")}
        except (TypeError, ValueError):
            self.on = None

    def _save(self):
        if not self.path:
            return
        on = self.on
        d = {"on": {"since": on["since"].isoformat(), "until": on["until"].isoformat() if on["until"] else None,
                    "words": on["words"], "by": on["by"], "key": on["key"]} if on else None, "done": self.done}
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, self.path)
        except OSError as e:
            log.warning("on a call: couldn't save: %s", e)

    # ---- starting and stopping
    def start(self, minutes: Optional[float] = None, until: Optional[datetime] = None, words: str = "", by: str = "phone") -> dict:
        now = self.now()
        if minutes is not None:
            if not 1 <= minutes <= LONGEST / 60:
                raise ValueError("between 1 minute and 8 hours")
            until = now + timedelta(minutes=minutes)
        if until is not None and not timedelta(0) < until - now <= timedelta(seconds=LONGEST):
            raise ValueError("the time to finish should be within the next 8 hours")
        with self.lock:
            was = self.on
            self.on = {"since": was["since"] if was else now, "until": until, "words": clean_words(words), "by": by, "key": ""}
            self.green, self.dark = None, False
            if was is None:
                self.missed = {}
            if was is not None:
                self._meeting_done(was)                      # (that meeting's sign doesn't come back afterwards)
            self._save()
        log.info("on a call: on%s (%s)", " until " + self.ctx.clock.local(until).strftime("%H:%M") if until else "", by)
        return self.info()

    def stop(self) -> dict:
        with self.lock:
            if self.on is not None:
                self._finish(self.now())
            else:
                self.green = None
        return self.info()

    def _finish(self, at: datetime):
        on, self.on = self.on, None
        self._meeting_done(on)
        self.green = (at, COME_IN) if self.come_in else None
        self._lit = on["by"] != "meeting"
        self._save()
        log.info("on a call: finished, %d game(s) to catch up on", len(self.missed))

    def _meeting_done(self, on: dict):
        for k in on["key"].split("\n") if on["key"] else ():
            self.done[k] = on["until"].timestamp()

    def next(self):
        """Next, on the phone: past COME IN."""
        self.green = None

    def screen_off(self):
        self.dark = True

    # ---- the calendar (from the poller)
    def meeting(self, now: datetime) -> Optional[Tuple[datetime, datetime, str]]:
        """(since, until, which) for the meeting you're in; ones that run straight on count as one."""
        from . import ics
        spans = []
        for b in self.calendars():
            with b._lock:
                cals = dict(b._events)
            for i, (name, _) in enumerate(b.feeds):
                if self.which and name not in self.which:
                    continue
                for o in ics.occurrences(cals.get(i) or [], now, now + timedelta(hours=10)):
                    if not o.all_day and not o.free and timedelta(0) < o.end - o.start <= timedelta(seconds=LONGEST):
                        spans.append((o.start, o.end, "%s@%s" % (o.uid, o.start.isoformat())))
        spans.sort(key=lambda s: s[0])
        hit = None
        for s, e, k in spans:
            if self.done.get(k, 0) >= e.timestamp():
                continue
            if hit is None:
                if s <= now < e:
                    hit = [s, e, k]
            elif s <= hit[1] + timedelta(seconds=SNAP) and e > hit[1]:
                hit[1], hit[2] = e, hit[2] + "\n" + k
        return tuple(hit) if hit else None                    # type: ignore

    def tick(self):
        """From the poller: a meeting that's started, or moved, or been cancelled."""
        now = self.now()
        self.state()                                     # (one that's run its time finishes)
        with self.lock:
            cut = now.timestamp() - 86400
            self.done = {k: v for k, v in self.done.items() if v > cut}
            if not self.meetings or (self.on is not None and self.on["by"] != "meeting"):
                return
            m = self.meeting(now)
            if m is None:
                if self.on is not None and self.on["until"] > now:      # it's been cancelled, or cut short
                    self.on["key"] = ""
                    self._finish(now)
                return
            if self.on is None or (self.on["until"], self.on["key"]) != (m[1], m[2]):
                if self.on is None:
                    self.missed, self.green, self.dark = {}, None, False
                    log.info("on a call: a meeting until %s", self.ctx.clock.local(m[1]).strftime("%H:%M"))
                self.on = {"since": m[0], "until": m[1], "words": "", "by": "meeting", "key": m[2]}
                self._save()

    # ---- for the display
    def state(self) -> Optional[dict]:
        """What the sign says now, or None when it's off."""
        now = self.now()
        with self.lock:
            if self.on is not None:
                end = self.on["until"] or self.on["since"] + timedelta(seconds=LONGEST)
                if now >= end:
                    self._finish(end)
            if self.on is not None:
                on = self.on
                left = (on["until"] - now).total_seconds() if on["until"] else None
                return {"phase": "nearly" if left is not None and left <= NEARLY else "on", "words": on["words"] or self.words,
                        "until": on["until"], "left": left, "for": (now - on["since"]).total_seconds()}
            if self.green is not None:
                ago = (now - self.green[0]).total_seconds()
                if 0 <= ago < self.green[1]:
                    return {"phase": "in", "words": "", "until": None, "left": None, "for": ago}
                self.green = None
        return None

    def active(self) -> bool:
        return self.state() is not None

    def lights(self) -> bool:
        """It lights the panel even when that's off: one you started yourself."""
        if self.dark:
            return False
        s = self.state()
        on = self.on
        return s is not None and (on["by"] != "meeting" if on is not None else self._lit)

    def busy(self) -> bool:
        """You're on the call itself: goals wait."""
        s = self.state()
        return s is not None and s["phase"] != "in"

    def hurry(self):
        """Your team's playing: COME IN is a few seconds, then the game."""
        if self.green is not None:
            self.green = (self.green[0], min(self.green[1], max(QUICK, (self.now() - self.green[0]).total_seconds() + 0.1)))

    # ---- your teams, while you were busy
    def on_event(self, ev):
        g = ev.game
        if not ev.mine or not self.hold or not self.busy() or getattr(g, "hidden", False):
            return
        sp = getattr(self.ctx, "spoiler", None)
        if sp is not None and sp():
            return
        if ev.kind in ("score", "final") or g.id in self.missed:
            self.missed[g.id] = ev

    def waiting(self) -> int:
        return len(self.missed)

    def take(self, favs: List[str], W: int, H: int) -> list:
        """The cards for what you missed, once: [(picture, seconds)]."""
        with self.lock:
            evs, self.missed = list(self.missed.values()), {}
        sp = getattr(self.ctx, "spoiler", None)
        if sp is not None and sp():
            return []
        out = []
        for ev in evs[:4]:
            g = ev.game
            mine_home = any(g.home.matches(k) for k in favs) or not any(g.away.matches(k) for k in favs)
            w = max(64, min(128, W))
            out.append((_centre(missed_card(ev.key, ev.lg, g, mine_home, w), W, H), MISSED))
        return out

    # ---- for the phone
    def info(self) -> dict:
        s, on = self.state(), self.on
        d = {"on": on is not None, "phase": s["phase"] if s else "", "waiting": self.waiting(),
             "settings": {"words": self.words, "meetings": self.meetings, "calendars": self.which, "comeIn": self.come_in,
                          "holdGoals": self.hold},
             "calendars": sorted({n for b in self.calendars() for n, _ in b.feeds})}
        if on is not None and s is not None:
            d.update(words=s["words"], by=on["by"], minutes=None if s["left"] is None else max(1, int(math.ceil(s["left"] / 60.0))),
                     until=self.ctx.clock.local(on["until"]).strftime("%H:%M") if on["until"] else "",
                     since=self.ctx.clock.local(on["since"]).strftime("%H:%M"))
        return d


def parse_until(s: str, now: datetime) -> datetime:
    """"11:30" -> the next time it's half past eleven."""
    h, _, m = str(s).strip().replace(".", ":").partition(":")
    at = now.replace(hour=int(h), minute=int(m or 0), second=0, microsecond=0)
    return at if at > now else at + timedelta(days=1)


