# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Weather warnings and floods (Dec 2026, wishlist W57), UK only, off until switched on
(Settings: `weatherWarnings`).

- **Met Office Weather Warnings** for the board's region, from the Met Office's regional RSS
  feed every 5 minutes (the warnings licence asks for no more than 5 minutes' delay on average).
  Items read "Yellow warning of rain affecting East Midlands: Derbyshire, ..., Northamptonshire,
  ... valid from 0600 Sun 13 Dec to 2100 Sun 13 Dec"; with `county` set, only warnings that list
  it are kept. Used under the NSWWS Open Licence: shown as "Met Office Weather Warnings", with
  the time of issue; the Guide carries the copyright line, the link and the delay notice.
- **Environment Agency flood warnings** near the board (England), from the real-time flood
  monitoring API every 15 minutes: severity 1 severe flood warning, 2 flood warning, 3 flood alert.
  Open Government Licence.

The region and the place come from the weather board's latitude and longitude (`region: auto`),
or a region chosen in Settings. A new or upgraded warning gets a banner once; while any is in
force a card comes round between boards every half hour: the warning triangle, the weather, the
level, when, then the time of issue; flood warnings and alerts with their area.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List, Optional, Tuple
from xml.etree import ElementTree

log = logging.getLogger(__name__)

RSS = "https://weather.metoffice.gov.uk/public/data/PWSCache/WarningsRSS/Region/%s"
FLOODS = "https://environment.data.gov.uk/flood-monitoring/id/floods"
MET_EVERY, FLOOD_EVERY = 300.0, 900.0
CARD_EVERY = 1800.0                     # seconds between the cards while a warning is in force
LEVELS = {"yellow": 1, "amber": 2, "red": 3}
# the Met Office's warning regions, and towns in each for `region: auto` (the nearest town decides)
REGIONS = {
    "os": "Orkney & Shetland", "he": "Highlands & Eilean Siar", "gr": "Grampian", "st": "Strathclyde",
    "ta": "Central, Tayside & Fife", "dg": "SW Scotland, Lothian Borders", "ni": "Northern Ireland", "wl": "Wales",
    "nw": "North West England", "ne": "North East England", "yh": "Yorkshire & Humber", "wm": "West Midlands",
    "em": "East Midlands", "ee": "East of England", "sw": "South West England", "se": "London & South East England",
}
TOWNS = {
    "os": [(60.15, -1.15), (58.98, -2.96)],
    "he": [(57.48, -4.22), (56.82, -5.10), (58.21, -6.39), (58.59, -3.52), (57.41, -6.19)],
    "gr": [(57.15, -2.09), (57.65, -3.32), (57.08, -2.78)],
    "ta": [(56.46, -2.97), (56.40, -3.43), (56.12, -3.94), (56.11, -3.16), (56.70, -3.72)],
    "st": [(55.86, -4.25), (55.46, -4.63), (56.41, -5.47), (55.78, -3.92)],
    "dg": [(55.95, -3.19), (55.07, -3.61), (55.61, -2.81), (54.90, -5.02)],
    "ni": [(54.60, -5.93), (55.00, -7.32), (54.34, -7.64), (54.18, -6.34)],
    "wl": [(51.48, -3.18), (51.62, -3.94), (52.41, -4.08), (53.23, -4.13), (53.05, -2.99), (52.51, -3.31),
           (51.80, -4.97), (51.59, -2.99)],
    "nw": [(53.48, -2.24), (53.41, -2.98), (53.76, -2.70), (54.89, -2.93), (54.33, -2.75), (53.19, -2.89)],
    "ne": [(54.98, -1.61), (54.78, -1.57), (54.57, -1.23), (55.77, -2.00)],
    "yh": [(53.80, -1.55), (53.38, -1.47), (53.96, -1.08), (53.74, -0.33), (54.28, -0.40), (53.57, -0.08)],
    "wm": [(52.49, -1.89), (52.41, -1.51), (53.00, -2.18), (52.71, -2.75), (52.19, -2.22), (52.06, -2.72)],
    "em": [(52.95, -1.15), (52.64, -1.13), (52.92, -1.48), (53.23, -0.54), (52.24, -0.90), (53.24, -1.42),
           (52.40, -0.73), (52.91, -0.64)],
    "ee": [(52.63, 1.30), (52.20, 0.12), (52.06, 1.16), (52.57, -0.24), (52.14, -0.47), (51.74, 0.47),
           (51.88, -0.42), (51.75, -0.34)],
    "se": [(51.51, -0.13), (50.82, -0.14), (51.75, -1.26), (51.45, -0.97), (50.90, -1.40), (51.28, 1.08),
           (52.04, -0.76), (51.24, -0.57), (51.82, -0.81)],
    "sw": [(51.45, -2.59), (50.72, -3.53), (50.38, -4.14), (50.26, -5.05), (50.72, -1.88), (51.86, -2.24),
           (51.56, -1.78), (51.02, -3.10)],
}
_ITEM = re.compile(r"^(Yellow|Amber|Red) warning of (.+?) affecting (.+?)(?::\s*(.*?))?\s+valid from\s+"
                   r"(\d{4} \w{3} \d{1,2} \w{3})\s+to\s+(\d{4} \w{3} \d{1,2} \w{3})", re.I | re.S)


@dataclass
class Warning_:
    level: str              # yellow | amber | red
    what: str               # RAIN, WIND, SNOW, ICE, THUNDERSTORM, FOG, EXTREME HEAT, ...
    areas: str
    start: datetime
    end: datetime
    issued: Optional[datetime]

    @property
    def key(self) -> str:
        return "%s|%s|%s" % (self.what, self.start.isoformat(), self.end.isoformat())


@dataclass
class Flood:
    level: int              # 1 severe, 2 warning, 3 alert
    area: str
    raised: str

    @property
    def key(self) -> str:
        return "flood|%s" % self.area

    @property
    def kind(self) -> str:
        return {1: "SEVERE FLOOD WARNING", 2: "FLOOD WARNING"}.get(self.level, "FLOOD ALERT")


def region_for(lat: float, lon: float) -> str:
    """The Met Office region of the nearest of its towns (Settings can say otherwise)."""
    k = math.cos(math.radians(lat))
    return min(((r, (la - lat) ** 2 + ((lo - lon) * k) ** 2) for r, ts in TOWNS.items() for la, lo in ts),
               key=lambda p: p[1])[0]


def _when(s: str, now: datetime) -> Optional[datetime]:
    """"0600 Sun 13 Dec" (UTC, no year) -> the nearest such date to now."""
    try:
        t = datetime.strptime(s.strip()[:4] + " " + " ".join(s.split()[2:4]), "%H%M %d %b")
    except ValueError:
        return None
    best = None
    for y in (now.year - 1, now.year, now.year + 1):
        try:
            d = t.replace(year=y, tzinfo=timezone.utc)
        except ValueError:
            continue
        if best is None or abs((d - now).total_seconds()) < abs((best - now).total_seconds()):
            best = d
    return best


def parse_rss(text: str, now: datetime, county: str = "") -> List[Warning_]:
    out = []
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return out
    for item in root.iter("item"):
        desc = (item.findtext("description") or item.findtext("title") or "").strip()
        m = _ITEM.search(desc)
        if not m:
            continue
        level, what, _region, areas, a, b = m.groups()
        areas = areas or ""
        if county and county.lower() not in areas.lower():
            continue
        start, end = _when(a, now), _when(b, now)
        if start is None or end is None:
            continue
        if end < start:
            end = end.replace(year=end.year + 1)
        issued = None
        try:
            issued = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError, IndexError):
            pass
        out.append(Warning_(level.lower(), what.strip().upper(), areas.strip(), start, end, issued))
    return out


