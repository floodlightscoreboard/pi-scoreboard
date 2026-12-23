# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Big moments look big (audit P3, #19): how much a score is worth showing off.

    small   a consolation: you're still behind by more than one score afterwards, or the
            game was already decided (rugby 21+, football 3+)
    normal  anything else
    big     it takes the lead or levels late (football 75'+, rugby 65'+), it's a derby or
            a final, or the game's stakes score 70+ with the Director (not counting the bonus
            every one of your teams' games gets)

Your celebrations follow it (small: played faster, about 60% of the time; big: an extra
fireworks finale, about 40% longer), so does the live card's touchline flare (one quick
flare / three), and other games' banners (no flash for a dead game, five flashes for a
big one, three otherwise). Nothing gets brighter at night - only longer.
`celebrations: scale` (on).
"""
from __future__ import annotations

import contextlib
import logging
import re
from typing import Dict, Optional

log = logging.getLogger(__name__)

LEVELS = ("small", "normal", "big")


def _aside(ctx):
    """These run inside an event, often while a board is being drawn: whatever they look at
    mustn't count towards that board's freshness (net.Http.aside)."""
    http = getattr(ctx, "http", None)
    return http.aside() if http is not None and hasattr(http, "aside") else contextlib.nullcontext()
FLARE: Dict[str, str] = {}          # game id -> the level of its last score (for the live card's flare)
enabled = True


def _int(v) -> Optional[int]:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def minute(g) -> Optional[float]:
    if getattr(g, "clock_secs", None):
        return g.clock_secs / 60.0
    m = re.match(r"\s*(\d+)(?:'?\s*\+\s*(\d+))?", getattr(g, "clock", "") or "")
    return float(int(m.group(1)) + int(m.group(2) or 0)) if m else None


def _rated(ctx, g):
    """The Director's last score for the game - never a new ranking (this runs inside an event)."""
    d = getattr(ctx, "director", None)
    if d is None:
        return None
    try:
        return (getattr(d, "known", None) or d.score_of)(g)
    except Exception:
        return None


YOUR_TEAM_BONUS = 50                 # the Director's +50 for your teams' games (director.rate)
BIG_STAKES = 70


def _stakes(r) -> int:
    """The game's stakes as the Director rates them, without the your-team bonus: every one of
    your teams' games has that, so with it every score of yours would look big (live check, 8 Nov)."""
    return int(r.score) - (YOUR_TEAM_BONUS if getattr(r, "mine", False) else 0)


CONF_FINAL = re.compile(r"\b(east|west)(ern)?( conference)? finals?\b")      # a semi-final by another name


def is_final(note: str) -> bool:
    n = (note or "").lower()
    if CONF_FINAL.search(n):
        return False
    return "final" in n and not any(w in n for w in ("semi", "quarter", "1/8", "round of", "qualif", "third", "play-off"))


def promotion_final(g) -> bool:
    """An EFL play-off final (W85): one game for a place in the division above. ESPN's round for it is a
    "promotion" one; its note may say nothing."""
    text = "%s %s" % (getattr(g, "round", "") or "", (getattr(g, "note", "") or "").lower())
    return "final" in text and any(w in text for w in ("promotion", "play-off", "playoff")) and \
        not any(w in text for w in ("semi", "quarter", "eliminat"))


def final_game(g, sport: str = "soccer") -> bool:
    """The game that decides a cup or a promotion, by ESPN's note or (football) its round."""
    if is_final(getattr(g, "note", "")):
        return True
    return sport == "soccer" and ((getattr(g, "round", "") or "") == "final" or promotion_final(g))


def _early_in_series(g) -> bool:
    """A Finals game that can't win the title yet."""
    from . import ussports
    return ussports.playoff(g) and not ussports.one_away(g)


def _big_day(ctx, g, mine_side=None) -> bool:
    if final_game(g) and not _early_in_series(g):
        return True
    rivals = list(getattr(getattr(ctx, "events", None), "rivals", []) or [])
    if mine_side is not None:
        other = g.away if mine_side is g.home else g.home
        if any(other.matches(r) for r in rivals):
            return True
    occ = getattr(ctx, "occasions", None)
    try:
        return occ is not None and any(g.id in {x.id for x in o.games} for o in occ.active_all(cached=True))
    except Exception:
        return False


def _for_yours(ctx, g, sport: str, fav_home: bool, scorer_home: bool, delta: int) -> str:
    """Your team scored (after the score): small, normal or big."""
    if not enabled:
        return "normal"
    mine = g.home if fav_home else g.away
    other = g.away if fav_home else g.home
    ms, os_ = _int(mine.score), _int(other.score)
    if ms is None or os_ is None or scorer_home != fav_home:
        return "normal"
    rugby = sport == "rugby"
    close, decided = (7, 21) if rugby else (1, 3)
    late = (65 if rugby else 75)
    mins = minute(g)
    before = ms - max(0, delta)
    if mins is not None and mins >= late and (ms == os_ or (ms > os_ and before <= os_)):
        return "big"                                   # levels it or takes the lead, late on
    if _big_day(ctx, g, mine):
        return "big"
    r = _rated(ctx, g)
    if r is not None and _stakes(r) >= BIG_STAKES and not (os_ - ms > close):
        return "big"
    if os_ - ms > close or before - os_ >= decided:
        return "small"                                 # a consolation, or the game was already won
    return "normal"


def _for_win(ctx, g, fav_home: bool) -> str:
    if not enabled:
        return "normal"
    return "big" if _big_day(ctx, g, g.home if fav_home else g.away) else "normal"


def _for_banner(ctx, g, lg, scorer_home: bool) -> str:
    """Another game's score: 'small' (dead, no flash), 'normal' (3 flashes), 'big' (5)."""
    if not enabled:
        return "normal"
    r = _rated(ctx, g)
    side = g.home if scorer_home else g.away
    other = g.away if scorer_home else g.home
    ss, os_ = _int(side.score), _int(other.score)
    mins = minute(g)
    late = 65 if lg.sport == "rugby" else 75
    from . import ussports
    if ussports.is_us(lg.sport):
        if ss is not None and os_ is not None and ss >= os_ and ussports.close_late(g, lg.sport, ss - os_):
            return "big"                               # levels it or goes ahead late (quarters, not minutes)
    elif ss is not None and os_ is not None and mins is not None and mins >= late and abs(ss - os_) <= (
            7 if lg.sport == "rugby" else 1) and ss >= os_:
        return "big"                                   # levels it or goes ahead late
    if r is not None and _stakes(r) >= BIG_STAKES:
        return "big"
    if r is not None and "decided" in r.reasons:
        return "small"
    return "normal"


def flashes(level: str) -> int:
    return {"small": 0, "normal": 3, "big": 5}.get(level, 3)


def for_yours(ctx, g, sport: str, fav_home: bool, scorer_home: bool, delta: int) -> str:
    """Your team scored (after the score): small, normal or big."""
    with _aside(ctx):
        return _for_yours(ctx, g, sport, fav_home, scorer_home, delta)


def for_win(ctx, g, fav_home: bool) -> str:
    with _aside(ctx):
        return _for_win(ctx, g, fav_home)


def for_banner(ctx, g, lg, scorer_home: bool) -> str:
    """Another game's score: 'small' (dead, no flash), 'normal' (3 flashes), 'big' (5)."""
    with _aside(ctx):
        return _for_banner(ctx, g, lg, scorer_home)
