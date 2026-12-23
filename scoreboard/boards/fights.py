# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Fight night (Dec 2026, wishlist W33): a UFC card from ESPN, in fight week only.

- **Before:** the main event (red and blue corners, records, weight class, rounds), then the
  running order: EARLY PRELIMS 22:00 · PRELIMS SUN 00:00 · MAIN CARD 02:00 in your time.
- **During:** the fight on now with the round and the round clock (R2 3:41, counting down
  between ESPN's readings), the last result (OLIVEIRA WINS · KO/TKO · R2 3:41), what's up next,
  and the results so far, three a page, by part of the card.
- **After:** the main event's result and every result, until the next evening.

What ESPN gives (checked 9 Dec 2026 on UFC 334 and UFC 335): the fights in card order, the early
prelims first and the main event last; each fight's start time, which is its part of the card's
start (so the parts are the fights grouped by time); `order` 1 and 2 for the corners; the weight
class; the rounds; the round and its clock live; `winner`, and how in `details[].type.text`
("Unofficial Winner Decision", "... Submission", "... Kotko" for KO/TKO), with the round and
time it ended. Results are hidden in spoiler mode. Nothing is fetched outside fight week but a
look at the card twice an hour; every 20 seconds while a fight is on.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from PIL.Image import Image

from .. import design, fonts, render
from ..config import duration
from ..espn import parse_time
from ..leagues import FIGHTS, resolve
from ..scenes import HScroll, Live, Scene, Static
from .base import Board
from .leaderboard import _plain

log = logging.getLogger(__name__)

ROUND = 300.0                 # UFC rounds are five minutes
AFTER = timedelta(hours=30)   # results stay up until the evening after the main card starts
TTL_LIVE, TTL_DAY, TTL_IDLE = 20.0, 120.0, 1800.0
PER_PAGE = 3


@dataclass
class Fighter:
    name: str                  # OLIVEIRA (the panel's plain letters)
    record: str = ""
    winner: bool = False
    corner: int = 1            # 1 red, 2 blue


@dataclass
class Fight:
    id: str
    idx: int
    start: Optional[datetime]
    state: str                 # pre / in / post
    period: int
    clock: float               # ESPN's clock, seconds
    shown: str                 # ESPN's displayClock, "3:41"
    detail: str
    rounds: int
    weight: str
    red: Fighter
    blue: Fighter
    method: str = ""           # ESPN's words for how it ended
    part: str = ""             # MAIN CARD / PRELIMS / EARLY PRELIMS

    @property
    def winner(self) -> Optional[Fighter]:
        return self.red if self.red.winner else (self.blue if self.blue.winner else None)

    @property
    def loser(self) -> Optional[Fighter]:
        w = self.winner
        return None if w is None else (self.blue if w is self.red else self.red)

    def vs(self) -> str:
        return "%s V %s" % (self.red.name, self.blue.name)


@dataclass
class Card:
    id: str
    title: str
    fights: List[Fight] = field(default_factory=list)
    parts: List[Tuple[str, datetime]] = field(default_factory=list)

    @property
    def main(self) -> Optional[Fight]:
        return self.fights[-1] if self.fights else None

    @property
    def first(self) -> Optional[datetime]:
        return self.parts[0][1] if self.parts else None

    @property
    def last(self) -> Optional[datetime]:
        return self.parts[-1][1] if self.parts else None


# ------------------------------------------------------------------ reading ESPN
def _surname(a: dict) -> str:
    short = str(a.get("shortName") or a.get("displayName") or "?")
    if ". " in short:
        short = short.split(". ", 1)[1]
    return _plain(short)


def _weight(s: str) -> str:
    s = _plain(s).strip()
    if s.startswith("W "):
        s = "WOMEN'S " + s[2:]
    return s.replace("CATCH WEIGHT", "CATCHWEIGHT")


def _secs(st: dict) -> float:
    try:
        return float(st.get("clock"))
    except (TypeError, ValueError):
        m = re.match(r"^(\d+):(\d\d)$", str(st.get("displayClock") or ""))
        return int(m.group(1)) * 60 + int(m.group(2)) if m else 0.0


def _method(comp: dict) -> str:
    texts = [str(((d.get("type") or {}).get("text")) or "") for d in comp.get("details") or []]
    won = [t for t in texts if "winner" in t.lower() or "draw" in t.lower() or "no contest" in t.lower()]
    return (won or texts or [""])[-1]


def parse(data: dict) -> Optional[Card]:
    evs = data.get("events") or []
    if not evs:
        return None
    ev = evs[0]
    name = str(ev.get("name") or ev.get("shortName") or "UFC")
    title = _plain(name.split(":", 1)[0] if ":" in name else (ev.get("shortName") or name))
    if not title.startswith("UFC"):
        title = "UFC FIGHT NIGHT"
    card = Card(str(ev.get("id") or ""), title)
    for i, comp in enumerate(ev.get("competitions") or []):
        cs = sorted(comp.get("competitors") or [], key=lambda c: c.get("order") or 9)
        if len(cs) != 2:
            continue
        fs = []
        for k, c in enumerate(cs):
            rec = next((r.get("summary") for r in c.get("records") or [] if r.get("summary")), "")
            fs.append(Fighter(_surname(c.get("athlete") or {}), str(rec or ""), bool(c.get("winner")), k + 1))
        st = comp.get("status") or {}
        ty = st.get("type") or {}
        rounds = ((comp.get("format") or {}).get("regulation") or {}).get("periods") or 3
        card.fights.append(Fight(
            str(comp.get("id") or i), i, parse_time(comp.get("startDate") or comp.get("date")),
            str(ty.get("state") or "pre"), int(st.get("period") or 0), _secs(st),
            str(st.get("displayClock") or ""), str(ty.get("detail") or ty.get("shortDetail") or ""),
            int(rounds), _weight((comp.get("type") or {}).get("abbreviation") or ""), fs[0], fs[1],
            _method(comp)))
    starts = sorted({f.start for f in card.fights if f.start})
    names = ["MAIN CARD", "PRELIMS", "EARLY PRELIMS"]
    for k, t in enumerate(reversed(starts)):
        card.parts.insert(0, (names[min(k, 2)], t))
    for f in card.fights:
        f.part = next((n for n, t in card.parts if t == f.start), "MAIN CARD")
    return card


def how(f: Fight) -> Tuple[str, str]:
    """(long, short): ('KO/TKO', 'KO'), ('SPLIT DECISION', 'SPLIT')..."""
    t = f.method.lower()
    if re.search(r"kotko|ko/tko|\btko\b|knock ?out|\bko\b", t):
        return "KO/TKO", "KO"
    if "submission" in t:
        return "SUBMISSION", "SUB"
    if "disqualif" in t or re.search(r"\bdq\b", t):
        return "DISQUALIFICATION", "DQ"
    if "no contest" in t:
        return "NO CONTEST", "NC"
    if "draw" in t or (f.state == "post" and f.winner is None):
        return "DRAW", "DRAW"
    if "decision" in t:
        for kind in ("split", "majority", "unanimous"):
            if kind in t:
                return "%s DECISION" % kind.upper(), {"split": "SPLIT", "majority": "MAJ"}.get(kind, "DEC")
        return "DECISION", "DEC"
    return "", "WIN"


def stops_early(long: str) -> bool:
    return long in ("KO/TKO", "SUBMISSION", "DISQUALIFICATION")


# ------------------------------------------------------------------ the board
class FightsBoard(Board):
    kind = "fights"

    def __init__(self, cfg: dict, ctx):
        super().__init__(cfg, ctx)
        self.lg = resolve(cfg if cfg.get("league") else dict(cfg, league="ufc"), FIGHTS)
        self.key = str(cfg.get("league") or "ufc").lower()
        self.name = cfg.get("name", "Fight night")
        self.days_ahead = int(cfg.get("daysAhead", 5) or 5)
        self.page = duration(cfg.get("pageDelay"), 5.0)
        self.live_time = duration(cfg.get("liveTime"), 15.0)
        self._card: Optional[Card] = None
        self._ticks: Dict[str, Tuple[int, float, float]] = {}     # fight -> (round, clock, when read)
        self._down = False                                          # ESPN's live clock counts down
        self._said: Dict[str, str] = {}

    # ---------------------------------------------------------------- data
    def prefetch(self):
        self.card()

    def card(self) -> Optional[Card]:
        card = parse(self.ctx.espn.leaderboard(self.lg, ttl=self._ttl_now()))
        if card is not None and card.fights and card.first is not None:
            self._card = card
            self._track(card)
        return card

    def _ttl_now(self) -> float:
        """How fresh ESPN's card must be: every 20 s from just before the first fight until the main
        card should be over (or while a fight is on), every 2 minutes in fight week, else twice an hour."""
        c = self._card
        if c is None:
            return TTL_DAY
        now = self.ctx.clock.now()
        if any(f.state == "in" for f in c.fights) or \
                c.first - timedelta(minutes=10) <= now <= c.last + timedelta(hours=6):
            return TTL_LIVE
        if c.first - timedelta(days=self.days_ahead) <= now <= c.last + AFTER:
            return TTL_DAY
        return TTL_IDLE

    def _track(self, card: Card):
        mono = time.monotonic()
        for f in card.fights:
            if f.state == "in":
                old = self._ticks.get(f.id)
                if old is None or (old[0], old[1]) != (f.period, f.clock):
                    if old is not None and old[0] == f.period and abs(f.clock - old[1]) > 2:
                        self._down = f.clock < old[1]
                    self._ticks[f.id] = (f.period, f.clock, mono)
            else:
                self._ticks.pop(f.id, None)
            said = "%s R%d %s %s %s" % (f.state, f.period, f.shown, f.detail, f.method)
            if f.state != "pre" and self._said.get(f.id) != said:       # for checking ESPN's live shape
                self._said[f.id] = said
                log.info("fight night %s: %s (%s)", f.vs(), said, f.part)

    def in_window(self, card: Optional[Card]) -> bool:
        if card is None or card.first is None:
            return False
        now = self.ctx.clock.now()
        return card.first - timedelta(days=self.days_ahead) <= now <= card.last + AFTER

    def live_now(self) -> bool:
        card = self.card()
        return card is not None and any(f.state == "in" for f in card.fights)

    def remaining(self, f: Fight) -> Tuple[float, float]:
        """(seconds left in the round, seconds gone), ticking on from ESPN's last reading."""
        p, clock, at = self._ticks.get(f.id, (f.period, f.clock, time.monotonic()))
        dt = max(0.0, time.monotonic() - at)
        if self._down:
            left = max(0.0, clock - dt)
        else:
            left = max(0.0, ROUND - min(ROUND, clock + dt))
        return left, ROUND - left

    # ---------------------------------------------------------------- words
    def _when(self, t: Optional[datetime], day: bool = True) -> str:
        if t is None:
            return ""
        local = self.ctx.clock.local(t)
        return ("%s %s" % (local.strftime("%a").upper(), local.strftime("%H:%M"))) if day else local.strftime("%H:%M")

    # ---------------------------------------------------------------- frames
    def _corner(self, img, x, y, corner: int):
        design.box(img, x, y, x + 1, y + 6, design.ident("CARD_RED") if corner == 1 else design.ident("KIT_BLUE"))

    def fight_card(self, card: Card, f: Fight, head: str, right: str) -> Image:
        W = self.width
        img = render.canvas(W, self.height)
        design.label(img, design.fit("%s · %s" % (card.title, head), "label",
                                     W - 6 - design.font("label").width(right)), right)
        role = "data_bold"
        fnt = design.font(role)
        room = W - 10
        a, b = f.red.name, f.blue.name
        if fnt.width(a) + fnt.width(b) + 6 > room:
            a, b = design.fit(a, role, room // 2 - 3), design.fit(b, role, room // 2 - 3)
        self._corner(img, 1, 9, 1)
        design.text(img, 4, 9, a, role, design.c("INK"))
        design.text_right(img, W - 4, 9, b, role, design.c("INK"))
        self._corner(img, W - 3, 9, 2)
        design.text(img, 4, 18, f.red.record, "label", design.c("QUIET"))
        design.text_right(img, W - 4, 18, f.blue.record, "label", design.c("QUIET"))
        line = "%s · %d ROUNDS" % (f.weight, f.rounds) if f.weight else "%d ROUNDS" % f.rounds
        design.text_centre(img, 0, W - 1, 25, design.fit(line, "label", W - 4), "label", design.c("QUIET"))
        return img

    def running_order(self, card: Card) -> Image:
        W = self.width
        img = render.canvas(W, self.height)
        first = self.ctx.clock.local(card.first)
        design.label(img, "%s · %s" % (card.title, first.strftime("%a %d %b").upper()))
        last_day = first.date()
        for j, (name, t) in enumerate(card.parts[-3:]):
            y = design.row(j)
            local = self.ctx.clock.local(t)
            when = self._when(t, day=local.date() != last_day)
            last_day = local.date()
            main = name == "MAIN CARD"
            design.text(img, 1, y, name, "data", design.c("INK") if main else design.c("QUIET"))
            design.text_right(img, W - 2, y, when, "data_bold" if main else "data",
                              design.c("INK") if main else design.c("QUIET"))
        return img

    def live_frame(self, card: Card, f: Fight) -> Image:
        W = self.width
        img = render.canvas(W, self.height)
        design.label(img, design.fit(f.vs(), "label", W - 24), "LIVE", right_col=design.c("LIVE"))
        design.text(img, 2, 9, "R%d" % max(1, f.period), "display_xl", design.c("INK"))
        between = "end" in f.detail.lower() and "round" in f.detail.lower()
        left, gone = self.remaining(f)
        if between:
            design.text_right(img, W - 3, 9, "END", "display_xl", design.c("QUIET"))
        else:
            design.text_right(img, W - 3, 9, "%d:%02d" % (int(left) // 60, int(left) % 60), "display_xl",
                              design.c("INK"))
        design.text(img, 2, 25, "OF %d" % f.rounds, "label", design.c("QUIET"))
        design.progress_pips(img, 22, 26, max(1, f.period), f.rounds)
        design.rail(img, 1.0 if between else gone / ROUND, design.c("LIVE"))
        return img

    def result_frame(self, card: Card, f: Fight) -> Image:
        W = self.width
        img = render.canvas(W, self.height)
        design.label(img, "%s · RESULT" % card.title, f.part if f.part != "MAIN CARD" else "")
        long, _ = how(f)
        w = f.winner
        if w is None:                                              # a draw or no contest
            design.text(img, 4, 9, design.fit(f.vs(), "data_bold", W - 8), "data_bold", design.c("INK"))
            design.text(img, 4, 18, long or "NO RESULT", "data", design.c("HONOUR"))
            design.text(img, 4, 26, design.fit("%s · %d ROUNDS" % (f.weight, f.period), "label", W - 6), "label",
                        design.c("QUIET"))
            return img
        self._corner(img, 1, 9, w.corner)
        design.text(img, 4, 9, design.fit(w.name, "data_bold", W - 36), "data_bold", design.c("INK"))
        design.text_right(img, W - 2, 9, "WINS", "data_bold", design.c("LIVE"))
        if stops_early(long):
            line = "%s · R%d %s" % (long, f.period, f.shown)
        elif long:
            line = "%s · %d ROUNDS" % (long, f.period)
            if design.font("data").width(line) > W - 6:
                line = long
        else:
            line = "R%d %s" % (f.period, f.shown)
        design.text(img, 4, 17, design.fit(line, "data", W - 6), "data", design.c("HONOUR"))
        beat = "BEAT %s" % f.loser.name + (" · %s" % f.weight if f.weight else "")
        design.text(img, 4, 26, design.fit(beat, "label", W - 6), "label", design.c("QUIET"))
        return img

    def results_pages(self, card: Card, done: List[Fight], most: int = 0) -> List[Image]:
        """Newest first, three a page, each part of the card under its own heading."""
        W = self.width
        out = []
        parts = [n for n, _ in reversed(card.parts)]
        for part in parts:
            fs = [f for f in reversed(done) if f.part == part]
            for k in range(0, len(fs), PER_PAGE):
                out.append((part, fs[k:k + PER_PAGE]))
        if most:
            out = out[:most]
        imgs = []
        for n, (part, fs) in enumerate(out):
            img = render.canvas(W, self.height)
            design.label(img, "%s · %s" % (card.title, part), "%d/%d" % (n + 1, len(out)) if len(out) > 1 else "")
            for j, f in enumerate(fs):
                y = design.row(j)
                _, short = how(f)
                if short in ("KO", "SUB", "DQ"):
                    short = "%s R%d" % (short, f.period)
                w = f.winner
                right_w = design.font("data").width(short) + 4
                if w is None:
                    design.text(img, 4, y, design.fit(f.vs(), "data_bold", W - 6 - right_w), "data_bold",
                                design.c("QUIET"))
                else:
                    self._corner(img, 1, y, w.corner)
                    design.text(img, 4, y, design.fit(w.name, "data_bold", W - 6 - right_w), "data_bold",
                                design.c("INK"))
                design.text_right(img, W - 2, y, short, "data", design.c("QUIET"))
            if len(out) > 1:
                design.rail_pages(img, len(out), n)
            imgs.append(img)
        return imgs

    # ---------------------------------------------------------------- scenes
    def _hidden(self) -> bool:
        sp = getattr(self.ctx, "spoiler", None)
        return bool(sp()) if callable(sp) else False

    def scenes(self) -> List[Scene]:
        card = self.card()
        if not self.in_window(card):
            return []
        if self.width < 128:
            return self._compact(card)
        hide = self._hidden()
        started = [f for f in card.fights if f.state != "pre"]
        done = [f for f in card.fights if f.state == "post"]
        live = [f for f in card.fights if f.state == "in"]
        main = card.main
        out: List[Scene] = []
        if not started or hide:
            out.append(Static(self.fight_card(card, main, "MAIN EVENT", self._when(main.start)), self.page))
            out.append(Static(self.running_order(card), self.page))
            return out
        if len(done) == len(card.fights):                           # all over
            out.append(Static(self.result_frame(card, main), self.page))
            out += [Static(i, self.page) for i in self.results_pages(card, done[:-1])]
            return out
        for f in live[:1]:
            out.append(Live(lambda t, f=f: self.live_frame(card, f), self.live_time))
        latest = max(done, key=lambda f: f.idx) if done else None
        if latest is not None:
            out.append(Static(self.result_frame(card, latest), self.page))
        if not live:
            nxt = next((f for f in card.fights if f.state == "pre"), None)
            if nxt is not None:
                now = self.ctx.clock.now()
                right = self._when(nxt.start) if nxt.start and nxt.start > now else ""
                head = "MAIN EVENT" if nxt is main else "UP NEXT"
                out.append(Static(self.fight_card(card, nxt, head, right), self.page))
        rest = [f for f in done if f is not latest]
        out += [Static(i, self.page) for i in self.results_pages(card, rest, most=2)]
        return out

    def _compact(self, card: Card) -> List[Scene]:
        """One 64x32 panel: a line that scrolls."""
        f5 = fonts.font("7x13B")
        main = card.main
        live = next((f for f in card.fights if f.state == "in"), None)
        done = [f for f in card.fights if f.state == "post"]
        if self._hidden() or not (live or done):
            parts = [(card.title, render.YELLOW), (main.vs(), render.WHITE), (self._when(main.start), render.GREY)]
        elif live is not None:
            left, _ = self.remaining(live)
            parts = [("R%d %d:%02d" % (live.period, int(left) // 60, int(left) % 60), render.GREEN),
                     (live.vs(), render.WHITE)]
        else:
            last = max(done, key=lambda f: f.idx)
            long, _ = how(last)
            who = last.winner.name + " WINS" if last.winner else last.vs()
            parts = [(card.title, render.YELLOW), (who, render.WHITE), (long or "", render.GREY)]
        strip = render.text_strip([p for p in parts if p[0]], f5, self.height, gap=10)
        return [HScroll(strip, self.scroll_delay)]

