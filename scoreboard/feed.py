# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The Floodlight match feed (audit P1.1): still pages of the match's events in place of
the scrolling ticker, for your live game and the full-time report.

    PREM · TNT SPORTS                 49'      <- label line: competition, TV, minute (or FT)
    | TRY  FREEMAN               51'           <- newest first while live
    | YC   HILL                  44'           <- a card: the card itself, then the name
    | PEN  SMITH                 38'
    ====================================       <- the Rail: match time with a tick per event

Each line: a 2-dot chip in the club's colour, what happened (TRY, GOAL, PEN, DG, OG; a
yellow or red card mark for cards), the surname in data bold (yellow for your team, as
everywhere), the minute in grey. Nothing scrolls. Conversions are left out, as on the
ticker (the try's line says enough). While your game is on, the last three events; at
full time, every event in order, three a page.

The old ticker stays as a choice: `matchDetail: {feed: scroll}` (Settings, "Match events
during your game").
"""
from __future__ import annotations

from typing import List, Optional

from PIL import Image

from . import design, render
from .design import box, c, text, text_right

KIND_WORD = {"try": "TRY", "goal": "GOAL", "own_goal": "OG", "penalty": "PEN", "drop_goal": "DG"}
ROWS = 3
TOP = 7         # rows at 7, 15, 23: the third clear of the Rail's event ticks on row 30 (seen on the LEI v NOR replay)


def wanted(ctx) -> bool:
    """Still pages (the default) rather than the scrolling ticker - Floodlight only."""
    md = getattr(ctx, "match_detail", None)
    return design.floodlight() and getattr(md, "feed", "pages") != "scroll"


def events(g, plays: List[dict]) -> List[dict]:
    """The events worth a line, oldest first: scores (not conversions) and cards."""
    out = []
    from .cards import cap_to_score               # never more scores than the score (a goal ruled out, P1.5)
    for p in cap_to_score(g, list(plays or [])) if g is not None else plays or []:
        k = p.get("kind")
        if k in KIND_WORD or k in ("yellow", "red"):
            out.append(p)
    return out


def _name_x(sport: str) -> int:
    """Where names start: after the widest word this sport uses, so the names line up."""
    words = ("TRY", "PEN", "DG") if sport == "rugby" else ("GOAL", "PEN", "OG")
    return 5 + max(design.font("data_bold").width(w) for w in words) + 4


def _line(img, y: int, p: dict, g, sport: str, favs, W: int):
    from .cards import club_colour, surname
    pid = str(p.get("team"))
    team = g.home if pid == str(g.home.id) else (g.away if pid == str(g.away.id) else None)
    if team is not None:
        box(img, 1, y, 2, y + 6, club_colour(team, sport))
    k = p.get("kind")
    if k in ("yellow", "red"):
        box(img, 5, y, 8, y + 6, c("CARD") if k == "yellow" else c("AGAINST"))
    else:
        text(img, 5, y, KIND_WORD.get(k, ""), "data_bold", c("QUIET"))
    x = _name_x(sport)
    minute = (p.get("clock") or "").strip()
    mw = design.font("data").width(minute)
    name = surname(p.get("player") or "") or ("OWN GOAL" if k == "own_goal" else "")
    mine = team is not None and bool(favs) and any(team.matches(f) for f in favs)
    text(img, x, y, design.fit(name, "data_bold", W - 2 - mw - 4 - x), "data_bold", c("YOU") if mine else c("INK"))
    if minute:
        text_right(img, W - 2, y, minute, "data", c("QUIET"))


def _frame(g, lg, rows: List[dict], favs, label: str, right: str, right_col, W: int, H: int,
           secs: Optional[float], plays: List[dict], pages: Optional[tuple] = None) -> Image.Image:
    from .cards import match_rail
    img = render.canvas(W, H)
    # the minute in 5x7 (read from the sofa, 18 Nov 2026), the competition and TV in the 3x5 label beside it
    rw = design.font("data").width(right) if right else 0
    design.label(img, design.fit(label, "label", W - 4 - rw - 4), right, right_col, right_role="data")
    for i, p in enumerate(rows[:ROWS]):
        _line(img, TOP + i * 8, p, g, lg.sport, favs, W)
    if pages is not None and pages[0] > 1:
        design.rail_pages(img, pages[0], pages[1])
    else:
        match_rail(img, lg.sport, secs, plays)
    return img


def _label(lg, tv: str) -> str:
    return (lg.short + ("  " + tv if tv else "")).upper()


def live_scene(ctx, g, lg, plays: List[dict], favs, tv: str, seconds: float, secs: Optional[float] = None):
    """The last three events of your live game, newest first; None before anything has happened."""
    from .scenes import Static
    ev = events(g, plays)
    if not ev:
        return None
    W, H = ctx.width, ctx.height
    minute = g.clock if "'" in (g.clock or "") else (g.detail or g.clock or "")
    img = _frame(g, lg, list(reversed(ev))[:ROWS], favs, _label(lg, tv), minute.upper(), c("LIVE"), W, H,
                 secs, plays)
    return Static(img, seconds)


def report_scenes(ctx, g, lg, plays: List[dict], favs, tv: str, pause: float) -> List:
    """Full time: every event in order, three a page, the score in the label line."""
    from .scenes import Static
    ev = events(g, plays)
    if not ev:
        return []
    W, H = ctx.width, ctx.height
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    score = "FT %s %s-%s %s" % (left.abbr, left.score or 0, right.score or 0, right.abbr)
    pages = [ev[i:i + ROWS] for i in range(0, len(ev), ROWS)]
    out = []
    for i, page in enumerate(pages):
        img = _frame(g, lg, page, favs, lg.short.upper(), score, c("QUIET"), W, H, None, plays, (len(pages), i))
        if len(pages) == 1:
            from .cards import match_rail, match_length
            match_rail(img, lg.sport, match_length(lg.sport), plays, fill=c("QUIET"))
        out.append(Static(img, max(3.0, pause + 0.5 * len(page))))
    return out