def parse_floods(data) -> List[Flood]:
    out = []
    for it in (data or {}).get("items") or []:
        try:
            lv = int(it.get("severityLevel") or 4)
        except (TypeError, ValueError):
            continue
        if not 1 <= lv <= 3:
            continue
        out.append(Flood(lv, str(it.get("description") or (it.get("floodArea") or {}).get("riverOrSea") or "your area"),
                         str(it.get("timeRaised") or "")))
    out.sort(key=lambda f: (f.level, f.area))
    return out


class Warnings:
    def __init__(self, ctx, path: str):
        self.ctx, self.path = ctx, path
        self.enabled = False
        self.region, self.county, self.floods_on, self.radius = "auto", "", True, 10
        self.met: List[Warning_] = []
        self.floods: List[Flood] = []
        self._next_met = self._next_flood = 0.0
        self._last_card = 0.0
        self._lock = threading.Lock()
        try:
            with open(path) as f:
                self._seen: Dict[str, int] = json.load(f)
        except (OSError, ValueError):
            self._seen = {}

    def configure(self, cfg: Optional[dict], app_cfg: Optional[dict] = None):
        cfg = cfg or {}
        self.enabled = bool(cfg.get("enabled", False))
        self.region = str(cfg.get("region") or "auto").lower()
        self.county = str(cfg.get("county") or "").strip()
        self.floods_on = cfg.get("floods", True) is not False
        try:
            self.radius = max(2, min(40, int(cfg.get("floodRadius", 10))))
        except (TypeError, ValueError):
            self.radius = 10
        self._app_cfg = app_cfg or {}

    def _coords(self) -> Optional[Tuple[float, float]]:
        from . import sun
        return sun.coords(self._app_cfg)

    def region_code(self) -> Optional[str]:
        if self.region in REGIONS:
            return self.region
        ll = self._coords()
        return region_for(*ll) if ll else None

    # ---- fetching (the poller)
    def _now(self) -> datetime:
        """The board's clock (frozen in tests and previews), in UTC."""
        try:
            return self.ctx.clock.now().astimezone(timezone.utc)
        except Exception:
            return datetime.now(timezone.utc)

    def tick(self):
        if not self.enabled:
            return
        mono = time.monotonic()
        now = self._now()
        if mono >= self._next_met:
            self._next_met = mono + MET_EVERY
            code = self.region_code()
            if code:
                try:
                    text = self._get(RSS % code)
                    met = [w for w in parse_rss(text, now, self.county) if w.end > now]
                    with self._lock:
                        self.met = sorted(met, key=lambda w: (-LEVELS[w.level], w.start))
                except Exception as e:
                    log.info("weather warnings: %s", type(e).__name__)
        if self.floods_on and mono >= self._next_flood:
            self._next_flood = mono + FLOOD_EVERY
            ll = self._coords()
            if ll:
                data = self.ctx.http.get_json(FLOODS, ttl=FLOOD_EVERY,
                                              params={"lat": "%.3f" % ll[0], "long": "%.3f" % ll[1],
                                                      "dist": str(self.radius)})
                if data is not None:
                    with self._lock:
                        self.floods = parse_floods(data)
        self._announce()

    def _get(self, url: str) -> str:
        http = self.ctx.http
        if getattr(http, "override", None) is not None:
            data = http.override(url)
            if data is None:
                raise ConnectionError("offline")
            return data
        http.sent(url)

        def ask():
            r = http.session.get(url, timeout=(5, 15))
            r.raise_for_status()
            return r.text
        return http.heard(url, ask)

    def _announce(self):
        """A banner once for each new warning, or one that's gone up a level."""
        from . import design
        al = getattr(self.ctx, "alerts", None)
        changed = False
        with self._lock:
            met, floods = list(self.met), list(self.floods)
        for w in met:
            lv = LEVELS[w.level]
            if self._seen.get(w.key, 0) >= lv:
                continue
            up = w.key in self._seen
            self._seen[w.key] = lv
            changed = True
            if al is not None:
                day = self.ctx.clock.local(w.start).strftime("%a").upper()
                al.push_text("UPGRADED" if up else "NEW WARNING", "%s · %s" % (w.level.upper(), w.what),
                             colour(w.level), day)
        for f in floods:
            if f.level > 2 or self._seen.get(f.key, 9) <= f.level:
                continue                                  # banners for warnings, not alerts
            self._seen[f.key] = f.level
            changed = True
            if al is not None:
                al.push_text(f.kind, f.area.upper(), design.ident("WARN_RED"), "")
        if changed:
            self._save()

    def _save(self):
        cutoff = self._now() - timedelta(days=3)
        keep = {}
        for k, v in self._seen.items():
            parts = k.split("|")
            try:
                if parts[0] != "flood" and datetime.fromisoformat(parts[2]) < cutoff:
                    continue
            except (IndexError, ValueError):
                pass
            keep[k] = v
        self._seen = keep
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w") as f:
                json.dump(keep, f)
            os.replace(tmp, self.path)
        except OSError as e:
            log.debug("warnings: %s", e)

    # ---- the card between boards
    def any(self) -> bool:
        return bool(self.met or self.floods)

    def card_due(self, mono: float) -> bool:
        return self.enabled and self.any() and mono - self._last_card >= CARD_EVERY

    def shown(self, mono: float):
        self._last_card = mono

    def frames(self, W: int = 128, H: int = 32) -> list:
        with self._lock:
            met, floods = list(self.met), list(self.floods)
        out = []
        n = len(met)
        for i, w in enumerate(met[:4]):
            out += warning_pages(self.ctx, w, i + 1, n, W, H)
        for f in floods[:3]:
            out += flood_pages(f, W, H)
        return out


