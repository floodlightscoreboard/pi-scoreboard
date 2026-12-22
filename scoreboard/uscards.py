# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your US team's live card (claude/us-sports-design.md, approved 11 Nov 2026).

The NFL:  crests, "Q2 10:08" in green, a small ball by the team that has it, the score;
          the bottom line is the down and distance with the spot ("1ST & 15 · BUF 42"), in the
          red zone with a red chip and the spot in red; between drives the last score
          ("TD LATU · Q2 0:44"); three timeout dots under each crest; the Rail as game time.
The NBA:  crests, "Q4 2:31", the score; the bottom line takes turns between a run of 6-0 or
          more ("LAL 10-0 RUN") and the game's top scorer ("JAMES 28 PTS"); the Rail as game time.

Everything comes from the scoreboard reading (TV Sync delays it) except the scorer and the top
scorer, which come from the match page the board already holds - never shown ahead of the
score on the card (the match page isn't delayed).
"""
from __future__ import annotations

import logging
from typing import List, Optional

from PIL import Image

from . import design, render, ussports
from .cards import CREST, X0, X1, _bottom_line, _motion, spinning, centre_fit, club_colour, crests, flare, \
    roll_state, score_roll, surname
from .design import box, c

log = logging.getLogger(__name__)
_RUNS = ussports.Runs()


def _int(v) -> Optional[int]:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _summary(mday, lg, g) -> dict:
    try:
        return mday.ctx.espn.summary_held(lg, g.id) or {}
    except Exception:
        return {}


def _not_ahead(g, home, away) -> bool:
    """A match-page item is shown only once the card's (delayed) score has caught up with it."""
    h, a = _int(home), _int(away)
    gh, ga = _int(g.home.score), _int(g.away.score)
    return h is not None and a is not None and gh is not None and ga is not None and h <= gh and a <= ga


def _top(img, g, sport: str):
    txt = ussports.clock_text(g, sport)
    live = g.state == "in" and not txt.startswith(("HALF", "END"))
    centre_fit(img, 0, txt, c("LIVE") if live else c("QUIET"), ("data_bold", "label"))


def _ball(img, x: int, y: int):
    """A 4x3 American football, brown with a white lace."""
    brown = design.ident("BALL_BROWN")
    box(img, x, y + 1, x + 3, y + 1, brown)
    box(img, x + 1, y, x + 2, y + 2, brown)
    box(img, x + 1, y + 1, x + 2, y + 1, design.ident("WHITE"))


def _timeouts(img, left_n, right_n):
    W = img.width
    for n, x0 in ((left_n, 2 + CREST // 2 - 5), (right_n, W - 2 - CREST + CREST // 2 - 5)):
        if n is None:
            continue
        for i in range(3):
            box(img, x0 + i * 4, 30, x0 + i * 4 + 1, 30, c("QUIET") if i < n else c("RULE"))


def _rail(img, g, lg, ticks=()):
    design.rail(img, ussports.game_frac(g, lg.sport, lg.espn), c("LIVE"), ticks)


def live_card(mday, g, key: str, lg, favs: List[str], t: float = 0.0, hide: bool = False,
              rail: bool = True) -> Image.Image:
    W, H = mday.W, mday.H
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    ls, rs = left.score or "0", right.score or "0"
    roll = None if hide else roll_state(g.id, (ls, rs), t)
    if lg.sport == "football" and not hide and not spinning(g, lg.sport, roll, t):
        from . import premium
        dt = premium.module("drivetracker")          # the NFL drive tracker (premium, Dec 2026)
        if dt is not None:
            try:
                img = dt.card(mday, g, key, lg, favs, t, rail)
                if img is not None:
                    return img
            except Exception as e:
                log.debug("drive tracker: %s", e)
    img = render.canvas(W, H)
    design.touchlines(img, club_colour(left, lg.sport), club_colour(right, lg.sport))
    crests(img, mday.ctx, left, right, key)
    you = "left" if any(left.matches(k) for k in favs) else ("right" if any(right.matches(k) for k in favs) else "")
    _top(img, g, lg.sport)
    if hide:
        from .cards import score_pair
        score_pair(img, 8, "?", "?", c("QUIET"), c("QUIET"))
        _bottom_line(img, [("SPOILER MODE", c("HIDDEN"))])
        return img
    score_roll(img, 8, ls, rs, c("YOU") if you == "left" else c("INK"), c("YOU") if you == "right" else c("INK"), roll)
    if roll:
        side = "left" if ls != roll["from"][0] else "right"
        from . import moments
        flare(img, side, club_colour(left if side == "left" else right, lg.sport), roll,
              moments.FLARE.get(g.id, "normal"))
    img = _motion(img, mday, g, key, left, right, roll, t, lg.sport)      # crest spins (W148, Settings › Look)
    if lg.sport == "football":
        _nfl(img, mday, g, lg, left, right, t)
    elif lg.sport == "basketball":
        _nba(img, mday, g, lg, left, right, t)
    elif lg.sport == "hockey":
        _nhl(img, mday, g, lg, left, right, t)
    if rail:
        _rail(img, g, lg, _ticks(mday, g, lg))
    from .cards import hourglass
    hourglass(img, mday.ctx, g)
    return img


def _nfl(img, mday, g, lg, left, right, t):
    si = g.situation or {}
    pos = str(si.get("possession") or "")
    if g.state == "in" and pos:
        if pos == left.id:
            _ball(img, X0 - 3, 12)
        elif pos == right.id:
            _ball(img, X1 - 0, 12)
    home_to, away_to = si.get("homeTimeouts"), si.get("awayTimeouts")
    lt, rt = (home_to, away_to) if left is g.home else (away_to, home_to)
    if g.state == "in":
        _timeouts(img, lt, rt)
    dd = (si.get("shortDownDistanceText") or "").upper()
    spot = (si.get("possessionText") or "").upper()
    if g.state == "in" and dd and not ussports.clock_text(g, lg.sport).startswith(("HALF", "END")):
        red = bool(si.get("isRedZone"))
        _bottom_line(img, [(dd + " ", c("INK")), (spot, c("AGAINST") if red else c("QUIET"))],
                     c("AGAINST") if red else None)
    else:
        last = _last_score(mday, g, lg)
        if last is not None:
            tm = left if last["team"] == left.id else right
            name = surname(last.get("player") or "")
            when = ("Q%d " % last["period"] if 0 < last["period"] <= 4 else "OT ") + (last.get("clock") or "")
            _bottom_line(img, [(ussports.SHORT.get(last["kind"], last["kind"]) + " ", c("INK")),
                               ((name + " ") if name else "", c("INK")), (when.strip(), c("QUIET"))],
                         club_colour(tm, lg.sport))


def _clock_secs(secs: float) -> str:
    secs = max(0, int(secs + 0.999))
    return "%d:%02d" % divmod(secs, 60)


def _nhl(img, mday, g, lg, left, right, t):
    """The NHL (decided 12 Nov 2026): the power play counting down ("PP TB 1:42", "4 ON 4 0:51"),
    else the last goal ("PPG KINDEL P3 3:28"); in a shootout, a dot an attempt for each side
    (green scored, grey missed)."""
    summ = _summary(mday, lg, g)
    if g.state in ("in", "post") and (ussports.shootout_time(g) or ussports.clock_text(g, lg.sport) in ("SHOOTOUT", "FINAL/SO")):
        _tally(img, ussports.shootout(g, summ), left, right)
        return
    if ussports.playoff(g) and _series_line(img, mday, g, lg, t):       # the playoffs (premium, W74, W77)
        return
    pp = ussports.power_play(g, summ) if g.state == "in" else None
    if pp is not None:
        if pp["team"]:
            tm = left if pp["team"] == left.id else right
            _bottom_line(img, [(pp["label"] + " ", c("INK")), (tm.abbr + " ", c("INK")),
                               (_clock_secs(pp["left"]), c("LIVE"))], club_colour(tm, lg.sport))
        else:
            _bottom_line(img, [(pp["label"] + " ", c("INK")), (_clock_secs(pp["left"]), c("LIVE"))])
        return
    gs = ussports.goals(g, summ)
    if gs:
        x = gs[-1]
        tm = left if x.get("team") == left.id else right
        when = ussports.tv_clock(int(x.get("period") or 0), x.get("clock") or "", ussports.ot_len(g, lg.sport))
        word = {"PP": "PPG", "SH": "SHG"}.get(x.get("strength"), "GOAL")
        name = surname(x.get("player") or "")
        _bottom_line(img, [(word + " ", c("INK")), ((name + " ") if name else "", c("INK")), (when.strip(), c("QUIET"))],
                     club_colour(tm, lg.sport))


def _series_line(img, mday, g, lg, t) -> bool:
    """The series on the bottom line for its turn ("GAME 6 · MIA 3-2", "NEXT GOAL WINS"): the pack's, when
    The playoffs is on. False when it isn't this line's turn."""
    if not getattr(mday, "playoffs", False):
        return False
    from . import premium
    po = premium.module("playoffs")
    try:
        got = po.live_line(g, lg, _summary(mday, lg, g), t) if po is not None else None
    except Exception as e:
        log.debug("series line: %s", e)
        got = None
    if not got:
        return False
    _bottom_line(img, got)
    return True


def _tally(img, attempts, left, right):
    """SO in the middle, each side's attempts as dots beside it, in shot order (green scored, grey missed)."""
    y = 25
    design.text_centre(img, X0, X1, 24, "SO", "label", c("QUIET"))
    mid = (X0 + X1) // 2
    for tm, right_side in ((left, False), (right, True)):
        tries = [a for a in attempts if a.get("team") == tm.id][:5]
        for i, a in enumerate(tries):                   # in shot order, left to right, either side of SO
            x = (mid + 6 + i * 5) if right_side else (mid - 8 - (len(tries) - 1 - i) * 5)
            box(img, x, y, x + 2, y + 2, c("LIVE") if a.get("scored") else c("QUIET"))


def _ticks(mday, g, lg) -> list:
    """A tick on the Rail for each NFL score and NHL goal (none ahead of the card's score)."""
    out = []
    if lg.sport == "hockey":
        for x in ussports.goals(g, _summary(mday, lg, g)):
            at = ussports._at(int(x.get("period") or 0), x.get("clock") or "", ussports.ot_len(g, lg.sport))
            if at is not None:
                out.append((min(1.0, at / ussports.length(lg.sport, lg.espn)), c("INK")))
        return out
    if lg.sport != "football":
        return out
    for p in _scoring(mday, g, lg):
        at = ussports.elapsed(type("P", (), {"period": p["period"], "clock": p.get("clock")})(), lg.sport, lg.espn)
        if at is not None:
            out.append((min(1.0, at / ussports.length(lg.sport, lg.espn)), c("INK")))
    return out


def _scoring(mday, g, lg) -> list:
    from .espn import _us_scoring
    data = _summary(mday, lg, g)
    if not data:
        return []
    return [p for p in _us_scoring(data) if _not_ahead(g, p.get("home"), p.get("away"))]


def _last_score(mday, g, lg) -> Optional[dict]:
    sc = _scoring(mday, g, lg)
    return sc[-1] if sc else None


def _nba(img, mday, g, lg, left, right, t):
    turns = []
    gh, ga = _int(g.home.score), _int(g.away.score)
    if gh is not None and ga is not None:
        _RUNS.update(g.id, gh, ga)
        run = (_RUNS._run.get(g.id) or None)
        if run and run[1] >= 6 and g.state == "in":
            tm = g.home if run[0] == "home" else g.away
            turns.append(([(tm.abbr + " ", c("INK")), ("%d-0 RUN" % run[1], c("LIVE"))], club_colour(tm, lg.sport)))
    top = _top_scorer(mday, g, lg)
    if top is not None:
        tm = left if top[0] == left.id else right
        turns.append(([(surname(top[1]) + " ", c("INK")), ("%s PTS" % top[2], c("QUIET"))], club_colour(tm, lg.sport)))
    if ussports.playoff(g) and _series_line(img, mday, g, lg, t):       # the playoffs (premium, W74)
        return
    if turns:
        line, chip = turns[int(t // 3) % len(turns)]
        _bottom_line(img, line, chip)


def _top_scorer(mday, g, lg) -> Optional[tuple]:
    """(team id, name, points) - the game's top scorer from the match page, once the card's score
    has caught up with the page's."""
    data = _summary(mday, lg, g)
    if not data:
        return None
    comp = ((data.get("header") or {}).get("competitions") or [{}])[0]
    sc = {x.get("homeAway"): x.get("score") for x in comp.get("competitors") or []}
    if not _not_ahead(g, sc.get("home"), sc.get("away")):
        return None
    best = None
    for team in data.get("leaders") or []:
        tid = str((team.get("team") or {}).get("id") or "")
        for cat in team.get("leaders") or []:
            if cat.get("name") != "points" or not cat.get("leaders"):
                continue
            top = cat["leaders"][0]
            pts = _int(top.get("displayValue")) or _int(top.get("value"))
            name = ((top.get("athlete") or {}).get("displayName") or "")
            if pts is not None and name and (best is None or pts > best[2]):
                best = (tid, name, pts)
    return best


