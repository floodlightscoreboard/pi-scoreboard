# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Floodlight match-day cards before kick-off (and the form card after it):
the kick-off clock, the match card, form, the last five meetings, the weather
at the ground, and the line-ups in formation.

Line-ups (the user's note 2, Oct 2026): FPL-style pitch pages with shirts in
club colours and shirt numbers. Rugby: 1-5, 6-10, 11-15, then the bench.
Football: ESPN's positions (keeper and defence, midfield, attack), with the
formation from the team sheet, then the bench.
"""
from __future__ import annotations

import re
from typing import List, Optional, Sequence

from PIL import Image

from . import design, render
from .cards import X0, X1, centre_fit, club_colour, crests, score_pair
from .design import box, c, text, text_centre, text_right
from .ussports import walkout_word
from .scenes import Live, Scene, Static

SHIRT = ["###.###", "#######", ".#####.", ".#####.", ".#####.", ".#####."]
KEEPER = design.ident("KEEPER")


def _you(fx, t) -> bool:
    return t.matches(fx.team)


# ------------------------------------------------------------------ 1. kick-off clock
def kickoff_drawer(ctx, g, key: str, sport: str, left, right, foot: str, span: float):
    """draw(t) for the ticking kick-off clock: touchlines, crests, H:MM:SS, the TV
    channel or kick-off time, and the Rail filling over the last `span` seconds."""
    W, H = ctx.width, ctx.height
    base = render.canvas(W, H)
    design.touchlines(base, club_colour(left, sport), club_colour(right, sport))
    crests(base, ctx, left, right, key)

    def draw(t=0.0):
        img = base.copy()
        left_s = (g.start - ctx.clock.now()).total_seconds()
        if left_s > 0:
            text_centre(img, X0, X1, 0, walkout_word(sport) + " IN", "label", c("QUIET"))
            hh, rem = divmod(int(left_s), 3600)
            mm, ss = divmod(rem, 60)
            clock = ("%d:%02d:%02d" % (hh, mm, ss)) if hh else ("%d:%02d" % (mm, ss))
            centre_fit(img, 8, clock, c("INK"), ("display", "data_bold"))
        else:
            text_centre(img, X0, X1, 0, walkout_word(sport), "label", c("QUIET"))
            centre_fit(img, 10, "ANY MOMENT", c("LIVE"), ("data_bold", "data"))
        centre_fit(img, 24, foot, c("INK"), ("data", "label"))
        frac = 1.0 - max(0.0, left_s) / max(1.0, span)
        design.rail(img, max(0.0, min(1.0, frac)), c("QUIET"))
        return img
    return draw


# ------------------------------------------------------------------ 6. line-ups in formation
RUGBY_PAGES = [("1-5", [[1, 2, 3], [4, 5]]), ("6-10", [[6, 8, 7], [9, 10]]), ("11-15", [[11, 12, 13, 14], [15]])]


def _line_of(pos: str) -> int:
    """0 keeper, 1 defence, 2 midfield, 3 attack (from ESPN's position code)."""
    p = (pos or "").upper()
    if p.startswith("G"):
        return 0
    if "M" in p:
        return 2
    if p in ("F", "CF", "ST", "SS", "LW", "RW", "LF", "RF", "W") or (p.endswith("F") and p != "F") or p == "F":
        return 3
    if "B" in p or p.startswith("CD") or p == "D":
        return 1
    return 2


def football_lines(lu: dict) -> List[List[dict]]:
    xi = list(lu["starters"])
    if any(p.get("pos") for p in xi):
        lines = [[p for p in xi if _line_of(p.get("pos", "")) == k] for k in range(4)]
        return [ln for ln in lines if ln]
    digits = [int(d) for d in re.findall(r"\d", lu.get("formation") or "")]
    if digits and sum(digits) == len(xi) - 1:
        if any(p.get("place") for p in xi):
            xi.sort(key=lambda p: p.get("place") or 99)
        out, i = [xi[:1]], 1
        for d in digits:
            out.append(xi[i:i + d])
            i += d
        return out
    return [xi[i:i + 4] for i in range(0, len(xi), 4)]


def _shirt(img, x: int, y: int, kit: Sequence[tuple], k: float = 1.0):
    body = kit[0]
    sleeve = kit[1] if len(kit) > 1 else kit[0]
    for j, row in enumerate(SHIRT):
        for i, ch in enumerate(row):
            if ch == "#":
                col = sleeve if j < 2 and i in (0, 6) else body
                img.putpixel((x + i, y + j), tuple(int(v * k) for v in col))


def lineup_page(title: str, right: str, rows: List[List[dict]], kit, n: int, i: int, bench: bool = False,
                keeper_row: Optional[int] = None, W: int = 128, H: int = 32) -> Image.Image:
    img = render.canvas(W, H)
    design.label(img, title, right)
    for y in range(8, 30, 4):                                        # halfway line, faint
        box(img, W // 2, y, W // 2, y, c("RULE"))
    fl = design.font("label")
    for r, players in enumerate(rows[:2]):
        y = 7 + r * 12
        cw = W / max(1, len(players))
        for j, p in enumerate(players):
            cx = int(cw * j + cw / 2)
            num = str(p["jersey"]) if p.get("jersey") else ""
            shirt_kit = [KEEPER] if keeper_row == r else kit
            gw = 7 + (2 + fl.width(num) if num else 0) + (5 if p.get("captain") else 0)
            x = int(cx - gw / 2)
            _shirt(img, x, y, shirt_kit, 0.5 if bench else 1.0)
            if num:
                x2 = text(img, x + 9, y, num, "label", c("QUIET"))
                if p.get("captain"):
                    text(img, x2 + 1, y, "C", "label", c("HONOUR"))
            name = design.fit(p["name"], "label", int(cw) - 2)
            if name.endswith("."):                  # shortened: leave a dot of air before the next name (P1.2)
                name = design.fit(p["name"], "label", int(cw) - 5)
            nw = fl.width(name)
            nx = max(1, min(W - 1 - nw, int(cx - nw / 2)))
            fl.draw(img, (nx, y + 7), name, c("QUIET") if bench else c("INK"))
    design.rail_pages(img, n, i)
    return img


def lineup_pages(teams, lineups: dict, sport: str, subs: bool, hold: float, W: int = 128,
                 H: int = 32) -> List[Scene]:
    """Your team's line-up (first in `teams`), then the opposition's, a page at a time."""
    rugby = sport == "rugby"
    out: List[Scene] = []
    for t in teams:
        lu = lineups.get(t.id)
        if not lu:
            continue
        kit = _kit(t, sport)
        name = (t.short_name or t.name or t.abbr).upper()
        pages = []
        if rugby:
            by = {p["jersey"]: p for p in lu["starters"]}
            for label, rows in RUGBY_PAGES:
                prow = [[by[n] for n in row if n in by] for row in rows]
                prow = [r_ for r_ in prow if r_]
                if prow:
                    pages.append((design.fit(name, "label", 80) + " XV", label, prow, False, None))
        else:
            lines = football_lines(lu)
            form = lu.get("formation") or ""
            room = 124 - design.font("label").width(form) - 4
            nm = name if design.font("label").width(name) <= room else t.abbr.upper()
            title = nm + ((" " + form) if form else "")
            # keeper and defence first; then the rest two lines a page (a lone deep line on its own)
            groups = [lines[:2]] if len(lines) > 2 else [lines]
            rest = lines[2:]
            if len(rest) % 2:
                groups.append(rest[:1])
                rest = rest[1:]
            groups += [rest[k:k + 2] for k in range(0, len(rest), 2)]
            for k, grp in enumerate(groups):
                keeper = 0 if k == 0 and len(lines[0]) == 1 else None
                pages.append((title, "", grp, False, keeper))
        if subs and lu.get("subs"):
            subs = lu["subs"][:16]
            for k in range(0, len(subs), 8):
                chunk = subs[k:k + 8]
                half = (len(chunk) + 1) // 2
                pages.append((design.fit(name, "label", 80), "BENCH", [chunk[:half], chunk[half:]], True, None))
        n = len(pages)
        for i, (title, right, rows, bench, keeper) in enumerate(pages):
            out.append(Static(lineup_page(title, right, rows, kit, n, i, bench, keeper, W, H), hold))
    return out


def _kit(t, sport: str):
    from . import style
    cols = style.kit_for(t.name, t.short_name, t.abbr, sport=sport)
    if not cols:
        raw = [x for x in (render.hex_color(t.color, None), render.hex_color(t.alt_color, None)) if x]
        cols = style.team_colours(raw)
    cols = [col for col in (cols or []) if sum(col) >= 120] or [club_colour(t, sport)]
    return cols