# ---------------------------------------------------------------- drawing
def colour(level: str):
    from . import design
    return design.ident({"yellow": "WARN_YELLOW", "amber": "WARN_AMBER", "red": "WARN_RED"}.get(level, "WARN_YELLOW"))


def triangle(img, x: int, y: int, col, size: int = 15, mark: str = "!"):
    """A warning triangle, filled, with a black mark: ! for weather, two waves for a flood."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    h = size - 2
    d.polygon([(x + size // 2, y), (x + size - 1, y + h), (x, y + h)], fill=col)
    cx = x + size // 2
    black = (0, 0, 0)
    if mark == "!":
        d.line([(cx, y + 4), (cx, y + h - 5)], fill=black)
        d.point((cx, y + h - 2), fill=black)
    else:
        for yy in (y + h - 6, y + h - 3):
            for k in range(x + 4, x + size - 4):
                d.point((k, yy + (0 if (k // 2) % 2 else 1)), fill=black)


def _span(ctx, w: Warning_) -> str:
    a, b = ctx.clock.local(w.start), ctx.clock.local(w.end)
    if a.date() == b.date():
        return "%s %s - %s" % (a.strftime("%a").upper(), a.strftime("%H:%M"), b.strftime("%H:%M"))
    return "%s %s - %s %s" % (a.strftime("%a").upper(), a.strftime("%H:%M"), b.strftime("%a").upper(), b.strftime("%H:%M"))


def warning_pages(ctx, w: Warning_, i: int, n: int, W: int, H: int) -> list:
    from . import design, render
    col = colour(w.level)
    pages = []
    lines = [_span(ctx, w)]
    if w.issued is not None:
        lines.append("ISSUED " + ctx.clock.local(w.issued).strftime("%a %H:%M").upper())
    for k, line in enumerate(lines):
        img = render.canvas(W, H)
        design.label(img, "MET OFFICE WEATHER WARNINGS", "%d/%d" % (i, n) if n > 1 else "")
        triangle(img, 2, 9, col)
        word = design.fit(w.what, "display", W - 21 - 40)
        design.text(img, 21, 8, word, "display", col)
        design.text_right(img, W - 3, 11, w.level.upper(), "data", col)
        design.text(img, 21, 23, design.fit(line, "data", W - 22), "data", design.c("INK") if k == 0 else design.c("QUIET"))
        design.rail(img, 0.0, col)
        pages.append((img, 3.0 if k == 0 else 2.0))
    return pages


def flood_pages(f: Flood, W: int, H: int) -> list:
    from . import design, render
    col = design.ident("WARN_RED") if f.level <= 2 else design.ident("WARN_AMBER")
    base = render.canvas(W, H)
    design.label(base, "ENVIRONMENT AGENCY", "")
    triangle(base, 2, 9, col, mark="~")
    design.text(base, 21, 9, design.fit(f.kind, "data_bold", W - 22), "data_bold", col)
    design.rail(base, 0.0, col)
    fnt = design.font("data")
    text = f.area.upper()
    room = W - 22
    w = fnt.width(text)
    if w <= room:
        img = base.copy()
        fnt.draw(img, (21, 20), text, design.c("INK"))
        return [(img, 4.0)]
    strip = render.canvas(w + 2, fnt.height + 1)
    fnt.draw(strip, (0, 0), text, design.c("INK"))
    out = []
    offs = [0] * 15 + list(range(0, w - room + 1, 2)) + [w - room] * 15
    for o in offs:
        img = base.copy()
        img.paste(strip.crop((o, 0, o + room, fnt.height + 1)), (21, 20))
        out.append((img, 0.06))
    return out
