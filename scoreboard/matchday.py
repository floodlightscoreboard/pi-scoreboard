# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Match day for your teams (Saints, United - the teams with a countdown board).

From a couple of hours before kick-off the board turns into a match-day show:
the kick-off clock, the match card (venue, competition, TV), form and league
position, the last five meetings, the weather at the ground and the line-ups.
During the game the live card shows rugby sin-bin timers and red cards, and
after the final whistle the full-time report and the table stay up for a while
before the normal boards come back.

config.yaml:
    matchDay:
      enabled: true            # the takeover before and after the game
      startBefore: "2h"        # match-day show starts this long before kick-off
      keepAfter: "20m"         # full-time report stays this long after the final whistle
      otherBoards: []          # boards to keep in the match-day loop, e.g. [clock, spotify]
      groundWeather: true      # weather at the ground at kick-off
      stadium: false           # Premium: the pixel stadium before kick-off (and duel, playerCards,
                               # weatherEffects, bigMoments: match-day theatre, Dec 2026)
      sinBin: true             # live card: 10-minute yellow-card timers (rugby)
      sinBinTime: "10m"
      redCardTime: "0"         # e.g. "20m" for 20-minute red cards; 0 = just marked
"""
from __future__ import annotations

import logging
import re
import threading
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Dict, List, Optional, Tuple

from PIL import Image

from . import design, fonts, premium, render, style
from .config import duration
from .espn import Game, Team
from .leagues import League
from .scenes import HScroll, Live, Scene, Static

log = logging.getLogger(__name__)

YELLOW_CARD, RED_CARD = design.ident("CARD_YELLOW"), design.ident("CARD_RED")
RESULT = {"W": render.GREEN, "L": render.RED, "D": render.GREY}


@dataclass
class Fixture:
    game: Game
    key: str              # league key, e.g. prem
    lg: League
    team: str             # your team, as written on the countdown board
    board: object         # the countdown board that found it

    @property
    def home(self) -> bool:
        return self.game.home.matches(self.team)

    @property
    def mine(self) -> Team:
        return self.game.home if self.home else self.game.away

    @property
    def other(self) -> Team:
        return self.game.away if self.home else self.game.home

    @property
    def sides(self) -> Tuple[Team, Team]:
        g = self.game
        return (g.home, g.away) if self.lg.home_first else (g.away, g.home)


def _short(t: Team, f, width: int) -> str:
    """Club name that fits: "BATH", "NORTHAMPTON", "MAN UNITED", else the code."""
    for cand in ((t.short_name or t.name), (t.short_name or t.name or "").split(" ")[0], t.name, t.abbr):
        cand = (cand or "").upper()
        if cand and f.width(cand) <= width and (len(cand) >= 4 or cand == t.abbr.upper()):
            return cand
    return t.abbr.upper()


def venue_name(name: str) -> str:
    """'cinch Stadium at Franklin's Gardens' -> "Franklin's Gardens"."""
    name = (name or "").strip()
    if " at " in name:
        name = name.split(" at ", 1)[1]
    return name


def ordinal(n: int) -> str:
    return "%d%s" % (n, "TH" if 10 <= n % 100 <= 20 else {1: "ST", 2: "ND", 3: "RD"}.get(n % 10, "TH"))


