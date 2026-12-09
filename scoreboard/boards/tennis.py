# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Tennis (Dec 2026, wishlist W28): singles scores from ESPN while a tournament is on.

Each match is a frame with two rows: the country, the player and their set scores, the set in
play in bold green and tiebreaks in small figures. Live matches first (your players first, then
the latest rounds), then the day's results; at a final the winner is gold and the top line says
CHAMPION. The Grand Slams only by default (ESPN marks them `major`), or every tournament the tour
plays. ESPN gives sets and games only - no server and no points - so the board shows those.

What ESPN gives (checked 9 Dec 2026 on the ATP Finals): events with `major`, groupings
("Men's Singles", slug mens-singles; doubles are teams and are left out), and in each match
`round.displayName`, `status.type.state` and `period` (the set), and per player
`athlete.displayName`/`shortName`, `flag.alt` (the country's name), `curatedRank` (the seed),
`winner`, and `linescores` with `value`, `tiebreak` and `winner` for each set.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from PIL.Image import Image

from .. import design, fonts, render
from ..config import duration
from ..espn import parse_time
from ..leagues import TENNIS
from ..scenes import HScroll, Scene, Static
from .base import Board
from .leaderboard import _plain

log = logging.getLogger(__name__)

TTL_LIVE, TTL_DAY, TTL_IDLE = 30.0, 300.0, 1800.0
RECENT = timedelta(hours=30)        # results: from yesterday morning on
SOON = timedelta(hours=14)

# the country codes players are listed under (the panel has room for three letters)
CODES = {
    "argentina": "ARG", "australia": "AUS", "austria": "AUT", "belarus": "BLR", "belgium": "BEL", "brazil": "BRA",
    "bulgaria": "BUL", "canada": "CAN", "chile": "CHI", "china": "CHN", "colombia": "COL", "croatia": "CRO",
    "czech republic": "CZE", "czechia": "CZE", "denmark": "DEN", "ecuador": "ECU", "egypt": "EGY", "estonia": "EST",
    "finland": "FIN", "france": "FRA", "georgia": "GEO", "germany": "GER", "great britain": "GBR", "greece": "GRE",
    "hungary": "HUN", "india": "IND", "ireland": "IRL", "israel": "ISR", "italy": "ITA", "japan": "JPN",
    "kazakhstan": "KAZ", "latvia": "LAT", "lithuania": "LTU", "mexico": "MEX", "monaco": "MON", "morocco": "MAR",
    "netherlands": "NED", "new zealand": "NZL", "norway": "NOR", "paraguay": "PAR", "peru": "PER",
    "philippines": "PHI", "poland": "POL", "portugal": "POR", "romania": "ROU", "russia": "RUS", "serbia": "SRB",
    "slovakia": "SVK", "slovenia": "SLO", "south africa": "RSA", "south korea": "KOR", "korea": "KOR",
    "spain": "ESP", "sweden": "SWE", "switzerland": "SUI", "taiwan": "TPE", "chinese taipei": "TPE",
    "tunisia": "TUN", "turkey": "TUR", "ukraine": "UKR", "united kingdom": "GBR", "usa": "USA",
    "united states": "USA", "uruguay": "URU", "uzbekistan": "UZB",
}
SHORT_EVENT = {"AUSTRALIAN OPEN": "AUS OPEN", "ROLAND GARROS": "FRENCH OPEN", "BILLIE JEAN KING CUP": "BJK CUP"}
SHORT_ROUND = {"QUARTER-FINAL": "QF", "SEMI-FINAL": "SF", "ROUND OF 16": "R16", "ROUND 4": "R4", "ROUND 3": "R3",
               "ROUND 2": "R2", "ROUND 1": "R1", "GROUP STAGE": "GROUPS", "QUALIFYING": "QUALS"}
ROUNDS = [("quarterfinal", "QUARTER-FINAL", 7), ("quarter-final", "QUARTER-FINAL", 7),
          ("semifinal", "SEMI-FINAL", 8), ("semi-final", "SEMI-FINAL", 8), ("final", "FINAL", 9),
          ("round of 16", "ROUND OF 16", 6), ("4th round", "ROUND 4", 6), ("fourth round", "ROUND 4", 6),
          ("3rd round", "ROUND 3", 5), ("third round", "ROUND 3", 5), ("round 3", "ROUND 3", 5),
          ("2nd round", "ROUND 2", 4), ("second round", "ROUND 2", 4), ("round 2", "ROUND 2", 4),
          ("1st round", "ROUND 1", 3), ("first round", "ROUND 1", 3), ("round 1", "ROUND 1", 3),
          ("group", "GROUP STAGE", 5), ("qualif", "QUALIFYING", 1)]


@dataclass
class Player:
    name: str                    # SINNER
    country: str                 # ITA
    seed: Optional[int] = None
    winner: bool = False
    sets: List[Tuple[int, Optional[int], bool]] = field(default_factory=list)    # (games, tiebreak, won)


@dataclass
class Match:
    id: str
    event: str                   # AUSTRALIAN OPEN
    major: bool
    women: bool
    round: str                   # SEMI-FINAL
    depth: int                   # later rounds are bigger
    start: Optional[datetime]
    state: str                   # pre / in / post
    a: Player
    b: Player

    @property
    def final(self) -> bool:
        return self.round == "FINAL"

    def has(self, names) -> bool:
        return any(n and (n in self.a.name or n in self.b.name) for n in names)


def country(flag: dict) -> str:
    alt = str((flag or {}).get("alt") or "").strip()
    return CODES.get(alt.lower(), _plain(alt)[:3])


def round_name(s: str) -> Tuple[str, int]:
    low = str(s or "").lower()
    for key, name, depth in ROUNDS:
        if key in low:
            return name, depth
    return _plain(s or ""), 2


def event_name(s: str) -> str:
    n = _plain(s or "")
    for key in ("ATP FINALS", "WTA FINALS", "AUSTRALIAN OPEN", "ROLAND GARROS", "FRENCH OPEN", "WIMBLEDON",
                "US OPEN", "DAVIS CUP", "BILLIE JEAN KING CUP"):
        if key in n:
            return key
    return n


def _surname(a: dict) -> str:
    short = str(a.get("shortName") or a.get("displayName") or "?")
    if ". " in short:
        short = short.split(". ", 1)[1]
    return _plain(short)


def parse(data: dict) -> List[Match]:
    out: List[Match] = []
    for ev in data.get("events") or []:
        name, major = event_name(ev.get("shortName") or ev.get("name")), bool(ev.get("major"))
        for gr in ev.get("groupings") or []:
            g = gr.get("grouping") or {}
            slug = str(g.get("slug") or g.get("displayName") or "").lower()
            if "singles" not in slug:
                continue
            women = slug.startswith("women")
            for comp in gr.get("competitions") or []:
                cs = sorted(comp.get("competitors") or [], key=lambda c: c.get("order") or 9)
                if len(cs) != 2 or any(c.get("type") not in (None, "athlete") for c in cs):
                    continue
                ps = []
                for c in cs:
                    a = c.get("athlete") or {}
                    sets = []
                    for ls in c.get("linescores") or []:
                        try:
                            v = int(float(ls.get("value")))
                        except (TypeError, ValueError):
                            continue
                        tb = ls.get("tiebreak")
                        try:
                            tb = int(tb) if tb is not None else None
                        except (TypeError, ValueError):
                            tb = None
                        sets.append((v, tb, bool(ls.get("winner"))))
                    rank = c.get("curatedRank")
                    ps.append(Player(_surname(a), country(a.get("flag") or {}),
                                     rank if isinstance(rank, int) and rank < 99 else None,
                                     bool(c.get("winner")), sets))
                if any(p.name in ("TBD", "") for p in ps):
                    continue
                st = ((comp.get("status") or {}).get("type") or {})
                rnd, depth = round_name((comp.get("round") or {}).get("displayName"))
                out.append(Match(str(comp.get("id") or ""), name, major, women, rnd, depth,
                                 parse_time(comp.get("date") or comp.get("startDate")),
                                 str(st.get("state") or "pre"), ps[0], ps[1]))
    return out


class TennisBoard(Board):
    kind = "tennis"

    def __init__(self, cfg: dict, ctx):
        super().__init__(cfg, ctx)
        tours = cfg.get("tours") or ["atp", "wta"]
        tours = [str(t).lower() for t in (tours if isinstance(tours, list) else [tours])]
        self.leagues = [TENNIS[t] for t in tours if t in TENNIS] or [TENNIS["atp"]]
        self.men = any(lg.espn == "atp" for lg in self.leagues)          # a Grand Slam is on both tours'
        self.women = any(lg.espn == "wta" for lg in self.leagues)        # scoreboards: each keeps its own
        self.name = cfg.get("name", "Tennis")
        self.majors_only = cfg.get("majorsOnly", True) is not False
        self.players = [_plain(p).strip() for p in (cfg.get("players") or []) if str(p).strip()]
        self.page = duration(cfg.get("pageDelay"), 5.0)
        self.most_live = int(cfg.get("liveMatches", 4) or 4)
        self.most_done = int(cfg.get("results", 4) or 4)
        self._ttl = TTL_DAY

    # ---------------------------------------------------------------- data
    def prefetch(self):
        self.matches()

    def matches(self) -> List[Match]:
        seen, out = set(), []
        for lg in self.leagues:
            for m in parse(self.ctx.espn.leaderboard(lg, ttl=self._ttl)):
                if m.id in seen or (self.majors_only and not m.major and not self._mine(m)):
                    continue
                if (m.women and not self.women) or (not m.women and not self.men):
                    continue
                seen.add(m.id)
                out.append(m)
        now = self.ctx.clock.now()
        if any(m.state == "in" for m in out):
            self._ttl = TTL_LIVE
        elif any(m.start and now - RECENT <= m.start <= now + SOON for m in out):
            self._ttl = TTL_DAY
        else:
            self._ttl = TTL_IDLE
        return out

    def _mine(self, m: Match) -> bool:
        return bool(self.players) and m.has(self.players)

    def live_now(self) -> bool:
        return any(m.state == "in" for m in self.matches())

    # ---------------------------------------------------------------- frames
    def _row(self, img, y: int, p: Player, live_set: int, name_col):
        W = self.width
        design.text(img, 1, y + 1, p.country, "label", design.c("QUIET"))
        x = W - 3
        for k in range(len(p.sets) - 1, -1, -1):
            g, tb, won = p.sets[k]
            if tb is not None:
                s = str(tb)
                x -= design.font("label").width(s)
                design.text(img, x, y - 1, s, "label", design.c("QUIET"))
                x -= 1
            role = "data_bold" if k == live_set else "data"
            col = design.c("LIVE") if k == live_set else (design.c("INK") if won else design.c("QUIET"))
            s = str(g)
            x -= design.font(role).width(s)
            design.text(img, x, y, s, role, col)
            x -= 4
        design.text(img, 15, y, design.fit(p.name, "data_bold", max(10, x - 17)), "data_bold", name_col)

    def match_frame(self, m: Match) -> Image:
        W = self.width
        img = render.canvas(W, self.height)
        if m.state == "in":
            live_set = max(len(m.a.sets), len(m.b.sets)) - 1
            right, rcol = "SET %d" % (live_set + 1), design.c("LIVE")
        else:
            live_set = -1
            right, rcol = ("CHAMPION", design.c("HONOUR")) if m.final else ("RESULT", design.c("QUIET"))
        room = W - 6 - design.font("label").width(right)
        ev, short_ev = m.event, SHORT_EVENT.get(m.event, m.event)
        women = "WOMEN'S " if m.women else ""
        rd, short_rd = m.round, SHORT_ROUND.get(m.round, m.round)
        tries = ["%s · %s%s" % (ev, women, rd), "%s · %s%s" % (short_ev, women, rd),
                 "%s · %s%s" % (short_ev, women, short_rd), "%s · %s%s" % (short_ev, "W " if women else "", short_rd)]
        head = next((t for t in tries if design.font("label").width(t) <= room), design.fit(tries[-1], "label", room))
        design.label(img, head, right, right_col=rcol)
        for y, p in ((10, m.a), (21, m.b)):
            if m.state == "post":
                col = design.c("HONOUR") if (m.final and p.winner) else (design.c("INK") if p.winner else design.c("QUIET"))
            else:
                col = design.c("INK")
            self._row(img, y, p, live_set, col)
        return img

    # ---------------------------------------------------------------- scenes
    def _hidden(self) -> bool:
        sp = getattr(self.ctx, "spoiler", None)
        return bool(sp()) if callable(sp) else False

    def pick(self, ms: List[Match]) -> Tuple[List[Match], List[Match]]:
        now = self.ctx.clock.now()
        key = lambda m: (not self._mine(m), not m.major, -m.depth)          # noqa: E731
        live = sorted([m for m in ms if m.state == "in"], key=key)[:self.most_live]
        done = [m for m in ms if m.state == "post" and m.start and now - RECENT <= m.start <= now]
        done = sorted(done, key=lambda m: (not self._mine(m), -m.depth, -(m.start.timestamp())))[:self.most_done]
        return live, done

    def scenes(self) -> List[Scene]:
        if self._hidden():
            return []
        live, done = self.pick(self.matches())
        if not live and not done:
            return []
        if self.width < 128:
            return self._compact(live, done)
        return [Static(self.match_frame(m), self.page) for m in live + done]

    def _compact(self, live, done) -> List[Scene]:
        f = fonts.font("7x13B")
        parts = []
        for m in live + done:
            sets = " ".join("%d-%d" % (a[0], b[0]) for a, b in zip(m.a.sets, m.b.sets))
            parts += [("%s V %s" % (m.a.name, m.b.name), render.WHITE),
                      (sets, render.GREEN if m.state == "in" else render.GREY)]
        strip = render.text_strip(parts, f, self.height, gap=8)
        return [HScroll(strip, self.scroll_delay)]
