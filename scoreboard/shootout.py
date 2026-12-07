# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The penalty shoot-out, kick by kick (code review, 16 Nov 2026).

During a shoot-out in your game the score stays level and the live card used to sit on 1-1 for ten
minutes. This card shows it as it happens:

    PENALTIES                         SUDDEN DEATH     (label line; "ENG WIN" once it's over)
    ENG  ● ● ✕ ● ●                         4           (green: scored, red cross: missed,
    ESP  ● ✕ ● ●                           3            grey: still to take)
    ───────────────────────────────────────────────    (the Rail, grey)

From ESPN's match events (the kicks, in order, with `shootout: true`) and each side's shoot-out score.
Built and tested on made-up data: no recording has a shoot-out in it yet.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

ROUND = 5          # kicks each before sudden death
PIP = 5            # pip size (dots)
GAP = 2


def kicks(g, plays: List[dict]) -> Tuple[List[bool], List[bool]]:
    """(home kicks, away kicks) in order: True scored, False missed."""
    home, away = [], []
    for p in plays or []:
        if p.get("kind") != "shootout":
            continue
        (home if p.get("team") == g.home.id else away if p.get("team") == g.away.id else []).append(bool(p.get("scored")))
    return home, away


def on(g, plays: List[dict]) -> bool:
    """A shoot-out has started in this game (kicks taken, or ESPN's shoot-out score or words say so)."""
    if any(p.get("kind") == "shootout" for p in plays or []):
        return True
    if g.home.shootout is not None or g.away.shootout is not None:
        return True
    d = (g.detail or "").upper()
    return g.state == "in" and ("PEN" in d or "SHOOTOUT" in d or "SO" == d.strip())


def tally(g, h: List[bool], a: List[bool]) -> Tuple[int, int]:
    """The shoot-out score: ESPN's when it gives one, else counted from the kicks (never fewer)."""
    hs, as_ = sum(h), sum(a)
    if g.home.shootout is not None:
        hs = max(hs, g.home.shootout) if len(h) else g.home.shootout
    if g.away.shootout is not None:
        as_ = max(as_, g.away.shootout) if len(a) else g.away.shootout
    return hs, as_


def decided(h: List[bool], a: List[bool]) -> Optional[str]:
    """'home' / 'away' once one side can't be caught, else None."""
    hs, as_ = sum(h), sum(a)
    if len(h) <= ROUND and len(a) <= ROUND:
        if hs > as_ + (ROUND - len(a)):
            return "home"
        if as_ > hs + (ROUND - len(h)):
            return "away"
        return None
    if len(h) == len(a) and hs != as_:          # sudden death: after each pair
        return "home" if hs > as_ else "away"
    return None


def frame(g, lg, plays: List[dict], favs, w: int, h_: int):
    from . import design, render
    img = render.canvas(w, h_)
    home, away = kicks(g, plays)
    hs, as_ = tally(g, home, away)
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    lk, rk = (home, away) if lg.home_first else (away, home)
    ls, rs = (hs, as_) if lg.home_first else (as_, hs)
    who = decided(home, away)
    if g.state == "post" or who:
        win = (g.home if who == "home" else g.away) if who else (left if ls > rs else right if rs > ls else None)
        right_word = ("%s WIN" % win.abbr) if win is not None else "FULL TIME"
    elif len(home) > ROUND or len(away) > ROUND or (len(home) == len(away) == ROUND):
        right_word = "SUDDEN DEATH"
    else:
        right_word = ""
    design.label(img, "PENALTIES", right_word, design.c("YOU") if right_word.endswith("WIN") and any(
        (left if ls > rs else right).matches(k) for k in favs or []) else None)
    for row, (team, ks, sc) in enumerate(((left, lk, ls), (right, rk, rs))):
        y = 9 + row * 11
        mine = any(team.matches(k) for k in favs or [])
        design.text(img, 1, y, (team.abbr or "?")[:4], "data_bold", design.c("YOU") if mine else design.c("INK"))
        x0 = 30
        show = max(ROUND, len(lk), len(rk))
        room = max(1, (w - 30 - x0) // (PIP + GAP))
        first = max(0, show - room)                       # a long sudden death: the latest kicks
        for k in range(first, show):
            x = x0 + (k - first) * (PIP + GAP)
            if k < len(ks):
                if ks[k]:
                    design.box(img, x, y + 1, x + PIP - 1, y + PIP, design.c("LIVE"))
                else:
                    col = design.c("AGAINST")
                    for d in range(PIP):                  # a small cross
                        design.box(img, x + d, y + 1 + d, x + d, y + 1 + d, col)
                        design.box(img, x + PIP - 1 - d, y + 1 + d, x + PIP - 1 - d, y + 1 + d, col)
            else:
                design.box(img, x, y + 1, x + PIP - 1, y + 1, design.c("RULE"))            # still to take: an outline
                design.box(img, x, y + PIP, x + PIP - 1, y + PIP, design.c("RULE"))
                design.box(img, x, y + 1, x, y + PIP, design.c("RULE"))
                design.box(img, x + PIP - 1, y + 1, x + PIP - 1, y + PIP, design.c("RULE"))
        design.text_right(img, w - 3, y, str(sc), "data_bold", design.c("YOU") if mine else design.c("INK"))
    design.rail(img, 0.0)
    return img


def scene(ctx, g, lg, plays: List[dict], favs, seconds: float):
    from .scenes import Static
    return Static(frame(g, lg, plays, favs, ctx.width, ctx.height), seconds)
