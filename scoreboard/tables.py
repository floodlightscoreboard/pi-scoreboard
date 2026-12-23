# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Floodlight league tables (strategy step 1.4).

- The Ladder, for a table of up to 8 teams (the Six Nations): one column per
  team, its colour bar on top, the code, the points big in the middle and
  wins-losses underneath; an alternate frame shows bonus points ("BP 3") or,
  for football, goal difference. Your team in yellow, underlined on the Rail.
- The window, for bigger leagues: the top three on the left and the three
  around your team on the right (or the bottom three if you don't follow anyone
  there), all in 5x7 bold with a club-colour bar beside each code.
- The full table, three rows a page in 5x7 with the columns that fit (P W D L
  PD BP PTS, most important kept first), the Rail counting the pages.

As It Stands (strategy step 2.3, maths in livetable.py): during a round the
same tables are drawn live - the Ladder's columns slide when a score changes the
order, a gold pip drops in when a team earns a try bonus, and each team in a
game shows its live score; the window and full table get green/red arrows for
places gained or lost since kick-off and "AS IT STANDS" in the label. A What
You Need card follows for your team ("SAINTS 2ND", "1 PT OFF TOP", "WIN = 1ST").

standings.view on a league board: auto (Ladder for up to 8 teams, else the
window then the full table), glance (Ladder or window only), full (the full
table only).
"""
from __future__ import annotations

import logging
from typing import Callable, List, Optional, Sequence

from PIL import Image

from . import design, render
from .design import box, c, text, text_centre, text_right
from .scenes import Live, Scene, Static, StopGo, pages

log = logging.getLogger(__name__)

Kit = Callable[[dict], Sequence[tuple]]
ROW = 8


# ------------------------------------------------------------------ helpers
def is_you(r: dict, favs: Sequence[str]) -> bool:
    names = {str(r.get(k) or "").strip().lower() for k in ("abbr", "name", "full_name", "id")} - {""}
    return any(str(f).strip().lower() in names for f in favs if str(f).strip())


def signed(v) -> str:
    s = str(v if v not in (None, "") else "0")
    try:
        if float(s) > 0 and not s.startswith("+"):
            return "+" + s
    except ValueError:
        pass
    return s


def _num(v, default=0) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def points(r: dict) -> str:
    p = str(r.get("points") or "")
    return p or "%s-%s" % (r.get("won") or 0, r.get("lost") or 0)


def has_draws(rows) -> bool:
    return any(_num(r.get("drawn")) for r in rows)


def _h_bar(img, x0: int, x1: int, y: int, cols):
    """A 2px horizontal bar split between up to three club colours."""
    cols = list(cols)[:3] or [c("QUIET")]
    n = len(cols)
    w = x1 - x0 + 1
    x = x0
    for k, col in enumerate(cols):
        seg = w // n + (1 if k < w % n else 0)
        box(img, x, y, x + seg - 1, y + 1, col)
        x += seg


def arrow(img, x: int, y: int, moved: int):
    """A 5x3 triangle: green up for places gained, red down for places lost."""
    if not moved:
        return
    col = c("LIVE") if moved > 0 else c("AGAINST")
    rows = ((2, 2), (1, 3), (0, 4)) if moved > 0 else ((0, 4), (1, 3), (2, 2))
    for k, (a, b) in enumerate(rows):
        box(img, x + a, y + k, x + b, y + k, col)


def live_sub(r: dict, room: int) -> str:
    """A team's live game in a narrow column: the score if it fits ("28-17"),
    else the margin ("+11", "-4", "DRAW")."""
    score = str(r.get("score") or "")
    if design.font("label").width(score) <= room:
        return score
    try:
        f, a = [int(x) for x in score.split("-", 1)]
    except ValueError:
        return ""
    return "DRAW" if f == a else "%+d" % (f - a)


def live_ink(r: dict, you: bool):
    """Points colour: yours yellow, a team playing now green, else white."""
    if you:
        return c("YOU")
    return c("LIVE") if r.get("playing") == "in" else c("INK")


class Frames(Scene):
    def __init__(self, frames):
        self.list = frames

    def frames(self, w, h):
        yield from self.list


class _Seq(Scene):
    def __init__(self, scenes):
        self.scenes = [s for s in scenes if s is not None]

    def frames(self, w, h):
        for sc in self.scenes:
            yield from sc.frames(w, h)


# ------------------------------------------------------------------ the Ladder
def ladder_frame(rows: List[dict], kit: Kit, favs, sport: str, alt: bool, W: int = 128, H: int = 32,
                 pos: Optional[Sequence[float]] = None, pips: Optional[dict] = None,
                 mode: Optional[str] = None) -> Image.Image:
    """`pos`: each column's place as a (fractional) index, for the slide; `pips`:
    row index -> y of the bonus pip (it drops in).

    The row under the points has one meaning per frame (audit P1.2): `mode` "record" (wins-losses,
    the default), "extra" (bonus points in rugby, goal difference in football; `alt=True`) or
    "live" (this round's game for each team playing or finished: the score or margin; blank for
    the others)."""
    mode = mode or ("extra" if alt else "record")
    img = render.canvas(W, H)
    n = max(1, len(rows))
    cw = (W - 2) // n
    x_start = 1 + (W - 2 - cw * n) // 2
    soccer = sport == "soccer"
    draws = has_draws(rows)
    # the still columns first, then the movers - the one going up drawn on top
    def moving(i):
        return bool(pos) and abs(pos[i] - i) > 1e-6
    order = [i for i in range(len(rows)) if not moving(i)] + \
        sorted((i for i in range(len(rows)) if moving(i)), key=lambda i: pos[i] - i)
    for i in order:
        r = rows[i]
        x0 = x_start + int(round((pos[i] if pos else i) * cw))
        x1 = x0 + cw - 2                                   # one dot of air before the divider
        if moving(i):
            box(img, x0 - 1, 0, x1 + 1, H - 1, (0, 0, 0))
        you = is_you(r, favs)
        col = c("YOU") if you else c("INK")
        _h_bar(img, x0 + 2, x1 - 2, 0, kit(r))
        code = str(r.get("abbr") or "?")
        room = x1 - x0 + 1 - 3                               # keep neighbouring codes apart
        role = next((ro for ro in ("data_bold", "data", "label") if design.font(ro).width(code) <= room), "label")
        text_centre(img, x0, x1, 4 + (1 if role == "label" else 0), code, role, col)
        pts = points(r)
        prole = next((ro for ro in ("display", "data_bold", "data") if design.font(ro).width(pts) <= room), "data")
        text_centre(img, x0, x1, 13 if prole == "display" else 15, pts, prole,
                    col if you or r.get("playing") != "in" else c("LIVE"))
        sub_col = c("QUIET")
        lw = design.font("label").width
        if mode == "live":
            sub = ""
            if r.get("playing") in ("in", "post"):
                sub = live_sub(r, x1 - x0 + 1 - 3)      # the live score (or margin), from this team's side
                sub_col = c("LIVE") if r.get("playing") == "in" else c("QUIET")
        elif mode == "record":
            sub = "%d-%d-%d" % (_num(r.get("won")), _num(r.get("drawn")), _num(r.get("lost"))) if draws else \
                "%d-%d" % (_num(r.get("won")), _num(r.get("lost")))
            if draws and lw(sub) > x1 - x0 + 1 - 3 and sport != "soccer":
                sub = "%d-%d" % (_num(r.get("won")), _num(r.get("lost")))      # no room for W-D-L
        else:
            # bonus points / goal difference, with its name while there's room ("BP 3", then "BP3", then "3")
            name, val = ("GD", signed(r.get("diff"))) if soccer else ("BP", str(_num(r.get("bp"))))
            sub = next((t for t in (name + " " + val, name + val, val) if lw(t) <= x1 - x0 + 1 - 3), val)
        sub = design.fit(sub, "label", x1 - x0 + 1)
        text_centre(img, x0, x1, 25, sub, "label", sub_col)
        if r.get("try_bonus"):
            py = (pips or {}).get(i, 13)
            if py is not None:
                box(img, x1 - 2, py, x1 - 1, py + 1, c("HONOUR"))
        if you:
            box(img, x0 + 2, 31, x1 - 2, 31, c("YOU"))
    for i in range(1, n):
        x = x_start + i * cw - 1
        box(img, x, 4, x, 29, c("RULE"))
    return img


def ladder_intro(old: Optional[List[str]], rows: List[dict], kit: Kit, favs, sport: str, new_pips: Sequence[int],
                 W: int = 128, H: int = 32) -> Optional[Scene]:
    """The columns slide from the order last shown to this one, then any new
    bonus pip drops in."""
    frames = []
    codes = [str(r.get("abbr")) for r in rows]
    if old:
        start = [old.index(cd) if cd in old else i for i, cd in enumerate(codes)]
        steps = 8
        for k in range(1, steps + 1):
            e = k / steps
            e = e * e * (3 - 2 * e)                                  # ease in and out
            pos = [a + (i - a) * e for i, a in enumerate(start)]
            frames.append((ladder_frame(rows, kit, favs, sport, False, W, H, pos=pos,
                                        pips={i: None for i in new_pips}, mode="live"), 0.07))
    for y in range(2, 14, 2) if new_pips else ():
        frames.append((ladder_frame(rows, kit, favs, sport, False, W, H, pips={i: y for i in new_pips},
                                    mode="live"), 0.06))
    return Frames(frames) if frames else None


def ladder_scenes(rows: List[dict], kit: Kit, favs, sport: str, pause: float, W: int = 128,
                  H: int = 32, live=None, key: str = "", grp: str = "") -> List[Scene]:
    """Two frames: wins-losses, then bonus points (rugby) or goal difference. During a round
    (teams playing or just finished), this round's games come first on a frame of their own,
    so each frame's lower row means one thing (audit P1.2). Live (an As It Stands result):
    the slide and the bonus pip first."""
    alt_useful = sport == "soccer" or any(_num(r.get("bp")) for r in rows)
    out: List[Scene] = []
    lt = getattr(live, "tables", None)
    if lt is not None:
        old = lt.changed_order(key, grp, rows)
        new_pips = [i for i, r in enumerate(rows) if lt.new_bonus(r)]
        intro = ladder_intro(old, rows, kit, favs, sport, new_pips, W, H)
        if intro is not None:
            out.append(intro)
    if any(r.get("playing") in ("in", "post") for r in rows):
        out.append(Static(ladder_frame(rows, kit, favs, sport, False, W, H, mode="live"), max(4.0, pause * 1.6)))
    out.append(Static(ladder_frame(rows, kit, favs, sport, False, W, H), max(3.0, pause * 1.2)
                      if any(r.get("playing") in ("in", "post") for r in rows) else max(4.0, pause * 1.6)))
    if alt_useful:
        out.append(Static(ladder_frame(rows, kit, favs, sport, True, W, H), max(3.0, pause * 1.2)))
    return out


def ladder_scene(rows: List[dict], kit: Kit, favs, sport: str, pause: float, W: int = 128, H: int = 32,
                 live=None, key: str = "", grp: str = "") -> Scene:
    return _Seq(ladder_scenes(rows, kit, favs, sport, pause, W, H, live, key, grp))


# ------------------------------------------------------------------ the window
def window_rows(rows: List[dict], favs) -> tuple:
    """(left three, right three, gap?) - top three, then the three around your team
    (or 4-6 if you're near the top, or the bottom three if you aren't in it)."""
    left = rows[:3]
    rest = rows[3:]
    mine = next((i for i, r in enumerate(rows) if is_you(r, favs)), None)
    if mine is None:
        right = rows[-3:] if len(rows) > 6 else rest[:3]
    elif mine <= 4:
        right = rows[3:6]
    else:
        lo = min(max(3, mine - 1), max(3, len(rows) - 3))
        right = rows[lo:lo + 3]
    gap = bool(right) and rows.index(right[0]) > 3
    return left, right, gap


def live_label(live) -> str:
    return "PROVISIONAL" if getattr(live, "provisional", False) else "AS IT STANDS"


def window_frame(title: str, rows: List[dict], kit: Kit, favs, W: int = 128, H: int = 32, live=None) -> Image.Image:
    img = render.canvas(W, H)
    played = max((_num(r.get("played")) for r in rows), default=0)
    if live is not None:
        design.label(img, title.upper(), live_label(live), c("LIVE"))
    else:
        design.label(img, title.upper(), ("%d PLAYED" % played) if played else "")
    left, right, gap = window_rows(rows, favs)
    dx = 5 if live is not None else 0                      # room for the arrows
    for col, part in ((0, left), (1, right)):
        x0 = 1 + col * 64
        for i, r in enumerate(part):
            y = design.row(i)
            you = is_you(r, favs)
            ink = c("YOU") if you else c("INK")
            if live is not None:
                arrow(img, x0, y + 2, _num(r.get("moved")))
            text_right(img, x0 + 11 + dx, y, str(r.get("rank") or ""), "data", c("YOU") if you else c("QUIET"))
            design.colour_bar(img, x0 + 13 + dx, y, kit(r), h=7, w=2)
            pts = points(r)
            pw = design.font("data_bold").width(pts)
            code = design.fit(str(r.get("abbr") or "?"), "data_bold", min(30, 59 - pw - 2 - (17 + dx)))
            text(img, x0 + 17 + dx, y, code, "data_bold", ink)
            text_right(img, x0 + 59, y, pts, "data_bold", live_ink(r, you) if live is not None else ink)
    # the divider: dotted where rows are skipped, a plain rule where the table runs on
    for y in range(design.row(0), 30):
        if not gap or y % 2 == 0:
            box(img, 63, y, 63, y, c("QUIET") if gap else c("RULE"))
    return img


# ------------------------------------------------------------------ the full table
def full_table_scene(title: str, rows: List[dict], kit: Kit, favs, sport: str, delay: float, pause: float,
                     W: int = 128, H: int = 32, live=None, lines: Optional[dict] = None) -> Scene:
    """`lines`: row index -> colour, a dotted rule under that row (promotion, play-offs, relegation: W87)."""
    fd, fb, fl = design.font("data"), design.font("data_bold"), design.font("label")
    draws = has_draws(rows) or sport == "soccer"
    bp = sport == "rugby" and any(_num(r.get("bp")) for r in rows)
    gd = "GD" if sport == "soccer" else "PD"
    # column groups, most important first; a group goes in only if all of it fits
    if sport == "soccer":
        cand = [[("PTS", "points")], [(gd, "diff")], [("P", "played")], [("W", "won"), ("D", "drawn"), ("L", "lost")]]
    else:
        wl = [("W", "won")] + ([("D", "drawn")] if draws else []) + [("L", "lost")]
        cand = [[("PTS", "points")], [(gd, "diff")]] + ([[("BP", "bp")]] if bp else []) + [[("P", "played")], wl]
    order = ["played", "won", "drawn", "lost", "diff", "bp", "points"]
    GAP = 6

    def val(r, key):
        if key == "points":
            return points(r)
        if key == "diff":
            return signed(r.get("diff"))
        return str(r.get(key) if r.get(key) not in (None, "") else "0")

    def colw(lab, key):
        f = fb if key == "points" else fd
        return max([f.width(val(r, key)) for r in rows] + [fl.width(lab), 11])

    code_w = max(fb.width(str(r.get("abbr") or "?")) for r in rows)
    dx = 5 if live is not None else 0                      # room for the arrows
    name_x = 17 + dx
    keep = []
    for grp in cand:                               # most important first, while the codes still fit
        trial = keep + grp
        need = sum(colw(lb, k) + GAP for lb, k in trial)
        if W - 2 - need - name_x >= code_w + 2:
            keep = trial
    keep.sort(key=lambda lk: order.index(lk[1]))
    cols, x = [], W - 2
    for lab, key in reversed(keep):
        cols.insert(0, (lab, key, x))
        x -= colw(lab, key) + GAP
    name_w = x - name_x

    def name_for(r):
        full = (r.get("name") or "").upper()
        first = full.split(" ")[0] if full else ""
        for cand_name, f in ((full, fb), (first, fb)):
            if cand_name and len(cand_name) >= 4 and f.width(cand_name) <= name_w:
                return cand_name
        return str(r.get("abbr") or "?")
    firsts = [((r.get("name") or "").upper().split(" ") or [""])[0] for r in rows]
    names = []
    for r, first in zip(rows, firsts):
        nm = name_for(r)
        if nm == first and firsts.count(first) > 1:      # two clubs share a first word: use the code
            nm = str(r.get("abbr") or "?")
        names.append(nm)
    codes = [str(r.get("abbr") or "?") for r in rows]
    if any(n == cd for n, cd in zip(names, codes)):     # names for all, or codes for all: never a mix
        names = codes

    head = render.canvas(W, H)
    if live is not None:
        text(head, 1, 0, live_label(live), "label", c("LIVE"))
    else:
        design.label(head, title.upper())
    for lab, key, xr in cols:
        text_right(head, xr, 0, lab, "label", c("QUIET"))
    body = render.canvas(W, max(ROW, len(rows) * ROW))
    for i, r in enumerate(rows):
        y = i * ROW
        you = is_you(r, favs)
        ink = c("YOU") if you else c("INK")
        quiet = c("YOU") if you else c("QUIET")
        if live is not None:
            arrow(body, 1, y + 2, _num(r.get("moved")))
        text_right(body, 11 + dx, y, str(r.get("rank") or ""), "data", quiet)
        design.colour_bar(body, 13 + dx, y, kit(r), h=7, w=2)
        text(body, name_x, y, names[i], "data_bold", ink)
        for lab, key, xr in cols:
            role = "data_bold" if key == "points" else "data"
            pc = (live_ink(r, you) if live is not None else ink) if key == "points" else quiet
            text_right(body, xr, y, val(r, key), role, pc)
        if lines and i in lines:
            for x in range(1, W - 1, 2):
                body.putpixel((x, y + 7), lines[i])
    per = 3 * ROW
    stops = pages(body.height, per)
    n = len(stops)

    def overlay(img, idx):
        if n > 1:
            design.rail_pages(img, n, min(idx, n - 1))
        top = stops[min(idx, n - 1)] // ROW - 1            # a line under the last page's last row: over this one
        if lines and top in lines:
            for x in range(1, W - 1, 2):
                img.putpixel((x, design.row(0) - 1), lines[top])
    return StopGo(body, stops, delay, pause, "y", box=(0, design.row(0), W, per - 1), base=head, overlay=overlay)


# ------------------------------------------------------------------ choosing
# ------------------------------------------------------------------ What You Need
def need_card(need: dict, league: str, kit_cols, live: bool, W: int = 128, H: int = 32) -> Scene:
    """Your team's place and what it means, as it stands, on one card:

        PREM                    AS IT STANDS
        | SAINTS                         2ND     <- a smaller heading (data bold)
          1 PT OFF TOP                           <- the lines under it, two at a time
          WIN = 1ST                                 at 128x32 (more on a taller panel)

    One heading for all the lines (content rule, audit P1.2; the smaller heading chosen
    24 Oct 2026). With more lines than fit, they page under the same heading with the
    Rail's page ticks; PROVISIONAL is a line like the others, in grey."""
    lines = [ln for ln in need["lines"] if ln] or [""]
    rows = max(1, (H - 24) // 8 + 1)              # rows under the heading: 2 at 32 high, 6 at 64
    pages = [lines[i:i + rows] for i in range(0, len(lines), rows)]
    per = 4.0 if len(pages) == 1 else 3.5

    def draw(t):
        img = render.canvas(W, H)
        right = "AS IT STANDS" if live else ""
        lf = design.font("label")
        if right and lf.width(league.upper()) + 4 + lf.width(right) > W - 3:
            right = "LIVE"                        # a 64-wide panel
        design.label(img, league.upper(), right, c("LIVE"))
        top = design.row(0)
        design.colour_bar(img, 1, top, kit_cols, h=7, w=2)
        place = need["place"]
        pw = design.font("data_bold").width(place)
        text_right(img, W - 2, top, place, "data_bold", c("INK"))
        text(img, 6, top, design.fit(need["head"], "data_bold", W - 2 - pw - 4 - 6), "data_bold", c("YOU"))
        k = min(int(t // per), len(pages) - 1)
        for i, ln in enumerate(pages[k]):
            col = c("QUIET") if ln == "PROVISIONAL" else c("INK")
            role = "data" if design.font("data").width(ln) <= W - 7 else "label"    # small, not cut, when narrow
            text(img, 6, design.row(i + 1) + (1 if role == "label" else 0), design.fit(ln, role, W - 7), role, col)
        if len(pages) > 1:
            design.rail_pages(img, len(pages), k)
        return img
    return Live(draw, per * len(pages), 0.25)


def need_scenes(board, res, groups) -> List[Scene]:
    """A What You Need card for each of your teams in this table (premium: livetable.py)."""
    out: List[Scene] = []
    favs = [f for f in board.favs if f]
    lt = getattr(board.ctx, "livetables", None)
    if not favs or lt is None:
        return out
    from .livetable import need_lines
    seen = set()
    for f in favs:
        hit = res.row_for(f) if res is not None else None
        if not hit or id(hit[1]) in seen:
            continue
        seen.add(id(hit[1]))
        game = _next_game(board, hit[1])
        need = need_lines(res, f, board.lg, game, lt, short=_short_name(board.lg.sport, hit[1]))
        if need and need["lines"]:
            out.append(need_card(need, board.lg.short, board._team_kit(hit[1]), bool(need["live"]),
                                 board.width, board.height))
    return out


def _short_name(sport, r: dict) -> str:
    """How the club is called on the board: rugby clubs by nickname (SAINTS,
    TIGERS, BEARS), others by ESPN's short name (MAN UNITED)."""
    full = str(r.get("full_name") or r.get("name") or "").strip()
    words = full.split()
    if sport == "rugby" and len(words) >= 2 and words[-1].lower() not in ("rugby", "rfc", "club", "bulls"):
        return words[-1].upper()
    return str(r.get("name") or r.get("abbr") or "").upper()


def _next_game(board, r: dict):
    """This team's game today, live or still to come (for "WIN = 1ST")."""
    try:
        sb = board.ctx.espn.scoreboard(board.lg, 0, 0)
    except Exception:
        return None
    from .tablerules import row_matches
    for g in sb.games:
        if g.state in ("pre", "in") and (row_matches(r, g.home) or row_matches(r, g.away)):
            return g
    return None


def team_need_scene(ctx, lg, team: str, game, kit_cols, W: int = 128, H: int = 32) -> Optional[Scene]:
    """What You Need for one of your teams before their game (countdown and
    match day): "SAINTS 2ND", "1 PT OFF TOP", "WIN = 1ST" - from the table as it stands."""
    lt = getattr(ctx, "livetables", None)
    rec = getattr(ctx, "recording", None)
    if lt is None or lg.sport not in ("soccer", "rugby") or (rec is not None and rec.hides_league(lg)):
        return None
    try:
        res = lt.snapshot(lg)
    except Exception:
        return None
    if res is None:
        return None
    from .livetable import need_lines
    hit = res.row_for(team)
    if not hit:
        return None
    need = need_lines(res, team, lg, game, lt, short=_short_name(lg.sport, hit[1]))
    if not need or not need["lines"]:
        return None
    return need_card(need, lg.short, kit_cols, res.live and bool(hit[1].get("playing")), W, H)


def lines_for(board, rows) -> Optional[dict]:
    """{row index: colour} for the table's lines when they're switched on (premium, W87)."""
    if not getattr(getattr(board.ctx, "matchday", None), "zone_lines", False):
        return None
    from . import premium
    zl = premium.module("zonelines")
    try:
        return zl.table_lines(board.lg, rows) if zl is not None else None
    except Exception as e:
        log.debug("zone lines: %s", e)
        return None


def live_result(board):
    """The As It Stands table for a league board, or None (nothing on, switched
    off, or spoiler mode with one of your games in it)."""
    if str(board.standings_cfg.get("asItStands", True)).lower() in ("false", "0", "no", "off"):
        return None
    lt = getattr(board.ctx, "livetables", None)
    rec = getattr(board.ctx, "recording", None)
    if lt is None or (rec is not None and rec.hides_league(board.key)):
        return None
    try:
        res = lt.for_league(board.lg, board.favs, board.standings_cfg.get("liveRules"))
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("as it stands %s: %s", board.lg.short, e)
        return None
    if res is None:
        return None
    if any((board.spoils(g) if hasattr(board, "spoils") else board.hide_fav and board.favs and g.involves(board.favs))
           for g in res.games):
        return None
    return res


def standings_scene(board, groups, live=None) -> Optional[Scene]:
    from . import looks
    if looks.on():                                   # Teletext's P324, split-flap rows (W47/W48)
        alt = looks.table(board, groups, live)
        if alt is not None:
            return alt
    sc = board.standings_cfg
    view = str(sc.get("view") or "auto").lower()
    limit = int(sc.get("limitPlayers", sc.get("limit", 0)) or 0)
    W, H = board.width, board.height
    kit = board._team_kit
    favs = board.favs
    sport = board.lg.sport
    from .config import duration
    delay = duration(sc.get("scrollDelay"), 0.05)
    if live is not None:
        groups = live.groups
    out: List[Scene] = []
    for grp in groups:
        rows = grp["rows"]
        if not rows:
            continue
        title = (grp["name"] if len(groups) > 1 and grp["name"] else board.lg.short)
        small = len(rows) <= 8 and len(groups) == 1
        if view in ("auto", "glance"):
            if small:                     # the Ladder already shows every team
                out.append(ladder_scene(rows, kit, favs, sport, board.scroll_pause, W, H, live,
                                        board.key, grp.get("name", "")))
                continue
            elif len(rows) > 6:
                out.append(Static(window_frame(title, rows, kit, favs, W, H, live), max(5.0, board.scroll_pause * 2)))
                if view == "glance":
                    continue
        shown = rows[:limit] if limit else rows
        if limit and favs and not any(is_you(r, favs) for r in shown):
            shown = shown + [r for r in rows if is_you(r, favs)][:1]
        out.append(full_table_scene(title, shown, kit, favs, sport, delay, board.scroll_pause, W, H, live,
                                    lines_for(board, rows) if len(groups) == 1 else None))
    if live is not None and str(sc.get("whatYouNeed", True)).lower() not in ("false", "0", "no", "off"):
        out += need_scenes(board, live, groups)
    md = getattr(board.ctx, "matchday", None)
    if out and md is not None and (getattr(md, "title_race", False) or getattr(md, "final_day", False)):
        from . import premium
        ss = premium.module("seasonstory")          # the title race (W133) and the final day (W136)
        try:
            if ss is not None and live is None and md.title_race:
                out = ss.race_scenes(board.ctx, board.lg, board.key, groups, throttle=1800.0) + out
            elif ss is not None and live is not None and md.final_day:
                out = ss.room_scenes(board.ctx, board.lg, board.key, live) + out
        except Exception as e:
            log.debug("season story: %s", e)
    if out and live is not None and getattr(md, "zone_lines", False):
        from . import premium
        zl = premium.module("zonelines")            # the promotion, play-off and relegation lines (W87)
        try:
            out = (zl.line_scenes(board, live) if zl is not None else []) + out
        except Exception as e:
            log.debug("zone lines: %s", e)
    if out and live is None and md is not None and getattr(md, "clinched", False):
        from . import premium
        cl = premium.module("clinched")             # PLAY-OFF PLACE CLINCHED, SAFE... once a day (W21)
        try:
            card = cl.table_card(board, groups) if cl is not None else None
        except Exception as e:
            log.debug("clinched: %s", e)
            card = None
        if card is not None:
            out.insert(0, card)
    if not out:
        return None
    return out[0] if len(out) == 1 else _Seq(out)
