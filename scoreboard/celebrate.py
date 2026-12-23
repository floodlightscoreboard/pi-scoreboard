# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Score celebrations: short animations when a favourite team scores, concedes or wins.

The league boards spot score changes for your favourite teams and hand them to
`Celebrations`, which the main loop checks between frames. Each animation is a
Scene drawn frame by frame (50 ms a frame) on the fly.

Themes:
  saints  - Northampton-style: green/gold/black kit, pointed crosses, Shoe Army
  united  - red/black/gold, ball into the net, flashing GOAL!
  auto    - any other favourite, using the team's own colour from ESPN
"""
from __future__ import annotations

import logging
import math
import os
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache
from types import SimpleNamespace as NS
from typing import Callable, Dict, Iterator, List, Optional

from PIL import Image, ImageDraw

from . import fonts, render
from .espn import Game, Team
from .scenes import Scene

log = logging.getLogger(__name__)


BLACK, WHITE = (0, 0, 0), (255, 255, 255)
GREEN, GOLD, DKGREEN = (0, 140, 60), (255, 190, 0), (0, 60, 25)
RED, DKRED, UGOLD = (218, 18, 26), (90, 0, 6), (255, 205, 0)
SKIN, HAIR, BALL = (225, 170, 130), (60, 35, 20), (150, 75, 30)


def lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def auto_theme(team: Team) -> dict:
    """Theme for a favourite without a hand-made one: built from its ESPN colours."""
    prim = render.brighten(render.hex_color(team.color, (0, 120, 220)), 70)
    alt = render.hex_color(team.alt_color, WHITE)
    if abs(sum(alt) - sum(prim)) < 120:
        alt = WHITE
    name = (team.short_name or team.abbr or "").upper()
    return {"style": "auto", "name": name, "primary": prim, "secondary": alt, "third": BLACK,
            "dark": tuple(int(v * 0.3) for v in prim), "shorts": BLACK, "socks": prim,
            "firework": prim, "win": "%s WIN!" % (team.abbr or name), "chant": "COME ON %s!" % name,
            "shoes": False, "crosses": False}


# ----------------------------------------------------------------- lettering


# ------------------------------------------------------------------- events
@dataclass
class Event:
    kind: str                 # score | conceded | win
    what: str                 # TRY, TRY+CONV, PENALTY, CONVERSION, DROP GOAL, GOAL, SCORE, WIN
    sport: str                # rugby / soccer / ...
    left: Team
    right: Team
    lscore: str
    rscore: str
    fav_left: bool            # favourite on the left of the score card
    scorer_left: bool         # which side just scored
    tag: str                  # line above the score, e.g. "TRY! 52'"
    theme: dict
    league: str = ""
    created: float = field(default_factory=time.monotonic)
    scorer: str = ""          # for the replay banner, e.g. "Tommy Freeman"
    minute: str = ""
    lookup: Optional[Callable[[], Optional[tuple]]] = None   # finds the scorer later if ESPN was slow
    summary: Optional[Callable[[], dict]] = None   # the match page: the scorer's number and the kit (W18)
    plays: list = field(default_factory=list)      # the game's scores so far: the kicker's record today (W06)
    replay: bool = True
    key: tuple = ()           # (game id, ...) as queued: a score ruled out takes its celebration back
    level: str = "normal"     # small / normal / big (moments.py, audit P3 #19)
    final: str = ""           # a win in a final: its title ("SUPER BOWL LXI"), for the confetti (premium)
    final_word: str = ""      # ...and the word under the winners' name ("CHAMPIONS")
    extra: dict = field(default_factory=dict)      # sport-specific detail (MLB: runs, distance, inning)


class Animation(Scene):
    def __init__(self, gen: Callable[[], Iterator[Image.Image]], delay: float = 0.05):
        self.gen, self.delay = gen, delay

    def frames(self, w, h):
        for img in self.gen():
            yield img, self.delay


# ------------------------------------------------------------------ drawing
class Artist:
    """Draws the animation frames. Layout is designed for 128x32."""

    def __init__(self, w: int, h: int, logo: Callable[[Team, str, int], Optional[Image.Image]]):
        self.W, self.H, self.logo = w, h, logo
        self._sprites: Dict[str, Image.Image] = {}

    # -- helpers --
    def centre(self, img, sprite, dy=0):
        render.paste(img, sprite, ((self.W - sprite.width) // 2, (self.H - sprite.height) // 2 + dy))


    def team_box(self, t: Team, league: str) -> Image.Image:
        H = self.H
        box = render.canvas(H, H)
        lg = self.logo(t, league, H)
        if lg is not None:
            render.paste(box, lg, ((H - lg.width) // 2, (H - lg.height) // 2))
        else:
            box = render.draw_box_badge(H, H, t.abbr, render.hex_color(t.color))
        return box

    def score_card(self, ev: Event, t: float, bg=BLACK, grey=False) -> Image.Image:
        W, H = self.W, self.H
        img = render.canvas(W, H, bg)
        if W < 96:                                # one 64x32 panel: small crests, room for the score
            s = 16
            for t_, x in ((ev.left, 0), (ev.right, W - s)):
                lg = self.logo(t_, ev.league, s)
                b = render.canvas(s, s) if lg is not None else render.draw_box_badge(s, s, t_.abbr,
                                                                                    render.hex_color(t_.color))
                if lg is not None:
                    render.paste(b, lg, ((s - lg.width) // 2, (s - lg.height) // 2))
                img.paste(b, (x, 10))
            x0, x1 = s, W - s
        else:
            img.paste(self.team_box(ev.left, ev.league), (0, 0))
            img.paste(self.team_box(ev.right, ev.league), (W - H, 0))
            x0, x1 = H, W - H
        tagcol = (200, 200, 200) if grey else ev.theme["secondary"]
        if ev.kind in ("conceded", "missed"):
            tagcol = render.GREY
        f = fonts.fit(ev.tag, x1 - x0 - 2, ("6x10", "5x7", "4x6"))
        render.text_centered(img, 0, render.truncate(ev.tag, f, x1 - x0 - 2), f, tagcol, x0, x1)
        ls, rs = str(ev.lscore or 0), str(ev.rscore or 0)
        fb = fonts.fit(ls + "-" + rs, x1 - x0 - 2, ("9x18B", "7x13B", "6x10"))
        x = x0 + (x1 - x0 - fb.width(ls + "-" + rs)) // 2
        y = 12 if fb.height > 13 else 14
        hot = (255, 80, 80) if ev.kind == "conceded" else tagcol
        flash = lerp(WHITE, hot, abs(math.sin(t * 8)))
        if ev.kind in ("missed", "opp_missed"):
            flash = WHITE                     # nothing changed on the scoreboard
        x = fb.draw(img, (x, y), ls, flash if ev.scorer_left else WHITE)
        x = fb.draw(img, (x, y), "-", render.GREY)
        fb.draw(img, (x, y), rs, WHITE if ev.scorer_left else flash)
        return img

    def card_frames(self, ev: Event, n=40):
        for i in range(n):
            yield self.score_card(ev, i / n)

    # the free board's one standard celebration: the score card, flashing in the club's colour. The full
    # celebrations (tries, goals, wins in the club's style, scorer banners, big finales) are the premium
    # pack's (fullcelebrate.py, FullArtist)
    def scene(self, ev: Event) -> Animation:
        return Animation(lambda: self.card_frames(ev))

    def scaled(self, ev: Event) -> Scene:
        return self.scene(ev)


    # -- replay banner: who scored, big, before the new score --
    BANNER_WORD = {"TRY": "TRY", "TRY+CONV": "TRY", "PENALTY": "PENALTY", "CONVERSION": "CONVERTED",
                   "DROP GOAL": "DROP GOAL", "GOAL": "GOAL", "SCORE": "SCORE", "MISSED": "CONVERSION MISSED",
                   # US sports (ussports.py)
                   "TD": "TD", "FG": "FIELD GOAL", "SAFETY": "SAFETY", "2PT": "2-PT GOOD", "PAT MISSED": "PAT NO GOOD",
                   "2PT MISSED": "2-PT NO GOOD", "RUN": "RUN", "BUZZER": "BUZZER-BEATER", "PPG": "POWER PLAY GOAL"}


# --------------------------------------------------------------- manager
SUFFIXES = {"JR", "JR.", "SR", "SR.", "II", "III", "IV", "V"}


def _surname(name: str) -> str:
    """The last name: 'James Cook III' -> COOK (US suffixes skipped)."""
    parts = (name or "").strip().split()
    while len(parts) > 1 and parts[-1].upper() in SUFFIXES:
        parts.pop()
    return parts[-1].upper() if parts else ""


def rugby_what(delta: int, play: str) -> str:
    p = (play or "").lower()
    if "drop" in p:
        return "DROP GOAL"
    if "penalty try" in p:
        return "TRY"
    if delta == 7:
        return "TRY+CONV"
    if delta >= 5:
        return "TRY"
    if delta == 3:
        return "PENALTY"
    if delta == 2:
        return "CONVERSION"
    return "SCORE"


SHORT = {"TRY": "TRY", "TRY+CONV": "TRY", "PENALTY": "PEN", "CONVERSION": "CONV",
         "DROP GOAL": "DROP GOAL", "SCORE": "SCORE", "GOAL": "GOAL"}


LABEL = {"TRY": "TRY!", "TRY+CONV": "TRY!", "PENALTY": "PENALTY", "CONVERSION": "CONVERSION",
         "DROP GOAL": "DROP GOAL", "SCORE": "SCORE!"}


class Celebrations:
    """Queue of pending celebrations, plus the settings for them."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.lock = threading.Lock()
        self.queue: deque = deque()
        self.played: List[Event] = []
        self.enabled, self.opposition, self.wins = True, True, True
        self.scale = True
        self.max_age = 600.0
        self.themes: Dict[str, str] = {}
        self._seen = set()
        self._last: Dict[str, tuple] = {}    # theme style -> (Game, league key, sport, home_first)
        self._last_team: Dict[str, tuple] = {}   # favourite's name (lower case) -> the same
        self.replay, self.conversions = True, True
        self._pending_conv: Dict[tuple, dict] = {}   # (game id, home?) -> try waiting for its conversion
        from . import premium
        self.full = premium.module("fullcelebrate")          # the full celebrations (premium), or None
        self.artist = (self.full.FullArtist if self.full else Artist)(ctx.width, ctx.height, self._logo)

    def configure(self, cfg: dict):
        cfg = cfg or {}
        self.enabled = bool(cfg.get("enabled", True))
        self.opposition = bool(cfg.get("opposition", True))
        self.wins = bool(cfg.get("wins", True))
        self.replay = bool(cfg.get("replayBanner", True))
        self.conversions = bool(cfg.get("missedConversions", True))
        self.scale = cfg.get("scale", True) is not False            # big moments look big (audit P3)
        # NFL touchdowns and field goals in the helmet style (Premium, 17 Dec 2026): an extra option
        self.helmets = cfg.get("helmets", False) is True and self.full is not None
        self.artist.helmets = self.helmets
        from . import moments
        moments.enabled = self.scale
        themes = cfg.get("themes")
        defaults = self.full.DEFAULT_THEMES if self.full else {}
        self.themes = dict(defaults) if themes is None else {str(k): str(v).lower() for k, v in themes.items()}
        if self.full is None:                # full celebrations, scorer banners and big finales are premium
            self.replay = self.scale = moments.enabled = False

    def _logo(self, t: Team, league: str, size: int):
        return self.ctx.logos.get(t.logo or None, (size, size), league, t.abbr, t.id)

    def theme_for(self, team: Team) -> dict:
        themes = self.full.THEMES if self.full else {}
        for key, name in self.themes.items():
            if team.matches(key) and name in themes:
                return themes[name]
        return auto_theme(team)

    # -- called by the league boards --
    def remember(self, g: Game, league: str, sport: str, home_first: bool, fav_home: bool):
        fav = g.home if fav_home else g.away
        self._last[self.theme_for(fav)["style"] + ":" + sport] = (g, league, sport, home_first, fav_home)
        self._last_team[fav.name.lower()] = (g, league, sport, home_first, fav_home)

    def _event(self, g, league, sport, home_first, fav_home, kind, what, tag, scorer_home) -> Event:
        left, right = (g.home, g.away) if home_first else (g.away, g.home)
        fav = g.home if fav_home else g.away
        return Event(kind=kind, what=what, sport=sport, left=left, right=right,
                     lscore=left.score, rscore=right.score,
                     fav_left=(fav is left), scorer_left=((g.home if scorer_home else g.away) is left),
                     tag=tag, theme=self.theme_for(fav), league=league, plays=list(getattr(g, "plays", None) or []))

    def scored(self, g: Game, league: str, sport: str, home_first: bool, fav_home: bool,
               scorer_home: bool, delta: int, summary: Optional[Callable[[], dict]] = None):
        """A score went up in a game involving a favourite."""
        if not self.enabled:
            return
        ours = scorer_home == fav_home
        if sport in ("football", "basketball"):
            return self._scored_us(g, league, sport, home_first, fav_home, scorer_home, delta, summary)
        if sport == "hockey":
            return self._scored_nhl(g, league, home_first, fav_home, scorer_home, summary)
        if sport == "baseball":
            return self._scored_mlb(g, league, home_first, fav_home, scorer_home, delta)
        if not ours and not self.opposition:
            return
        side = g.home if scorer_home else g.away
        play = g.last_play(side.id)
        if play is None and summary is not None:
            try:                      # rugby scoreboards often lack the detail; ask the match page
                play = g.last_play(side.id, summary().get("plays") or [])
            except Exception as e:
                log.debug("summary for celebration: %s", e)
        clock = (play or {}).get("clock") or (g.clock if "'" in g.clock else "")
        scorer = (play or {}).get("player", "")
        if sport == "rugby":
            what = rugby_what(delta, (play or {}).get("type", ""))
            tag = "%s %s" % (LABEL[what], clock) if ours else "%s %s %s" % (side.abbr, SHORT[what], clock)
        else:
            what = "GOAL"
            p = play or {}
            if p.get("own_goal"):
                who = "OWN GOAL"
            else:
                who = _surname(p.get("player", "")) or "GOAL!"
            tag = "%s %s" % (who, clock) if ours else "%s GOAL %s" % (side.abbr, clock)
        ev = self._event(g, league, sport, home_first, fav_home,
                         "score" if ours else "conceded", what, tag.strip(), scorer_home)
        want = {"TRY": ("try",), "TRY+CONV": ("try",), "PENALTY": ("penalty",), "CONVERSION": ("conversion",),
                "DROP GOAL": ("drop_goal",), "GOAL": ("goal", "own_goal"), "SCORE": ()}.get(what, ())
        if play is not None and play.get("kind") not in want:
            play, scorer, clock = None, "", (g.clock if "'" in g.clock else "")
        ev.scorer, ev.minute, ev.replay = scorer, clock, self.replay
        ev.summary = summary
        if not scorer and summary is not None and want:
            ev.lookup = self._finder(g, side.id, want, summary)
        if ours and self.scale:
            from . import moments
            try:
                ev.level = moments.for_yours(self.ctx, g, sport, fav_home, scorer_home, delta)
            except Exception as e:
                log.debug("moment level: %s", e)
            moments.FLARE[g.id] = ev.level
        self._push(ev, (g.id, g.home.score, g.away.score))
        if sport == "rugby" and what == "TRY" and "penalty try" not in (play or {}).get("type", "").lower():
            try:
                n = int(float(side.score or 0))
            except ValueError:
                return
            self._pending_conv[(g.id, scorer_home)] = {"score": n, "clock": g.clock_secs, "mono": time.monotonic()}

    # ------------------------------------------------------------- MLB (the diamond, W34, 19 Dec 2026)
    def _scored_mlb(self, g: Game, league: str, home_first: bool, fav_home: bool, scorer_home: bool, delta: int):
        """A run (or runs) in your baseball game. A home run is HOME RUN (GRAND SLAM with the bases loaded,
        WALK-OFF when it ends the game in the 9th or later); other runs say RUN SCORES / 2 RUNS SCORE, never
        GOAL. With the diamond on (Premium) your home run is the ballpark celebration (diamond.py)."""
        from . import ussports
        ours = scorer_home == fav_home
        if not ours and not self.opposition:
            return
        side = g.home if scorer_home else g.away
        other = g.away if scorer_home else g.home
        lp = (getattr(g, "situation", None) or {}).get("lastPlay") or {}
        kind = str(lp.get("type") or "").lower()
        words = (kind + " " + str(lp.get("text") or "")).lower()
        homer = "home run" in kind or "homer" in words or "grand slam" in words
        try:
            ss, os_ = int(float(side.score or 0)), int(float(other.score or 0))
        except ValueError:
            ss = os_ = 0
        inning = ussports.clock_text(g, "baseball").upper()
        walkoff = homer and scorer_home and int(g.period or 0) >= 9 and ss > os_ and \
            (g.state == "post" or inning.startswith("BOT"))
        if homer:
            what = "WALK-OFF" if walkoff else ("GRAND SLAM" if delta >= 4 or "grand slam" in words else "HOME RUN")
        else:
            what = "RUN SCORES" if delta <= 1 else "%d RUNS SCORE" % delta
        player = str(lp.get("player") or "")
        tag = ("%s %s" % (what, inning)) if ours else "%s %s" % (side.abbr, "HOMER" if homer else what)
        ev = self._event(g, league, "baseball", home_first, fav_home, "score" if ours else "conceded", what,
                         tag.strip(), scorer_home)
        ev.scorer, ev.minute, ev.replay = player if homer else "", inning, self.replay and homer
        from re import search
        m = search(r"\((\d{3})\s*(?:feet|ft)\)", str(lp.get("text") or ""))
        ev.extra = {"runs": max(1, min(4, delta)), "distance": int(m.group(1)) if m else 0, "inning": inning,
                    "homer": homer}
        self._push(ev, (g.id, g.home.score, g.away.score))

    # ------------------------------------------------------------- the NHL (decided 12 Nov 2026)
    def _scored_nhl(self, g: Game, league: str, home_first: bool, fav_home: bool, scorer_home: bool, summary=None):
        """Every goal: GOAL! (PP GOAL! on a power play) with the scorer the scoreboard named, else the
        match page's when it has it; the sad puck for theirs. A shootout's winning point isn't a goal:
        the win says it."""
        from . import ussports
        if ussports.shootout_time(g):
            return
        ours = scorer_home == fav_home
        if not ours and not self.opposition:
            return
        side = g.home if scorer_home else g.away
        ussports.observe(g)
        seen = ussports.seen_goal(g)
        scorer = (seen or {}).get("player", "") if (seen or {}).get("team") == side.id else ""
        summ = {}
        if summary is not None:
            try:
                summ = summary() or {}
            except Exception as e:
                log.debug("nhl summary: %s", e)
        pp = ussports.power_play(g, summ)
        ppg = pp is not None and pp["team"] == side.id
        clock = ussports.clock_text(g, "hockey")
        what = "PPG" if ppg else "GOAL"
        tag = ("%s %s" % ("PP GOAL!" if ppg else "GOAL!", clock)) if ours else \
            "%s %s %s" % (side.abbr, "PPG" if ppg else "GOAL", clock)
        ev = self._event(g, league, "hockey", home_first, fav_home, "score" if ours else "conceded", what,
                         tag.strip(), scorer_home)
        ev.scorer, ev.minute, ev.replay = scorer, clock, self.replay
        if ours and ussports.playoff(g) and int(g.period or 0) >= 4:     # sudden death: the goal that ends it (W77)
            ev.extra = {"ot": int(g.period) - 3, "series": side.id in ussports.one_away(g)}
        if not scorer and summary is not None:
            home, away = str(g.home.score), str(g.away.score)

            def find():
                for x in ussports.goals(g, summary() or {}):
                    if (str(x.get("home")), str(x.get("away"))) == (home, away) and x.get("player"):
                        return x["player"], clock
                return None
            ev.lookup = find
        if ours and self.scale:
            from . import moments
            try:
                ev.level = moments.for_yours(self.ctx, g, "hockey", fav_home, scorer_home, 1)
            except Exception as e:
                log.debug("moment level: %s", e)
            if ev.extra.get("ot"):
                ev.level = "big"
            moments.FLARE[g.id] = ev.level
        self._push(ev, (g.id, g.home.score, g.away.score))

    # ------------------------------------------------------------- US sports (us-sports-design.md)
    def _scored_us(self, g: Game, league: str, sport: str, home_first: bool, fav_home: bool,
                   scorer_home: bool, delta: int, summary=None):
        from . import ussports
        ours = scorer_home == fav_home
        side = g.home if scorer_home else g.away
        other = g.away if scorer_home else g.home
        try:
            ss, os_ = int(float(side.score or 0)), int(float(other.score or 0))
        except ValueError:
            return
        clock = ussports.clock_text(g, sport)
        if sport == "basketball":
            runs = self.__dict__.setdefault("_runs", ussports.Runs())
            try:
                runs.update(g.id, int(float(g.home.score or 0)), int(float(g.away.score or 0)))
            except ValueError:
                pass
            sd = "home" if scorer_home else "away"
            prev = self.__dict__.setdefault("_us_prev", {}).get(g.id)
            if prev is not None and ussports.buzzer(prev[0], prev[1], g, sport):
                # maybe a buzzer-beater: the match page says (its plays have the clock), a little later.
                # The readings alone guessed 7 wrong for 4 right over 13 games (9-10 Nov recordings)
                self.__dict__.setdefault("_buzzer", {})[(g.id, prev[1])] = {
                    "mono": time.monotonic(), "league": league, "sport": sport, "home_first": home_first,
                    "fav_home": fav_home, "clock": "END " + ("Q%d" % prev[1] if prev[1] <= 4 else "OT")}
            n = runs.celebrate(g.id, sd, ussports.RUN_MINE if ours else ussports.RUN_AGAINST)
            if n is None or (not ours and not self.opposition):
                return
            word = "%d-0 RUN" % n
            ev = self._event(g, league, sport, home_first, fav_home, "score" if ours else "conceded", "RUN",
                             word if ours else "%s %s" % (side.abbr, word), scorer_home)
            ev.minute, ev.replay, ev.level = word, False, "small"
            self._push(ev, (g.id, "run", sd, ss))
            return
        # the NFL
        lp = g.situation.get("lastPlay") or {}
        kind = ussports.nfl_kind(delta, lp.get("type", "") if lp.get("team") in ("", side.id) else "")
        if kind == "PAT":
            self.__dict__.setdefault("_pending_pat", {}).pop((g.id, scorer_home), None)
            return                                         # quiet: the score card simply updates (decided 11 Nov)
        if kind == "2PT":
            self.__dict__.setdefault("_pending_pat", {}).pop((g.id, scorer_home), None)
        if not ours and not self.opposition:
            return
        tag = ("%s %s" % (ussports.SHORT[kind], clock)) if ours else "%s %s %s" % (side.abbr, ussports.SHORT[kind], clock)
        ev = self._event(g, league, sport, home_first, fav_home, "score" if ours else "conceded", kind, tag.strip(),
                         scorer_home)
        ev.replay = self.replay
        if ours and self.scale:
            before = ss - delta
            late = ussports.is_late(g, sport) or ussports.overtime(g, sport)
            if late and before <= os_ and ss >= os_:
                ev.level = "big"                               # levels it or takes the lead, late on
            elif kind in ("FG", "SAFETY", "2PT"):
                ev.level = "small"
            elif os_ - ss > 16 or before - os_ >= 17:
                ev.level = "small"                             # a consolation, or the game was already won
        if kind == "TD":
            self.__dict__.setdefault("_pending_pat", {})[(g.id, scorer_home)] = {
                "score": ss, "mono": time.monotonic(), "play": lp.get("id", ""), "two": False}
        if summary is not None and kind in ("TD", "FG", "2PT"):
            ev.lookup = self._us_finder(g, side.id, kind, summary)
        self._push(ev, (g.id, scorer_home, ss))

    @staticmethod
    def _us_finder(g: Game, team_id: str, kind: str, summary):
        """The scorer and the yards from the match page's scoring plays (they come 30-50 s after
        the scoreboard): ("Keleki Latu", "25 YD PASS")."""
        def find():
            for p in reversed(summary().get("us_scoring") or []):
                if p.get("team") == team_id and p.get("kind") == kind:
                    return p.get("player", ""), p.get("yards", "")
            return None
        return find

    def _check_buzzer(self, g: Game, summary):
        """A possible buzzer-beater (see _scored_us): confirmed from the match page's baskets - a
        basket with 3 s or less left in that quarter - or let go once the page has moved past it
        (or after 3 minutes). Yours: a celebration, big if it levels or wins the game at the end;
        theirs: the sad ball (if you have those on)."""
        from . import ussports
        pend = self.__dict__.get("_buzzer") or {}
        for (gid, per), p in list(pend.items()):
            if gid != g.id:
                continue
            if time.monotonic() - p["mono"] > 180 or summary is None:
                pend.pop((gid, per), None)
                continue
            try:
                baskets = summary().get("us_baskets") or []
            except Exception as e:
                log.debug("buzzer check: %s", e)
                continue
            last = next((b for b in reversed(baskets) if b.get("last")), None)
            hits = [b for b in baskets if not b.get("last") and b["period"] == per
                    and (ussports.clock_secs(NS(clock=b["clock"])) or 99) <= ussports.BUZZER]
            past = last is not None and (last["period"] > per or (last["period"] == per and
                                                                  (ussports.clock_secs(NS(clock=last["clock"])) or 0) <= 0.05))
            if not hits:
                if past:
                    pend.pop((gid, per), None)                   # the page has the quarter's end: no buzzer basket
                continue
            pend.pop((gid, per), None)
            b = hits[-1]
            scorer_home = b["team"] == g.home.id
            fav_home = p["fav_home"]
            ours = scorer_home == fav_home
            if not ours and not self.opposition:
                continue
            side = g.home if scorer_home else g.away
            ev = self._event(g, p["league"], p["sport"], p["home_first"], fav_home, "score" if ours else "conceded",
                             "BUZZER", ("BUZZER " if ours else "%s BUZZER " % side.abbr) + p["clock"], scorer_home)
            try:
                ss = int(float(side.score or 0))
                os_ = int(float((g.away if scorer_home else g.home).score or 0))
            except ValueError:
                ss = os_ = 0
            final_q = per >= 4
            ev.level = "big" if ours and final_q and ss >= os_ and ss - b["points"] <= os_ else "normal"
            ev.scorer, ev.minute, ev.replay = b.get("player", ""), "%d PTS" % b["points"], self.replay
            self._push(ev, (g.id, "buzzer", per))

    def _check_pat(self, g: Game, league: str, sport: str, home_first: bool, fav_home: bool):
        """After a touchdown: the extra point (or a two-point try) normally follows within half a
        minute. If the game has moved on (a kickoff, or another drive's play) with the score
        unchanged, the kick missed: a small PAT NO GOOD, like rugby's missed conversion."""
        pend = self.__dict__.get("_pending_pat") or {}
        lp = g.situation.get("lastPlay") or {}
        typ, text = (lp.get("type") or "").lower(), (lp.get("text") or "").lower()
        for scorer_home in (True, False):
            p = pend.get((g.id, scorer_home))
            if not p:
                continue
            side = g.home if scorer_home else g.away
            try:
                n = int(float(side.score or 0))
            except ValueError:
                continue
            if "two-point" in typ or "two-point" in text or "two point" in text:
                p["two"] = True
            if n != p["score"] or g.state == "post":
                pend.pop((g.id, scorer_home), None)
                continue
            moved_on = lp.get("id") and lp.get("id") != p["play"] and (
                "kickoff" in typ or "extra point" in typ and ("no good" in text or "blocked" in text or "missed" in text)
                or ("two-point" in typ and "fail" in text))
            if not moved_on and time.monotonic() - p["mono"] < 300:
                continue
            pend.pop((g.id, scorer_home), None)
            if not moved_on:
                continue                                     # five minutes and nothing to go on: say nothing
            ours = scorer_home == fav_home
            if not ours and not self.opposition:
                continue
            what = "2PT MISSED" if p["two"] else "PAT MISSED"
            word = self.BANNER_WORD[what]
            ev = self._event(g, league, sport, home_first, fav_home, "missed" if ours else "opp_missed", what,
                             word if ours else "%s %s" % (side.abbr, word), scorer_home)
            ev.replay, ev.level = self.replay, "small"
            self._push(ev, (g.id, "pat", scorer_home, n))

    @staticmethod
    def _finder(g: Game, team_id: str, kinds, summary):
        """Look the scorer up again when the banner is about to show (ESPN often
        adds the name a little after the score changes)."""
        at = g.clock_secs

        def find():
            plays = summary().get("plays") or []
            for p in reversed(plays):
                if p.get("team") == team_id and p.get("kind") in kinds:
                    if at is not None and p.get("secs") is not None and abs(at - p["secs"]) > 300:
                        return None          # that's an older score - the new one isn't listed yet
                    return p.get("player", ""), p.get("clock", "")
            return None
        return find

    def check_conversions(self, g: Game, league: str, sport: str, home_first: bool, fav_home: bool, summary=None):
        """After a try: the conversion went over (the score goes up 2 - the normal
        celebration shows it) or it was missed (no change after a couple of minutes)."""
        if sport in ("football", "basketball"):
            from .ussports import clock_secs
            self.__dict__.setdefault("_us_prev", {})[g.id] = (clock_secs(g), int(g.period or 0))
            if sport == "football" and self.enabled and self.conversions:
                self._check_pat(g, league, sport, home_first, fav_home)
            if sport == "basketball" and self.enabled:
                self._check_buzzer(g, summary)
            return
        if not (self.enabled and self.conversions) or sport != "rugby":
            return
        for scorer_home in (True, False):
            p = self._pending_conv.get((g.id, scorer_home))
            if not p:
                continue
            side = g.home if scorer_home else g.away
            try:
                n = int(float(side.score or 0))
            except ValueError:
                continue
            if n != p["score"] or g.state == "post":
                del self._pending_conv[(g.id, scorer_home)]     # converted (or something else happened)
                continue
            if g.clock_secs is not None and p["clock"] is not None:
                waited, limit = g.clock_secs - p["clock"], 150
            else:
                waited, limit = time.monotonic() - p["mono"], 240
            if waited < limit:
                continue
            del self._pending_conv[(g.id, scorer_home)]
            ours = scorer_home == fav_home
            if not ours and not self.opposition:
                continue
            side_abbr = side.abbr
            tag = "CONV MISSED" if ours else "%s CONV MISSED" % side_abbr
            ev = self._event(g, league, sport, home_first, fav_home, "missed" if ours else "opp_missed",
                             "MISSED", tag, scorer_home)
            ev.replay = self.replay
            kicks = [k for k in g.plays if k.get("team") == side.id and k.get("kind") in ("conversion", "penalty")]
            ev.scorer = kicks[-1].get("player", "") if kicks else ""      # their usual goal-kicker
            ev.minute = g.clock if "'" in (g.clock or "") else ""
            self._push(ev, (g.id, "miss", scorer_home, n))

    def finished(self, g: Game, league: str, sport: str, home_first: bool, fav_home: bool):
        if not (self.enabled and self.wins):
            return
        fav, other = (g.home, g.away) if fav_home else (g.away, g.home)
        try:
            mine, theirs = float(fav.score or 0), float(other.score or 0)
            # level at the end, and ESPN names your team the winner: a cup tie won on penalties
            # (the score stays 1-1) - as much a win as any other (code review, 16 Nov 2026)
            won = mine > theirs or (mine == theirs and bool(fav.winner) and not other.winner)
        except ValueError:
            won = fav.winner
        tag = "FULL TIME"
        if sport == "rugby" and mine == theirs and not fav.winner and not other.winner:
            from .results import knockout                # level after extra time: the most tries wins it (W83)
            from .tablerules import tries_in
            t = tries_in(g.plays)
            if knockout(getattr(g, "note", "")) and t.get(fav.id, 0) > t.get(other.id, 0):
                won, tag = True, "WON ON TRIES"
        if getattr(getattr(self.ctx, "matchday", None), "two_legs", False) and getattr(g, "agg", None):
            from . import legs                       # a second leg: what counts is going through (W86)
            t = legs.through(g)
            if t is not None:
                won, tag = t is fav, "THROUGH %d-%d" % (max(legs.aggregate(g)), min(legs.aggregate(g)))
        if won:
            ev = self._event(g, league, sport, home_first, fav_home, "win", "WIN", tag, fav_home)
            occ = getattr(self.ctx, "occasions", None)
            if occ is not None and hasattr(occ, "final_for"):
                try:
                    ev.final, ev.final_word = occ.final_for(g) or ("", "")
                except Exception as e:
                    log.debug("final: %s", e)
            if self.scale:
                from . import moments
                try:
                    ev.level = moments.for_win(self.ctx, g, fav_home)
                except Exception as e:
                    log.debug("moment level: %s", e)
            self._push(ev, (g.id, "win"))

    def _push(self, ev: Event, key):
        sp = getattr(self.ctx, "spoiler", None)
        if sp is not None and sp():
            return                        # spoiler mode: no celebrations giving the game away
        with self.lock:
            if key in self._seen:
                return
            self._seen.add(key)
            ev.key = key
            self.queue.append(ev)
        log.info("celebration queued: %s %s %s", ev.kind, ev.what, ev.tag)

    def ruled_out(self, g: Game, side_home: bool):
        """A score in this game was ruled out (audit P1.5): its celebration, if it hasn't played yet,
        is taken back, the scores it was remembered at are forgotten (so the next real goal at the
        same score still celebrates), and a try's conversion is no longer waited for."""
        try:
            now = int(float((g.home if side_home else g.away).score or 0))
        except ValueError:
            return
        i = 1 if side_home else 2

        def above(key) -> bool:
            if len(key) != 3 or key[0] != g.id:
                return False
            try:
                return int(float(key[i] or 0)) > now
            except (TypeError, ValueError):
                return False
        with self.lock:
            before = len(self.queue)
            self.queue = deque(e for e in self.queue if not above(e.key))
            self._seen = {k for k in self._seen if not above(k)}
            self._pending_conv.pop((g.id, side_home), None)
        if len(self.queue) != before:
            log.info("celebration taken back: a score in %s-%s was ruled out", g.home.abbr, g.away.abbr)
        notes = getattr(self.ctx, "season", None)        # it had already played: its note goes
        if notes is not None:
            try:
                notes.ruled_out(g.id, side_home, now)
            except Exception as e:
                log.debug("season note: %s", e)
        book = getattr(self.ctx, "scrapbook", None)      # ...and its clip (W90)
        if book is not None:
            try:
                book.ruled_out(g.id, side_home, now)
            except Exception as e:
                log.debug("scrapbook: %s", e)

    # -- called by the main loop --
    def pending(self) -> bool:
        return bool(self.queue)

    def clear(self):
        with self.lock:
            self.queue.clear()

    def scene_for(self, ev: Event) -> Scene:
        """One celebration drawn straight away, outside the queue: nothing is noted for the season reel
        (showcase.py's made-up goals)."""
        return self.artist.scaled(ev) if self.scale else self.artist.scene(ev)

    def pop_scenes(self) -> List[Scene]:
        out, played = [], []
        with self.lock:
            while self.queue:
                ev = self.queue.popleft()
                if time.monotonic() - ev.created <= self.max_age:
                    try:
                        out.append(self.artist.scaled(ev) if self.scale else self.artist.scene(ev))
                    except Exception as e:           # one that can't be drawn doesn't take the others with it
                        log.warning("celebration %s couldn't be drawn: %s: %s", getattr(ev, "what", "?"),
                                    type(e).__name__, e, exc_info=True)
                        continue
                    played.append(ev)
        self.played = played                             # (what's just gone up: the facts, stickers and scrapbook)
        notes = getattr(self.ctx, "season", None)        # the season reel's notes (season.py)
        guests = getattr(self.ctx, "guests", None)
        for ev in played:
            try:
                if notes is not None and (guests is None or guests.of_event(ev) is None):
                    notes.note(ev)
            except Exception as e:
                log.warning("season note: %s", e)
        return out

    # -- test from the web page --
    RUGBY_TESTS = ["try", "try_conversion", "penalty", "conversion", "drop_goal", "win", "conceded",
                   "missed_conversion"]
    SOCCER_TESTS = ["goal", "win", "conceded"]
    FOOTBALL_TESTS = ["touchdown", "field_goal", "safety", "two_point", "missed_pat", "win", "conceded"]   # the NFL
    BASKETBALL_TESTS = ["run", "buzzer", "win", "conceded"]
    HOCKEY_TESTS = ["goal", "power_play_goal", "win", "conceded"]
    TESTS = {"rugby": RUGBY_TESTS, "soccer": SOCCER_TESTS, "football": FOOTBALL_TESTS, "basketball": BASKETBALL_TESTS,
             "hockey": HOCKEY_TESTS}
    TEST_LEAGUE = {"rugby": "prem", "soccer": "epl", "football": "nfl", "basketball": "nba", "hockey": "nhl"}
    LEGACY = {"saints": ("rugby", "Northampton Saints"), "united": ("soccer", "Manchester United")}
    OPPONENTS = {
        "rugby": [Team(id="25898", abbr="BAT", name="Bath Rugby", short_name="Bath", color="1a3cff",
                       logo="https://a.espncdn.com/i/teamlogos/rugby/teams/500/25898.png"),
                  Team(id="25903", abbr="LEI", name="Leicester Tigers", short_name="Leicester", color="1d7a3a",
                       logo="https://a.espncdn.com/i/teamlogos/rugby/teams/500/25903.png")],
        "soccer": [Team(id="363", abbr="CHE", name="Chelsea", short_name="Chelsea", color="034694",
                        logo="https://a.espncdn.com/i/teamlogos/soccer/500/363.png"),
                   Team(id="359", abbr="ARS", name="Arsenal", short_name="Arsenal", color="ef0107",
                        logo="https://a.espncdn.com/i/teamlogos/soccer/500/359.png")],
        "football": [Team(id="6", abbr="DAL", name="Dallas Cowboys", short_name="Cowboys", color="002a5c",
                          logo="https://a.espncdn.com/i/teamlogos/nfl/500/dal.png"),
                     Team(id="12", abbr="KC", name="Kansas City Chiefs", short_name="Chiefs", color="e31837",
                          logo="https://a.espncdn.com/i/teamlogos/nfl/500/kc.png")],
        "basketball": [Team(id="2", abbr="BOS", name="Boston Celtics", short_name="Celtics", color="007a33",
                            logo="https://a.espncdn.com/i/teamlogos/nba/500/bos.png"),
                       Team(id="13", abbr="LAL", name="Los Angeles Lakers", short_name="Lakers", color="552583",
                            logo="https://a.espncdn.com/i/teamlogos/nba/500/lal.png")],
        "hockey": [Team(id="1", abbr="BOS", name="Boston Bruins", short_name="Bruins", color="ffb81c",
                        logo="https://a.espncdn.com/i/teamlogos/nhl/500/bos.png"),
                   Team(id="10", abbr="TOR", name="Toronto Maple Leafs", short_name="Maple Leafs", color="00205b",
                        logo="https://a.espncdn.com/i/teamlogos/nhl/500/tor.png")]}
    SCORERS = {"saints": {"try": "Tommy Freeman", "try_conversion": "Henry Pollock"}, "united": {"goal": "Bruno Fernandes"}}

    def test_names(self) -> List[str]:
        return [sp + "_" + w for sp, ws in self.TESTS.items() for w in ws]

    def _test_us(self, sport: str, what: str, fav: Team, opp: Team, league: str, fav_home: bool) -> bool:
        """The US sports' tests: the same scenes a real game plays (us-sports-design.md)."""
        import copy
        fav, opp = copy.copy(fav), copy.copy(opp)
        fav.score, opp.score = {"football": ("24", "17"), "hockey": ("3", "2")}.get(sport, ("98", "92"))
        home, away = (fav, opp) if fav_home else (opp, fav)
        clock = {"football": "Q3 6:11", "hockey": "P3 6:11"}.get(sport, "Q4 2:31")
        g = Game(id="test", start=None, state="in", detail="6:11 - 3rd", clock="6:11", period=3, home=home, away=away)
        kind, scorer_home = "score", fav_home
        scorer, minute, level = "", "", "normal"
        if sport == "football":
            w, tag = {"touchdown": ("TD", "TD " + clock), "field_goal": ("FG", "FG " + clock),
                      "safety": ("SAFETY", "SAFETY " + clock), "two_point": ("2PT", "2-PT " + clock),
                      "missed_pat": ("PAT MISSED", "PAT NO GOOD"), "win": ("WIN", "FULL TIME"),
                      "conceded": ("TD", "%s TD %s" % (opp.abbr, clock))}[what]
            scorer, minute = {"touchdown": ("Sam Taylor", "25 YD PASS"), "field_goal": ("Alex Brown", "43 YD"),
                              "two_point": ("Sam Taylor", "")}.get(what, ("", ""))
            level = "small" if what in ("field_goal", "safety", "two_point", "missed_pat") else "normal"
        elif sport == "hockey":
            w, tag = {"goal": ("GOAL", "GOAL! " + clock), "power_play_goal": ("PPG", "PP GOAL! " + clock),
                      "win": ("WIN", "FULL TIME"), "conceded": ("GOAL", "%s GOAL %s" % (opp.abbr, clock))}[what]
            scorer = {"goal": "Chris Jones", "power_play_goal": "Sam Taylor"}.get(what, "")
            minute = clock if what in ("goal", "power_play_goal") else ""
        else:
            w, tag = {"run": ("RUN", "10-0 RUN"), "buzzer": ("BUZZER", "BUZZER END Q2"), "win": ("WIN", "FULL TIME"),
                      "conceded": ("RUN", "%s 12-0 RUN" % opp.abbr)}[what]
            minute = {"run": "10-0 RUN", "buzzer": "3 PTS", "conceded": "12-0 RUN"}.get(what, "")
            scorer = "Chris Jones" if what == "buzzer" else ""
            level = "small" if what == "run" else "normal"
        if what == "conceded":
            kind, scorer_home = "conceded", not fav_home
        elif what == "win":
            kind = "win"
        elif what == "missed_pat":
            kind = "missed"
        ev = self._event(g, league, sport, True, fav_home, kind, w, tag, scorer_home)
        ev.scorer, ev.minute, ev.level = scorer, minute, level
        ev.replay = self.replay and w not in ("RUN",) and not (sport == "hockey" and what == "conceded")
        with self.lock:
            self.queue.append(ev)
        return True

    def _test_team(self, sport: str, team: str):
        """(fav, opp, league, home_first, fav_home) for a test: the team's last real game if the
        board has seen one, else the team looked up on ESPN, else a stand-in."""
        key = team.strip().lower()
        for k, last in self._last_team.items():
            if last[2] == sport and (not key or k == key):
                g, league, sport_, home_first, fav_home = last
                fav, opp = (g.home, g.away) if fav_home else (g.away, g.home)
                return fav, opp, league, home_first, fav_home
        fav, league = None, self.TEST_LEAGUE.get(sport, "epl")
        if key:
            from . import teamfinder
            hit = teamfinder.find(self.ctx, team, sport)
            if hit and hit["sport"] == sport:
                fav, league = hit["team"], hit["league"]
            elif not hit:
                fav = Team(id="", abbr=team.strip()[:3].upper(), name=team.strip(), short_name=team.strip(),
                           color="1f6fd0")
        if fav is None:
            # a rugby test with a football team picked (or no team): one of your teams that plays this sport
            # rather than the blue stand-in (25 Oct)
            for k, last in self._last_team.items():
                if last[2] == sport:
                    g, league, sport_, home_first, fav_home = last
                    f_, o_ = (g.home, g.away) if fav_home else (g.away, g.home)
                    return f_, o_, league, home_first, fav_home
            from . import teamfinder
            for name in list(getattr(self.ctx, "mine", None) or []):
                try:
                    hit = teamfinder.find(self.ctx, name, sport)
                except Exception:
                    hit = None
                if hit and hit["sport"] == sport:
                    fav, league = hit["team"], hit["league"]
                    break
        if fav is None:
            fav = Team(id="", abbr="YOU", name="Your Team", short_name="Your Team", color="1f6fd0")
        opp = next((o for o in self.OPPONENTS[sport] if o.id != fav.id), self.OPPONENTS[sport][0])
        return fav, opp, league, True, True

    def test(self, name: str, team: str = "") -> bool:
        style, _, what = name.partition("_")
        if style in self.LEGACY:
            sport, legacy_team = self.LEGACY[style]
            team = team or legacy_team
        elif style in self.TESTS:
            sport = style
        else:
            return False
        if what not in self.TESTS[sport]:
            return False
        fav, opp, league, home_first, fav_home = self._test_team(sport, team)
        if sport in ("football", "basketball", "hockey"):
            return self._test_us(sport, what, fav, opp, league, fav_home)
        import copy
        fav, opp = copy.copy(fav), copy.copy(opp)
        if sport == "rugby":
            fav.score, opp.score = "24", "17"
        else:
            fav.score, opp.score = "2", "1"
        home, away = (fav, opp) if fav_home else (opp, fav)
        g = Game(id="test", start=None, state="in", detail="52'", clock="52'", period=2, home=home, away=away)
        kind, scorer_home = "score", fav_home
        if what == "conceded":
            kind, scorer_home = "conceded", not fav_home
        what_map = {"try": "TRY", "try_conversion": "TRY+CONV", "penalty": "PENALTY",
                    "conversion": "CONVERSION", "drop_goal": "DROP GOAL", "goal": "GOAL",
                    "win": "WIN", "conceded": "TRY" if sport == "rugby" else "GOAL",
                    "missed_conversion": "MISSED"}
        w = what_map[what]
        side = home if scorer_home else away
        if what == "win":
            kind, tag = "win", "FULL TIME"
        elif what == "missed_conversion":
            kind, tag = "missed", "CONV MISSED"
        elif kind == "conceded":
            tag = "%s %s 52'" % (side.abbr, SHORT[w])
        elif sport == "rugby":
            tag = "%s 52'" % LABEL[w]
        else:
            tag = "GOAL! 52'"
        ev = self._event(g, league, sport, home_first, fav_home, kind, w, tag, scorer_home)
        ev.replay, ev.minute = self.replay, "52'"
        own = self.SCORERS.get(self.theme_for(fav)["style"], {})
        ev.scorer = own.get(what) or {"try": "Tom Smith", "try_conversion": "Sam Taylor", "penalty": "Alex Brown",
                                      "conversion": "Alex Brown", "drop_goal": "Alex Brown",
                                      "missed_conversion": "Alex Brown", "goal": "Chris Jones"}.get(what, "")
        with self.lock:
            self.queue.append(ev)
        return True
