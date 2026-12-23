# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Floodlight match cards (strategy step 1.3): the score cards, league card,
your team's live card, the full-time card, match stats and the alert banner.

Same crest-score-crest layout as the 2026 cards, on the Floodlight rules
(design.py): unlit labels, yellow only for your team, club colours only as
identity marks (touchlines, chips), and the Rail on the bottom row for match
time or the page you're on. Used when display.boardStyle is "floodlight".
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image

from . import datefmt
from . import design, render, style
from .design import box, c, text, text_centre, text_right

log = logging.getLogger(__name__)

CREST = 28
X0, X1 = 32, 95                   # the middle, between the crests
SCORING = ("try", "goal", "own_goal", "penalty", "drop_goal", "conversion")
KIND_WORD = {"try": "TRY", "goal": "GOAL", "own_goal": "OG", "penalty": "PEN", "drop_goal": "DG",
             "conversion": "CON"}


# ------------------------------------------------------------------ helpers
def crest(ctx, t, key: str, s: int = CREST) -> Image.Image:
    return style.logo_box(ctx.logos, t.logo, s, s, key, t.abbr, t.id,
                          fallback_text=t.abbr, fallback_color=render.hex_color(t.color),
                          name=getattr(t, "name", "") or "")


def crests(img, ctx, left, right, key: str):
    img.paste(crest(ctx, left, key), (2, 1))
    img.paste(crest(ctx, right, key), (img.width - CREST - 2, 1))


def club_colour(t, sport: str):
    """A club's main colour, bright enough to show on the panel (never black)."""
    cols = style.kit_for(t.name, t.short_name, t.abbr, sport=sport)
    if not cols:
        c = [x for x in (render.hex_color(t.color, None), render.hex_color(t.alt_color, None)) if x]
        cols = style.team_colours(c)
    c = cols[0] if cols else render.GREY
    if sum(c) < 120:                               # black kits: use the second colour or grey
        c = cols[1] if len(cols) > 1 and sum(cols[1]) >= 120 else design.ident("TEAM_FALLBACK")
    return render.brighten(c, 80)


def fit_role(s: str, width: int, roles: Sequence[str]) -> str:
    for r in roles:
        if design.font(r).width(s) <= width:
            return r
    return roles[-1]


