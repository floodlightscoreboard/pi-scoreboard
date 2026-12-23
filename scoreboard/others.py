# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Floodlight versions of the remaining boards: golf (intro, leaderboard, your
players, Ryder Cup), F1 (the horizontal timing tower kept - the user's note 6),
weather, Spotify, FPL (gameweek and mini-league; the pitch page keeps its
layout), stocks and league news.
"""
from __future__ import annotations

import re
import textwrap
import time
from typing import List, Optional, Sequence

from PIL import Image, ImageDraw

from . import design, render, style
from .design import box, c, text, text_centre, text_right
from .scenes import BoxScroll, Live, Scene, Static, StopGo, pages

ROW = 8


def paged(head: Image.Image, body: Image.Image, delay: float, pause: float, per: int = 3,
          W: int = 128, H: int = 32) -> Scene:
    """Rows `ROW` high under an unlit label line, `per` a page, the Rail counting pages."""
    if body.height <= per * ROW:
        img = head.copy()
        img.paste(body, (0, design.row(0)))
        return Static(img, max(4.0, pause * 1.6))
    stops = pages(body.height, per * ROW)
    n = len(stops)

    def overlay(img, idx):
        design.rail_pages(img, n, min(idx, n - 1))
    return StopGo(body, stops, delay, pause, "y", box=(0, design.row(0), W, per * ROW - 1), base=head, overlay=overlay)


def marquee_scene(base: Image.Image, s: str, role: str, x: int, y: int, avail: int, col, delay: float,
                  pause: float, minimum: float) -> Scene:
    f = design.font(role)
    if f.width(s) <= avail:
        img = base.copy()
        f.draw(img, (x, y), s, col)
        return Static(img, minimum)
    dur = style.marquee_time(f.width(s), avail, delay, pause, minimum)

    def draw(t):
        img = base.copy()
        style.draw_marquee(img, f, s, x, y, avail, col, t, delay, pause)
        return img
    return Live(draw, dur, delay)


def _round(detail: str) -> Optional[int]:
    m = re.search(r"ROUND (\d)", detail or "")
    return int(m.group(1)) if m else None


# ------------------------------------------------------------------ golf
def golf_intro(board, logo, title: str, line2: str, line3: str, major: str, frac: float) -> tuple:
    """(scene, last frame): logo, title, round and course, MAJOR in gold, leader."""
    W, H = board.width, board.height
    base = render.canvas(W, H)
    if logo is not None:
        render.paste(base, logo, (1 + (28 - logo.width) // 2, (H - logo.height) // 2))
    else:
        box(base, 2, 3, 27, 27, design.ident("GOLF_TILE"))
        text_centre(base, 2, 27, 12, board.lg.short.split()[0][:4], "data_bold", c("INK"))
    x0 = 33
    avail = W - x0 - 1
    if major:
        text(base, x0, 10, design.fit(line2, "label", avail), "label", c("QUIET"))
        design.font("data").draw(base, (x0, 17), "MAJOR", c("HONOUR"), spacing=1)
        text(base, x0, 26, design.fit(line3, "label", avail), "label", c("INK"))
        ty = 1
    else:
        text(base, x0, 11, design.fit(line2, "label", avail), "label", c("QUIET"))
        r3 = "data" if design.font("data").width(line3) <= avail else "label"
        text(base, x0, 19, design.fit(line3, r3, avail), r3, c("INK"))
        ty = 2
    if frac > 0:
        design.rail(base, frac, c("HONOUR") if major else c("QUIET"))
    title = design.fit_title(title, "data_bold", avail)    # P1.2: sponsor off, short forms - no scrolling, no cut
    sc = marquee_scene(base, title, "data_bold", x0, ty, avail, c("INK"), board.scroll_delay,
                       board.scroll_pause, max(3.0, board.scroll_pause + 1))
    last = base.copy()
    design.font("data_bold").draw(last, (x0, ty), title, c("INK"))
    return sc, last


def golf_rows(rows: List[dict], arrows: bool = False, W: int = 128) -> Image.Image:
    body = render.canvas(W, max(ROW, len(rows) * ROW))
    for i, r in enumerate(rows):
        y = i * ROW
        you = bool(r.get("fav"))
        pos = r.get("pos") or ""
        out = pos.upper() in ("CUT", "MC", "WD", "DQ")
        prole = "data" if design.font("data").width(pos) <= 15 else "label"     # CUT, MC: the small face (P1.2)
        text_right(body, 14, y + (1 if prole == "label" else 0), pos, prole, c("YOU") if you and not out else c("QUIET"))
        x = 18
        if arrows and r.get("move"):
            up = r["move"] > 0
            style.arrow(body, 18, y + (1 if up else 2), up, c("LIVE") if up else c("AGAINST"), 5)
            x = 25
        sc = r.get("score") or ""
        thru = (r.get("thru") or "")[:5]
        name_w = 104 - design.font("data_bold").width(sc) - x - 4
        text(body, x, y, design.fit(r["name"], "data_bold", name_w), "data_bold", c("YOU") if you else c("INK"))
        text_right(body, 104, y, sc, "data_bold", c("AGAINST") if sc.startswith("-") else c("INK"))
        trole = "data" if design.font("data").width(thru) <= W - 2 - 104 - 3 else "label"   # a tee time (14:45)
        text_right(body, W - 2, y + (1 if trole == "label" else 0), thru, trole, c("QUIET"))
    return body


def golf_table(board, rows: List[dict], left: str) -> Scene:
    W, H = board.width, board.height
    head = render.canvas(W, H)
    design.label(head, design.fit(left, "label", 100), "THRU")
    return paged(head, golf_rows(rows, W=W), board.scroll_delay, board.scroll_pause, W=W, H=H)


def golf_players(board, rows: List[dict]) -> Optional[Scene]:
    mine = [r for r in rows if r.get("fav")]
    if not mine:
        return None
    W, H = board.width, board.height
    head = render.canvas(W, H)
    design.label(head, "YOUR PLAYERS", "THRU")
    return paged(head, golf_rows(mine, arrows=True, W=W), board.scroll_delay, board.scroll_pause, W=W, H=H)


def golf_frac(detail: str, state: str) -> float:
    rnd = _round(detail)
    if not rnd:
        return 0.0
    done = state == "post" or "FINAL" in (detail or "") or "COMPLETE" in (detail or "")
    return min(1.0, (rnd - (0 if done else 0.5)) / 4.0)


def f1_tower(board, rows: List[dict], sess: str, detail: str, state: str) -> Scene:
    """The horizontal timing tower (kept as the user likes it); only the lit
    session band becomes an unlit label."""
    W, H = board.width, board.height
    fd, fb, fl = design.font("data"), design.font("data_bold"), design.font("label")
    pieces = []
    for r in rows:
        gap = r["gap"] or ("LEADER" if r["pos"] == "1" else "")
        tile_w = max(fd.width(r["pos"]) + 3 + fb.width(r["code"]), fl.width(gap)) + 8
        t = render.canvas(tile_w, H)
        box(t, 0, 3, 1, 28, r["col"])
        x = text(t, 4, 4, r["pos"], "data", c("QUIET"))
        text(t, x + 3, 4, r["code"], "data_bold", c("INK"))
        text(t, 4, 17, gap, "label", c("LIVE") if r["pos"] == "1" else c("INK"))
        pieces.append(t)
    strip = render.hstack(pieces, 6, H)
    P = 24
    base = render.canvas(W, H)
    text_centre(base, 0, P - 3, 1, design.fit(sess or "F1", "label", P - 2), "label", c("QUIET"))
    lap = detail
    if "LAP" in lap:
        text_centre(base, 0, P - 3, 13, "LAP", "label", c("QUIET"))
        text_centre(base, 0, P - 3, 20, design.fit(lap.replace("LAP", "").strip(), "label", P - 2), "label", c("INK"))
    else:
        word = "LIVE" if state == "in" else ("FINAL" if state == "post" else "")
        text_centre(base, 0, P - 3, 17, word, "label", c("LIVE") if state == "in" else c("QUIET"))
    box(base, P - 2, 2, P - 2, 29, c("RULE"))
    m = re.search(r"(\d+)\s*/\s*(\d+)", detail or "")
    if m and int(m.group(2)):
        box(base, 0, 31, W - 1, 31, (0, 0, 0))
        design.rail(base, int(m.group(1)) / int(m.group(2)), c("LIVE"))
    return BoxScroll(strip, board.scroll_delay, (P, 0, W - P, H - 1), base, lead_in=False)


# ------------------------------------------------------------------ weather
def weather_now(board, cur: dict, daily: dict, t: float, icon_fn) -> Image.Image:
    from .boards.weather import CONDITIONS
    W, H = board.width, board.height
    img = render.canvas(W, H)
    words, kind = CONDITIONS.get(int(cur.get("weather_code", 0)), ("", "cloud"))
    design.label(img, design.fit(board.label or "WEATHER", "label", 90), "NOW")
    img.paste(icon_fn(kind, 22, t, not cur.get("is_day", 1)), (2, 8))
    tt = "%d" % round(cur.get("temperature_2m", 0))
    x = text(img, 28, 9, tt, "display_xl", c("INK"))
    box(img, x + 1, 9, x + 2, 10, c("INK"))
    x0 = x + 7
    avail = W - 1 - x0
    lines = textwrap.wrap(words, 12) or [""]
    if len(lines) == 1 or all(design.font("data_bold").width(ln) <= avail for ln in lines[:2]):
        for k, ln in enumerate(lines[:2]):
            role = "data_bold" if design.font("data_bold").width(ln) <= avail else "data"
            text(img, x0, 9 + k * 8 if len(lines) > 1 else 12, design.fit(ln, role, avail), role, c("INK"))
    else:
        text(img, x0, 12, design.fit(words, "data", avail), "data", c("INK"))
    foot = []
    try:
        foot.append("H%d L%d" % (round(daily["temperature_2m_max"][0]), round(daily["temperature_2m_min"][0])))
    except (KeyError, IndexError, TypeError):
        pass
    try:
        rain = board.rain_soon()
    except Exception:
        rain = ""
    if rain:
        foot.append(rain)
    elif cur.get("wind_speed_10m") is not None:
        foot.append("WIND %dMPH" % round(cur["wind_speed_10m"]))
    if foot:
        text(img, x0, 26, design.fit("  ".join(foot), "label", avail), "label", c("QUIET"))
    return img


def weather_days(board, daily: dict, days: Sequence[int], t: float, icon_fn) -> Image.Image:
    from datetime import date
    from .boards.weather import CONDITIONS
    W, H = board.width, board.height
    img = render.canvas(W, H)
    n = max(1, len(days))
    cw = (W - 1) // n
    for j, i in enumerate(days):
        x = 1 + j * cw
        d = date.fromisoformat(daily["time"][i])
        _, kind = CONDITIONS.get(int(daily["weather_code"][i]), ("", "cloud"))
        text(img, x, 0, d.strftime("%a").upper(), "label", c("QUIET"))
        pp = (daily.get("precipitation_probability_max") or [None] * 10)[i]
        if pp:
            text_right(img, x + cw - 3, 0, "%d%%" % pp, "label", design.c("WET"))
        img.paste(icon_fn(kind, 20, t + j * 0.9, False), (x, 9))
        text(img, x + 23, 9, "%d" % round(daily["temperature_2m_max"][i]), "data_bold", c("INK"))
        text(img, x + 23, 19, "%d" % round(daily["temperature_2m_min"][i]), "data", c("QUIET"))
        if j:
            box(img, x - 2, 1, x - 2, 29, c("RULE"))
    return img


def weather_scenes(board, cur: dict, daily: dict) -> List[Scene]:
    from .boards.weather import animated_icon, icon

    def icon_fn(kind, s, t, night):
        return animated_icon(kind, s, t, night) if board.animated else icon(kind, s, night)
    delay = 0.1 if board.animated else 1.0
    out: List[Scene] = []
    if board.current and cur:
        out.append(Live(lambda t: weather_now(board, cur, daily, t, icon_fn), board.board_delay, delay))
    if board.daily and daily.get("time"):
        n = min(max(1, board.daily_n), len(daily["time"]) - 1)
        days = list(range(1, n + 1))
        for k in range(0, len(days), 3):
            page = days[k:k + 3]
            out.append(Live(lambda t, page=page: weather_days(board, daily, page, t, icon_fn), board.board_delay, delay))
    return out


# ------------------------------------------------------------------ Spotify
def spotify_scene(board, np: dict) -> Scene:
    """Full-height cover, NOW PLAYING and the time, the title on up to two lines
    (it wraps rather than scrolls), the artist, and the Rail as track progress."""
    W, H = board.width, board.height
    art = board.ctx.logos.get(np["art"], (H, H), "spotify", "", "") if np["art"] else None
    x0 = H + 4 if art is not None else 1
    avail = W - 1 - x0
    base = render.canvas(W, H)
    if art is not None:
        render.paste(base, art, ((H - art.width) // 2, (H - art.height) // 2))
    text(base, x0, 1, "NOW PLAYING", "label", c("QUIET"))
    fb = design.font("data_bold")
    title = np["title"].upper()
    words, lines, cur = title.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if fb.width(trial) <= avail:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    two = len(lines) <= 2 and all(fb.width(ln) <= avail for ln in lines)
    if two:
        for k, ln in enumerate(lines):
            text(base, x0, design.row(k) if len(lines) == 2 else 12, ln, "data_bold", c("INK"))
    text(base, x0, 25, design.fit(np["artist"].upper(), "label", avail), "label", c("QUIET"))
    pause = board.track_pause
    over = not two
    dur = style.marquee_time(fb.width(title), avail, board.scroll_delay, pause, board.board_delay) if over \
        else board.board_delay

    def draw(t):
        img = base.copy()
        if over:
            style.draw_marquee(img, fb, title, x0, 12, avail, c("INK"), t, board.scroll_delay, pause)
        if np["length"]:
            pos = max(0.0, min(np["length"], np["progress"] + (time.monotonic() - np["at"])))
            text_right(img, W - 2, 1, "%d:%02d" % (pos // 60, pos % 60), "label", c("QUIET"))
            box(img, x0, 31, W - 2, 31, c("RULE"))
            box(img, x0, 31, x0 + int((W - 2 - x0) * pos / np["length"]), 31, c("LIVE"))
        return img
    return Live(draw, dur, board.scroll_delay if over else 1.0)


# ------------------------------------------------------------------ FPL
def fpl_split(board, d: dict, data: dict) -> Optional[Scene]:
    from .boards.fpl import short_rank
    res = ((data or {}).get("standings") or {}).get("results") or []
    if not res:
        return None
    mine = board.team_id
    rows = res[: board.limit] if board.limit else res
    if board.limit and not any(str(r.get("entry")) == mine for r in rows):
        me = next((r for r in res if str(r.get("entry")) == mine), None)
        if me:
            rows = rows[:-1] + [me]
    W, H = board.width, board.height
    hist, e = d["history"], d["entry"]
    pts = int(hist.get("points", 0) or 0) - int(hist.get("event_transfers_cost", 0) or 0)
    head = render.canvas(W, H)
    # live: the gameweek goes green, as live things do on the board, with a live dot at the column's
    # edge. (The word LIVE beside it overlapped "GW12" from gameweek 10 on: 29 dots hold one or the other.)
    text(head, 1, 0, "GW%d" % d["gw"], "label", c("LIVE") if d["live"] else c("QUIET"))
    if d["live"]:
        box(head, 26, 1, 28, 3, c("LIVE"))
    p = str(pts)
    text(head, 1, 9, p, "display_xl" if design.font("display_xl").width(p) <= 29 else "display", c("INK"))
    rank = hist.get("overall_rank") or e.get("summary_overall_rank")
    if rank:
        prev = d.get("prev_rank")
        moved = 0
        try:
            moved = (1 if int(rank) < int(prev) else -1 if int(rank) > int(prev) else 0) if prev else 0
        except (TypeError, ValueError):
            moved = 0
        room = 29 - (6 if moved else 0)                    # the live rank arrow (strategy step 3.3)
        sr = short_rank(rank)
        sr = ("RANK " + sr) if design.font("label").width("RANK " + sr) <= room else ("#" + sr.replace(".00M", "M"))
        if design.font("label").width(sr) > room and sr.endswith("M"):
            sr = "#%.1fM" % (int(rank) / 1e6)
        x = text(head, 1, 26, design.fit(sr, "label", room), "label", c("QUIET"))
        if moved:
            from .tables import arrow
            arrow(head, x + 1, 27, moved)
    box(head, 31, 1, 31, 29, c("RULE"))
    name = ((data.get("league") or {}).get("name") or "LEAGUE").upper()
    design.font("label").draw(head, (35, 0), design.fit(name, "label", W - 37), c("QUIET"))
    x0 = 33
    bw = W - x0
    body = render.canvas(bw, max(ROW, len(rows) * ROW))
    for i, r in enumerate(rows):
        y = i * ROW
        me = str(r.get("entry")) == mine
        ink = c("YOU") if me else c("INK")
        text_right(body, 8, y, str(r.get("rank", "")), "data", c("YOU") if me else c("QUIET"))
        nm = ((r.get("player_name") if board.cfg.get("showManagers") else r.get("entry_name")) or "").upper()
        total = str(r.get("total", ""))
        tw = design.font("data_bold").width(total)
        text(body, 11, y, design.fit(nm, "data", bw - 11 - tw - 10), "data", ink)
        text_right(body, bw - 6, y, total, "data_bold", ink)
        rk, last = r.get("rank") or 0, r.get("last_rank") or 0
        if last and rk != last:
            box(body, bw - 4, y + 2, bw - 2, y + 4, c("LIVE") if rk < last else c("AGAINST"))
    per = 3
    if body.height <= per * ROW:
        img = head.copy()
        img.paste(body, (x0, 8))
        return Static(img, max(4.0, board.scroll_pause * 1.6))
    stops = pages(body.height, per * ROW)
    n = len(stops)

    def overlay(img, idx):
        box(img, x0, 31, W - 1, 31, (0, 0, 0))
        nseg = n
        w = max(1, (bw - 2 * (nseg - 1)) // nseg)
        for k in range(nseg):
            xs = x0 + 1 + k * (w + 2)
            box(img, xs, 31, xs + w - 1, 31, c("QUIET") if k == min(idx, n - 1) else c("RULE"))
    return StopGo(body, stops, board.table_delay, board.scroll_pause, "y", box=(x0, 8, bw, per * ROW - 1),
                  base=head, overlay=overlay)


# ------------------------------------------------------------------ stocks
def stock_card(board, label: str, q: dict) -> Image.Image:
    W, H = board.width, board.height
    img = render.canvas(W, H)
    change = q["price"] - q["prev"]
    pct = (change / q["prev"] * 100) if q["prev"] else 0
    up = change >= 0
    col = c("LIVE") if up else c("AGAINST")
    design.label(img, label.upper(), "%+.2f%%" % pct, col)
    price = "{:,.2f}".format(q["price"]) if q["price"] < 1000 else "{:,.0f}".format(q["price"])
    spark_x0 = W - 44
    role = "display_xl" if design.font("display_xl").width(price) <= spark_x0 - 4 else "display"
    text(img, 1, 9 if role == "display_xl" else 10, price, role, c("INK"))
    text(img, 1, 26, "%+.1f TODAY" % change, "label", c("QUIET"))
    closes = q["closes"]
    if len(closes) >= 2:
        x0, x1, y0, y1 = spark_x0, W - 2, 9, 29
        lo, hi = min(closes + [q["prev"]]), max(closes + [q["prev"]])
        span = (hi - lo) or 1
        yprev = int(round(y1 - (q["prev"] - lo) / span * (y1 - y0)))
        for px in range(x0, x1 + 1, 3):
            img.putpixel((px, yprev), c("RULE"))
        d = ImageDraw.Draw(img)
        n = len(closes)
        pts = [(x0 + (x1 - x0) * i / (n - 1), y1 - (cv - lo) / span * (y1 - y0)) for i, cv in enumerate(closes)]
        d.line([(int(x), int(y)) for x, y in pts], fill=col)
    return img


# ------------------------------------------------------------------ news
def news_scenes(board, heads: List[str]) -> List[Scene]:
    """Each headline as up to three still lines of bold text; longer ones page.
    The Rail counts the pages."""
    W, H = board.width, board.height
    fb = design.font("data_bold")
    pages_: List[List[str]] = []
    for h in heads:
        words, lines, cur = h.upper().split(), [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if fb.width(trial) <= W - 2:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = design.fit(w, "data_bold", W - 2)
        if cur:
            lines.append(cur)
        for k in range(0, len(lines), 3):
            pages_.append(lines[k:k + 3])
    out: List[Scene] = []
    n = len(pages_)
    title = (board.lg.short + " NEWS").upper()
    for i, pg in enumerate(pages_):
        img = render.canvas(W, H)
        design.label(img, title, "%d/%d" % (i + 1, n) if n > 1 else "")
        for k, ln in enumerate(pg):
            text(img, 1, 7 + k * 8, ln, "data_bold", c("INK"))      # a clear row above the Rail (P1.2)
        if n > 1:
            design.rail_pages(img, n, i)
        words = sum(len(ln.split()) for ln in pg)
        out.append(Static(img, max(3.5, min(9.0, 1.5 + words * 0.45))))
    return out


# ------------------------------------------------------------------ FPL live (strategy step 3.3)
def fpl_captain(board, d: dict):
    """Your captain this gameweek: points so far, or a warning when he's blanked."""
    cap = next((r for r in d["rows"] if r["captain"]), None)
    if cap is None:
        return None
    W, H = board.width, board.height
    img = render.canvas(W, H)
    mult = cap["mult"] or 2
    design.label(img, "GW%d  CAPTAIN" % d["gw"], "x%d" % mult if mult > 2 else "", c("YOU"))
    name = cap["name"]
    role = next((r for r in ("display", "data_bold") if design.font(r).width(name) <= W - 40), "data_bold")
    text(img, 1, 9 if role == "display" else 12, design.fit(name, role, W - 40), role, c("YOU"))
    pts = str(cap["points"])
    text_right(img, W - 2, 9, pts, "display", c("INK"))
    if cap["done"] and cap["base"] <= 2:
        line, col = ("BLANKED" if cap["minutes"] else "DIDN'T PLAY"), c("AGAINST")
    elif cap["done"]:
        line, col = "DONE: %d x %d" % (cap["base"], mult), c("QUIET")
    elif cap["minutes"]:
        line, col = "PLAYING NOW", c("LIVE")
    else:
        line, col = "STILL TO PLAY", c("QUIET")
    text(img, 1, 24, line, "label", col)
    text_right(img, W - 2, 24, "PTS", "label", c("QUIET"))
    return Static(img, max(4.0, board.board_delay / 2))


def fpl_deadline(board, d: dict, dl):
    """The deadline counting down, with a captain reminder."""
    from .scenes import Live
    gw, when = dl
    W, H = board.width, board.height
    cap = next((r["name"] for r in d["rows"] if r["captain"]), "")
    local = board.ctx.clock.local(when)

    def draw(t):
        img = render.canvas(W, H)
        left = max(0, int((when - board.ctx.clock.now()).total_seconds() - t))
        hrs, mins = left // 3600, (left % 3600) // 60
        s = ("%dD %02dH" % (hrs // 24, hrs % 24)) if hrs >= 24 else ("%dH %02dM" % (hrs, mins) if hrs else
                                                                        "%dM %02dS" % (mins, left % 60))
        design.label(img, "GW%s DEADLINE" % gw, local.strftime("%a %H:%M").upper(),
                      c("AGAINST") if left < 3 * 3600 else c("QUIET"))
        text_centre(img, 0, W - 1, 9, s, "display", c("AGAINST") if left < 3 * 3600 else c("INK"))
        if cap:
            text_centre(img, 0, W - 1, 24, design.fit("CAPTAIN: %s?" % cap, "label", W - 4), "label", c("YOU"))
        return img
    return Live(draw, max(5.0, board.board_delay / 2), 1.0)
