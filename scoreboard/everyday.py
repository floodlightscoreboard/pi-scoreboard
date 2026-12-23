# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Floodlight versions of the everyday boards: the countdown to your next match,
Coming up (your teams' fixtures) and the clock.

- Countdown: NEXT MATCH, both crests, "3 DAYS / TO GO" big, the day and kick-off
  underneath; the Rail fills over the last week. On match day it becomes the
  ticking kick-off clock (the same card as the match-day show).
- Coming up: three fixtures a page - day, kick-off, the teams (yours in yellow)
  and the competition, which takes turns with the TV channel.
- Clock: the time big, the date, the weather now (or "RAIN FROM 18:45"), your
  next match on the bottom line, and the Rail as the day so far, with a tick for
  each of your kick-offs today and for sunset.
"""
from __future__ import annotations

from typing import List

from PIL import Image

from . import datefmt
from . import design, render, style
from .design import c, text, text_centre, text_right
from .scenes import Live, Scene, Static


def _ko(ctx, g, h24: bool = True) -> str:
    local = ctx.clock.local(g.start)
    return local.strftime("%H:%M") if h24 else local.strftime("%I:%M%p").lstrip("0").upper()


def _day(ctx, g, short: bool = True) -> str:
    local = ctx.clock.local(g.start)
    d = (local.date() - ctx.clock.now().date()).days
    if d == 0:
        return "TODAY"
    if d == 1:
        return "TMRW" if short else "TOMORROW"
    if d < 7:
        return local.strftime("%a").upper()
    return datefmt.numeric(local)


def _crest(ctx, t, key: str, s: int) -> Image.Image:
    return style.logo_box(ctx.logos, t.logo, s, s, key, t.abbr, t.id,
                          fallback_text=t.abbr, fallback_color=render.hex_color(t.color))


# ------------------------------------------------------------------ countdown
def countdown_scenes(board, g, key: str, lg, mine, other, home: bool, tv: str) -> List[Scene]:
    ctx = board.ctx
    W, H = board.width, board.height
    local = ctx.clock.local(g.start)
    days = (local.date() - ctx.clock.now().date()).days
    if days <= 0:
        from .matchcards import kickoff_drawer
        from .ussports import starts
        midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
        span = max(3600.0, (g.start - midnight).total_seconds())
        foot = tv.upper() if tv else starts(lg.sport, _ko(ctx, g, board.h24))
        left, right = (mine, other)
        return [Live(kickoff_drawer(ctx, g, key, lg.sport, left, right, foot, span), board.board_delay, 1.0)]
    img = render.canvas(W, H)
    design.label(img, "NEXT MATCH", lg.short.upper())
    img.paste(_crest(ctx, mine, key, 22), (1, 7))
    img.paste(_crest(ctx, other, key, 22), (W - 23, 7))
    x0, x1 = 25, W - 26
    num = str(days)
    word = "DAY" if days == 1 else "DAYS"
    fx, fb, fd = design.font("display_xl"), design.font("data_bold"), design.font("data")
    block = fx.width(num) + 4 + max(fb.width(word), fd.width("TO GO"))
    x = x0 + (x1 - x0 + 1 - block) // 2
    x = text(img, x, 8, num, "display_xl", c("INK")) + 4
    text(img, x, 8, word, "data_bold", c("INK"))
    text(img, x, 16, "TO GO", "data", c("QUIET"))
    foot = "%s %s  %s" % (local.strftime("%a").upper(), _ko(ctx, g, board.h24), "HOME" if home else "AWAY")
    if tv and fd.width(foot + "  " + tv.upper()) <= W - 2:
        foot += "  " + tv.upper()
    text_centre(img, 1, W - 2, 23, design.fit(foot, "data", W - 2), "data", c("INK"))   # a row clear of the Rail
    design.rail(img, max(0.0, min(1.0, 1 - days / 7.0)), c("QUIET"))
    return [Static(img, board.board_delay)]


# ------------------------------------------------------------------ Coming up
def coming_up_scenes(board, items, pause: float) -> List[Scene]:
    """items: [(game, league key, League, your team)]; three a page."""
    ctx = board.ctx
    W, H = board.width, board.height
    md = getattr(ctx, "match_detail", None)
    spoiler = ctx.spoiler()
    pages = [items[i:i + 3] for i in range(0, len(items), 3)]
    n = len(pages)
    out: List[Scene] = []
    for pi, page in enumerate(pages):
        frames = []
        tvs = [(md.tv_for(key) if md else "") for _, key, _, _ in page]
        for show_tv in ((False, True) if any(tvs) else (False,)):
            img = render.canvas(W, H)
            k = len(items)
            design.label(img, board.name.upper(), "%d %s" % (k, "GAME" if k == 1 else "GAMES"))
            for i, ((g, key, lg, team), tv) in enumerate(zip(page, tvs)):
                y = design.row(i)
                left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
                if g.live:
                    text(img, 1, y + 1, "LIVE", "label", c("LIVE"))
                    sc = "?-?" if spoiler or getattr(g, "hidden", False) else "%s-%s" % (left.score or 0, right.score or 0)
                    text(img, 21, y, sc, "data", c("INK"))
                else:
                    text(img, 1, y + 1, _day(ctx, g), "label", c("QUIET"))
                    text(img, 21, y, _ko(ctx, g, board.h24), "data", c("INK"))
                x = 53
                f5 = design.font("data")
                for txt, t in ((left.abbr.upper(), left), (" V ", None), (right.abbr.upper(), right)):
                    col = c("QUIET") if t is None else (c("YOU") if t.matches(team) else c("INK"))
                    x = f5.draw(img, (x, y), txt, col)
                tag = tv.upper() if (show_tv and tv) else lg.short.upper()
                room = W - 2 - x - 3
                tag = tag if design.font("label").width(tag) <= room else design.fit(tag.split()[0], "label", room)
                text_right(img, W - 2, y + 1, tag, "label", c("QUIET"))
            if n > 1:
                design.rail_pages(img, n, pi)
            frames.append(img)
        each = max(2.0, pause * 1.2) if len(frames) > 1 else max(3.0, pause * 1.6)
        out += [Static(f, each) for f in frames]
    return out


# ------------------------------------------------------------------ the clock
def _next_games(ctx):
    """[(game, league key, League, your team)] - each countdown team's next match, soonest first."""
    out = []
    for cd in getattr(ctx, "countdowns", []) or []:
        try:
            nxt = cd._next()
        except Exception:
            nxt = None
        if nxt and nxt[0].start:
            out.append((nxt[0], nxt[1], nxt[2], cd.team))
    out.sort(key=lambda x: x[0].start)
    return out


def _weather_line(ctx) -> str:
    wx = getattr(ctx, "weather", None)
    if wx is None:
        return ""
    try:
        rain = wx.rain_soon() if wx.cfg.get("rainWarning", True) else ""
        if rain:
            return rain
        data = wx._data() or {}
        cur = data.get("current") or {}
        if "temperature_2m" not in cur:
            return ""
        from .boards.weather import CONDITIONS
        words = CONDITIONS.get(int(cur.get("weather_code", 0)), ("", ""))[0]
        return "%d° %s" % (round(cur["temperature_2m"]), words)
    except Exception:
        return ""


GAP = 3          # at least this many unlit columns between the teams and the kick-off on the clock


def clock_scene(board) -> Scene:
    ctx = board.ctx
    W, H = board.width, board.height
    games = _next_games(ctx)
    wx = _weather_line(ctx)
    sun = None
    wxb = getattr(ctx, "weather", None)
    if wxb is not None:
        try:
            from . import sun as sunmod
            ll = wxb._coords()
            if ll:
                sun = sunmod.times(ctx, {"boards": [{"type": "weather", "latitude": ll[0], "longitude": ll[1]}]})
        except Exception:
            sun = None

    pet = getattr(ctx, "mascot", None)               # the mascot's corner, bottom right (W88, premium)
    E = W - 22 if pet is not None and pet.on(board) else W

    def draw(t):
        now = ctx.clock.now()
        img = render.canvas(W, H)
        hm = now.strftime("%H:%M") if board.h24 else now.strftime("%I:%M").lstrip("0")
        x = design.font("display_xl").draw(img, (1, 1), hm, c("INK"), spacing=1)     # 12:40 needs air
        text_right(img, W - 2, 1, design.fit(datefmt.wdm(now).upper(), "data_bold", W - 4 - x),
                   "data_bold", c("INK"))
        if wx:
            col = c("INK") if wx.startswith("RAIN") else c("QUIET")
            room = E - 6 - x
            s = wx
            if design.font("data").width(s) > room and " " in s and not s.startswith("RAIN"):
                temp, words = s.split(" ", 1)
                s = temp + " " + words.split()[-1]          # 13° PARTLY CLOUDY -> 13° CLOUDY
            text_right(img, E - 2, 11, design.fit(s, "data", room), "data", col)
        if games:
            g, key, lg, team = games[int(t // 5) % len(games)]
            left, right = (g.home, g.away) if lg.home_first else (g.away, g.home)
            fx = design.font("data")
            if g.live:
                whens = ["LIVE"]
            else:
                day, ko = _day(ctx, g), _ko(ctx, g, board.h24)
                # the kick-off, as much as fits beside the teams with a clear gap (25 Oct: MAN V BOU
                # ran into TODAY 14:00): day and time, else the time today, else just the day
                whens = ["%s %s" % (day, ko), ko if day == "TODAY" else day]
            text(img, 1, 23, "NEXT", "label", c("QUIET"))

            def teams(on, tight):
                """Draw MAN V BOU (with a tighter V when needed); returns where it ends."""
                xx = 1 + design.font("label").width("NEXT") + 3
                parts = ((left.abbr.upper(), left, 2), ("V", None, 2), (right.abbr.upper(), right, 0)) if tight \
                    else ((left.abbr.upper(), left, 0), (" V ", None, 0), (right.abbr.upper(), right, 0))
                for txt, tm, gap in parts:
                    col = c("QUIET") if tm is None else (c("YOU") if tm.matches(team) else c("INK"))
                    xx = fx.draw(on, (xx, 22), txt, col) + gap
                return xx
            scratch = render.canvas(W, H)
            # empty columns between the last team's letters and the kick-off: W - width - xx
            pick = next(((w, tight) for w in whens for tight in (False, True)
                         if E - fx.width(w) - teams(scratch, tight) >= GAP), (whens[-1], True))
            when = pick[0]
            teams(img, pick[1])
            text_right(img, E - 2, 22, when, "data", c("LIVE") if g.live else c("INK"))
        # the Rail is the day: ticks for your kick-offs today and for sunset
        day_frac = (now.hour * 3600 + now.minute * 60 + now.second) / 86400.0
        ticks = []
        for g, _k, _lg, _t in games:
            local = ctx.clock.local(g.start)
            if local.date() == now.date():
                ticks.append(((local.hour * 60 + local.minute) / 1440.0, c("YOU")))
        if sun:
            ss = sun[1]
            ticks.append(((ss.hour * 60 + ss.minute) / 1440.0, c("QUIET")))
        design.rail(img, day_frac, c("QUIET"), ticks)
        return img
    return Live(draw, board.board_delay, 1.0)