def centre_fit(img, y: int, s: str, col, roles=("data_bold", "data", "label"), x0: int = X0, x1: int = X1):
    """Centred text in the first role that fits (cut to fit in the last)."""
    r = fit_role(s, x1 - x0 + 1, roles)
    s = design.fit(s, r, x1 - x0 + 1)
    yy = y + (1 if r == "label" else 0)
    f = design.font(r)
    sp = 1 if r == "display_xl" and ":" in s and f.width(s, 1) <= x1 - x0 + 1 else 0   # 15:00 needs air
    f.draw(img, (x0 + (x1 - x0 + 1 - f.width(s, sp)) // 2, yy), s, col, spacing=sp)
    return r


def score_pair(img, y: int, ls: str, rs: str, lc, rc, x0: int = X0, x1: int = X1):
    """'24-17' centred: 10x14 digits if they fit, else 7x13, else 5x7 bold."""
    for role, gap, dy in (("display_xl", 4, 0), ("display", 3, 1), ("data_bold", 2, 4)):
        f = design.font(role)
        dash = 6 if role == "display_xl" else 5
        w = f.width(ls) + f.width(rs) + 2 * gap + dash
        if w <= x1 - x0 + 1 or role == "data_bold":
            break
    x = x0 + (x1 - x0 + 1 - w) // 2
    x = f.draw(img, (x, y + dy), ls, lc)
    mid = y + dy + f.ascent // 2 - 1
    box(img, x + gap - 1, mid, x + gap + dash - 2, mid + (1 if role == "display_xl" else 0), c("QUIET"))
    f.draw(img, (x + 2 * gap + dash - 1, y + dy), rs, rc)
    return x + gap - 1, x + gap + dash - 2            # where the dash is (for the score roll)


# ------------------------------------------------------------------ the score roll (strategy step 2.5)
ROLL_TIME = 0.42                  # seven frames of 60 ms
FLARE_TIME = 1.2
_ROLLS: Dict[str, dict] = {}      # game id -> the score last shown, and the roll in progress


def roll_state(gid: str, pair: tuple, t: float) -> Optional[dict]:
    """The roll in progress for this game at scene time t (or None). A new score
    since the last frame drawn starts one; a new scene (t back near 0) ends it."""
    st = _ROLLS.get(gid)
    if st is None:
        _ROLLS[gid] = {"pair": pair, "from": None, "t0": 0.0, "last": t}
        return None
    if t < st["last"]:                       # a new scene: anything older has finished
        st["from"] = None if st["pair"] == pair else st["pair"]
        st["t0"] = t
    elif st["pair"] != pair:
        st["from"], st["t0"] = st["pair"], t
    st["pair"], st["last"] = pair, t
    if st["from"] is None or t - st["t0"] > FLARE_TIME:
        return None
    return {"from": st["from"], "age": t - st["t0"]}


def settle(gid: str, pair: tuple) -> None:
    """The celebration has just shown this score: the live card comes back with it, not with the old one first."""
    st = _ROLLS.get(gid)
    if st is not None:
        st["pair"], st["from"] = pair, None


def score_roll(img, y: int, ls: str, rs: str, lc, rc, roll: Optional[dict]):
    """score_pair, with the changed side's digits rolling up from below."""
    if not roll or roll["age"] >= ROLL_TIME:
        score_pair(img, y, ls, rs, lc, rc)
        return
    ol, orr = roll["from"]
    new = render.canvas(img.width, img.height)
    old = render.canvas(img.width, img.height)
    d0, d1 = score_pair(new, y, ls, rs, lc, rc)
    score_pair(old, y, ol, orr, lc, rc)
    f = min(1.0, roll["age"] / ROLL_TIME)
    f = 1 - (1 - f) ** 2                                     # ease out
    h = 16
    same = design.font("display_xl").width(ls) == design.font("display_xl").width(ol) and \
        design.font("display_xl").width(rs) == design.font("display_xl").width(orr)
    if same and ls == ol:
        xa, xb = d1 + 1, X1                                  # only the right side changed
    elif same and rs == orr:
        xa, xb = X0, d0 - 1
    else:
        xa, xb = X0, X1
    band_old = old.crop((xa, y, xb + 1, y + h))
    band_new = new.crop((xa, y, xb + 1, y + h))
    shift = int(round(f * h))
    img.paste(new.crop((X0, y, X1 + 1, y + h)), (X0, y))
    box(img, xa, y, xb, y + h - 1, (0, 0, 0))
    img.paste(band_old.crop((0, shift, band_old.width, h)), (xa, y))
    img.paste(band_new.crop((0, 0, band_new.width, shift)), (xa, y + h - shift))


def flare(img, side: str, col, roll: Optional[dict], level: str = "normal"):
    """The scorer's touchline flares full height for a moment after a score: once, quickly,
    for a small moment; three pulses for a big one (moments.py, audit P3)."""
    if not roll:
        return
    import math
    age = roll["age"]
    if level == "small":
        if age > FLARE_TIME / 2:
            return
        k = max(0.0, 1.0 - age / (FLARE_TIME / 2))
    elif level == "big":
        k = max(0.0, 1.0 - age / FLARE_TIME) * (0.5 + 0.5 * math.cos(age / FLARE_TIME * 2.5 * 2 * math.pi))   # pulses at 0, 40%, 80%
    else:
        k = max(0.0, 1.0 - age / FLARE_TIME)
    bright = tuple(min(255, int(v + (255 - v) * 0.5 * k)) for v in col)
    xs = (0, 1) if side == "left" else (img.width - 2, img.width - 1)
    box(img, xs[0], 0, xs[1], img.height - 1, bright)


def play_secs(p: dict) -> Optional[float]:
    s = p.get("secs")
    if s is not None:
        return float(s)
    m = re.match(r"\s*(\d+)(?:'?\s*\+\s*(\d+))?", p.get("clock") or "")
    if not m:
        return None
    return (int(m.group(1)) - 1 + int(m.group(2) or 0)) * 60.0 + 30


def match_length(sport: str) -> float:
    return 80 * 60.0 if sport == "rugby" else 90 * 60.0


def et_length(g, sport: str) -> Optional[float]:
    """The whole game's length once it's in extra time (rugby 100 minutes, football 120), else None."""
    d = (getattr(g, "detail", "") or "").upper()
    if g.state == "in" and (int(getattr(g, "period", 0) or 0) in (3, 4) or "EXTRA" in d):
        return 100 * 60.0 if sport == "rugby" else 120 * 60.0
    return None


def match_rail(img, sport: str, secs: Optional[float], plays: List[dict], fill=None, hide: bool = False,
               total: Optional[float] = None):
    """The Rail as match time, with a tick for each score and card."""
    total = total or match_length(sport)
    ticks = []
    if not hide:
        for p in plays:
            k = p.get("kind")
            col = c("INK") if k in SCORING and k != "conversion" else (
                c("CARD") if k == "yellow" else (c("AGAINST") if k == "red" else None))
            at = play_secs(p)
            if col is not None and at is not None:
                ticks.append((min(1.0, at / total), col))
    design.rail(img, min(1.0, (secs or 0) / total), fill or c("LIVE"), ticks)


def is_half_time(g) -> bool:
    d = (g.detail or "").upper().replace(" ", "").replace("-", "")
    return d in ("HT", "HALFTIME") or "HALFTIME" in d


def hourglass(img, ctx, g):
    """A small hourglass top left while TV Sync is holding this game back."""
    tv = getattr(ctx, "tvsync", None)
    if tv is None or not tv.active_for(g):
        return
    col = c("QUIET")
    box(img, 1, 0, 6, 5, (0, 0, 0))                     # a black patch so it reads over a crest
    if getattr(tv, "paused", False):                     # paused (P1.4): a pause sign instead
        box(img, 1, 0, 2, 4, col)
        box(img, 4, 0, 5, 4, col)
        return
    for y, row in enumerate(("#####", ".#.#.", "..#..", ".#.#.", "#####")):
        for x, ch in enumerate(row):
            if ch == "#":
                img.putpixel((1 + x, y), col)


def surname(name: str) -> str:
    """The last name, upper case: 'James Cook III' -> COOK (US suffixes skipped)."""
    parts = (name or "").strip().split()
    while len(parts) > 1 and parts[-1].upper().rstrip(".") in ("JR", "SR", "II", "III", "IV", "V"):
        parts.pop()
    return parts[-1].upper() if parts else ""


# ------------------------------------------------------------------ league board
def score_card(board, g) -> Image.Image:
    """One game on a league board: crest, score or kick-off, crest."""
    W, H = 128, board.height
    img = render.canvas(W, H)
    lg = board.lg
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    lside, rside = ("home", "away") if lg.home_first else ("away", "home")
    crests(img, board.ctx, left, right, board.key)
    favs = board.favs
    you = "left" if favs and any(left.matches(k) for k in favs) else (
        "right" if favs and any(right.matches(k) for k in favs) else "")
    comp = lg.short.upper()
    if g.state == "pre":
        text_centre(img, X0, X1, 0, design.fit(comp, "label", X1 - X0), "label", c("QUIET"))
        ko = board._kickoff(g).upper()
        centre_fit(img, 7, ko, c("INK"), ("display_xl", "display", "data_bold"))
        day, _ = board._status(g, board.ctx.clock.now())
        centre_fit(img, 23, day, c("QUIET"), ("data", "label"))
        return img
    hide = (board.spoils(g) if hasattr(board, "spoils") else (board.hide_fav and favs and g.involves(favs))) \
        or getattr(g, "hidden", False)
    if g.state == "in":
        if is_half_time(g):
            centre_fit(img, 0, "HT", c("QUIET"), ("data_bold", "label"))
        else:
            status, _ = board._status(g, board.ctx.clock.now())
            centre_fit(img, 0, status, c("LIVE"), ("data_bold", "label"))
        text_centre(img, X0, X1, 25, design.fit(comp, "label", X1 - X0), "label", c("QUIET"))
    else:
        status, _ = board._status(g, board.ctx.clock.now())
        top = comp + "  " + status if design.font("label").width(comp + "  " + status) <= X1 - X0 else status
        text_centre(img, X0, X1, 0, design.fit(top, "label", X1 - X0), "label", c("QUIET"))
        tries = _tries(g, g.plays)
        if lg.sport == "rugby" and any(tries.values()) and not hide:
            text_centre(img, X0, X1, 25, "TRIES %d-%d" % (tries.get(left.id, 0), tries.get(right.id, 0)),
                        "label", c("QUIET"))
    if hide:
        score_pair(img, 8, "?", "?", c("QUIET"), c("QUIET"))
        return img
    ls, rs = left.score or "0", right.score or "0"
    lc = _side_colour(board, g, lside, you == "left")
    rc = _side_colour(board, g, rside, you == "right")
    score_pair(img, 8, ls, rs, lc, rc)
    hourglass(img, board.ctx, g)
    return img


def _side_colour(board, g, side: str, mine: bool):
    key = (g.id, side)
    if board._highlight.get(key, 0) > 0:          # just changed: red for a few showings
        board._highlight[key] -= 1
        return c("AGAINST")
    return c("YOU") if mine else c("INK")


def _tries(g, plays) -> Dict[str, int]:
    out = {g.home.id: 0, g.away.id: 0}
    for p in plays or []:
        if p.get("kind") == "try" and p.get("team") in out:
            out[p["team"]] += 1
    return out


def score_scene(board, games, logo_url: str):
    """The games one at a time, sliding sideways; the Rail counts the pages."""
    from .scenes import StopGo
    W, H = board.width, board.height
    pauses = None
    d = getattr(board.ctx, "director", None)
    if d is not None:
        games, pauses = d.order(list(games), board.scroll_pause)     # live first, best first, held for its airtime
    cards = [score_card(board, g) for g in games]
    strip = render.canvas(W * len(cards), H)
    for i, im in enumerate(cards):
        strip.paste(im, (i * W, 0))
    n = len(cards)

    def overlay(img, idx):
        if n > 1:
            box(img, 0, 31, W - 1, 31, (0, 0, 0))
            design.rail_pages(img, n, min(idx, n - 1))
    return StopGo(strip, [i * W for i in range(n)], board.scroll_delay, board.scroll_pause, "x",
                  box=(0, 0, W, H), overlay=overlay, pauses=pauses)


def _when(board, games) -> str:
    clock = board.ctx.clock
    today = clock.now().date()
    days = sorted({clock.local(g.start).date() for g in games if g.start})
    if not days:
        return ""

    def one(d):
        k = (d - today).days
        return {0: "TODAY", 1: "TOMORROW", -1: "YESTERDAY"}.get(k) or datefmt.wdm(d).upper()
    if len(days) == 1:
        return one(days[0])
    a, b = days[0], days[-1]
    return datefmt.span(a, b).upper()


def league_card(board, logo_url: str, games=None) -> Image.Image:
    """Competition logo, its name, when and how many games (and how many live)."""
    W, H = board.width, board.height
    img = render.canvas(W, H)
    style_ = board.card_style
    logo = None if style_ == "text" else board._league_logo(logo_url, 30, 30)
    if style_ == "logo" and logo is not None:
        big = board._league_logo(logo_url, W - 4, H - 2)
        if big is not None:
            render.paste(img, big, ((W - big.width) // 2, (H - big.height) // 2))
            return img
    x0 = 1
    if logo is not None:
        render.paste(img, logo, (1 + (30 - logo.width) // 2, 1 + (30 - logo.height) // 2))
        x0 = 36
    avail = W - 1 - x0
    name = board.name.upper()
    role = fit_role(name, avail, ("data_bold", "data"))
    if design.font(role).width(name) > avail:
        name, role = board.lg.short.upper(), fit_role(board.lg.short.upper(), avail, ("data_bold", "data"))
    text(img, x0, 2, design.fit(name, role, avail), role, c("INK"))
    games = list(games or [])
    when = _when(board, games) if games else ""
    if when:
        text(img, x0, 12, design.fit(when, "data", avail), "data", c("QUIET"))
    n = len(games)
    live = sum(1 for g in games if g.state == "in")
    if n:
        x = text(img, x0, 22, "%d %s" % (n, "GAME" if n == 1 else "GAMES"), "data", c("INK"))
        if live:
            text(img, x + 6, 22, "%d LIVE" % live, "data", c("LIVE"))
    return img


def message_card(board, msg: str) -> Image.Image:
    img = render.canvas(board.width, board.height)
    design.label(img, board.lg.short.upper())
    centre_fit(img, 12, msg.upper(), c("QUIET"), ("data_bold", "data", "label"), 1, board.width - 2)
    return img


# ------------------------------------------------------------------ your team's live card
def _kicked_off(g, sport: str = "soccer") -> bool:
    """The first minute of the game: the live card's crests spin in (W148). The US sports' clocks count
    down, so for them it's the first minute played (ussports.elapsed); baseball has no clock: the first
    batter of the top of the 1st, nobody out."""
    if g.state != "in" or (g.period or 0) != 1:
        return False
    from . import ussports
    if sport == "baseball":
        si = getattr(g, "situation", None) or {}
        try:
            outs = int(si.get("outs") or 0)
        except (TypeError, ValueError):
            outs = 0
        return str(g.detail or "").lower().startswith("top") and outs == 0 and not any(
            si.get(k) for k in ("onFirst", "onSecond", "onThird"))
    if ussports.is_us(sport):
        secs = ussports.elapsed(g, sport)
        return secs is not None and secs <= 60
    clock = (g.clock or "").replace("'", "").strip()
    return clock.isdigit() and int(clock) <= 1


def spinning(g, sport: str, roll: Optional[dict], t: float) -> bool:
    """Is a crest spin running on this frame (the kick-off's, or the scorer's)? The NFL's drive tracker,
    which has no crests, steps aside for it."""
    from . import motion
    if not motion.on():
        return False
    if roll:
        return motion.goal_angle(roll["age"]) is not None
    return _kicked_off(g, sport) and motion.kickoff_angle(t) is not None


def _motion(img, mday, g, key: str, left, right, roll, t: float, sport: str = "soccer"):
    """W148: at kick-off both crests spin in; on a goal the scorer's crest spins and a glint runs across
    the score (motion.py, Settings › Look, off by default)."""
    from . import motion
    if not motion.on():
        return img
    W = img.width
    spots = {"left": (left, 2), "right": (right, W - CREST - 2)}
    turns = {}
    if roll:
        a = motion.goal_angle(roll["age"])
        if a is not None:
            ol, orr = roll["from"]
            turns["left" if (left.score or "0") != ol else "right"] = a
        pos = motion.glint_pos(roll["age"])
        if pos is not None:
            img = motion.glint(img, (X0, 8, X1 + 1, 24), pos)
    elif _kicked_off(g, sport):
        a = motion.kickoff_angle(t)
        if a is not None:
            turns = {"left": a, "right": a + 0.35}
    for side, a in turns.items():
        team, x = spots[side]
        box(img, x, 1, x + CREST - 1, CREST, (0, 0, 0))
        img.paste(motion.spun(crest(mday.ctx, team, key), a), (x, 1))
    return img


def live_card(mday, g, key: str, lg, plays: List[dict], favs: List[str], t: float = 0.0,
              hide: bool = False) -> Image.Image:
    from . import looks
    if looks.on():                                   # the retro look's own live page (W47/W48)
        alt = looks.live_card(mday, g, key, lg, favs, t, hide)
        if alt is not None:
            return alt
    # the MLB diamond (W34); it steps aside for the crests spinning in at the first pitch (it has its own
    # moment for a run: the runners come home and the score pops)
    if lg.sport == "baseball" and getattr(mday, "diamond", False) and not hide and not spinning(g, lg.sport, None, t):
        from . import premium
        dm = premium.module("diamond")
        if dm is not None:
            try:
                img = dm.card(mday, g, key, lg, favs, t)
                if img is not None:
                    return img
            except Exception as e:
                import logging
                logging.getLogger(__name__).debug("diamond: %s", e)
    if lg.sport in ("football", "basketball", "hockey"):  # the US sports' own (uscards.py)
        from .uscards import live_card as us_card
        return us_card(mday, g, key, lg, favs, t, hide)
    W, H = mday.W, mday.H
    img = render.canvas(W, H)
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    lcol, rcol = club_colour(left, lg.sport), club_colour(right, lg.sport)
    if design.colour_blind() and design.confusable(lcol, rcol):
        rcol = c("INK")                              # W161: red v green shirts, told apart (the away side in white)
    design.touchlines(img, lcol, rcol)
    crests(img, mday.ctx, left, right, key)
    you = "left" if any(left.matches(k) for k in favs) else ("right" if any(right.matches(k) for k in favs) else "")
    cards = mday.cards(g, plays, lg.sport)
    # cards on the crests' inner top corners: yellow while in the bin, red for the rest of the game
    for side, cx, step in ((left, 2 + CREST - 5, -6), (right, W - CREST - 2, 6)):
        mine = [cd for cd in cards if cd["team"] == side.id and (cd["kind"] == "red" or (cd["left"] or 0) > 0)]
        mine.sort(key=lambda cd: cd["kind"] != "red")
        for k, cd in enumerate(mine[:4]):
            card_icon(img, cx + k * step, 1, cd["kind"])
            if getattr(mday, "bin_clock", False) and cd["left"] and cd["left"] > 0:      # it empties as the time goes (W131)
                of = (mday.red_time if cd["kind"] == "red" else mday.sinbin_time) or 600.0
                gone = int(round(7 * (1 - min(1.0, cd["left"] / of))))
                if gone:
                    box(img, cx + k * step, 1, cx + k * step + 3, gone, c("RULE"))
    # the minute
    if is_half_time(g):
        centre_fit(img, 0, "HALF TIME", c("QUIET"), ("data_bold", "label"))
    elif g.state == "in" and "'" in (g.clock or ""):
        centre_fit(img, 0, g.clock.upper(), c("LIVE"), ("data_bold", "label"))
    else:
        centre_fit(img, 0, (g.detail or g.clock or "").upper(), c("LIVE") if g.state == "in" else c("QUIET"),
                   ("data_bold", "label"))
    # the score
    if hide:
        score_pair(img, 8, "?", "?", c("QUIET"), c("QUIET"))
    else:
        ls, rs = left.score or "0", right.score or "0"
        roll = roll_state(g.id, (ls, rs), t)
        score_roll(img, 8, ls, rs, c("YOU") if you == "left" else c("INK"), c("YOU") if you == "right" else c("INK"),
                   roll)
        if roll:
            ol, orr = roll["from"]
            side = "left" if ls != ol else "right"
            from . import moments
            flare(img, side, club_colour(left if side == "left" else right, lg.sport), roll,
                  moments.FLARE.get(g.id, "normal"))
        img = _motion(img, mday, g, key, left, right, roll, t, lg.sport)
    # bottom line: sin-bin timers take turns, else red cards and the last score
    teams = {g.home.id: g.home, g.away.id: g.away}
    line: List[Tuple[str, tuple]] = []
    chip = None
    if hide:
        line = [("SPOILER MODE", c("HIDDEN"))]
    else:
        bins = [cd for cd in cards if cd["kind"] == "yellow" or cd["left"] is not None]
        if bins:
            cd = bins[int(t // 3) % len(bins)]
            tm = teams.get(cd["team"])
            name = surname(cd["player"]) or (tm.abbr if tm else "")
            secs = cd["left"] or 0
            if secs > 0:
                m, s = divmod(int(secs + 0.999), 60)
                line = [(name + " ", c("INK")), ("%d:%02d" % (m, s), c("CARD_TIME") if cd["kind"] == "yellow" else c("AGAINST"))]
            else:
                line = [(name + " ", c("INK")), ("BACK ON" if cd["kind"] == "yellow" else "REPLACED", c("LIVE"))]
            chip = c("CARD") if cd["kind"] == "yellow" else c("AGAINST")
        else:
            sc = [p for p in plays if p.get("kind") in SCORING and p.get("kind") != "conversion"]
            turns = list(cards) + ([sc[-1]] if sc else [])
            pick = turns[int(t // 3) % len(turns)] if turns else None
            tie = None
            if getattr(mday, "two_legs", False) and getattr(g, "agg", None):       # AGG 3-2, HUL THROUGH (W86)
                from . import legs
                tie = legs.live_line(g, lg, t)
            if lg.sport == "rugby" and getattr(mday, "road", False):               # extra time: TRIES 4-3 (W83)
                from . import premium
                et = premium.module("extratime")
                tie = et.live_line(g, lg, plays, t) if et is not None else None
            if tie:
                line = tie
            elif pick is not None and pick.get("kind") == "red":
                line = [(surname(pick["player"]) + " ", c("INK")), (pick.get("clock") or "", c("QUIET"))]
                chip = c("AGAINST")
            elif pick is not None:
                tm = teams.get(pick.get("team"))
                name = surname(pick.get("player") or "")
                line = [(KIND_WORD.get(pick["kind"], "") + " ", c("INK")), ((name + " ") if name else "", c("INK")),
                        (pick.get("clock") or "", c("QUIET"))]
                chip = club_colour(tm, lg.sport) if tm else None
    if line:
        _bottom_line(img, line, chip)
    if not hide:
        secs = mday._game_secs(g)
        match_rail(img, lg.sport, secs, plays, total=et_length(g, lg.sport))
    hourglass(img, mday.ctx, g)
    return img


def card_icon(img, x: int, y: int, kind: str, h: int = 7):
    box(img, x - 1, y - 1, x + 4, y + h, (0, 0, 0))
    box(img, x, y, x + 3, y + h - 1, c("CARD") if kind == "yellow" else c("AGAINST"))


_CLOCK = re.compile(r"^(\d{1,3}(\+\d{1,2})?'|\d{1,2}:\d\d)$")   # 67', 90+3', 9:31: a minute or a timer, nothing else


def _bottom_line(img, line, chip=None, y: int = 23):
    """Segments centred between the crests, in 5x7; an optional 2px chip in front (a card, or the
    scoring club's colour). The last segment is the minute or a timer, read from the sofa: when the
    line is too long the words in front are shortened ("TRY FREEMAN" -> "TRY FREEM.", then "TRY"),
    never the minute, and the line stays in 5x7 (sofa text, 18 Nov 2026). Only text that can't be
    shortened, or that doesn't end in a minute (US downs, field position, "P3 16:32") falls back to 3x5
    whole, as before."""
    lead = 5 if chip else 0
    width = X1 - X0 + 1 - lead
    role, f = "data", design.font("data")
    s = "".join(p for p, _ in line).rstrip()
    if f.width(s) > width and len(line) > 1 and _CLOCK.match(line[-1][0].strip()):
        last = (line[-1][0].strip(), line[-1][1])
        head = [(seg.strip(), col) for seg, col in line[:-1] if seg.strip()]
        if len(head) > 1 and head[0][0] == "GOAL":
            head = head[1:]                       # the scorer over the word: "KANE 88'", not "GOAL 88'" (26 Nov)

        def shorten(room):
            out, used = [], 0
            for seg, col in head:
                avail = room - used
                if avail < f.width("AB"):
                    break
                t = seg if f.width(seg) <= avail else next(
                    (seg[:n].rstrip() + "." for n in range(len(seg) - 1, 2, -1)
                     if f.width(seg[:n].rstrip() + ".") <= avail), "")
                if not t:
                    break                         # shortened with a stop ("POLLOC."), never cut bare ("MBEU")
                out.append((t + " ", col))
                used += f.width(t + " ")
            return out + [last]
        room = width - f.width(last[0]) - f.width(" ")
        for _ in range(12):                       # widths gain a dot at each join: trim until it fits
            line = shorten(room)
            s = "".join(p for p, _ in line).rstrip()
            if f.width(s) <= width:
                break
            room -= 1
    if f.width(s) > width:                          # no minute to keep (or one long word): as before
        role = fit_role(s, width, ("data", "label"))
        f = design.font(role)
        if f.width(s) > width:                      # still too long: drop the last part, then cut
            line = line[:-1] if len(line) > 1 else line
            s = "".join(p for p, _ in line).rstrip()
            role = fit_role(s, width, ("data", "label"))
            f = design.font(role)
    tw = min(width, f.width(s)) + lead
    x = X0 + (X1 - X0 + 1 - tw) // 2
    yy = y + (1 if role == "label" else 0)
    if chip:
        wide = 3 if chip in (c("CARD"), c("AGAINST")) else 2      # a card, or a club-colour bar
        box(img, x, yy, x + wide - 1, yy + f.ascent - 1, chip)
        x += lead
    for seg, col in line:
        seg = design.fit(seg, role, X1 + 1 - x) if f.width(seg) > X1 + 1 - x else seg
        if not seg:
            break
        x = f.draw(img, (x, yy), seg, col)


# ------------------------------------------------------------------ full time
# your team's (rank, played) before each game counted, kept on disk: the board restarts when an
# update is installed, and the MUN 0-3 BOU card after one just said LOST (25 Oct)
_BEFORE: Dict[str, Tuple[int, int]] = {}          # game id -> (rank, played)
_STAMP: Dict[str, float] = {}                     # game id -> when noted (old ones are forgotten)
_TRIED: Dict[str, float] = {}                     # game id -> last look with no table row (a cup game)
_LOADED: Dict[str, bool] = {}
KEEP_DAYS = 14
RETRY = 600.0


def _path(ctx) -> Optional[str]:
    d = getattr(ctx, "data_dir", None)
    return os.path.join(d, "table_before.json") if isinstance(d, str) and d else None


def _load(ctx):
    p = _path(ctx)
    if not p or _LOADED.get(p):
        return
    _LOADED[p] = True
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError, RecursionError):
        return
    for gid, v in (d if isinstance(d, dict) else {}).items():
        try:
            rank, played, t = int(v[0]), int(v[1]), float(v[2])
        except (TypeError, ValueError, IndexError):
            continue
        _BEFORE.setdefault(gid, (rank, played))
        _STAMP.setdefault(gid, t)


def _save(ctx):
    p = _path(ctx)
    if not p:
        return
    cut = time.time() - KEEP_DAYS * 86400
    for gid in [k for k, t in _STAMP.items() if t < cut]:
        _BEFORE.pop(gid, None)
        _STAMP.pop(gid, None)
    try:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({k: [r, n, _STAMP.get(k, time.time())] for k, (r, n) in _BEFORE.items()}, f)
        os.replace(tmp, p)
    except OSError as e:
        log.debug("full time: couldn't save the table positions: %s", e)


def _note(ctx, gid: str, rank: int, played: int):
    _BEFORE[gid] = (rank, played)
    _STAMP[gid] = time.time()
    _save(ctx)


def _row(ctx, lg, t, ttl: Optional[float] = None) -> Optional[dict]:
    try:
        groups = ctx.espn.standings(lg) if ttl is None else ctx.espn.standings(lg, ttl=ttl)
    except Exception:
        return None
    for grp in groups or []:
        for r in grp["rows"]:
            if t.matches(r.get("abbr", "")) or t.matches(r.get("name", "")) or t.matches(r.get("full_name", "")):
                return r
    return None


def _int(v) -> Optional[int]:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


_FIXED: Dict[str, str] = {}          # game id -> its table note, given (showcase.py)


def no_position(gid: str, note: str = "") -> None:
    """Never look this game up in a table (showcase.py's made-up games: no request, nothing saved);
    `note` is what the full-time card says instead ("UP TO 2ND")."""
    _TRIED[gid] = time.time() + 365 * 86400.0
    _FIXED[gid] = note


def remember_position(ctx, lg, g, t):
    """Note where your team stood before this game, for "UP TO 1ST" at full time."""
    _load(ctx)
    if g.id in _BEFORE or g.state == "post":
        return
    now = time.time()
    if now - _TRIED.get(g.id, 0.0) < RETRY:
        return                                   # no table for this one (a cup game): don't ask every poll
    r = _row(ctx, lg, t)
    if r and _int(r.get("rank")) and _int(r.get("played")) is not None:
        _note(ctx, g.id, _int(r["rank"]), _int(r["played"]))
    else:
        _TRIED[g.id] = now


def on_event(ctx):
    """Events subscriber: note the position for every game of yours from kick-off (or the first
    reading after a restart), whatever the panel happens to be showing."""
    def handle(e):
        if not getattr(e, "mine", False) or e.game.state != "in":
            return
        favs = list(getattr(ctx.events, "favs", []) or [])
        for side in (e.game.home, e.game.away):
            if any(side.matches(f) for f in favs):
                try:
                    remember_position(ctx, e.lg, e.game, side)
                except Exception as ex:
                    log.debug("full time: couldn't note the position: %s", ex)
    return handle


def _played_before(ctx, g, t) -> Optional[int]:
    """Games played before this one, from the live table's memory (kept on disk too)."""
    lt = getattr(ctx, "livetables", None)
    b = getattr(lt, "_base", {}).get(g.id) if lt is not None else None
    n = (b or {}).get("played", {}).get(getattr(t, "id", None))
    return _int(n)


def table_note(ctx, lg, g, t) -> str:
    """'UP TO 1ST' / 'DOWN TO 3RD' / 'STAYS 2ND' once ESPN's table includes this
    game (it has one more game played than before kick-off); 'NOW 16TH' when where you
    were before isn't known but the table has the game; '' until then."""
    from .matchday import ordinal
    if g.id in _FIXED:
        return _FIXED[g.id]
    _load(ctx)
    before = _BEFORE.get(g.id)
    r = _row(ctx, lg, t, ttl=300.0)
    rank, played = (_int(r.get("rank")), _int(r.get("played"))) if r else (None, None)
    if not before:
        base = _played_before(ctx, g, t)
        if rank and played is not None and base is not None:
            if played > base:
                return "NOW " + ordinal(rank)
            if g.state == "post":
                _note(ctx, g.id, rank, played)           # ESPN's table doesn't have it yet: this is before
                before = _BEFORE[g.id]
        if not before:
            return ""
    if not rank or played is None or played <= before[1]:
        rank = _live_rank(ctx, lg, g, t)       # As It Stands: no waiting for ESPN's table
        if not rank:
            return ""
    if rank < before[0]:
        return "UP TO " + ordinal(rank)
    if rank > before[0]:
        return "DOWN TO " + ordinal(rank)
    return "STAYS " + ordinal(rank)


def _live_rank(ctx, lg, g, t) -> Optional[int]:
    """Your place with this finished game counted, once every game in the round is over."""
    lt = getattr(ctx, "livetables", None)
    if lt is None or g.state != "post":
        return None
    try:
        res = lt.snapshot(lg)
    except Exception:
        return None
    if res is None or res.live:
        return None
    hit = res.row_for(t)
    if not hit or hit[1].get("game") != g.id:
        return None
    return hit[1]["rank"]


def fulltime_card(ctx, g, key: str, lg, team: str, plays: List[dict]) -> Image.Image:
    W, H = ctx.width, ctx.height
    img = render.canvas(W, H)
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    design.touchlines(img, club_colour(left, lg.sport), club_colour(right, lg.sport))
    crests(img, ctx, left, right, key)
    mine = left if left.matches(team) else right
    other = right if mine is left else left
    you = "left" if mine is left else "right"
    tries = _tries(g, plays or g.plays)
    top = "FT"
    us = lg.sport in ("football", "basketball", "hockey", "baseball")
    if us:
        from . import ussports
        top = ussports.clock_text(g, lg.sport) if g.state == "post" else "FINAL"
    if lg.sport == "rugby" and any(tries.values()):
        top = "FT  TRIES %d-%d" % (tries.get(left.id, 0), tries.get(right.id, 0))
    top_role = fit_role(top, X1 - X0 + 1, ("data", "label"))   # FT in 5x7 when it fits (sofa text)
    text_centre(img, X0, X1, 0, design.fit(top, top_role, X1 - X0 + 1), top_role, c("QUIET"))
    score_pair(img, 8, left.score or "0", right.score or "0",
               c("YOU") if you == "left" else c("INK"), c("YOU") if you == "right" else c("INK"))
    ms, os_ = _int(mine.score) or 0, _int(other.score) or 0
    word, col = ("WON", c("YOU")) if ms > os_ else (("LOST", c("AGAINST")) if ms < os_ else ("DREW", c("QUIET")))
    opts = []
    if us:                                    # the record and the division place: "7-1 · 1ST AFC EAST"
        try:
            opts = ussports.standing_options(ctx.espn.summary(lg, g.id, ttl=300), mine)
        except Exception as e:
            log.debug("standing line: %s", e)
        note = opts[0] if opts else ""
    else:
        note = table_note(ctx, lg, g, mine)
    # the table move when there is one, the result word only when there isn't: the score already
    # says who won ("LOST  DOWN TO 12TH" was cut, then "LOST" said nothing new - 25 Oct)
    roles = ("data_bold", "data", "label")
    room = X1 - X0 + 1
    tries_ = (opts or [note]) if note else [word]
    s = next((t for t in tries_ if design.font(fit_role(t, room, roles)).width(t) <= room), tries_[-1])
    centre_fit(img, 23, s, col, roles)
    if us:
        design.rail(img, 1.0, c("QUIET"))
    else:
        match_rail(img, lg.sport, match_length(lg.sport), plays or g.plays, fill=c("QUIET"))
    return img


# ------------------------------------------------------------------ alert banner
BAND = 9


def _readable_on(col) -> tuple:
    r, g, b = col
    return (0, 0, 0) if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else design.ident("WHITE")


def alert_strips(a, width: int, top: bool = False) -> Tuple[Image.Image, Image.Image]:
    """(settled, flash) banners for one alert. Settled: black with a rule and a
    2px bar in the scoring club's colour; flash: the whole band in that colour."""
    hot_team = a.left if a.hot == "left" else (a.right if a.hot == "right" else None)
    club = club_colour(hot_team, getattr(a, "sport", "soccer")) if hot_team is not None else c("QUIET")
    lc = c("INK") if a.hot != "right" else c("QUIET")
    rc = c("INK") if a.hot != "left" else c("QUIET")
    main = [(a.left.abbr + " ", lc), (a.ls, lc), ("-", c("QUIET")), (a.rs, rc), (" " + a.right.abbr, rc)]
    tail = (a.who + (" " if a.who and a.minute else "") + (a.minute or "")).strip()
    fl, fb = design.font("label"), design.font("data_bold")

    def build(fill, tag: bool, tail_on: bool):
        kind = a.kind
        parts_w = [fl.width(kind) + 3, fl.width(a.league) + 3 if tag else 0,
                   fb.width("".join(s for s, _ in main)), (fl.width(tail) + 4) if (tail and tail_on) else 0]
        need = 4 + sum(parts_w) + 2
        w = max(width, need)
        img = render.canvas(w, BAND)
        ink = _readable_on(club) if fill else None
        if fill:
            box(img, 0, 0, w - 1, BAND - 1, club)
        else:
            ry = BAND - 1 if top else 0
            box(img, 0, ry, w - 1, ry, club)
            box(img, 0, 1 if not top else 0, 1, BAND - (1 if top else 2), club)
        y = 1 if not top else 0
        x = 4
        x = fl.draw(img, (x, y + 1), kind, ink or club) + 3
        if tag:
            x = fl.draw(img, (x, y + 1), a.league, ink or c("QUIET")) + 3
        for s, col in main:
            x = fb.draw(img, (x, y), s, ink or col)
        if tail and tail_on:
            if need <= width:
                text_right(img, w - 2, y + 1, tail, "label", ink or c("INK"))
            else:
                fl.draw(img, (x + 4, y + 1), tail, ink or c("INK"))
        return img, need <= width

    # league tag and the scorer with the minute if they fit; then no tag; then the
    # scorer without the minute; then no scorer; else it scrolls with everything
    full_tail = tail
    for tag, t_ in ((True, full_tail), (False, full_tail), (False, (a.who or full_tail).strip()), (False, "")):
        tail = t_
        settled, ok = build(False, tag, bool(t_))
        if ok:
            break
    else:
        tag, tail = True, full_tail
        settled, _ = build(False, True, True)
    flash, _ = build(True, tag, bool(tail))
    return settled, flash


# ---------------------------------------------------------------- scores and the events behind them
SCORE_POINTS = {"try": 5, "conversion": 2, "penalty": 3, "drop_goal": 3, "goal": 1}


def cap_to_score(g, plays: list) -> list:
    """Scoring events in time order, only as many as add up to each side's score
    (cards and own goals by the clock alone)."""
    try:
        limit = {g.home.id: int(float(g.home.score or 0)), g.away.id: int(float(g.away.score or 0))}
    except ValueError:
        return plays
    got = {k: 0 for k in limit}
    out = []
    for p in sorted(plays, key=lambda p: play_secs(p) or 0):
        pts = SCORE_POINTS.get(p.get("kind"), 0)
        if p.get("kind") == "try" and "penalty try" in (p.get("type") or "").lower():
            pts = 7
        team = p.get("team")
        if pts and team in limit:
            if got[team] + pts > limit[team]:
                continue                      # not on your TV yet
            got[team] += pts
        out.append(p)
    return out
