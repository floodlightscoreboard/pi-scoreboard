# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Cricket's pictures (W27, 27 Dec 2026), drawn for 128 by 32: the live board, the chase, the old scoreboard at the far end of
the ground with its tins turning over, today's match and the result. What they show comes from cricket.py."""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from typing import List, Tuple

from PIL import Image

from . import design, premium, render
from .cricket import Ball, Batter, Innings, Match, Side
from .design import box, c, ident, text, text_centre, text_right

W, H = 128, 32
Tins = Tuple[str, str, str, str, str, str, str]      # total, wickets, the two batters' runs, overs, and the batters' numbers


def wide(s: str, role: str) -> int:
    return design.font(role).width(s)


def new() -> Image.Image:
    return render.canvas(W, H).convert("RGB")


def colour(side: Side):
    """The side's own colour, bright enough for the panel."""
    v = render.hex_color(side.color, None)
    return render.brighten(v, 110) if v else ident("KIT_PLAIN")


@lru_cache(maxsize=64)
def _flag(name: str, w: int, h: int):
    flags = premium.module("flags")
    im = flags.flag(name, w, h) if flags is not None else None
    return im.convert("RGB") if im is not None else None


def badge(img, side: Side, x: int, y: int, w: int = 11, h: int = 7) -> int:
    """A country's flag (with Premium), else the side's colour in stripes. Where the name goes after it."""
    im = _flag(side.name, w, h) if side.national else None
    if im is not None:
        img.paste(im, (x, y))
    else:
        col = colour(side)
        for i in range((w + 1) // 2):
            box(img, x + i * 2, y, min(x + w - 1, x + i * 2 + 1), y + h - 1, col if i % 2 == 0 else ident("KIT_WHITE"))
    return x + w + 2


# ================================================================== the live board
MARKS = {"4": "CRICKET_FOUR", "6": None, "W": None}


def this_over(img, x: int, y: int, m: Match, room: int = 57) -> None:
    """This over, a mark a ball: a dot, the runs, 4 in blue, 6 in gold, W in red; the ones still to come are grey."""
    balls = m.this_over[-9:]
    n = max(5 if m.form == "hundred" else 6, len(balls))
    step = min(9, room // n)
    for i in range(n):
        at = x + i * step
        if i >= len(balls):
            box(img, at + 3, y + 3, at + 4, y + 4, ident("BALL_TO_COME"))
            continue
        b = balls[i].label
        if b == ".":
            box(img, at + 3, y + 3, at + 4, y + 4, c("QUIET"))
        elif b in ("WD", "NB"):
            text_centre(img, at, at + step - 2, y + 1, b, "label", c("QUIET"))
        else:
            col = ident("CRICKET_FOUR") if b == "4" else c("HONOUR") if b == "6" else c("AGAINST") if b == "W" else c("INK")
            text_centre(img, at, at + 7, y, b, "data_bold", col)


def _head(m: Match) -> Tuple[str, str, int]:
    """The total, the letters it's in, and how wide the left side needs to be."""
    total = m.now.total
    role = "display_xl" if wide(total, "display_xl") <= 63 else "display"
    return total, role, max(52, wide(total, role) + 2)


def _left(img, m: Match, t: float, room: int) -> None:
    total, role, _ = _head(m)
    side = m.sides[m.bat]
    x = badge(img, side, 1, 0)
    text(img, x, 0, side.label(room - x, "data"), "data", c("QUIET"))
    text(img, 0 if role == "display_xl" else 1, 9 if role == "display_xl" else 10, total, role, c("INK"))
    behind = m.behind().replace(" BY", "")
    if behind and int(t / 4) % 2:
        text(img, 1, 25, behind, "data", c("QUIET"))
    else:
        text(img, 1, 25, m.overs, "data_bold", c("INK"))
        at, word = 1 + wide(m.overs, "data_bold") + 4, "BALLS" if m.form == "hundred" else "OVERS"
        text(img, at, 25, word if at + wide(word, "data") <= room + 1 else "OV", "data", c("QUIET"))


def _name(s: str, room: int, bold: bool) -> Tuple[str, str]:
    """A player's name in the letters that fit: bold, plain, then cut short (LAWREN), as the board at a ground would."""
    if bold and wide(s, "data_bold") <= room:
        return s, "data_bold"
    while s and wide(s, "data") > room:
        s = s[:-1].rstrip(" -'")
    return s, "data"


def live(m: Match, t: float = 0.0, back: str = "") -> Image.Image:
    """The total and the overs, both batters (the arrow is on the one facing), the bowler, and this over ball by ball."""
    img = new()
    _, _, room = _head(m)
    _left(img, m, t, room)
    x = room + 5
    box(img, x - 3, 0, x - 3, H - 1, c("RULE"))
    for j, b in enumerate(m.batters[:2]):
        y = j * 8
        if b.facing:
            for q in range(3):
                box(img, x - 1 + q, y + 1 + q, x - 1 + q, y + 5 - q, c("LIVE"))
        name, role = _name(b.name, 126 - max(13, wide(str(b.runs), "data_bold")) - 3 - (x + 4), b.facing)
        text(img, x + 4, y, name, role, c("INK"))
        text_right(img, 126, y, str(b.runs), "data_bold", c("INK"))
    if m.bowler:
        name, role = _name(m.bowler, 126 - wide(m.figures, "data") - 3 - (x + 4), False)
        text(img, x + 4, 16, name, role, c("QUIET"))
        text_right(img, 126, 16, m.figures, "data", c("QUIET"))
    if not m.batters:                                       # only the list to go on: how the other side did
        _other(img, m, x + 4)
    if m.word:
        say = "BACK " + back if back and int(t / 3) % 2 else m.word
        role = "data_bold" if wide(say, "data_bold") <= 126 - x - 3 else "data"
        text(img, x + 4, 24, design.fit(say, role, 126 - x - 3), role, c("HONOUR"))
    elif m.fresh and m.batters:
        this_over(img, x + 2, 24, m, 126 - x)
    return img


def _other(img, m: Match, x: int) -> None:
    other = m.sides[1 - m.bat]
    did = " & ".join(i.total for i in m.innings if i.side != m.bat)
    text(img, x, 2, other.label(126 - x, "data"), "data", c("QUIET"))
    text(img, x, 11, did or "TO BAT", "data_bold" if wide(did, "data_bold") <= 126 - x else "data", c("INK"))


def rate(m: Match) -> Tuple[str, str]:
    if m.left <= 0:
        return "", ""
    if m.form == "hundred":
        return "%.2f" % (m.need / m.left), "A BALL"
    return "%.2f" % (m.need * m.bpo / m.left), "AN OVER"


def chase(m: Match, t: float = 0.0) -> Image.Image:
    """What they need, and from how many."""
    img = new()
    side = m.sides[m.bat]
    x = badge(img, side, 1, 0)
    text(img, x, 0, side.label(64 - x, "data"), "data", c("QUIET"))
    text(img, 1, 8, m.now.total, "display", c("INK"))
    if m.now.overs or m.now.balls:
        text_right(img, 63, 10, m.overs, "data", c("QUIET"))
    if m.word:
        text(img, 1, 24, design.fit(m.word, "data_bold", 62), "data_bold", c("HONOUR"))
    elif m.fresh:
        this_over(img, -1, 24, m, 64)
    x = 70
    box(img, x - 4, 0, x - 4, H - 1, c("RULE"))
    text(img, x, 0, "NEED", "data_bold", c("QUIET"))
    need = str(m.need)
    role = "display_xl" if wide(need, "display_xl") <= 28 else "display"
    text(img, x, 9 if role == "display_xl" else 10, need, role, c("YOU"))
    if m.left:
        at = x + wide(need, role) + 4
        text(img, at, 9, "FROM", "label", c("QUIET"))
        text(img, at, 16, str(m.left), "data_bold", c("INK"))
        per, what = rate(m)
        text(img, x, 25, per, "data_bold", c("INK"))
        text(img, x + wide(per, "data_bold") + 4, 27, what, "label", c("QUIET"))
    else:
        text(img, x, 25, "TO WIN", "data", c("QUIET"))
    return img


# ================================================================== the old scoreboard
def tins(m: Match) -> Tins:
    """What the old scoreboard says now."""
    b = (m.batters + [None, None])[:2]
    runs = [str(x.runs) if x else "" for x in b]
    nos = [str(x.pos) if x and x.pos else "" for x in b]
    return (str(m.now.runs), str(min(9, m.now.wkts)) if m.now.wkts < 10 else "10", runs[0], runs[1], str(int(m.now.overs)), nos[0], nos[1])


@lru_cache(maxsize=128)
def _plate(ch: str, w: int, h: int, role: str) -> Image.Image:
    f = Image.new("RGB", (w, h), ident("TIN_PLATE"))
    box(f, 0, 0, w - 1, 0, ident("TIN_EDGE"))
    if ch != " ":
        g = Image.new("RGB", (w + 8, 24), (0, 0, 0))
        text(g, 4, 4, ch, role, ident("TIN_NUMBER"))
        g = g.crop(g.convert("L").getbbox() or (0, 0, 1, 1))
        f.paste(g, ((w - g.width) // 2, (h - g.height) // 2 + (1 if h > 12 else 0)), g.convert("L").point(lambda v: 255 if v > 8 else 0))
    return f


def old_board(was: Tins, now: Tins, t: float = 9.0) -> Image.Image:
    """White numbers on black tins. The ones that have changed since it last came round turn over, one after another."""
    img = Image.new("RGB", (W, H), ident("TIN_BOARD"))
    step = [0]

    def row(x: int, y: int, a: str, b: str, n: int, w: int, h: int, role: str) -> None:
        a, b = a.rjust(n)[-n:], b.rjust(n)[-n:]
        for i in range(n):
            at, u = x + i * (w + 1), 1.0
            if a[i] != b[i]:
                u = max(0.0, min(1.0, (t - step[0] * 0.13) / 0.34))
                step[0] += 1
            f = _plate(a[i] if u < 0.5 else b[i], w, h, role)
            q = max(1, int(h * abs(1 - 2 * u)))
            box(img, at, y, at + w - 1, y + h - 1, ident("TIN_GAP"))
            img.paste(f.resize((w, q), Image.BOX) if q < h else f, (at, y + (h - q) // 2))

    lab = ident("TIN_LABEL")
    text_centre(img, 1, 28, 1, ("BAT " + now[5]).strip(), "label", lab)
    row(1, 9, was[2], now[2], 3, 8, 14, "display")
    text_centre(img, 98, 126, 1, ("BAT " + now[6]).strip(), "label", lab)
    row(100, 9, was[3], now[3], 3, 8, 14, "display")
    text_centre(img, 33, 75, 1, "TOTAL", "label", lab)
    row(33, 8, was[0], now[0], 3, 13, 20, "display_xl")
    text_centre(img, 79, 96, 0, "WKTS", "label", lab)
    n = max(len(was[1]), len(now[1]))
    row(84 if n < 2 else 80, 6, was[1], now[1], n, 8, 9, "data_bold")
    text_centre(img, 79, 96, 17, "OVER", "label", lab)
    long = len(now[4]) > 2
    row(76 if long else 80, 23, was[4], now[4], 3 if long else 2, 7 if long else 8, 9, "data_bold")
    return img


# ================================================================== before and after
def _where(m: Match, room: int) -> str:
    """2ND TEST · LORD'S, or just the match when the ground doesn't fit too."""
    both = " · ".join(x for x in (m.title, m.venue) if x)
    return both if wide(both, "label") <= room else design.fit(m.title or m.venue, "label", room)


def coming(m: Match, at: datetime, day: str, clock: str) -> Image.Image:
    """Today's match: who, where and when."""
    img = new()
    design.label(img, _where(m, 124 - wide(day, "label")), day, right_col=c("INK"))
    role = "display_xl" if len(clock) <= 5 and wide(clock, "display_xl") <= 58 else "display"
    w = wide(clock, role)
    for y, s in ((9, m.sides[0]), (20, m.sides[1])):
        x = badge(img, s, 1, y)
        room = 126 - w - 4 - x
        role_ = "data_bold" if s.label(room, "data_bold") == s.title else "data"
        text(img, x + 1, y, s.label(room, role_), role_, c("INK"))
    text_right(img, 126, 12, clock, role, c("YOU"))
    return img


def result(m: Match, mine: int = -1) -> Image.Image:
    """How it finished."""
    img = new()
    design.label(img, _where(m, 92), "RESULT")
    for i, s in enumerate(m.sides):
        y = 8 + i * 9
        did = " & ".join(x.total for x in m.innings if x.side == i)
        won = m.winner == i
        role = "data_bold" if won and wide(did, "data_bold") < 70 else "data"
        text_right(img, 126, y, did, role, c("INK") if won or m.winner < 0 else c("QUIET"))
        x = badge(img, s, 1, y)
        room = 126 - wide(did, role) - 4 - x
        r = "data_bold" if won and s.label(room, "data_bold") in (s.title,) else "data"
        text(img, x + 1, y, s.label(room, r), r, c("INK") if won or m.winner < 0 else c("QUIET"))
    say = m.result()
    if m.winner >= 0 and wide(m.sides[m.winner].title + " " + say, "data") <= 124:
        say = m.sides[m.winner].title + " " + say
    text(img, 1, 25, design.fit(say, "data", 126), "data", c("YOU") if mine >= 0 and m.winner == mine else c("HONOUR"))
    return img


def strip(m: Match) -> list:
    """The same for a small panel, as words to scroll."""
    out = []
    for i, s in enumerate(m.sides):
        did = " & ".join(x.total for x in m.innings if x.side == i)
        out.append((s.title, render.WHITE))
        if did:
            out.append((did, render.GREEN if m.live and m.bat == i else render.GREY))
    tail = m.word or (("NEED %d FROM %d" % (m.need, m.left) if m.chasing and m.left else m.behind()) if m.live else m.result())
    return out + ([(tail, render.GREY)] if tail else [])


# ================================================================== made-up matches: test card T15, and the pictures on the phone
def _over(m: Match, over: int, said: str, batter: str = "HART", bowler: str = "REID") -> List[Ball]:
    return [Ball(len(m.innings) * 100000 + over * 100 + i + 1, over, s, innings=len(m.innings), batter=batter, bowler=bowler, overs=over - 1 + (i + 1) / 10.0)
            for i, s in enumerate(said)]


def sample_match(which: str = "county") -> Match:
    """Harbour and Ironside, or two countries, with players nobody has heard of."""
    if which == "test":
        sides = [Side("1", "England", "ENG", "0673c1", True), Side("2", "Australia", "AUS", "f3f702", True)]
        m = Match("s3", "s", "Australia tour of England", "3RD TEST", "test", "LORD'S", state="in", day=1, sides=sides)
        m.innings = [Innings(0, 315, 6, 90.0)]
        m.batters, m.bowler, m.figures = [Batter("HART", 104, 171, 4, True), Batter("COLE", 21, 40, 8)], "REID", "3-61"
        return m
    sides = [Side("9001", "Harbour", "HARB", "1d6fd8"), Side("9002", "Ironside", "IRON", "c8322e")]
    if which == "t20":
        m = Match("s2", "s", "Coast T20", "QUARTER-FINAL", "t20", "THE QUAY", state="in", sides=sides[::-1], limit=120, left=14)
        m.innings = [Innings(0, 177, 6, 20.0), Innings(1, 155, 4, 17.4, target=178)]
        m.batters, m.bowler, m.figures = [Batter("HART", 62, 38, 3, True), Batter("WARD", 0, 0, 6)], "MARSH", "1-34"
        m.balls = _over(m, 18, "1.4W")
        return m
    m = Match("s1", "s", "Coast Championship", "7TH MATCH", "fc", "THE QUAY", state="in", day=1, sides=sides)
    m.innings = [Innings(0, 245, 6, 62.3)]
    m.batters, m.bowler, m.figures = [Batter("HART", 84, 120, 5, True), Batter("COLE", 12, 30, 7)], "REID", "2-61"
    m.balls = _over(m, 63, ".41")
    return m


def samples(ctx) -> list:
    """The free board's pages, one after another."""
    from .scenes import Live, Static
    a, b = sample_match(), sample_match("t20")
    was, now = ("241", "5", "80", "12", "61", "5", "7"), tins(a)
    return [Static(live(a), 4.0), Live(lambda t: old_board(was, now, t - 0.8), 4.5, 0.06), Static(live(b), 3.0), Static(chase(b), 4.0)]
