# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Two-legged ties (wishlist W86, 23 Dec 2026): the aggregate, and who's going through.

ESPN gives each side an aggregate score on a second leg only (a first leg just says "1st Leg"), and once it's
over the note says who advanced. Whether that aggregate already has tonight's goals in it isn't promised, so the
board keeps the first leg's score from before kick-off and adds the card's own score: the aggregate is then never
ahead of the score you see (TV Sync) nor behind it.

- your live card's bottom line takes turns: AGG 3-2, then HUL THROUGH or LEVEL ON AGG;
- the tie card, on the competition's board and in the match-day show: the aggregate big between the crests,
  who's through as it stands, then both legs;
- at the final whistle, going through is a win even if you lost on the night, and a win on the night that isn't
  enough isn't celebrated (celebrate.finished).

Setup > Match day > Two-legged ties (`matchDay.twoLegs`, off).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from . import design, render
from .design import c, text_centre

_FIRST: Dict[str, Tuple[int, int]] = {}            # game id -> the first leg, (tonight's home side, away side)
MAX_KEPT = 200
ROUNDS = (("promotion", "PLAY-OFF SEMI"), ("knockout-round-playoff", "PLAY-OFF"), ("round-of-16", "LAST 16"),
          ("round-of-32", "LAST 32"), ("quarter", "QUARTER-FINAL"), ("semi", "SEMI-FINAL"), ("playoff", "PLAY-OFF"),
          ("play-off", "PLAY-OFF"), ("final", "FINAL"))


def _int(v) -> Optional[int]:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def first_leg(g) -> Optional[Tuple[int, int]]:
    """The first leg's score as (tonight's home side, tonight's away side); None when this isn't a second leg."""
    agg = getattr(g, "agg", None) or {}
    if "home" not in agg:
        return None
    a = (agg["home"], agg["away"])
    if g.id in _FIRST:
        return _FIRST[g.id]
    h, w = _int(g.home.score) or 0, _int(g.away.score) or 0
    if g.state == "pre" or (h == 0 and w == 0):
        first = a
    else:                                           # joined part-way: take tonight's goals off, if they're in it
        first = (a[0] - h, a[1] - w)
        if min(first) < 0:
            first = a
    if len(_FIRST) >= MAX_KEPT:
        _FIRST.pop(next(iter(_FIRST)))
    _FIRST[g.id] = first
    return first


def aggregate(g) -> Optional[Tuple[int, int]]:
    """(home, away) over the two legs, with the score on the card."""
    first = first_leg(g)
    if first is None:
        return None
    if g.state == "pre":
        return first
    return first[0] + (_int(g.home.score) or 0), first[1] + (_int(g.away.score) or 0)


def through(g):
    """The side that has gone through once it's over: on aggregate, else (extra time's over, penalties) as ESPN
    says. None while it's on, or when nobody can say yet."""
    agg = aggregate(g)
    if agg is None or g.state != "post":
        return None
    if agg[0] != agg[1]:
        return g.home if agg[0] > agg[1] else g.away
    who = (getattr(g, "agg", None) or {}).get("through")
    return g.home if who == g.home.id else (g.away if who == g.away.id else None)


def ahead(g):
    agg = aggregate(g)
    if agg is None or agg[0] == agg[1]:
        return None
    return g.home if agg[0] > agg[1] else g.away


def says(g) -> Tuple[str, tuple]:
    """HUL GO THROUGH, HUL THROUGH, HUL LEAD, LEVEL ON AGG - and its colour."""
    if g.state == "post":
        t = through(g)
        return ("%s GO THROUGH" % t.abbr, c("HONOUR")) if t is not None else ("LEVEL ON AGG", c("INK"))
    t = ahead(g)
    if t is None:
        return "LEVEL ON AGG", c("INK")
    return ("%s LEAD" % t.abbr, c("INK")) if g.state == "pre" else ("%s THROUGH" % t.abbr, c("LIVE"))


def _sides(g, lg):
    return (g.home, g.away) if lg.home_first else (g.away, g.home)


