# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Top scorers (Dec 2026, wishlist W24): on a football league board, with the table, the Golden
Boot race and the top six scorers, three a page, each with their club's colour and your team's
players in yellow.

From ESPN's leaders (checked 9 Dec 2026 on the Premier League):
sports.core.api.espn.com/v2/sports/soccer/leagues/{league}/seasons/{year}/types/1/leaders has a
"goals" category whose leaders give the goals and only links to the player and the club. So: the
list every six hours, and each player and club once a week (about a dozen small answers, kept),
all fetched in the background (prefetch), so the board never waits on them. The season's year
comes from the league's scoreboard, as the season window already reads it. A league ESPN keeps
no leaders for shows nothing. `topScorers: false` on a league board leaves it out.

A league ESPN answers "not found" for (no leaders kept for that competition) isn't asked again
for a day: it used to be asked on every refresh of the board, a "404" warning in the log every
15-25 minutes (a board's log, 13 Dec 2026). The first one is noted in the log once, as information.
"""
from __future__ import annotations

import contextlib
import logging
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

from . import design, render
from .espn import Team

log = logging.getLogger(__name__)

CORE = "https://sports.core.api.espn.com/v2/sports/soccer/leagues/%s/seasons/%s/types/1/leaders"
TOP = 6
LIST_TTL = 6 * 3600.0
REF_TTL = 7 * 86400.0
NONE_TTL = 24 * 3600.0     # a league with no leaders at ESPN is asked again after this
FRAME = 4.0


@dataclass
class Scorer:
    pos: str           # "1", "2", "=" (level with the one above)
    name: str          # HAALAND
    goals: int
    team: Team
    id: str = ""       # ESPN's number for the player, the same one as on the team sheets


def _https(ref: str) -> str:
    return ref.replace("http://", "https://", 1) if ref.startswith("http://") else ref


def _surname(a: dict) -> str:
    from .boards.leaderboard import _plain
    last = str(a.get("lastName") or "").strip()
    short = str(a.get("shortName") or "").strip()
    if not last and ". " in short:
        last = short.split(". ", 1)[1]
    return _plain(last or short or a.get("displayName") or "?")


class Scorers:
    def __init__(self, ctx):
        self.ctx = ctx
        self._lock = threading.Lock()
        self._have: Dict[str, tuple] = {}            # league -> (when, [Scorer])
        self._none: Dict[str, float] = {}            # league -> when ESPN said it has no leaders for it

    def _get(self, url: str, ttl: float) -> dict:
        http = self.ctx.http
        try:
            with (http.aside() if hasattr(http, "aside") else contextlib.nullcontext()):
                return http.get_json(url, ttl=ttl) or {}
        except Exception as e:
            log.debug("scorers %s: %s", url, e)
            return {}

    def refresh(self, lg) -> List[Scorer]:
        """Fetch (in the background): the top six, with names and clubs."""
        with self._lock:
            none_at = self._none.get(lg.espn)
        if none_at is not None and time.monotonic() - none_at < NONE_TTL:
            return self.top(lg)
        year = (self.ctx.espn.season_info(lg) or {}).get("year")
        if not year:
            return self.top(lg)
        url = CORE % (lg.espn, year)
        data = self._get(url, LIST_TTL)
        http = self.ctx.http
        if not data and hasattr(http, "not_there") and http.not_there(url):
            with self._lock:
                first = lg.espn not in self._none
                self._none[lg.espn] = time.monotonic()
            if first:
                log.info("top scorers: ESPN keeps no scorers list for %s - asking again tomorrow",
                         getattr(lg, "name", lg.espn))
            return self.top(lg)
        cats = data.get("categories") or []
        cat = next((c for c in cats if c.get("name") == "goals"), None) or \
            next((c for c in cats if c.get("name") == "goalsLeaders"), None)
        out: List[Scorer] = []
        last = None
        for k, row in enumerate((cat or {}).get("leaders") or []):
            if len(out) >= TOP:
                break
            try:
                goals = int(float(row.get("value")))
            except (TypeError, ValueError):
                continue
            a = self._get(_https(str((row.get("athlete") or {}).get("$ref") or "")), REF_TTL) \
                if (row.get("athlete") or {}).get("$ref") else {}
            t = self._get(_https(str((row.get("team") or {}).get("$ref") or "")), REF_TTL) \
                if (row.get("team") or {}).get("$ref") else {}
            if not a:
                continue
            team = Team(id=str(t.get("id") or ""), abbr=str(t.get("abbreviation") or ""),
                        name=str(t.get("displayName") or t.get("name") or ""),
                        short_name=str(t.get("shortDisplayName") or ""), color=str(t.get("color") or ""),
                        alt_color=str(t.get("alternateColor") or ""))
            pos = "=" if last == goals else str(len(out) + 1)
            last = goals
            out.append(Scorer(pos, _surname(a), goals, team, str(a.get("id") or "")))
        if out or cat is not None:
            with self._lock:
                self._have[lg.espn] = (time.monotonic(), out)
        return self.top(lg)

    def top(self, lg) -> List[Scorer]:
        """What we have (no fetching: the display thread calls this)."""
        with self._lock:
            got = self._have.get(lg.espn)
        return list(got[1]) if got else []

    # ------------------------------------------------------------- frames
    def frames(self, lg, favs, W: int = 128, H: int = 32) -> List:
        from .cards import club_colour
        rows = self.top(lg)
        if not rows or W < 128:
            return []
        mine = lambda s: any(s.team.matches(f) for f in favs)    # noqa: E731
        out = []
        lead = rows[0]
        img = render.canvas(W, H)
        design.label(img, "GOLDEN BOOT", design.fit(lg.name.upper(), "label", W - 54))
        design.box(img, 1, 10, 2, 18, club_colour(lead.team, "soccer"))
        n = str(lead.goals)
        nw = design.font("display_xl").width(n)
        design.text(img, 5, 10, design.fit(lead.name, "display", W - 14 - nw), "display",
                    design.c("YOU") if mine(lead) else design.c("INK"))
        design.text_right(img, W - 3, 9, n, "display_xl", design.c("HONOUR"))
        level = [s for s in rows[1:] if s.goals == lead.goals]
        you = next((s for s in rows[1:] if mine(s)), None)
        if level:
            line, col = "LEVEL WITH %s" % level[0].name, design.c("QUIET")
        elif len(rows) > 1:
            gap = lead.goals - rows[1].goals
            line, col = "%d CLEAR OF %s" % (gap, rows[1].name), design.c("QUIET")
        else:
            line, col = "", design.c("QUIET")
        if you is not None:
            place = next(i for i, s in enumerate(rows) if s is you) + 1
            line = "%s %d, %s" % (you.name, you.goals, {1: "1ST", 2: "2ND", 3: "3RD"}.get(place, "%dTH" % place))
            line = ("%d CLEAR · " % (lead.goals - rows[1].goals) if not level else "") + line
            col = design.c("YOU")
        if line:
            design.text(img, 1, 25, design.fit(line, "label", W - 2), "label", col)
        out.append(img)
        pages = [rows[i:i + 3] for i in range(0, len(rows), 3)]
        for k, page in enumerate(pages):
            img = render.canvas(W, H)
            design.label(img, design.fit("%s · TOP SCORERS" % lg.name.upper(), "label", W - 20),
                         "%d/%d" % (k + 1, len(pages)) if len(pages) > 1 else "")
            for j, s in enumerate(page):
                y = design.row(j)
                design.text_right(img, 6, y, s.pos, "data", design.c("QUIET"))
                design.box(img, 9, y, 10, y + 6, club_colour(s.team, "soccer"))
                col = design.c("YOU") if mine(s) else design.c("INK")
                gw = design.font("data_bold").width(str(s.goals))
                design.text(img, 13, y, design.fit(s.name, "data_bold", W - 20 - gw), "data_bold", col)
                design.text_right(img, W - 3, y, str(s.goals), "data_bold", col)
            if len(pages) > 1:
                design.rail_pages(img, len(pages), k)
            out.append(img)
        return out


_one: Optional[Scorers] = None
_one_lock = threading.Lock()


def scorers(ctx) -> Scorers:
    """One for the board (each league board asks it for its own league)."""
    global _one
    with _one_lock:
        if _one is None or _one.ctx is not ctx:
            _one = Scorers(ctx)
        return _one
