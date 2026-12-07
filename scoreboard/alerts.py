# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Goal and try alerts from other games: a slim banner slides up over whatever
the board is showing - "EPL [GOAL] ARS 2-1 CHE SAKA 67'" - then slides away.

config.yaml:
    alerts:
      enabled: true
      leagues: [epl, ucl, prem, championscup]   # or [all] for every league board
      time: "6s"              # how long each banner stays up
      position: bottom        # or top
      fullTime: false         # a banner when a game in those leagues finishes
      rugbyKicks: true        # penalties and drop goals as well as tries
      rugbyConversions: false # conversions on their own (a try + conversion shows as one)

Your own teams' games are left to the celebrations (and stay hidden in spoiler
mode). Checks every 15 seconds while those leagues have games on, every 10
minutes otherwise.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Dict, List, Optional, Tuple

from PIL import Image

from . import render, style
from .config import duration
from .espn import Game, Team
from .leagues import LEAGUES, League

log = logging.getLogger(__name__)

BAND = 9
# the kind chip's colour token (design.py), by alert kind
CHIP = {"GOAL": "CHIP_GOAL", "TRY": "CHIP_TRY", "PEN": "CHIP_KICK", "DG": "CHIP_KICK", "CON": "CHIP_KICK",
        "FT": "CHIP_FT", "SCORE": "CHIP_KICK"}


@dataclass
class Alert:
    league: str           # short label, e.g. EPL
    kind: str             # GOAL / TRY / PEN / DG / CON / FT / SCORE
    left: Team
    right: Team
    ls: str
    rs: str
    hot: Optional[str]    # "left" / "right": the side that just scored
    who: str = ""
    minute: str = ""
    created: float = field(default_factory=time.monotonic)
    sport: str = "soccer"
    text: str = ""            # a text alert (rival watch, FPL): shown instead of the score line
    glyph: str = ""           # "grin" (rival watch)
    colour: Optional[tuple] = None
    mine: bool = False        # about your own game (NO GOAL): shown even over your live game
    level: str = "normal"     # small: no flash (a dead game); big: five flashes (moments.py)


GRIN = (".#####.", "#######", "##.#.##", "#######", "#.###.#", "##...##", ".#####.")


def text_alert(tag: str, text: str, colour, tail: str = "", glyph: str = "") -> "Alert":
    blank = Team()
    return Alert(tag, tag, blank, blank, "", "", None, tail, "", text=text, glyph=glyph, colour=colour)


def text_strip(a: "Alert", width: int, top: bool = False) -> Image.Image:
    """A text alert's band: a rule and bar in its colour, the grin (or the tag), the text, the tail."""
    from . import design
    from .design import box, text_right
    col = a.colour or style.AMBER
    fl, fb = design.font("label"), design.font("data_bold")
    lead = 9 if a.glyph else fl.width(a.league) + 4
    need = 4 + lead + fb.width(a.text) + (fl.width(a.who) + 6 if a.who else 0) + 2
    w = max(width, need)
    img = render.canvas(w, BAND)
    ry = BAND - 1 if top else 0
    box(img, 0, ry, w - 1, ry, col)
    box(img, 0, 1 if not top else 0, 1, BAND - (1 if top else 2), col)
    y = 1 if not top else 0
    x = 4
    if a.glyph == "grin":
        for gy, row in enumerate(GRIN):
            for gx, ch in enumerate(row):
                if ch == "#":
                    img.putpixel((x + gx, y + gy), col)
        x += 9
    else:
        x = fl.draw(img, (x, y + 1), a.league, col) + 4
    x = fb.draw(img, (x, y), a.text, col)
    if a.who:
        if need <= width:
            text_right(img, w - 2, y + 1, a.who, "label", design.c("QUIET"))
        else:
            fl.draw(img, (x + 6, y + 1), a.who, design.c("QUIET"))
    return img


def _surname(name: str) -> str:
    return name.strip().split(" ")[-1].upper() if name and name.strip() else ""


