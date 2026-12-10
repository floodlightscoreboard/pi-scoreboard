# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Weather from MET Norway (free for any use, CC BY 4.0; see metno.py)."""
from __future__ import annotations

from datetime import date
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw

import math

from .. import design, fonts, metno, render, style
from ..scenes import HScroll, Live, Scene, Static
from .base import Board


CONDITIONS = {
    0: ("CLEAR", "sun"), 1: ("MOSTLY CLEAR", "partly"), 2: ("PARTLY CLOUDY", "partly"),
    3: ("OVERCAST", "cloud"), 45: ("FOG", "fog"), 48: ("FOG", "fog"),
    51: ("DRIZZLE", "rain"), 53: ("DRIZZLE", "rain"), 55: ("DRIZZLE", "rain"),
    56: ("FREEZING DRIZZLE", "rain"), 57: ("FREEZING DRIZZLE", "rain"),
    61: ("LIGHT RAIN", "rain"), 63: ("RAIN", "rain"), 65: ("HEAVY RAIN", "rain"),
    66: ("FREEZING RAIN", "rain"), 67: ("FREEZING RAIN", "rain"),
    71: ("LIGHT SNOW", "snow"), 73: ("SNOW", "snow"), 75: ("HEAVY SNOW", "snow"), 77: ("SNOW", "snow"),
    80: ("SHOWERS", "rain"), 81: ("SHOWERS", "rain"), 82: ("HEAVY SHOWERS", "rain"),
    85: ("SNOW SHOWERS", "snow"), 86: ("SNOW SHOWERS", "snow"),
    95: ("THUNDER", "storm"), 96: ("THUNDER", "storm"), 99: ("THUNDER", "storm"),
}


