# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Clock and custom-text boards."""
from __future__ import annotations

import re
from datetime import date
from typing import List

from .. import datefmt
from .. import fonts, render, style
from ..scenes import HScroll, Live, Scene, Static, TextScroll
from .base import Board


class ClockBoard(Board):
    kind = "clock"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.h24 = bool(cfg.get("enable24Hour", True))
        self.show_date = bool(cfg.get("showDate", True))
        self.color = tuple(cfg.get("color", render.WHITE))
        self.style = str(cfg.get("style", "classic")).lower()     # classic | nextUp

    def draw(self, _elapsed=0.0):
        W, H = self.width, self.height
        now = self.ctx.clock.now()
        img = render.canvas(W, H)
        t = now.strftime("%H:%M") if self.h24 else now.strftime("%I:%M").lstrip("0")
        big = fonts.fit(t, W - 4, ("10x20", "9x18B", "7x13B"))
        small = fonts.font("5x7")
        if self.show_date:
            y = max(0, (H - big.height - small.height - 2) // 2)
            render.text_centered(img, y, t, big, self.color)
            if not self.h24:
                small.draw(img, (W // 2 + big.width(t) // 2 + 2, y + 2), now.strftime("%p"), render.GREY)
            render.text_centered(img, y + big.height + 2, datefmt.wdm(now, weekday="%A", month="%B").upper(), small, render.GREY)
        else:
            render.text_centered(img, (H - big.height) // 2, t, big, self.color)
        return img

    # ---- redesign: clock + "next up" fixtures ticker
    def _fixtures(self):
        parts = []
        for cd in getattr(self.ctx, "countdowns", []) or []:
            try:
                nxt = cd._next()
            except Exception:
                nxt = None
            if not nxt:
                continue
            g, _key, _lg = nxt
            if not g.start:
                continue
            home = (g.home.short_name or g.home.abbr).upper()
            away = (g.away.short_name or g.away.abbr).upper()
            local = self.ctx.clock.local(g.start)
            today = self.ctx.clock.now().date()
            d = (local.date() - today).days
            day = "TODAY" if d == 0 else ("TOMORROW" if d == 1 else local.strftime("%a %d").upper())
            ko = local.strftime("%H:%M") if self.h24 else local.strftime("%I:%M%p").lstrip("0").lower()
            if g.state == "in":
                day, ko = "LIVE", ""
            parts.append((g.start, "%s V %s" % (home, away), (day + " " + ko).strip()))
        parts.sort(key=lambda p: p[0])
        return [(a, b) for _, a, b in parts]

    def _ticker(self, fixtures, h: int, rain: str = ""):
        f = style.data_font()
        segs = [(rain, render.BLUE), ("·", style.LINE)] if rain else []
        for name, when in fixtures:
            segs += [(name, render.WHITE), (when, style.AMBER), ("·", style.LINE)]
        return render.text_strip(segs, f, h, gap=6)

    def draw_next_up(self, elapsed: float, strip) -> "render.Image.Image":
        W, H = self.width, self.height
        now = self.ctx.clock.now()
        img = render.canvas(W, H)
        big = style.role("clock")
        hh = now.strftime("%H") if self.h24 else now.strftime("%I").lstrip("0")
        cy = max(0, (20 - big.height) // 2 + (1 if big.height >= 18 else 0))
        x = big.draw(img, (2, cy), hh, self.color) + 1
        colon_col = self.color if now.second % 2 == 0 else style.LINE
        x = big.draw(img, (x, cy), ":", colon_col) + 1
        x = big.draw(img, (x, cy), now.strftime("%M"), self.color)
        fs = style.data_font()
        dx = max(x + 6, 60)
        fs.draw(img, (dx, 2), now.strftime("%A").upper(), render.GREY)
        style.bold_font().draw(img, (dx, 11), datefmt.dm(now).upper(), render.WHITE)
        # bottom third: NEXT tag + fixtures ticker
        img.paste(style.AMBER, (0, 21, 21, H))
        style.label_font().draw(img, (3, 23), "NEXT", render.BLACK)
        bx, bw, bh = 24, W - 24, H - 21
        if strip is not None:
            L = strip.width + 24
            off = int(elapsed / max(0.005, self.scroll_delay)) % L - bw
            win = render.canvas(bw, bh)
            win.paste(strip, (-off, (bh - strip.height) // 2))
            if off > L - bw:   # wrap round so there is never a long gap
                win.paste(strip, (-off + L, (bh - strip.height) // 2))
            img.paste(win, (bx, 21))
        return img

    def _rain(self):
        wx = getattr(self.ctx, "weather", None)
        if wx is None or not self.cfg.get("rainWarning", True):
            return ""
        try:
            return wx.rain_soon()
        except Exception:
            return ""

    def scenes(self) -> List[Scene]:
        from .. import design
        from .. import premium
        tall = premium.module("tall")
        if (tall is not None and tall.on(self.ctx)):                            # 128x64: the clock full height
            return [tall.clock_scene(self)]
        if design.floodlight() and self.width >= 128:
            from ..everyday import clock_scene
            return [clock_scene(self)]
        from .. import compact
        if compact.on(self.width):                       # one 64x32 panel
            from ..everyday import _next_games
            items = [x for x in _next_games(self.ctx) if not x[0].live]
            return [Live(lambda t: compact.clock_card(self.ctx, items, self.width, self.height, self.h24),
                         self.board_delay, 1.0)]
        if self.style == "nextup" and self.width >= 96:
            fixtures = self._fixtures()
            rain = self._rain()
            if fixtures or rain:
                strip = self._ticker(fixtures, self.height - 21, rain)
                one_pass = (strip.width + self.width) * self.scroll_delay
                dur = max(self.board_delay, one_pass)
                return [Live(lambda t: self.draw_next_up(t, strip), dur, self.scroll_delay)]
        return [Live(self.draw, self.board_delay, 1.0)]


_UNTIL = re.compile(r"\{\{\s*daysUntil\s+\"?(\d{4}-\d{2}-\d{2})\"?\s*\}\}")


class TextBoard(Board):
    """Custom text. Supports {{ daysUntil "2026-12-25" }} for countdowns."""
    kind = "text"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.text = str(cfg.get("text", ""))
        c = cfg.get("textColor") or {}
        self.color = (int(c.get("red", 255)), int(c.get("green", 255)), int(c.get("blue", 255)))
        self.font = str(cfg.get("font", "9x18B"))
        self.style = str(cfg.get("style", "classic")).lower()     # classic | static
        self.sparkles = bool(cfg.get("sparkles", True))

    def _expand(self, text: str) -> str:
        today = self.ctx.clock.now().date()

        def repl(m):
            target = date.fromisoformat(m.group(1))
            return str(max(0, (target - today).days))

        return _UNTIL.sub(repl, text)

    # sparkle positions round the edge (x, y)
    _SPARKS = [(6, 3), (20, 28), (40, 1), (88, 29), (104, 2), (121, 27), (3, 16), (124, 13), (62, 29), (75, 2)]

    def _static(self, text: str) -> Scene:
        """Redesign: the message split onto two still, centred lines ("|" sets
        the break), first line white, second in textColor, slow sparkles."""
        import math
        W, H = self.width, self.height
        if "|" in text:
            lines = [p.strip() for p in text.split("|", 1)]
        else:
            words, best = text.split(), None
            for i in range(1, len(words)):   # most even split
                a, b = " ".join(words[:i]), " ".join(words[i:])
                if best is None or abs(len(a) - len(b)) < abs(len(best[0]) - len(best[1])):
                    best = (a, b)
            lines = list(best) if best and len(text) > 14 else [text]
        lines = [l.upper() for l in lines]
        f = None
        for name in ("7x13B", "6x10", "5x7", "4x6"):
            cand = fonts.font(name)
            if all(cand.width(l) <= W - 6 for l in lines) and cand.height * len(lines) + 3 <= H - 4:
                f = cand
                break
        f = f or fonts.font("4x6")
        gap = 3
        total = f.height * len(lines) + gap * (len(lines) - 1)
        base = render.canvas(W, H)
        y = (H - total) // 2
        cols = [render.WHITE, self.color] if len(lines) > 1 else [self.color]
        for l, c in zip(lines, cols):
            render.text_centered(base, y, style.clip(l, f, W - 2), f, c)
            y += f.height + gap
        if not self.sparkles:
            return Static(base, self.board_delay)

        def draw(t):
            img = base.copy()
            px = img.load()
            for i, (x, y) in enumerate(self._SPARKS):
                if x >= W or y >= H:
                    continue
                v = max(0.0, math.sin(t * 1.7 + i * 2.3))
                if v < 0.15:
                    continue
                if v > 0.8:
                    k = int(255 * v * 0.5)
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        if 0 <= x + dx < W and 0 <= y + dy < H and px[x + dx, y + dy] == (0, 0, 0):
                            px[x + dx, y + dy] = (k, k, k)
                if px[x, y] == (0, 0, 0):
                    px[x, y] = (int(255 * v),) * 3
            return img

        return Live(draw, self.board_delay, 0.1)

    def scenes(self) -> List[Scene]:
        text = self._expand(self.text)
        if not text:
            return []
        if self.style == "static":
            return [self._static(text)]
        f = fonts.font(self.font)
        strip = render.text_strip([(text, self.color)], f, self.height)
        if self.scroll_mode:
            return [HScroll(strip, self.scroll_delay)]
        return [TextScroll(strip, self.scroll_delay, self.board_delay)]


def message_scene(W: int, H: int, text: str, seconds: float) -> Scene:
    """A message sent from the control page: still and centred on one or two lines
    (with "|" or an even split), sparkles round the edge; scrolls if it's long."""
    import math
    words = text.split()
    if "|" in text:
        lines = [p.strip() for p in text.split("|", 1)]
    elif len(text) > 14 and len(words) > 1:
        best = None
        for i in range(1, len(words)):
            a, b = " ".join(words[:i]), " ".join(words[i:])
            if best is None or abs(len(a) - len(b)) < abs(len(best[0]) - len(best[1])):
                best = (a, b)
        lines = list(best)
    else:
        lines = [text]
    lines = [l.upper() for l in lines]
    f = None
    for name in ("7x13B", "bold", "data"):
        cand = fonts.font(name) if name == "7x13B" else style.role(name)
        if all(cand.width(l) <= W - 6 for l in lines) and cand.height * len(lines) + 3 <= H - 2:
            f = cand
            break
    if f is None:          # too long to stand still: scroll it, big
        big = fonts.font("9x18B")
        strip = render.text_strip([(text.upper(), render.CYAN)], big, H)
        sc = HScroll(strip, 0.03)
        return sc
    base = render.canvas(W, H)
    gap = 3
    total = f.height * len(lines) + gap * (len(lines) - 1)
    y = (H - total) // 2
    for l, c in zip(lines, [render.WHITE, render.CYAN] if len(lines) > 1 else [render.CYAN]):
        render.text_centered(base, y, l, f, c)
        y += f.height + gap
    sparks = [(4, 3), (20, 28), (40, 1), (88, 29), (104, 2), (122, 27), (2, 16), (125, 13), (62, 30), (75, 1)]

    def draw(t):
        img = base.copy()
        px = img.load()
        for i, (x, yy) in enumerate(sparks):
            if x >= W or yy >= H:
                continue
            v = max(0.0, math.sin(t * 2.2 + i * 2.3))
            if v > 0.15 and px[x, yy] == (0, 0, 0):
                px[x, yy] = (int(255 * v),) * 3
        return img

    return Live(draw, seconds, 0.1)