def _pieces(a: Alert, small_tail: bool, tag: bool):
    fd, fl = style.data_font(), style.label_font()
    pieces = []
    if tag:
        pieces.append(render.text_strip([(a.league, style.AMBER)], fd, BAND - 1))
    chip_w = fl.width(a.kind) + 6
    chip = render.canvas(chip_w, BAND - 1)
    from . import design
    chip.paste(design.c(CHIP.get(a.kind, "CHIP_FT")), (0, 0, chip_w, BAND - 1))
    fl.draw(chip, (3, (BAND - 1 - fl.height) // 2 + 1), a.kind, render.WHITE)
    pieces.append(chip)
    lcol = render.WHITE if a.hot != "right" else render.GREY
    rcol = render.WHITE if a.hot != "left" else render.GREY
    parts = [(a.left.abbr + " ", lcol), (a.ls, style.FAV if a.hot == "left" else render.WHITE), ("-", render.GREY),
             (a.rs, style.FAV if a.hot == "right" else render.WHITE), (" " + a.right.abbr, rcol)]
    pieces.append(render.text_strip(parts, fd, BAND - 1))
    tail = [(a.who, render.WHITE)] if a.who else []
    if a.minute:
        tail.append(((" " if a.who else "") + a.minute, render.GREY))
    if tail:
        pieces.append(render.text_strip(tail, fl if small_tail else fd, BAND - 1))
    return render.hstack(pieces, 4, BAND - 1)


def banner(a: Alert, width: int, top: bool = False) -> Image.Image:
    """The banner strip. Shrinks to fit the panel if it can (scorer in small
    letters, then no league tag); if it still doesn't fit it scrolls."""
    strip = None
    for small, tag in ((False, True), (True, True), (True, False)):
        strip = _pieces(a, small, tag)
        if strip.width + 4 <= width:
            break
    else:
        strip = _pieces(a, False, True)
    out = render.canvas(max(width, strip.width + 4), BAND)
    line = BAND - 1 if top else 0                 # thin amber edge on the side facing the board
    out.paste(style.dim(style.AMBER, 0.55), (0, line, out.width, line + 1))
    out.paste(strip, (2 if strip.width + 4 > width else (width - strip.width) // 2, 0 if top else 1))
    return out


class Alerts:
    def __init__(self, ctx):
        self.ctx = ctx
        self.lock = threading.Lock()
        self.queue: deque = deque(maxlen=8)
        self._scores: Dict[str, tuple] = {}
        self._next: Dict[str, float] = {}
        self._now: Optional[dict] = None        # banner on screen: alert, strip, start, length
        self.configure({}, [], [])

    def configure(self, cfg: Optional[dict], league_boards: List[str], favs: List[str]):
        cfg = cfg or {}
        self.enabled = bool(cfg.get("enabled", True))
        # over your own live game: the Director's corner badge (default) or every banner as usual
        self.during_yours = "banners" if str(cfg.get("duringYourGame", "corner")).lower() == "banners" else "corner"
        want = [str(x).lower() for x in (cfg.get("leagues") or [])]
        if "all" in want:
            want = list(league_boards)
        self.leagues: List[Tuple[str, League]] = [(k, LEAGUES[k]) for k in dict.fromkeys(want) if k in LEAGUES]
        self.time = duration(cfg.get("time"), 6.0)
        self.top = str(cfg.get("position", "bottom")).lower() == "top"
        self.full_time = bool(cfg.get("fullTime", False))
        self.kicks = bool(cfg.get("rugbyKicks", True))
        self.conversions = bool(cfg.get("rugbyConversions", False))
        self.favs = list(favs)
        self.rival_watch = bool(cfg.get("rivals", True))
        self.rivals: List[str] = []

    # ------------------------------------------------------------ checking
    def poll(self):
        """Kept for old callers: the live event engine (events.py) does the looking now."""
        ev = getattr(self.ctx, "events", None)
        if ev is not None:
            ev.poll()

    def keys(self) -> List[str]:
        return [k for k, _ in self.leagues] if self.enabled else []

    def _mine(self, g: Game) -> bool:
        return bool(self.favs) and g.involves(self.favs)

    def on_event(self, ev):
        """A score or full time from the event engine, in a league with alerts on."""
        if not self.enabled or ev.kind not in ("score", "final", "ruled_out"):
            return
        g, lg = ev.game, ev.lg
        if getattr(g, "hidden", False):
            return                      # recorded
        if ev.kind == "ruled_out":
            self._ruled_out(ev)
            return
        if self.rival_watch and self.rivals and not self._mine(g) and g.involves(self.rivals):
            self._rival(ev)             # rival watch: their own style, from any competition
            return
        if ev.key not in self.keys():
            return
        if self._mine(g):
            return                      # your teams: celebrations (or spoiler mode) instead
        left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
        if ev.kind == "final":
            if self.full_time:
                self._push(Alert(lg.short, "FT", left, right, left.score or "0", right.score or "0", None,
                                 sport=lg.sport))
            return
        team = g.home if ev.side == "home" else g.away
        if lg.sport in ("football", "basketball", "baseball", "hockey"):
            self._us_score(ev, lg, g, team, left, right)     # TD / FG / RUN, never "GOAL" (27 Nov)
            return
        kind = self._kind(lg.sport, ev.delta)
        if kind is None:
            return
        play = g.last_play(team.id) or {}
        want = {"GOAL": ("goal", "own_goal"), "TRY": ("try",), "PEN": ("penalty",), "DG": ("drop_goal",),
                "CON": ("conversion",)}.get(kind, ())
        if play.get("kind") == "drop_goal" and kind == "PEN":
            kind = "DG"
        who, minute = "", g.clock if "'" in (g.clock or "") else ""
        if play.get("kind") in want:
            who = "OWN GOAL" if play.get("kind") == "own_goal" else _surname(play.get("player", ""))
            minute = play.get("clock") or minute
        level = "normal"
        try:
            from . import moments
            level = moments.for_banner(self.ctx, g, lg, ev.side == "home")
        except Exception as e:
            log.debug("moment level: %s", e)
        self._push(Alert(lg.short, kind, left, right, left.score or "0", right.score or "0",
                         "left" if team is left else "right", who, minute, sport=lg.sport, level=level))

    def _ruled_out(self, ev):
        """'NO GOAL ARS 1-1 CHE' in AGAINST red (audit P1.5): a goal or try taken off by VAR or the
        TMO. In an alerts league, and in your own games too (no celebration says it there)."""
        g, lg = ev.game, ev.lg
        if ev.key not in self.keys() and not self._mine(g):
            return
        sp = getattr(self.ctx, "spoiler", None)
        if self._mine(g) and sp is not None and sp():
            return                      # spoiler mode: nothing about your game
        if lg.sport == "rugby":
            word = "NO TRY" if ev.delta in (5, 7) else "SCORE CHANGED"
        else:
            word = "NO GOAL"
        left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
        from . import design
        a = text_alert(lg.short, word, design.c("AGAINST"),
                       "%s %s-%s %s" % (left.abbr, left.score or 0, right.score or 0, right.abbr))
        a.mine = self._mine(g)
        self._push(a)

    def _rival(self, ev):
        """Rival watch (premium: rivalwatch.py): 'LEI LOSING 10-24' with a grin."""
        from . import premium
        rival = premium.attr("rivalwatch", "rival")
        if rival is not None:
            rival(self, ev)

    def push_text(self, tag: str, text: str, colour, tail: str = ""):
        """A text banner from elsewhere (FPL points)."""
        if self.enabled:
            self._push(text_alert(tag, text, colour, tail))

    def _us_score(self, ev, lg, g, team, left, right):
        """A score in another NFL, NBA, NHL or MLB game. The NFL: TD, FG, SAFETY or 2-PT (an extra
        point is quiet, as in a celebration); the NBA: no banner for a basket (the score cards keep up,
        and full time still gets one); the NHL: GOAL; MLB: RUN or 2 RUNS. The clock as US boards write
        it ("Q3 6:11", "P2 4:10")."""
        from . import ussports
        if lg.sport == "basketball":
            return
        if lg.sport == "football":
            lp = (getattr(g, "situation", None) or {}).get("lastPlay") or {}
            kind = ussports.nfl_kind(ev.delta, lp.get("type", "") if lp.get("team") in ("", team.id) else "")
            if kind == "PAT":
                return
            kind = ussports.SHORT.get(kind, kind)
        elif lg.sport == "hockey":
            kind = "GOAL"
        else:
            kind = "RUN" if ev.delta == 1 else "%d RUNS" % ev.delta
        minute = ussports.clock_text(g, lg.sport)
        self._push(Alert(lg.short, kind, left, right, left.score or "0", right.score or "0",
                         "left" if team is left else "right", "", minute, sport=lg.sport))

    def _kind(self, sport: str, delta: int) -> Optional[str]:
        if sport != "rugby":
            return "GOAL"
        if delta in (5, 7):
            return "TRY"
        if delta == 3:
            return "PEN" if self.kicks else None
        if delta == 2:
            return "CON" if self.conversions else None
        return "SCORE" if self.kicks else None

    def _push(self, a: Alert):
        with self.lock:
            self.queue.append(a)
        log.info("alert: %s %s %s", a.league, a.kind, a.text or "%s %s-%s %s" % (a.left.abbr, a.ls, a.rs, a.right.abbr))

    def test(self) -> bool:
        """A sample banner for the control page."""
        t1 = Team(id="1", abbr="ARS", name="Arsenal", color="EF0107")
        t2 = Team(id="2", abbr="CHE", name="Chelsea", color="034694")
        self._push(Alert("EPL", "GOAL", t1, t2, "2", "1", "left", "SAKA", "67'"))
        return True

    def clear(self, keep_mine: bool = False):
        """Drop the banners waiting (and the one showing); keep_mine: except ones about your game."""
        with self.lock:
            if keep_mine:
                self.queue = deque((a for a in self.queue if a.mine), maxlen=self.queue.maxlen)
                if self._now is not None and not self._now["a"].mine:
                    self._now = None
            else:
                self.queue.clear()
                self._now = None

    # ------------------------------------------------------------- showing
    SLIDE = 0.3
    FLASH = 0.15         # each flash and each gap (Floodlight)

    def active(self) -> bool:
        """A banner is on screen (or one is waiting and can start now)."""
        mono = time.monotonic()
        with self.lock:
            if self._now is not None and mono - self._now["start"] >= self._now["length"]:
                self._now = None
            while self._now is None and self.queue:
                a = self.queue.popleft()
                if mono - a.created > 180:
                    continue                    # stale (the screen was busy for ages)
                from . import design
                flash = None
                if a.text:
                    strip = text_strip(a, self.ctx.width, self.top)
                elif design.floodlight() and self.ctx.width >= 48:      # 128 wide, or the compact family
                    from .cards import alert_strips
                    strip, flash = alert_strips(a, self.ctx.width, self.top)
                else:
                    strip = banner(a, self.ctx.width, self.top)
                over = max(0, strip.width - self.ctx.width)
                scroll = over * 0.03 + (1.5 if over else 0)
                from .moments import flashes
                self._now = {"a": a, "strip": strip, "flash": flash, "start": mono, "over": over,
                             "flashes": flashes(getattr(a, "level", "normal")),
                             "length": self.SLIDE * 2 + max(self.time, scroll + 2.0)}
                fl = getattr(self.ctx, "flight", None)
                if fl is not None:              # the flight recorder: a banner went over the board
                    what = a.text or "%s %s %s-%s %s" % (a.kind, a.left.abbr, a.ls, a.rs, a.right.abbr)
                    fl.mark("banner", ("%s %s" % (a.league, what)).strip(), "alert", self._now["length"])
            return self._now is not None

    def compose(self, img: Image.Image) -> Image.Image:
        """The frame with the banner on it (if one is showing)."""
        if not self.active():
            return img
        n = self._now
        t = time.monotonic() - n["start"]
        L = n["length"]
        k = min(1.0, t / self.SLIDE, max(0.0, (L - t) / self.SLIDE))
        shown = int(round(BAND * k))
        if shown <= 0:
            return img
        strip = n["strip"]
        # Floodlight: three quick flashes in the scoring club's colour once it's up
        if n.get("flash") is not None and self.SLIDE <= t < self.SLIDE + 2 * n.get("flashes", 3) * self.FLASH:
            if int((t - self.SLIDE) / self.FLASH) % 2 == 0:
                strip = n["flash"]
        x = 0
        if n["over"]:
            x = int(min(n["over"], max(0.0, t - self.SLIDE - 1.2) / 0.03))
        band = strip.crop((x, 0, x + self.ctx.width, BAND))
        out = img.convert("RGB").copy()
        H = out.height
        if self.top:
            out.paste(band.crop((0, BAND - shown, self.ctx.width, BAND)), (0, 0))
        else:
            out.paste(band.crop((0, 0, self.ctx.width, shown)), (0, H - shown))
        return out
