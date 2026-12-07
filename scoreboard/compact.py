# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The compact family (sizes step 3): Floodlight designs for a single 64x32 panel (and
the 64x32 main area of a 64x64), so a one-panel board isn't stuck with the 2026
Classic look. Same rules as the 128-wide designs (design.py): black canvas, unlit
labels, yellow only for your team, the Rail on row 31. What changes is the amount
on each frame - one game, four table rows, one fixture - and 14px crests.

Everything takes its width from the canvas, so it also works between 64 and 127 wide.
The 128-wide boards are untouched: `on(W)` is only true below 128.
"""
from __future__ import annotations

from typing import Callable, List, Optional, Sequence, Tuple

from PIL import Image

from . import datefmt
from . import design, render
from .design import c, text, text_centre, text_right

CREST = 14


def on(width: int) -> bool:
    """Use the compact designs: Floodlight, and narrower than the 128-wide designs."""
    return design.floodlight() and 48 <= int(width) < 128


# --------------------------------------------------------------------- pieces
def crest(ctx, t, key: str, s: int = CREST) -> Image.Image:
    from .cards import crest as big
    return big(ctx, t, key, s)


def _mine(t, favs: Sequence[str]) -> bool:
    return bool(favs) and any(t.matches(f) for f in favs)


def _score_role(s: str, width: int) -> str:
    for r in ("display", "data_bold", "data", "label"):
        if design.font(r).width(s) <= width:
            return r
    return "label"


def score_line(img, x0: int, x1: int, y: int, ls: str, rs: str, lc, rc):
    """'31-24' centred between x0 and x1 in the biggest face that fits, each side its own colour."""
    s = "%s-%s" % (ls, rs)
    role = _score_role(s, x1 - x0 + 1)
    f = design.font(role)
    x = x0 + (x1 - x0 + 1 - f.width(s)) // 2
    yy = y + {"display": 0, "data_bold": 2, "data": 2, "label": 3}[role]
    x = f.draw(img, (x, yy), ls, lc)
    x = f.draw(img, (x, yy), "-", c("QUIET"))
    f.draw(img, (x, yy), rs, rc)


def pages_rail(frames: List[Image.Image]) -> List[Image.Image]:
    if len(frames) > 1:
        for i, im in enumerate(frames):
            design.rail_pages(im, len(frames), i)
    return frames


# --------------------------------------------------------------------- one game
def game_card(ctx, g, key: str, lg, favs: Sequence[str], W: int = 64, H: int = 32, *, top: str = "",
              top_col=None, middle: str = "", hide: bool = False, colours: Optional[Tuple] = None) -> Image.Image:
    """Crest - score (or kick-off) - crest, the team codes under the crests and one
    line on top (competition, minute, FT or the day)."""
    img = render.canvas(W, H)
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    img.paste(crest(ctx, left, key), (0, 7))
    img.paste(crest(ctx, right, key), (W - CREST, 7))
    for t, x0 in ((left, 0), (right, W - CREST - 2)):
        text_centre(img, x0, x0 + CREST + 1, 24, t.abbr.upper()[:3], "label",
                    c("YOU") if _mine(t, favs) else c("QUIET"))
    if top:
        role = "data_bold" if top_col == c("LIVE") and design.font("data_bold").width(top) <= W - 2 else "label"
        text_centre(img, 0, W - 1, 0, design.fit(top, role, W - 2), role, top_col or c("QUIET"))
    x0, x1 = CREST + 1, W - CREST - 2                  # a clear column either side of the score
    if middle:                                         # kick-off time
        role = _score_role(middle, x1 - x0 + 1)
        text_centre(img, x0, x1, 9 if role == "display" else 11, middle, role, c("INK"))
        return img
    if hide:
        score_line(img, x0, x1, 9, "?", "?", c("QUIET"), c("QUIET"))
        return img
    lc, rc = colours or (c("YOU") if _mine(left, favs) else c("INK"), c("YOU") if _mine(right, favs) else c("INK"))
    score_line(img, x0, x1, 9, left.score or "0", right.score or "0", lc, rc)
    return img


def league_game(board, g) -> Image.Image:
    """A league board's game in the compact card: kick-off, live minute or result."""
    from .cards import _side_colour, is_half_time
    lg, favs = board.lg, board.favs
    W, H = board.width, board.height
    comp = lg.short.upper()
    now = board.ctx.clock.now()
    if g.state == "pre":
        day, _ = board._status(g, now)
        day = {"TOMORROW": "TMRW"}.get(day, day)
        return game_card(board.ctx, g, board.key, lg, favs, W, H, top="%s %s" % (comp, day),
                         middle=board._kickoff(g).upper())
    hide = (board.spoils(g) if hasattr(board, "spoils") else (board.hide_fav and favs and g.involves(favs))) \
        or getattr(g, "hidden", False)
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    lside, rside = ("home", "away") if lg.home_first else ("away", "home")
    us = lg.sport in ("football", "basketball", "hockey")
    if g.state == "in" and us:                      # "Q2 10:08" ("HALF", "END Q3" in grey)
        top = board._status(g, now)[0]
        col = c("QUIET") if top.startswith(("HALF", "END")) else c("LIVE")
    elif g.state == "in":
        top, col = ("HT", c("QUIET")) if is_half_time(g) else (board._status(g, now)[0], c("LIVE"))
    else:
        status = board._status(g, now)[0]
        top, col = ("%s %s" % (comp, status) if design.font("label").width(comp + " " + status) <= W - 2
                    else status), c("QUIET")
    lc = _side_colour(board, g, lside, _mine(left, favs))
    rc = _side_colour(board, g, rside, _mine(right, favs))
    if g.state == "post" and not hide:              # the loser's score drops back
        try:
            ls, rs = float(left.score or 0), float(right.score or 0)
            if ls < rs and lc == c("INK"):
                lc = c("QUIET")
            elif rs < ls and rc == c("INK"):
                rc = c("QUIET")
        except ValueError:
            pass
    img = game_card(board.ctx, g, board.key, lg, favs, W, H, top=top, top_col=col, hide=hide, colours=(lc, rc))
    if g.state == "in" and not hide and us:
        from . import ussports
        from .cards import hourglass
        us_extras(img, g, lg, left, right)
        design.rail(img, ussports.game_frac(g, lg.sport, lg.espn), c("LIVE"))
        hourglass(img, board.ctx, g)
    elif g.state == "in" and not hide:
        from .cards import hourglass, match_length, play_secs
        secs = play_secs({"clock": str(g.clock or "")})     # the minute on the Rail
        if secs:
            design.rail(img, secs / match_length(lg.sport), c("LIVE"))
        hourglass(img, board.ctx, g)
    return img