class MatchDay:
    def __init__(self, ctx):
        self.ctx = ctx
        self._lock = threading.Lock()
        self._cache: Tuple[float, Optional[Tuple[str, Fixture]]] = (-1e9, None)
        self._was_live: Dict[str, float] = {}       # game id -> when we last saw it live
        self._ended: Dict[str, float] = {}          # game id -> when we saw the final whistle
        self._clock_seen: Dict[str, Tuple[float, float]] = {}
        self._p1_end: Dict[str, float] = {}
        self._card_seen: Dict[tuple, float] = {}
        self.configure({})

    def configure(self, cfg: Optional[dict]):
        cfg = cfg or {}
        self.enabled = bool(cfg.get("enabled", True))
        self.before = duration(cfg.get("startBefore"), 7200.0)
        self.after = duration(cfg.get("keepAfter"), 1200.0)
        self.other_boards = [str(x).lower() for x in (cfg.get("otherBoards") or [])]
        self.weather = bool(cfg.get("groundWeather", True))
        self.sinbin = bool(cfg.get("sinBin", True))
        self.sinbin_time = duration(cfg.get("sinBinTime"), 600.0)
        self.red_time = duration(cfg.get("redCardTime"), 0.0)
        self.live_card = bool(cfg.get("liveCard", True))
        self.card_time = duration(cfg.get("cardTime"), 6.0)
        self.live_time = duration(cfg.get("liveCardTime"), 10.0)
        from . import premium                        # the stats cards and the Pulse are premium
        self.stats_card = bool(cfg.get("statsCard", True)) and premium.module("stats") is not None
        self.pulse = bool(cfg.get("pulse", True)) and premium.module("pulse") is not None
        self.pulse_captions = cfg.get("pulseCaptions", True) is not False    # what the chart says (audit P3)
        self.what_it_means = bool(cfg.get("whatItMeans", True)) and premium.installed()   # after full time (3.3; premium)
        self.tape = cfg.get("taleOfTheTape", False) is True and premium.module("tape") is not None     # W13
        self.clinched = cfg.get("clinched", False) is True and premium.module("clinched") is not None  # W21
        th = premium.module("theatre")                   # match-day theatre (Premium, Dec 2026), all off by default
        self.stadium = cfg.get("stadium", False) is True and th is not None              # W139
        self.duel = cfg.get("duel", False) is True and th is not None                    # W135
        self.player_cards = cfg.get("playerCards", False) is True and th is not None     # W132
        self.weather_fx = cfg.get("weatherEffects", False) is True and th is not None    # W100
        ss = premium.module("seasonstory")              # the story of the season (Premium, Dec 2026), all off
        self.title_race = cfg.get("titleRace", False) is True and ss is not None         # W133
        self.record_watch = cfg.get("recordWatch", False) is True and ss is not None     # W134
        self.final_day = cfg.get("finalDay", False) is True and ss is not None           # W136
        self.rivalry = cfg.get("rivalry", False) is True and ss is not None              # W138
        # Premium, Dec 2026, off by default: the MLB diamond (W34), the cup draw (W153), F1 lights out (W101)
        self.diamond = cfg.get("diamond", False) is True and premium.module("diamond") is not None
        self.cup_draw = cfg.get("cupDraw", False) is True and premium.module("cupdraw") is not None
        self.lights_out = cfg.get("lightsOut", False) is True and premium.module("lightsout") is not None
        self.two_legs = cfg.get("twoLegs", False) is True                # the aggregate on second legs (legs.py, W86)
        self.zone_lines = cfg.get("zoneLines", False) is True and premium.module("zonelines") is not None      # W87
        self.road = cfg.get("roadToFinal", False) is True and premium.module("roadto") is not None       # W82, W83
        self.champions_reel = cfg.get("championsReel", False) is True and premium.module("reel") is not None    # W84
        self.playoffs = cfg.get("playoffs", False) is True and premium.module("playoffs") is not None  # W74-W79
        # Premium, Dec 2026, off by default: the season's collection and the match's extras (W89-W114, W160)
        flag = lambda key, mod: cfg.get(key, False) is True and premium.module(mod) is not None      # noqa: E731
        self.stickers = flag("stickers", "stickers")                   # GOT IT!: the sticker album (W89)
        self.scrapbook = flag("scrapbook", "scrapbook")                # Share this goal (W90)
        self.year_in_sport = flag("yearInSport", "wrapped")            # your year, and your season (W91)
        self.table_shuffle = flag("tableShuffle", "tableshuffle")      # the table moves at full time (W95)
        self.scorer_facts = flag("scorerFacts", "scorerfacts")         # HIS 9TH LEAGUE GOAL (W104)
        self.tifo = flag("tifo", "tifo")                               # the tifo before a big game (W114)
        self.tifo_always = cfg.get("tifoAlways", False) is True
        self.tifo_message = str(cfg.get("tifoMessage") or "").strip()[:40]
        self.breaking_news = flag("breakingNews", "breaking")          # the breaking strap (W160)
        self.lights_after = duration(cfg.get("lightsOutAfter"), 150.0)
        # the match-day arc (Premium, release 2): match day shares the panel until half an hour to go, and half
        # time and full time are each told once
        arc = premium.module("arc") is not None
        self.share = arc and str(cfg.get("sharePanel") or "share").lower() != "all"
        self.tell_once = arc and str(cfg.get("tellOnce") or "once").lower() != "loop"
        self.bin_clock = flag("sinBinClock", "sinbin")                 # the sin bin's own page (W131)
        self.turning = flag("turningPoint", "turning")                 # the turning point, at full time (W159)
        self.slept = flag("whileYouSlept", "slept")                    # last night's results, in the morning (W80)
        self.deadline = flag("deadlineDay", "deadline")                # the transfer window closing (W39)
        self.watch_you = flag("whenYouWatch", "sofa")                  # is it you? (W25)
        self.was_there = flag("iWasThere", "ticket")                   # a ticket for every game you go to (W26)
        self.season_chart = flag("seasonChart", "seasonchart")         # your place after every round (W22)
        self.highlights = flag("highlights", "highlights")             # your highlights show, at night
        self.highlights_at = str(cfg.get("highlightsAt") or "22:30").strip()
        self._cache = (-1e9, None)

    @property
    def W(self):
        return self.ctx.width

    @property
    def H(self):
        return self.ctx.height

    # ============================================================ finding it
    def _candidates(self) -> List[Fixture]:
        clock = self.ctx.clock
        today = clock.now().date()
        out, seen = [], set()
        for cd in getattr(self.ctx, "countdowns", []) or []:
            if not getattr(cd, "team", ""):
                continue
            for key, lg in cd.leagues:
                for day in (today - timedelta(days=1), today, today + timedelta(days=1)):
                    ttl = 60.0 if day == today else 600.0
                    try:
                        sb = self.ctx.espn.day(lg, day, ttl)
                    except Exception as e:
                        log.debug("match day %s %s: %s", key, day, e)
                        continue
                    for g in sb.games:
                        if g.id in seen or not g.involves([cd.team]):
                            continue
                        seen.add(g.id)
                        out.append(Fixture(g, key, lg, cd.team, cd))
        return out

    def current(self, max_age: float = 30.0) -> Optional[Tuple[str, Fixture]]:
        """("pre" | "live" | "post", fixture) for your team's game today, or None.
        Cached for `max_age` seconds - it's asked between every board."""
        mono = time.monotonic()
        with self._lock:
            at, hit = self._cache
            if mono - at < max_age:
                return hit
        hit = None
        if self.enabled:
            try:
                hit = self._find()
            except Exception as e:
                log.warning("match day: %s", e)
        with self._lock:
            self._cache = (mono, hit)
        return hit

    def look_again(self) -> None:
        """Your game has just ended: ask again now, not when the half-minute cache runs out."""
        with self._lock:
            self._cache = (-1e9, None)

    def _find(self) -> Optional[Tuple[str, Fixture]]:
        now = self.ctx.clock.now()
        mono = time.monotonic()
        live, pre, post = [], [], []
        for fx in self._candidates():
            g = fx.game
            if g.state == "in":
                self._was_live[g.id] = mono
                live.append(fx)
            elif g.state == "pre" and g.start:
                to_go = (g.start - now).total_seconds()
                if -1800 <= to_go <= self.before:      # ESPN can be slow to flip to live
                    pre.append((to_go, fx))
            elif g.state == "post" and g.start:
                if g.id in self._was_live and g.id not in self._ended:
                    self._ended[g.id] = mono
                if g.id in self._ended:
                    since = mono - self._ended[g.id]
                else:                                   # finished before we were watching
                    since = (now - g.start).total_seconds() - (6600 if fx.lg.sport == "soccer" else 6300)
                if -600 <= since <= self.after:
                    post.append((since, fx))
        if live:
            return "live", live[0]
        if pre:
            return "pre", min(pre, key=lambda x: x[0])[1]
        if post:
            return "post", min(post, key=lambda x: x[0])[1]
        return None

    def _tv(self, fx: Fixture, summ: dict) -> str:
        md = getattr(self.ctx, "match_detail", None)
        return md.tv_for(fx.key, summ) if md else ""

    def _ko(self, g: Game) -> str:
        local = self.ctx.clock.local(g.start)
        return local.strftime("%H:%M")

    def _crest(self, t: Team, key: str, s: int = 30) -> Image.Image:
        return style.logo_box(self.ctx.logos, t.logo, s, s, key, t.abbr, t.id,
                              fallback_text=t.abbr, fallback_color=render.hex_color(t.color))
    # 1. kick-off clock (the countdown board's own design)

    # ============================================================ the show (premium: matchshow.py)
    def takeover(self) -> Optional[Tuple[str, "Fixture"]]:
        """The match-day show (before kick-off and after full time) is the premium pack's."""
        return None

    def scenes(self, phase: str, fx: "Fixture") -> List[Scene]:
        return []

    # ============================================================ live card
    def _game_secs(self, g: Game) -> Optional[float]:
        """Match clock in seconds, ticking on between ESPN's updates (it pauses at half time)."""
        base = g.clock_secs
        if base is None:
            m = re.match(r"\s*(\d+)", g.clock or "")
            if not m:
                return None
            base = (int(m.group(1)) - 1) * 60.0 + 30
        mono = time.monotonic()
        if getattr(g, "held", False):                      # TV Sync paused (P1.4): the minute waits too,
            self._clock_seen[g.id] = (base, mono)          # and ticks on from here when you resume
            return base
        seen = self._clock_seen.get(g.id)
        if seen is None or seen[0] != base:
            seen = (base, mono)
            self._clock_seen[g.id] = seen
        paused = g.state != "in" or any(k in (g.detail or "").upper() for k in ("HT", "HALF", "BREAK")) \
            or getattr(g, "stale", False)                  # ESPN stopped answering: sin-bin timers wait too
        est = base if paused else base + min(mono - seen[1], 90.0)
        if g.period <= 1:
            self._p1_end[g.id] = max(self._p1_end.get(g.id, 0.0), est)
        return est

    def cards(self, g: Game, plays: List[dict], sport: str) -> List[dict]:
        """Yellow cards still in the bin (rugby) and red cards:
        [{kind, team, player, left (seconds, None = no timer), clock}]"""
        now = self._game_secs(g)
        mono = time.monotonic()
        half = 2400.0 if sport == "rugby" else 2700.0
        reds = [p for p in plays if p.get("kind") == "red"]
        sent_off = {(p.get("team"), p.get("player")) for p in reds}
        out = []

        def served(p) -> float:
            key = (g.id, p.get("team"), p.get("player"), p.get("clock"))
            first = self._card_seen.setdefault(key, mono)
            at = p.get("secs")
            if at is None:
                m = re.match(r"\s*(\d+)", p.get("clock") or "")
                at = (int(m.group(1)) - 1) * 60.0 + 30 if m else None
            if now is None or at is None:
                return mono - first
            if (p.get("period") or (1 if at < half else 2)) <= 1 and g.period >= 2:
                p1 = max(self._p1_end.get(g.id, half), at)
                return (p1 - at) + max(0.0, now - half)
            return now - at

        if self.sinbin and sport == "rugby":
            for p in plays:
                if p.get("kind") != "yellow" or (p.get("team"), p.get("player")) in sent_off:
                    continue
                left = self.sinbin_time - served(p)
                if left > -30:
                    out.append({"kind": "yellow", "team": p.get("team"), "player": p.get("player") or "",
                                "left": left, "clock": p.get("clock") or ""})
        for p in reds:
            left = (self.red_time - served(p)) if self.red_time and sport == "rugby" else None
            out.append({"kind": "red", "team": p.get("team"), "player": p.get("player") or "",
                        "left": left, "clock": p.get("clock") or ""})
        return out

    @staticmethod
    def _card_icon(img, x, y, kind, h=7):
        col = YELLOW_CARD if kind == "yellow" else RED_CARD
        img.paste((0, 0, 0), (x - 1, y - 1, x + 5, y + h + 1))
        img.paste(col, (x, y, x + 4, y + h))

    def live_scene(self, g: Game, key: str, lg: League, plays: List[dict], favs: List[str],
                   seconds: float, hide: bool = False) -> Scene:
        """A favourite's live game: crests, big score, the minute ticking, sin-bin
        timers and red cards along the bottom."""
        def draw(t):
            return self.live_frame(g, key, lg, plays, favs, t, hide)
        from . import cards
        left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
        st = cards._ROLLS.get(g.id)
        if st and not hide and st["pair"] != (left.score or "0", right.score or "0") and seconds > cards.FLARE_TIME:
            # a new score since it was last shown: smooth frames for the roll and flare, then as usual
            first = cards.FLARE_TIME
            from .scenes import Scene

            class _Roll(Scene):
                def frames(self, w, h):
                    yield from Live(draw, first, 0.06).frames(w, h)
                    yield from Live(lambda t: draw(t + first), seconds - first, 0.5).frames(w, h)
            return _Roll()
        if getattr(self, "diamond", False) and lg.sport == "baseball" and not hide and self.W >= 128:
            return Live(draw, seconds, 0.1)              # the diamond: runners and pitches move smoothly
        th = premium.module("theatre") if self.weather_fx and not hide else None
        if th is not None and th.live_kind(g.id):
            return Live(draw, seconds, 0.2)              # rain or snow at the ground: it falls smoothly
        return Live(draw, seconds, 0.5)

    def live_frame(self, g: Game, key: str, lg: League, plays: List[dict], favs: List[str],
                   t: float = 0.0, hide: bool = False) -> Image.Image:
        from . import design
        if design.floodlight() and self.W >= 128:
            from . import cards as fl
            for side in (g.home, g.away):
                if any(side.matches(k) for k in favs):
                    fl.remember_position(self.ctx, lg, g, side)
            img = fl.live_card(self, g, key, lg, plays, favs, t, hide)
            if self.weather_fx and not hide:             # the weather at the ground behind the score (W100)
                th = premium.module("theatre")
                if th is not None:
                    img = th.live_weather(img, g.id, t)
            return img
        W, H = self.W, self.H
        img = render.canvas(W, H)
        left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
        img.paste(self._crest(left, key), (1, 1))
        img.paste(self._crest(right, key), (W - 31, 1))
        x0, x1 = 33, W - 33
        mw = x1 - x0
        fl, fb = style.label_font(), style.bold_font()
        cards = self.cards(g, plays, lg.sport)
        # cards on the crests: yellow while in the bin, red for the rest of the game
        for side, cx, step in ((left, 25, -6), (right, W - 30, 6)):
            mine = [c for c in cards if c["team"] == side.id and (c["kind"] == "red" or (c["left"] or 0) > 0)]
            mine.sort(key=lambda c: c["kind"] != "red")
            for k, c in enumerate(mine[:4]):
                self._card_icon(img, cx + k * step, 1, c["kind"])
        # the minute, or HT / FT
        detail = (g.detail or "").upper()
        if detail in ("HT", "HALFTIME", "HALF TIME", "HALF-TIME") or "HALFTIME" in detail.replace(" ", ""):
            status, scol = "HALF TIME", style.AMBER
        elif g.state == "in" and "'" in (g.clock or ""):
            status, scol = g.clock.upper(), render.GREEN
        else:
            status, scol = (detail or g.clock or "").upper(), render.GREEN if g.state == "in" else render.GREY
        status = style.clip(status, fb, mw - 6)
        sw = fb.width(status) + (4 if g.state == "in" else 0)
        sx = x0 + (mw - sw) // 2
        if g.state == "in":
            if int(t * 2) % 2 == 0 or scol != render.GREEN:
                style.live_dot(img, sx, 3)
            sx += 4
        fb.draw(img, (sx, 0), status, scol)
        # score
        ls, rs = (left.score or "0"), (right.score or "0")
        if hide:
            ls = rs = "?"
        big = fonts.fit(ls + "-" + rs, mw, ("9x18B", "7x13B", "6x10"))
        gap = 3
        ws = [big.width(ls), big.width("-"), big.width(rs)]
        x = x0 + (mw - sum(ws) - 2 * gap) // 2
        y = 6 if big.height >= 18 else 9
        for txt, c, w_ in zip((ls, "-", rs), (render.WHITE, render.GREY, render.WHITE), ws):
            big.draw(img, (x, y), txt, c)
            x += w_ + gap
        # bottom line: sin-bin timers take turns, else red cards, else the last score
        teams = {g.home.id: g.home, g.away.id: g.away}
        bins = [c for c in cards if c["kind"] == "yellow" or c["left"] is not None]
        line: List[Tuple[str, tuple]] = []
        lead = None
        if bins:
            c = bins[int(t // 3) % len(bins)]
            tm = teams.get(c["team"])
            name = (c["player"] or "").split(" ")[-1].upper() or (tm.abbr if tm else "")
            left_s = c["left"] or 0
            if left_s > 0:
                m, s = divmod(int(left_s + 0.999), 60)
                line = [(name + " ", render.WHITE), ("%d:%02d" % (m, s), YELLOW_CARD if c["kind"] == "yellow" else RED_CARD)]
            else:
                line = [(name + " ", render.WHITE), ("BACK ON" if c["kind"] == "yellow" else "REPLACED", render.GREEN)]
            lead = c["kind"]
        else:
            # red cards and the last score take turns
            sc = [p for p in plays if p.get("kind") in ("try", "goal", "own_goal", "penalty", "drop_goal")]
            turns = list(cards) + ([sc[-1]] if sc and not hide else [])
            pick = turns[int(t // 3) % len(turns)] if turns else None
            if pick is not None and pick.get("kind") == "red":
                name = (pick["player"] or "").split(" ")[-1].upper()
                line = [(name + " ", render.WHITE), (pick["clock"], render.GREY)]
                lead = "red"
            elif pick is not None:
                p = pick
                tm = teams.get(p.get("team"))
                what = {"try": "TRY", "goal": "GOAL", "own_goal": "OG", "penalty": "PEN", "drop_goal": "DG"}.get(p["kind"], "")
                name = (p.get("player") or "").split(" ")[-1].upper()
                line = [((tm.abbr + " ") if tm else "", render.GREY), (what + " ", style.AMBER),
                        ((name + " ") if name else "", render.GREY), (p.get("clock") or "", render.GREY)]
        if line:
            text = "".join(s for s, _ in line)
            f = fb if fb.width(text) + (7 if lead else 0) <= mw else fl
            if f.width(text) + (7 if lead else 0) > mw:
                line = [(style.clip(text, f, mw - (7 if lead else 0)), render.WHITE)]
                text = line[0][0]
            tw = f.width(text) + (7 if lead else 0)
            x = x0 + (mw - tw) // 2
            y = H - f.height + (0 if f is fb else -1)
            if lead:
                self._card_icon(img, x + 1, y + f.ascent - 6, lead, 6)
                x += 7
            for s, c in line:
                x = f.draw(img, (x, y), s, c)
        return img