def _pair(g, lg, hw: Tuple[int, int]) -> str:
    return "%d-%d" % (hw if lg.home_first else (hw[1], hw[0]))


def live_line(g, lg, t: float) -> Optional[list]:
    """The live card's bottom line on the tie's turn (six seconds in every twelve), else None."""
    agg = aggregate(g)
    if agg is None or int(t) % 12 < 6:
        return None
    if int(t) % 6 < 3:
        return [("AGG ", c("QUIET")), (_pair(g, lg, agg), c("INK"))]
    return [says(g)]


def round_name(g) -> str:
    r = str(getattr(g, "round", "") or "")
    return next((w for k, w in ROUNDS if k in r), "")


def tie_frames(ctx, g, key: str, lg, favs=(), W: int = 128, H: int = 32) -> List[tuple]:
    """[(image, seconds)]: the aggregate and who's through, then the two legs."""
    from .cards import crest
    agg, first = aggregate(g), first_leg(g)
    if agg is None or W < 128 or H < 32:
        return []
    left, right = _sides(g, lg)
    if g.state == "pre":
        top = ctx.clock.local(g.start).strftime("%a %H:%M").upper() if g.start else ""
    else:
        top = (g.clock if g.state == "in" and "'" in (g.clock or "") else g.detail or "").upper()
    rnd = round_name(g)
    base = render.canvas(W, H)
    design.label(base, (rnd + " · " if rnd else "") + "2ND LEG", top, c("LIVE") if g.state == "in" else c("INK"))
    base.paste(crest(ctx, left, key, 22), (1, 8))
    base.paste(crest(ctx, right, key, 22), (W - 23, 8))
    one = base.copy()
    hw = agg if lg.home_first else (agg[1], agg[0])
    cols = [c("YOU") if any(t.matches(f) for f in favs or []) else c("INK") for t in (left, right)]
    f = design.font("display_xl")
    a, b = str(hw[0]), str(hw[1])
    w = f.width(a) + 10 + f.width(b)
    x = f.draw(one, ((W - w) // 2, 8), a, cols[0])
    design.box(one, x + 2, 14, x + 5, 15, c("QUIET"))
    f.draw(one, (x + 9, 8), b, cols[1])
    word, col = says(g)
    lead = "" if "AGG" in word else "AGG · "              # so the big figures aren't taken for tonight's score
    lw = design.font("label").width(lead) + (1 if lead else 0)
    x = (W - lw - design.font("label").width(word)) // 2
    design.text(one, x, 25, lead, "label", c("QUIET"))
    design.text(one, x + lw, 25, word, "label", col)
    two = base.copy()
    text_centre(two, 24, W - 25, 8, "1ST LEG " + _pair(g, lg, first), "data", c("QUIET"))
    if g.state == "pre":
        now = "2ND LEG " + (ctx.clock.local(g.start).strftime("%H:%M") if g.start else "TO COME")
    else:
        now = "2ND LEG " + _pair(g, lg, (agg[0] - first[0], agg[1] - first[1]))
    text_centre(two, 24, W - 25, 16, now, "data", c("INK"))
    text_centre(two, 24, W - 25, 25, "AGGREGATE " + _pair(g, lg, agg), "label", c("INK"))
    return [(one, 4.0), (two, 3.0)]


def board_scenes(board) -> list:
    """For a cup's board (and the EFL's, in May): the second legs on its list, yours first, up to three."""
    from .bins import Frames
    if board.lg.sport != "soccer" or board.width < 128:
        return []
    sb = board._scoreboard()
    games = [g for g in sb.games if aggregate(g) is not None and not getattr(g, "hidden", False) and not board.spoils(g)]
    games.sort(key=lambda g: (not g.involves(board.favs or []), {"in": 0, "pre": 1}.get(g.state, 2)))
    return [Frames(tie_frames(board.ctx, g, board.key, board.lg, board.favs, board.width, board.height))
            for g in games[:3]]
