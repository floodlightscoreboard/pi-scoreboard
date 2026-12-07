# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Stock / index ticker using Yahoo Finance's public chart endpoint (unofficial)."""
from __future__ import annotations

from typing import List, Optional

from PIL import ImageDraw

from .. import fonts, render, style
from ..config import duration
from ..scenes import HScroll, Scene, Static, StopGo
from .base import Board

CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"

ALIASES = {
    "S&P500": ("^GSPC", "S&P 500"), "^GSPC": ("^GSPC", "S&P 500"),
    "NASDAQ": ("^IXIC", "NASDAQ"), "^IXIC": ("^IXIC", "NASDAQ"),
    "DOW": ("^DJI", "DOW"), "^DJI": ("^DJI", "DOW"),
    "FTSE": ("^FTSE", "FTSE 100"), "^FTSE": ("^FTSE", "FTSE 100"),
    "FTSE250": ("^FTMC", "FTSE 250"),
}


class StocksBoard(Board):
    kind = "stocks"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.ttl = duration(cfg.get("updateInterval"), 300)
        seen, self.symbols = set(), []
        for s in cfg.get("symbols") or []:
            sym, label = ALIASES.get(str(s).upper(), (str(s).upper(), str(s).upper()))
            if sym not in seen:  # "S&P500" and "^GSPC" are the same thing
                seen.add(sym)
                self.symbols.append((sym, label))

    def _quote(self, sym: str) -> Optional[dict]:
        data = self.ctx.http.get_json(CHART.format(sym=sym), ttl=self.ttl,
                                      params={"range": "1d", "interval": "5m"}) or {}
        try:
            res = data["chart"]["result"][0]
            meta = res["meta"]
            price = float(meta["regularMarketPrice"])
            prev = float(meta.get("chartPreviousClose") or meta.get("previousClose") or price)
            closes = [c for c in ((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
                      if c is not None]
            return {"price": price, "prev": prev, "closes": closes}
        except (KeyError, IndexError, TypeError, ValueError):
            return None

    def active(self) -> bool:
        if not super().active():
            return False
        from .base import rotation_opt
        if rotation_opt(self.ctx, "stocksMarketHours"):
            now = self.ctx.clock.now()
            return now.weekday() < 5 and 8 <= now.hour < 21           # weekdays, while markets are open
        return True

    def prefetch(self):
        for sym, _ in self.symbols:
            self._quote(sym)

    def _tile(self, label: str, q: dict):
        W, H = self.width, self.height
        img = render.canvas(W, H)
        change = q["price"] - q["prev"]
        pct = (change / q["prev"] * 100) if q["prev"] else 0
        col = render.GREEN if change >= 0 else render.RED
        f1, f2 = fonts.font("6x10"), fonts.font("7x13B")
        chg = "%+.2f (%+.2f%%)" % (change, pct)
        f3 = fonts.font("5x7") if fonts.font("5x7").width(chg) <= W // 2 + 2 else fonts.font("4x6")
        if f3.width(chg) > W - 2:
            chg = "%+.2f%%" % pct                     # a narrow panel: the percentage only (P1.2)
        half = W // 2
        f1.draw(img, (1, 0), label, render.WHITE)
        f2.draw(img, (1, 11), "{:,.2f}".format(q["price"]), render.WHITE)
        f3.draw(img, (1, H - f3.height), chg, col)
        closes = q["closes"]
        if len(closes) >= 2:
            x0, x1, y0, y1 = max(half + 4, f2.width("{:,.2f}".format(q["price"])) + 6, f3.width(chg) + 5), W - 2, 2, H - 2
            lo, hi = min(closes + [q["prev"]]), max(closes + [q["prev"]])
            span = (hi - lo) or 1
            d = ImageDraw.Draw(img)
            yprev = y1 - (q["prev"] - lo) / span * (y1 - y0)
            for x in range(x0, x1, 3):
                d.point((x, int(yprev)), fill=render.DIM)
            pts = [(x0 + (x1 - x0) * i / (len(closes) - 1), y1 - (c - lo) / span * (y1 - y0))
                   for i, c in enumerate(closes)]
            d.line([(int(x), int(y)) for x, y in pts], fill=col)
        return img

    def _card(self, label: str, q: dict):
        """Redesign: one index per screen. Direction first (arrow and colour),
        price large, intraday line against the opening level on the right."""
        W, H = self.width, self.height
        img = render.canvas(W, H)
        change = q["price"] - q["prev"]
        pct = (change / q["prev"] * 100) if q["prev"] else 0
        up = change >= 0
        col = render.GREEN if up else render.RED
        fn, fl = style.data_font(), style.label_font()
        fn.draw(img, (2, 1), label, render.WHITE)
        pct_txt = "%.2f%%" % abs(pct)
        x = W - 2 - fn.width(pct_txt)
        fn.draw(img, (x, 1), pct_txt, col)
        style.arrow(img, x - 7, 2, up, col, 5)
        price = "{:,.2f}".format(q["price"])
        spark_x0 = W - 29
        fp = fonts.fit(price, spark_x0 - 5, ("9x18B", "7x13B", "6x10"))
        fp.draw(img, (2, 9 + (16 - fp.height) // 2), price, render.WHITE)
        fl.draw(img, (2, H - fl.height), "%+.2f TODAY" % change, render.GREY)
        closes = q["closes"]
        if len(closes) >= 2:
            x0, x1, y0, y1 = spark_x0, W - 2, 11, 27
            lo, hi = min(closes + [q["prev"]]), max(closes + [q["prev"]])
            span = (hi - lo) or 1
            yprev = int(round(y1 - (q["prev"] - lo) / span * (y1 - y0)))
            img.paste(style.LINE, (x0, yprev, x1 + 1, yprev + 1))
            n = len(closes)
            prev_y = None
            for px in range(x0, x1 + 1):
                c = closes[min(n - 1, int((px - x0) / max(1, x1 - x0) * (n - 1)))]
                yy = int(round(y1 - (c - lo) / span * (y1 - y0)))
                a, b = (yy, yy) if prev_y is None else (min(prev_y, yy), max(prev_y, yy))
                img.paste(col, (px, a, px + 1, b + 1))
                prev_y = yy
        return img

    def scenes(self) -> List[Scene]:
        from .. import design
        fl = design.floodlight() and self.width >= 128
        if (self.layout == "cards" and self.width >= 96) or fl:
            cards = []
            for sym, label in self.symbols:
                q = self._quote(sym)
                if q:
                    if fl:
                        from .. import others
                        cards.append(others.stock_card(self, label, q))
                    else:
                        cards.append(self._card(label, q))
            if not cards:
                return []
            W = self.width
            strip = render.canvas(W * len(cards), self.height)
            for i, c in enumerate(cards):
                strip.paste(c, (i * W, 0))
            return [StopGo(strip, [i * W for i in range(len(cards))], self.scroll_delay,
                           max(self.scroll_pause, 1.0), "x")]
        tiles = []
        for sym, label in self.symbols:
            q = self._quote(sym)
            if q:
                tiles.append(self._tile(label, q))
        if not tiles:
            return []
        if self.scroll_mode:
            return [HScroll(render.hstack(tiles, self.padding, self.height), self.scroll_delay)]
        return [Static(t, self.board_delay) for t in tiles]