def icon(kind: str, s: int, night: bool = False) -> Image.Image:
    img = render.canvas(s, s)
    d = ImageDraw.Draw(img)
    yel, grey, blue = design.ident("WX_SUN"), design.ident("WX_CLOUD"), design.ident("WX_RAIN")

    def sun(cx, cy, r):
        if night:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=design.ident("WX_MOON"))
            d.ellipse([cx - r + r // 2, cy - r - 1, cx + r + r // 2, cy + r - 1], fill=(0, 0, 0))
            return
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=yel)
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            k = 1.0 if dx == 0 or dy == 0 else 0.75
            d.line([cx + dx * (r + 2) * k, cy + dy * (r + 2) * k, cx + dx * (r + 4) * k, cy + dy * (r + 4) * k], fill=yel)

    def cloud(y_off=0, col=grey):
        b = int(s * 0.62) + y_off
        d.ellipse([s * 0.10, s * 0.38 + y_off, s * 0.50, b], fill=col)
        d.ellipse([s * 0.30, s * 0.22 + y_off, s * 0.78, b], fill=col)
        d.ellipse([s * 0.55, s * 0.36 + y_off, s * 0.92, b], fill=col)
        d.rectangle([s * 0.28, s * 0.48 + y_off, s * 0.75, b], fill=col)

    if kind == "sun":
        sun(s // 2, s // 2, s // 5)
    elif kind == "partly":
        sun(int(s * 0.35), int(s * 0.35), s // 6)
        cloud(int(s * 0.12))
    elif kind == "cloud":
        cloud(int(s * 0.08))
    elif kind == "fog":
        for i in range(4):
            y = int(s * (0.3 + 0.13 * i))
            d.line([s * 0.15 + (i % 2) * 2, y, s * 0.85, y], fill=grey)
    else:
        cloud(-2, design.ident("WX_CLOUD_DARK") if kind != "snow" else grey)
        if kind == "rain":
            for x in (0.30, 0.50, 0.70):
                d.line([s * x, s * 0.70, s * x - 2, s * 0.90], fill=blue)
        elif kind == "snow":
            for x, y in ((0.3, 0.75), (0.5, 0.88), (0.7, 0.75)):
                d.point([(s * x, s * y), (s * x + 1, s * y), (s * x, s * y + 1), (s * x + 1, s * y + 1)], fill=design.ident("WHITE"))
        elif kind == "storm":
            d.line([s * 0.55, s * 0.62, s * 0.42, s * 0.80, s * 0.58, s * 0.80, s * 0.45, s * 0.98], fill=yel, width=2)
    return img


def animated_icon(kind: str, s: int, t: float, night: bool = False) -> Image.Image:
    """The weather icons with gentle movement: clouds drift, sun rays turn,
    rain and snow fall, stars twinkle at night, lightning flickers."""
    img = render.canvas(s, s)
    d = ImageDraw.Draw(img)
    yel, ray, grey, dark, blue = (design.ident(k) for k in ("WX_SUN_A", "WX_RAY_A", "WX_CLOUD_A", "WX_DARK_A", "WX_RAIN_A"))
    drift = round(math.sin(t * 1.1) * 3)          # clouds sway 3 LEDs either way

    def disc(cx, cy, r, col):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)

    def sun(cx, cy, r, rays=True):
        disc(cx, cy, r, yel)
        if not rays:
            return
        for i in range(8):
            a = i * math.pi / 4 + t * 1.2             # rays turn
            ext = (2 if s >= 20 else 1) + (1 if math.sin(t * 4 + i * 1.6) > 0 else 0)   # and flicker
            for q in range(int(r) + 2, int(r) + 3 + ext):
                px, py = int(cx + math.cos(a) * q), int(cy + math.sin(a) * q)
                if 0 <= px < s and 0 <= py < s:
                    img.putpixel((px, py), ray)

    def moon(cx, cy, r, stars=True):
        disc(cx, cy, r, design.ident("WX_MOON_A"))
        disc(cx + r * 0.6, cy - r * 0.45, r * 0.85, (0, 0, 0))
        if stars and s >= 16:
            for i, (fx, fy) in enumerate(((0.12, 0.16), (0.86, 0.82), (0.22, 0.88), (0.9, 0.3))):
                v = max(0.0, math.sin(t * 2 + i * 2.1))
                if v > 0.1:
                    img.putpixel((int(fx * s), int(fy * s)), tuple(int(255 * v) for _ in range(3)))

    def cloud(ox, oy, col):
        disc(ox + 0.32 * s, oy + 0.60 * s, 0.20 * s, col)
        disc(ox + 0.56 * s, oy + 0.46 * s, 0.26 * s, col)
        disc(ox + 0.78 * s, oy + 0.62 * s, 0.17 * s, col)
        d.rectangle([ox + 0.14 * s, oy + 0.60 * s, ox + 0.92 * s, oy + 0.80 * s], fill=col)

    if kind == "sun":
        (moon if night else sun)(s / 2, s / 2, s * (0.3 if night else 0.24))
    elif kind == "partly":
        if night:
            moon(s * 0.62, s * 0.30, s * 0.18, stars=False)
        else:
            sun(s * 0.62, s * 0.30, s * 0.17, s >= 16)
        cloud(-s * 0.10 + drift, s * 0.20, grey)
    elif kind == "cloud":
        # a small dark cloud drifting across behind the main one
        span = s + 14
        bx = int((t * 4) % span) - 10
        d.ellipse([bx, s * 0.12, bx + s * 0.38, s * 0.42], fill=design.ident("WX_CLOUD_BACK"))
        d.ellipse([bx + s * 0.18, s * 0.06, bx + s * 0.55, s * 0.40], fill=design.ident("WX_CLOUD_BACK"))
        cloud(drift, s * 0.06, grey)
    elif kind == "fog":
        for i in range(4):
            y = int(s * (0.3 + 0.14 * i))
            x = int(s * 0.12) + int(math.sin(t * 0.8 + i) * 2)
            d.line([x, y, x + int(s * 0.72), y], fill=grey)
    else:
        cloud(drift, -s * 0.14, dark if kind != "snow" else grey)
        if kind == "rain":
            L, R = max(1, round(s * 0.12)), max(2, round(s * 0.18))
            R = max(3, round(s * 0.3))
            for i in range(4):
                x = int(s * (0.22 + 0.18 * i))
                f = (int(t * 14) + i * 3) % R
                y = int(s * 0.66) + f
                if y < s - 1:
                    d.line([x, y, x, min(s - 1, y + L)], fill=blue)
        elif kind == "snow":
            for i in range(3):
                x = int(s * (0.3 + 0.2 * i)) + int(math.sin(t * 2 + i) * 1)
                y = int(s * 0.70) + (int(t * 4) + i * 3) % max(2, int(s * 0.26))
                if y < s - 1:
                    d.rectangle([x, y, x + 1, y + 1], fill=design.ident("WHITE"))
        elif kind == "storm":
            if (t % 2.4) < 0.3 or 0.45 < (t % 2.4) < 0.6:
                d.line([s * 0.55, s * 0.62, s * 0.42, s * 0.80, s * 0.58, s * 0.80, s * 0.45, s * 0.98],
                       fill=yel, width=2)
    return img


def temp_color(c: float, metric: bool = True):
    if not metric:
        c = (c - 32) * 5 / 9
    if c <= 4:
        return design.ident("TEMP_COLD")
    if c <= 10:
        return design.ident("TEMP_COOL")
    if c <= 17:
        return design.ident("TEMP_MILD")
    if c <= 23:
        return design.ident("TEMP_WARM")
    return design.ident("TEMP_HOT")


class WeatherBoard(Board):
    kind = "weather"

    def __init__(self, cfg, ctx):
        super().__init__(cfg, ctx)
        self.metric = bool(cfg.get("metricUnits", True))
        self.lat = cfg.get("latitude")
        self.lon = cfg.get("longitude")
        self.place = cfg.get("location", "")
        self.label = str(cfg.get("label", self.place or "")).upper()
        self.current = bool(cfg.get("currentForecast", True))
        self.daily = bool(cfg.get("dailyForecast", True))
        self.daily_n = int(cfg.get("dailyNumber", 3))
        self.current_style = str(cfg.get("currentStyle", "classic")).lower()   # classic | big
        self.animated = bool(cfg.get("animatedIcons", self.current_style == "big"))

    def _coords(self) -> Optional[Tuple[float, float]]:
        if self.lat is not None and self.lon is not None:
            return float(self.lat), float(self.lon)
        if self.place:
            found = metno.place(self.ctx, self.place)
            if found:
                self.lat, self.lon = found
                return float(self.lat), float(self.lon)
        return None

    def _data(self):
        c = self._coords()
        if not c:
            return None
        return metno.forecast(self.ctx, c[0], c[1], days=max(2, self.daily_n + 1), metric=self.metric)

    def prefetch(self):
        self._data()
        from .. import looks
        if looks.on():
            looks.prefetch(self)          # Teletext's P401 map: three more places (W47)

    def matters(self) -> bool:
        """Weather worth a board of its own: rain on the way or likely today,
        a strong wind, frost or heat."""
        try:
            if self.rain_soon():
                return True
            data = self._data() or {}
            cur, daily = data.get("current") or {}, data.get("daily") or {}
            pp = (daily.get("precipitation_probability_max") or [0])[0] or 0
            if pp >= 50 or (cur.get("wind_speed_10m") or 0) >= 30:
                return True
            t = cur.get("temperature_2m")
            if t is not None:
                c = t if self.metric else (t - 32) * 5 / 9
                if c <= 0 or c >= 28:
                    return True
        except Exception:
            return True
        return False

    def active(self) -> bool:
        if not super().active():
            return False
        from .. import design
        from .base import rotation_opt
        clock_shows_it = design.floodlight() and any(
            getattr(b, "kind", "") == "clock" and b.enabled for b in getattr(self.ctx, "boards", []) or [])
        if clock_shows_it and rotation_opt(self.ctx, "weatherWhenItMatters") and not self.matters():
            return getattr(self.ctx, "rotation", 0) % 4 == 0      # the clock has the weather; full board now and then
        return True

    def rain_soon(self, within_min: int = 120, threshold: float = 0.2) -> str:
        """'RAIN NOW', 'RAIN FROM 18:45' or '' - from the next hours' rain, in quarters (metno.py)."""
        from datetime import datetime
        data = self._data() or {}
        m = data.get("minutely_15") or {}
        times, rain = m.get("time") or [], m.get("precipitation") or []
        if not times:
            return ""
        now = self.ctx.clock.now().replace(tzinfo=None)
        wet_now = False
        for i, (ts, mm) in enumerate(zip(times, rain)):
            try:
                t = datetime.fromisoformat(ts)
            except ValueError:
                continue
            mins = (t - now).total_seconds() / 60
            if mins < -15:
                continue
            if mins > within_min:
                break
            if (mm or 0) >= threshold:
                if mins <= 0 or wet_now:
                    wet_now = True
                    continue
                return "RAIN FROM " + t.strftime("%H:%M")
            elif wet_now:
                return "RAIN UNTIL " + t.strftime("%H:%M")
        return "RAIN NOW" if wet_now else ""

    def _current_tile(self, cur: dict, daily: dict) -> Image.Image:
        W, H = self.width, self.height
        img = render.canvas(W, H)
        code = int(cur.get("weather_code", 0))
        text, kind = CONDITIONS.get(code, ("", "cloud"))
        img.paste(icon(kind, H, night=not cur.get("is_day", 1)), (0, 0))
        temp = "%d°" % round(cur.get("temperature_2m", 0))
        big = fonts.font("9x18B")
        big.draw(img, (H + 2, (H - big.height) // 2), temp, render.WHITE)
        x = H + 4 + big.width(temp) + 3
        small = fonts.font("5x7")
        avail = W - x - 1
        if small.width(text) > avail or small.width(self.label) > avail:
            small = fonts.font("4x6")
        lines = [(render.truncate(self.label or text, small, avail), render.YELLOW if self.label else render.WHITE)]
        if self.label:
            lines.append((render.truncate(text, small, avail), render.WHITE))
        try:
            hi, lo = daily["temperature_2m_max"][0], daily["temperature_2m_min"][0]
            lines.append(("H%d L%d" % (round(hi), round(lo)), render.GREY))
        except (KeyError, IndexError, TypeError):
            pass
        y = (H - len(lines) * (small.height + 1)) // 2
        for t, c in lines:
            small.draw(img, (x, y), t, c)
            y += small.height + 1
        return img

    def _day_tile(self, daily: dict, i: int, w: int) -> Image.Image:
        H = self.height
        img = render.canvas(w, H)
        d = date.fromisoformat(daily["time"][i])
        code = int(daily["weather_code"][i])
        _, kind = CONDITIONS.get(code, ("", "cloud"))
        s = H - 8
        img.paste(icon(kind, s), (1, 8))
        small = fonts.font("5x7")
        small.draw(img, (2, 0), d.strftime("%a").upper(), render.YELLOW)
        f = fonts.font("6x10")
        x = s + 3
        f.draw(img, (x, 8), "%d°" % round(daily["temperature_2m_max"][i]), render.WHITE)
        f.draw(img, (x, 19), "%d°" % round(daily["temperature_2m_min"][i]), render.BLUE)
        pp = (daily.get("precipitation_probability_max") or [None] * 10)[i]
        if pp:
            small.draw(img, (w - small.width("%d%%" % pp) - 1, 0), "%d%%" % pp, render.CYAN)
        return img

    def _big_tile(self, cur: dict, daily: dict, t: float) -> Image.Image:
        """Redesign: big moving icon, temperature coloured by value, today's
        high and low; place, conditions, feels-like and wind on the right."""
        W, H = self.width, self.height
        img = render.canvas(W, H)
        code = int(cur.get("weather_code", 0))
        text, kind = CONDITIONS.get(code, ("", "cloud"))
        night = not cur.get("is_day", 1)
        ic = animated_icon(kind, 26, t, night) if self.animated else icon(kind, 26, night)
        img.paste(ic, (1, 3))
        tc = cur.get("temperature_2m", 0)
        big, fl = fonts.font("9x18B"), style.label_font()
        temp = "%d°" % round(tc)
        big.draw(img, (31, 2), temp, temp_color(tc, self.metric))
        right = 31 + big.width(temp)
        try:
            hi, lo = daily["temperature_2m_max"][0], daily["temperature_2m_min"][0]
            x = fl.draw(img, (31, 24), "H%d" % round(hi), temp_color(hi, self.metric)) + 4
            x = fl.draw(img, (x, 24), "L%d" % round(lo), temp_color(lo, self.metric))
            right = max(right, x)
        except (KeyError, IndexError, TypeError):
            pass
        x0 = right + 6
        avail = W - x0 - 1
        unit = "MPH"
        lines = [(self.label, style.AMBER), (text, render.WHITE)]
        if cur.get("apparent_temperature") is not None:
            lines.append(("FEELS %d°" % round(cur["apparent_temperature"]), render.GREY))
        if cur.get("wind_speed_10m") is not None:
            lines.append(("WIND %d%s" % (round(cur["wind_speed_10m"]), unit), render.GREY))
        lines = [(a, c) for a, c in lines if a][:4]
        fonts_ = [style.fit_font(t, avail) if i < 2 else fl for i, (t, _) in enumerate(lines)]
        heights = [f.height for f in fonts_]
        y = max(0, (H - sum(heights) - (len(lines) - 1)) // 2)
        for (txt, c), f in zip(lines, fonts_):
            f.draw(img, (x0, y), style.clip(txt, f, avail), c)
            y += f.height + 1
        return img

    def _day_big(self, img, daily: dict, i: int, x0: int, w: int, t: float):
        """Redesign forecast column: day, moving icon, high and low by colour, rain chance."""
        H = self.height
        d = date.fromisoformat(daily["time"][i])
        _, kind = CONDITIONS.get(int(daily["weather_code"][i]), ("", "cloud"))
        fd, fl, fb = style.data_font(), style.label_font(), style.bold_font()
        fd.draw(img, (x0 + 2, 1), d.strftime("%a").upper(), style.AMBER)
        pp = (daily.get("precipitation_probability_max") or [None] * 10)[i]
        if pp:
            render.text_right(img, 2, "%d%%" % pp, fl, render.CYAN, x0 + w - 3)
        ic = animated_icon(kind, 20, t + i * 0.9) if self.animated else icon(kind, 20)
        img.paste(ic, (x0 + 2, 10))
        hi, lo = daily["temperature_2m_max"][i], daily["temperature_2m_min"][i]
        tx = x0 + 26
        fb.draw(img, (tx, 11), "%d°" % round(hi), temp_color(hi, self.metric))
        fd.draw(img, (tx, 22), "%d°" % round(lo), temp_color(lo, self.metric))
        if x0:
            img.paste(style.LINE, (x0, 3, x0 + 1, H - 3))

    def scenes(self) -> List[Scene]:
        data = self._data()
        if not data:
            return []
        cur, daily = data.get("current") or {}, data.get("daily") or {}
        from .. import design
        if design.floodlight() and self.width >= 128:
            from .. import others
            return others.weather_scenes(self, cur, daily)
        tiles = []
        if self.current and cur and self.current_style == "big" and self.width >= 96:
            out: List[Scene] = [Live(lambda t: self._big_tile(cur, daily, t), self.board_delay,
                                     0.1 if self.animated else 1.0)]
            if self.daily and daily.get("time"):
                n = min(self.daily_n, len(daily["time"]) - 1)
                days = list(range(1, n + 1))
                per = max(1, self.width // 64)
                cw = self.width // per
                for k in range(0, len(days), per):
                    page = days[k:k + per]

                    def draw(t, page=page):
                        img = render.canvas(self.width, self.height)
                        for j, i in enumerate(page):
                            self._day_big(img, daily, i, j * cw, cw, t)
                        return img
                    out.append(Live(draw, self.board_delay, 0.1 if self.animated else 1.0))
            return out
        if self.current and cur:
            tiles.append(self._current_tile(cur, daily))
        days = []
        if self.daily and daily.get("time"):
            tw = 64 if self.width >= 128 else self.width
            n = min(self.daily_n, len(daily["time"]) - 1)
            days = [self._day_tile(daily, i, tw) for i in range(1, n + 1)]
        if self.scroll_mode:
            return [HScroll(render.hstack(tiles + days, self.padding, self.height), self.scroll_delay)]
        out: List[Scene] = [Static(t, self.board_delay) for t in tiles]
        per = max(1, self.width // 64)
        for i in range(0, len(days), per):
            page = render.canvas(self.width, self.height)
            for j, t in enumerate(days[i:i + per]):
                page.paste(t, (j * 64, 0))
            out.append(Static(page, self.board_delay))
        return out