def us_extras(img, g, lg, left, right):
    """The NFL on one 64x32 panel: the ball in the top corner of the side that has it, and the down
    and distance between the team codes ("3RD&4", red in the red zone)."""
    if lg.sport != "football":
        return
    from . import ussports
    from .uscards import _ball
    W = img.width
    si = g.situation or {}
    pos = str(si.get("possession") or "")
    if pos and pos in (left.id, right.id):
        _ball(img, 1 if pos == left.id else W - 5, 1)
    dd = (si.get("shortDownDistanceText") or "").upper().replace(" & ", "&").replace(" ", "")
    if dd and not ussports.clock_text(g, lg.sport).startswith(("HALF", "END")):
        x0, x1 = CREST + 3, W - CREST - 4
        import re
        short = re.sub(r"^(\d)(ST|ND|RD|TH)", r"\1", dd)          # "1ST&GOAL" -> "1&GOAL" -> "1&G"
        for s_ in (dd, short, short.replace("GOAL", "G")):
            if design.font("label").width(s_) <= x1 - x0 + 1:
                text_centre(img, x0, x1, 24, s_, "label", c("AGAINST") if si.get("isRedZone") else c("INK"))
                break


def games_scenes(board, games, each: float = 3.0):
    """One game per frame, the Rail counting them."""
    from .scenes import Static
    frames = [league_game(board, g) for g in games]
    if len(frames) > 1:                              # live games keep the minute on their Rail
        for i, (im, g) in enumerate(zip(frames, games)):
            if g.state != "in":
                design.rail_pages(im, len(frames), i)
    return [Static(f, each) for f in frames]


# --------------------------------------------------------------------- title frames
def _wrap(words: List[str], role: str, width: int, lines: int) -> Optional[List[str]]:
    f = design.font(role)
    out, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.width(t) <= width:
            cur = t
            continue
        if cur:
            out.append(cur)
        cur = w if f.width(w) <= width else design.fit(w, role, width)
    if cur:
        out.append(cur)
    return out if len(out) <= lines else None


def title_frame(title: str, sub: str = "", W: int = 64, H: int = 32, col=None, sub_col=None) -> Image.Image:
    """What follows, in as few lines as it takes: 'BUTTERFIELD / BERMUDA CHAMPIONSHIP'."""
    img = render.canvas(W, H)
    words = str(title).upper().split()
    room = 2 if sub else 3
    for role in ("data_bold", "data"):
        lines = _wrap(words, role, W - 2, room)
        if lines:
            break
    else:
        role, lines = "label", (_wrap(words, "label", W - 2, room + 1) or [design.fit(" ".join(words), "label", W - 2)])
    step = {"data_bold": 9, "data": 9, "label": 7}[role]
    total = len(lines) * step + (8 if sub else 0) - 2
    y = max(0, (H - 1 - total) // 2)
    for ln in lines:
        text_centre(img, 0, W - 1, y, ln, role, col or c("INK"))
        y += step
    if sub:
        text_centre(img, 0, W - 1, y + 1, design.fit(str(sub).upper(), "label", W - 2), "label", sub_col or c("QUIET"))
    return img


# --------------------------------------------------------------------- tables
def table_frames(rows: List[dict], is_mine: Callable[[dict], bool], title: str, sub: str = "",
                 W: int = 64, H: int = 32, view: str = "auto", per: int = 4) -> List[Image.Image]:
    """The table four rows a frame: position, team, points difference (small), points.
    'glance' = the top four and your team's four; 'auto' = those first, then the rest."""
    pages = [rows[i:i + per] for i in range(0, len(rows), per)]
    mine_at = next((i for i, r in enumerate(rows) if is_mine(r)), None)
    if view in ("glance", "auto") and mine_at is not None and mine_at >= per:
        start = max(0, min(len(rows) - per, mine_at - 1))
        glance = [rows[:per], rows[start:start + per]]
        pages = glance if view == "glance" else glance + [p for p in pages[1:] if p != glance[1]]
    elif view == "glance":
        pages = pages[:1]
    out = []
    head = title_frame(title, sub, W, H)             # what the table is
    for page in pages:
        img = render.canvas(W, H)
        for k, r in enumerate(page):
            y = k * 8
            mine = is_mine(r)
            col = c("YOU") if mine else c("INK")
            text_right(img, 10, y + 1, str(r.get("rank", ""))[:3], "label", c("QUIET"))
            text(img, 13, y, str(r.get("abbr") or r.get("name", ""))[:3].upper(), "data", col)
            diff = str(r.get("diff", ""))
            try:
                if float(diff) > 0 and not diff.startswith("+"):
                    diff = "+" + diff
            except ValueError:
                pass
            if diff and W >= 60:
                text_right(img, W - 19, y + 1, diff[:4], "label", c("QUIET"))
            pts = str(r.get("points") if r.get("points") not in (None, "") else "")
            text_right(img, W - 2, y, pts, "data", col)
        out.append(img)
    return [head] + pages_rail(out)


def standings_scenes(board, groups, each: float = 2.5):
    from .scenes import Static
    favs = [str(f).strip().lower() for f in board.favs or []]

    def mine(r):
        return any(f in (str(r.get("abbr", "")).lower(), str(r.get("name", "")).lower(),
                         str(r.get("full_name", "")).lower()) for f in favs)
    view = str(board.standings_cfg.get("view") or "auto").lower()
    out = []
    for gi, grp in enumerate(groups):
        title = board.lg.short.upper()
        sub = (grp.get("name") or "TABLE").upper() if len(groups) > 1 else "TABLE"
        frames = table_frames(grp["rows"], mine, title, sub, board.width, board.height, view)
        out.append(Static(frames[0], 1.5))
        out += [Static(f, each) for f in frames[1:]]
    return out


# --------------------------------------------------------------------- countdown and clock
def countdown_card(ctx, g, key: str, lg, mine, other, home: bool, h24: bool = True, W: int = 64,
                   H: int = 32) -> Image.Image:
    """Next match: the opponent's crest, days to go (or the kick-off time on the day), when."""
    from .everyday import _ko
    img = render.canvas(W, H)
    now = ctx.clock.now()
    local = ctx.clock.local(g.start)
    days = (local.date() - now.date()).days
    text(img, 1, 0, "V " + other.abbr.upper()[:3] + (" (H)" if home else " (A)"), "label", c("QUIET"))
    text_right(img, W - 2, 0, design.fit(lg.short.upper(), "label", W // 2 - 4), "label", c("QUIET"))
    img.paste(crest(ctx, other, key), (W - CREST - 1, 8))
    x1 = W - CREST - 3
    if days <= 0:
        ko = _ko(ctx, g, h24)
        role = _score_role(ko, x1)
        text_centre(img, 0, x1, 8, ko, role, c("YOU"))
        text_centre(img, 0, x1, 22, "TODAY", "label", c("QUIET"))
    else:
        num = str(days)
        fx = design.font("display_xl")
        word = "DAY" if days == 1 else "DAYS"
        bw = fx.width(num) + 3 + design.font("label").width(word)
        x = max(1, (x1 - bw) // 2)
        x = text(img, x, 8, num, "display_xl", c("INK")) + 3
        text(img, x, 9, word, "label", c("INK"))
        text(img, x, 16, "TO GO", "label", c("QUIET"))
        when = "%s %s" % (local.strftime("%a").upper(), _ko(ctx, g, h24))
        text_centre(img, 0, W - 1, 24, design.fit(when, "data", W - 2), "data", c("INK"))
    design.rail(img, max(0.0, min(1.0, 1 - days / 7.0)), c("QUIET"))
    return img


def clock_card(ctx, items: list, W: int = 64, H: int = 32, h24: bool = True) -> Image.Image:
    """The time big, the date, and your next game's day and kick-off."""
    from .everyday import _day, _ko
    now = ctx.clock.now()
    img = render.canvas(W, H)
    hm = now.strftime("%H:%M") if h24 else now.strftime("%I:%M").lstrip("0")
    role = "display_xl" if design.font("display_xl").width(hm) <= W - 4 else "display"
    text_centre(img, 0, W - 1, 1, hm, role, c("INK"))
    text_centre(img, 0, W - 1, 17, design.fit(datefmt.wdm(now).upper(), "data", W - 2), "data", c("QUIET"))
    if items:
        g, _key, lg, team = items[0]
        other = g.away if g.home.matches(team) else g.home
        s = "%s %s %s" % (other.abbr.upper(), _day(ctx, g), _ko(ctx, g, h24))
        text_centre(img, 0, W - 1, 26, design.fit(s, "label", W - 2), "label", c("YOU"))
    return img


def next_game_card(ctx, item, W: int = 64, H: int = 32, h24: bool = True) -> Image.Image:
    """One of your next games: who, then the day and kick-off big enough to read."""
    from .everyday import _day, _ko
    g, _key, lg, team = item
    img = render.canvas(W, H)
    left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
    text(img, 1, 0, "NEXT", "label", c("QUIET"))
    text_right(img, W - 2, 0, design.fit(lg.short.upper(), "label", W - 20), "label", c("QUIET"))
    f = design.font("data_bold")
    x = (W - f.width("%s V %s" % (left.abbr.upper(), right.abbr.upper()))) // 2
    for txt, tm in ((left.abbr.upper(), left), (" V ", None), (right.abbr.upper(), right)):
        col = c("QUIET") if tm is None else (c("YOU") if tm.matches(team) else c("INK"))
        x = f.draw(img, (x, 9), txt, col)
    if g.live:
        text_centre(img, 0, W - 1, 20, "LIVE", "data", c("LIVE"))
    else:
        text_centre(img, 0, W - 1, 20, "%s %s" % (_day(ctx, g), _ko(ctx, g, h24)), "data", c("INK"))
    return img


# --------------------------------------------------------------------- lists (golf, racing, FPL)
def list_frames(title: str, rows: List[Tuple[str, str, str, bool]], W: int = 64, H: int = 32,
                per: int = 4, sub: str = "") -> List[Image.Image]:
    """rows: (position, name, value, yours). A title frame, then four rows a frame."""
    head = title_frame(title, sub, W, H)
    out = []
    for i in range(0, len(rows), per):
        img = render.canvas(W, H)
        for k, (pos, name, val, mine) in enumerate(rows[i:i + per]):
            y = k * 8
            col = c("YOU") if mine else c("INK")
            text_right(img, 10, y + 1, str(pos)[:3], "label", c("QUIET"))
            vw = design.font("data").width(str(val)) if val else 0
            room = W - 2 - vw - 3 - 13
            text(img, 13, y, design.fit(str(name).upper(), "data", room), "data", col)
            if val:
                text_right(img, W - 2, y, str(val), "data", col)
        out.append(img)
    return [head] + pages_rail(out)


# --------------------------------------------------------------------- FPL and leaderboards
def fpl_card(d: dict, W: int = 64, H: int = 32) -> Image.Image:
    """Your gameweek: the team name, GW and points big, the total and overall rank."""
    from .boards.fpl import short_rank
    img = render.canvas(W, H)
    e, hist = d["entry"], d["history"]
    text(img, 1, 0, design.fit((e.get("name") or "FPL").upper(), "label", W - 2), "label", c("YOU"))
    pts = int(hist.get("points", 0) or 0) - int(hist.get("event_transfers_cost", 0) or 0)
    text(img, 1, 9, "GW%d" % d["gw"], "data_bold", c("QUIET"))
    text(img, 1, 18, "LIVE" if d["live"] else "PTS", "label", c("LIVE") if d["live"] else c("QUIET"))
    role = "display_xl" if design.font("display_xl").width(str(pts)) <= W - 30 else "display"
    text_right(img, W - 2, 8, str(pts), role, c("INK"))
    total = e.get("summary_overall_points") or hist.get("total_points") or 0
    rank = e.get("summary_overall_rank") or hist.get("overall_rank")
    foot = "%s  #%s" % (total, short_rank(rank)) if not d.get("chip") else str(d["chip"]).upper()
    text_centre(img, 0, W - 1, 25, design.fit(foot, "label", W - 2), "label", c("QUIET"))
    return img


def fpl_scenes(board, d: dict):
    from .scenes import Static
    out = [Static(fpl_card(d, board.width, board.height), max(4.0, board.board_delay / 2))]
    if board.show_leagues:
        mine = str(board.team_id)
        for lid in board._league_ids(d["entry"]):
            data = board._league(lid, d["live"]) or {}
            res = (data.get("standings") or {}).get("results") or []
            if not res:
                continue
            rows = res[: board.limit] if board.limit else res[:12]
            if not any(str(r.get("entry")) == mine for r in rows):
                me = next((r for r in res if str(r.get("entry")) == mine), None)
                if me:
                    rows = rows[:-1] + [me]            # always your own team
            name = ((data.get("league") or {}).get("name") or "LEAGUE").upper()
            frames = list_frames(name, [(r.get("rank", ""), r.get("entry_name") or "", r.get("total", ""),
                                         str(r.get("entry")) == mine) for r in rows],
                                 board.width, board.height, sub="GW%d" % d["gw"])
            out.append(Static(frames[0], 1.5))
            out += [Static(f, 2.5) for f in frames[1:]]
    return out


def leaderboard_scenes(board):
    """Golf and racing: the event, then the top of the leaderboard four a frame (your
    golfers in yellow, always included)."""
    from .scenes import Static
    try:                                              # a Ryder Cup week keeps its match-play board
        from . import premium
        golf = premium.module("golf")
        evs = board.ctx.espn.leaderboard(board.lg).get("events") or [] if golf is not None else []
        if evs and board.lg.sport != "racing" and golf.is_team_match_play(evs[0]):
            return None
    except Exception:
        pass
    res = board._entries()
    if not res:
        return []
    title, sub, rows = res
    if not rows:
        return [Static(list_frames(title, [], board.width, board.height, sub=sub)[0], 4.0)]
    players = [str(p).lower() for p in getattr(board.ctx, "golf_players", []) or []]

    def mine(name):
        n = str(name).lower()
        return any(p.split()[-1] == n or p == n for p in players) if players else False
    limit = board.limit or 12
    keep = rows[:limit]
    keep += [r for r in rows[limit:] if mine(r[1])]
    frames = list_frames(title, [(p, n, v, mine(n)) for p, n, v, _col in keep], board.width, board.height, sub=sub)
    return [Static(frames[0], 2.0)] + [Static(f, 2.5) for f in frames[1:]]


