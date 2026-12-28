# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Weather from MET Norway, place names from OpenStreetMap, sunrise and sunset worked out here.

Open-Meteo's free plan is for non-commercial use only, so the board moved on 18 Nov 2026 (roadmap 44):

- **Forecasts:** MET Norway's Locationforecast 2.0 (api.met.no). It's free for any use under CC BY 4.0
  ("Weather data from MET Norway"). Every request carries a User-Agent naming the board and where to find
  it, as MET's terms require. Coordinates go to 3 decimals (the terms allow up to 4), and an answer is kept
  for at least 30 minutes; a forecast changes about once an hour.
- **Place search** (Setup, a weather board given a town name, the ground on match day): OpenStreetMap's
  Nominatim (nominatim.openstreetmap.org), under its usage policy
  (operations.osmfoundation.org/policies/nominatim). It's only ever asked by a person pressing Search or
  once for a new place name; answers are kept for 30 days and calls are at least 1.1 s apart. Data
  (c) OpenStreetMap contributors, ODbL.
- **Sunrise and sunset:** the standard almanac formula, worked out on the Pi with no request at all.

forecast() hands back the same shape the boards were written for (Open-Meteo's: "current", "daily",
"hourly", "minutely_15", with WMO weather codes), so the drawing code didn't change."""
from __future__ import annotations

import math
import threading
import time
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Any, Dict, List, Optional, Tuple

from .version import version

LOCATION = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
HOME = "github.com/floodlightscoreboard/pi-scoreboard"
CONTACT = "floodlightscoreboard@gmail.com"        # the project's contact, as MET's terms ask (18 Nov 2026)
CREDIT = "Weather data from MET Norway"
MIN_TTL = 1800.0
MPH = 2.236936                                   # m/s to mph


def user_agent() -> str:
    return "pi-floodlight-scoreboard/%s (%s; %s)" % (version(), CONTACT, HOME)


# ----------------------------------------------------------------------- symbols to WMO codes
# MET's symbol_code ("lightrainshowers_day") to the WMO code the boards' icons and words use
SYMBOLS = {
    "clearsky": 0, "fair": 1, "partlycloudy": 2, "cloudy": 3, "fog": 45,
    "lightrain": 61, "rain": 63, "heavyrain": 65,
    "lightrainshowers": 80, "rainshowers": 81, "heavyrainshowers": 82,
    "lightsleet": 66, "sleet": 67, "heavysleet": 67,
    "lightsleetshowers": 66, "sleetshowers": 67, "heavysleetshowers": 67,
    "lightsnow": 71, "snow": 73, "heavysnow": 75,
    "lightsnowshowers": 85, "snowshowers": 85, "heavysnowshowers": 86,
}


def wmo(symbol: Optional[str]) -> Optional[int]:
    """'heavyrainshowersandthunder_night' -> 95; 'partlycloudy_day' -> 2; unknown -> None."""
    if not symbol:
        return None
    base = str(symbol).split("_")[0]
    if "thunder" in base:
        return 95
    return SYMBOLS.get(base)


def _night(symbol: Optional[str]) -> Optional[bool]:
    if not symbol or "_" not in symbol:
        return None
    return symbol.endswith("_night")


# ----------------------------------------------------------------------- sunrise and sunset
def sun_times(day: date, lat: float, lon: float) -> Tuple[Optional[datetime], Optional[datetime]]:
    """(sunrise, sunset) in UTC for that date, to a minute or two, or None for a sun that doesn't
    rise or set (polar day or night). The almanac method (zenith 90.833 degrees, refraction included)."""
    out = []
    n = day.timetuple().tm_yday
    lng_hour = lon / 15.0
    for rising in (True, False):
        t = n + ((6.0 if rising else 18.0) - lng_hour) / 24.0
        m = 0.9856 * t - 3.289
        lon_sun = (m + 1.916 * math.sin(math.radians(m)) + 0.020 * math.sin(math.radians(2 * m)) + 282.634) % 360
        ra = math.degrees(math.atan(0.91764 * math.tan(math.radians(lon_sun)))) % 360
        ra = (ra + (math.floor(lon_sun / 90) * 90 - math.floor(ra / 90) * 90)) / 15.0
        sin_dec = 0.39782 * math.sin(math.radians(lon_sun))
        cos_dec = math.cos(math.asin(sin_dec))
        cos_h = (math.cos(math.radians(90.833)) - sin_dec * math.sin(math.radians(lat))) / \
            (cos_dec * math.cos(math.radians(lat)))
        if cos_h > 1 or cos_h < -1:
            out.append(None)
            continue
        h = (360 - math.degrees(math.acos(cos_h)) if rising else math.degrees(math.acos(cos_h))) / 15.0
        ut = (h + ra - 0.06571 * t - 6.622 - lng_hour) % 24
        out.append(datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(hours=ut))
    return out[0], out[1]


def is_day(when: datetime, lat: float, lon: float) -> bool:
    when = when.astimezone(timezone.utc)
    rise, sset = sun_times(when.date(), lat, lon)
    if rise is None or sset is None:
        return 4 <= when.month <= 9 if lat >= 0 else not 4 <= when.month <= 9
    if sset < rise:                               # sunset after midnight UTC (far west)
        return not (sset <= when < rise)
    return rise <= when < sset


# ----------------------------------------------------------------------- feels like
def feels_like(temp_c: float, wind_ms: Optional[float], humidity: Optional[float]) -> float:
    """Wind chill below 10 C with wind over 3 mph; heat index above 27 C; otherwise the air temperature."""
    wind_kmh = (wind_ms or 0.0) * 3.6
    if temp_c <= 10 and wind_kmh > 4.8:
        v = wind_kmh ** 0.16
        return round(13.12 + 0.6215 * temp_c - 11.37 * v + 0.3965 * temp_c * v, 1)
    if temp_c >= 27 and humidity is not None:
        f, r = temp_c * 9 / 5 + 32, humidity
        hi = (-42.379 + 2.04901523 * f + 10.14333127 * r - 0.22475541 * f * r - 6.83783e-3 * f * f
              - 5.481717e-2 * r * r + 1.22874e-3 * f * f * r + 8.5282e-4 * f * r * r - 1.99e-6 * f * f * r * r)
        return round((hi - 32) * 5 / 9, 1)
    return round(temp_c, 1)


# ----------------------------------------------------------------------- the forecast
def fetch(ctx, lat: float, lon: float, ttl: float = MIN_TTL) -> Optional[dict]:
    return ctx.http.get_json(LOCATION, ttl=max(MIN_TTL, ttl),
                             params={"lat": "%.3f" % lat, "lon": "%.3f" % lon},
                             headers={"User-Agent": user_agent()})


def _when(ts: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def _block(entry: dict, key: str) -> dict:
    return ((entry.get("data") or {}).get(key) or {})


def forecast(ctx, lat: float, lon: float, days: int = 3, metric: bool = True, tz: Optional[tzinfo] = None,
             ttl: float = MIN_TTL, now: Optional[datetime] = None) -> Optional[dict]:
    """The forecast for (lat, lon) in Open-Meteo's shape, times local to tz (the board's time zone by
    default; timezone.utc for times in GMT). None if MET can't be reached and nothing is cached."""
    raw = fetch(ctx, lat, lon, ttl)
    if not raw:
        return None
    now = now or ctx.clock.now()
    tz = tz or now.tzinfo or timezone.utc
    key = (id(raw), round(lat, 3), round(lon, 3), days, metric, str(tz), now.strftime("%Y%m%d%H%M"))
    hit = _converted.get(key)
    if hit is None:                               # boards ask many times a minute: work it out once a minute
        if len(_converted) > 16:
            _converted.clear()
        hit = _converted[key] = convert(raw, lat, lon, days=days, metric=metric, tz=tz, now=now)
    return hit


_converted: Dict[tuple, dict] = {}


def convert(raw: dict, lat: float, lon: float, days: int = 3, metric: bool = True,
            tz: tzinfo = timezone.utc, now: Optional[datetime] = None) -> dict:
    series = ((raw.get("properties") or {}).get("timeseries")) or []
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)

    def temp(c):
        return None if c is None else (round(c, 1) if metric else round(c * 9 / 5 + 32, 1))

    rows = []
    for e in series:
        t = _when(e.get("time"))
        if t is None:
            continue
        inst = (_block(e, "instant").get("details")) or {}
        n1, n6, n12 = _block(e, "next_1_hours"), _block(e, "next_6_hours"), _block(e, "next_12_hours")
        sym = ((n1.get("summary") or {}).get("symbol_code") or (n6.get("summary") or {}).get("symbol_code"))
        pp = (n1.get("details") or {}).get("probability_of_precipitation")
        if pp is None:
            pp = (n6.get("details") or {}).get("probability_of_precipitation")
        rows.append({"t": t, "local": t.astimezone(tz), "temp": inst.get("air_temperature"),
                     "wind": inst.get("wind_speed"), "hum": inst.get("relative_humidity"),
                     "sym": sym, "pp": pp, "rain1": (n1.get("details") or {}).get("precipitation_amount"),
                     "sym6": (n6.get("summary") or {}).get("symbol_code"),
                     "sym12": (n12.get("summary") or {}).get("symbol_code"),
                     "pp6": (n6.get("details") or {}).get("probability_of_precipitation"),
                     "pp12": (n12.get("details") or {}).get("probability_of_precipitation"),
                     "hourly": bool(n1)})
    out: Dict[str, Any] = {"current": {}, "daily": {}, "hourly": {}, "minutely_15": {}, "source": "met.no"}
    if not rows:
        return out

    # now: the latest step that has started (MET's first step is the current hour)
    cur = rows[0]
    for r in rows:
        if r["t"] <= now:
            cur = r
        else:
            break
    night = _night(cur["sym"])
    out["current"] = {
        "time": cur["local"].strftime("%Y-%m-%dT%H:%M"),
        "temperature_2m": temp(cur["temp"]),
        "apparent_temperature": temp(feels_like(cur["temp"], cur["wind"], cur["hum"]))
        if cur["temp"] is not None and cur["wind"] is not None else None,
        "weather_code": wmo(cur["sym"]) if wmo(cur["sym"]) is not None else 3,
        "is_day": int(is_day(now, lat, lon) if night is None else not night),
        "wind_speed_10m": None if cur["wind"] is None else round(cur["wind"] * MPH, 1),
    }

    # hour by hour, where MET gives hours (about the next 2-3 days)
    hrs = [r for r in rows if r["hourly"]]
    out["hourly"] = {
        "time": [r["local"].strftime("%Y-%m-%dT%H:00") for r in hrs],
        "temperature_2m": [temp(r["temp"]) for r in hrs],
        "precipitation_probability": [None if r["pp"] is None else round(r["pp"]) for r in hrs],
        "precipitation": [r["rain1"] for r in hrs],                    # mm in the hour
        "weather_code": [wmo(r["sym"]) if wmo(r["sym"]) is not None else 3 for r in hrs],
        "wind_speed_10m": [None if r["wind"] is None else round(r["wind"] * MPH, 1) for r in hrs],
        "is_day": [int(is_day(r["t"], lat, lon) if _night(r["sym"]) is None else not _night(r["sym"]))
                   for r in hrs],
    }

    # rain in the next three hours, in quarters (MET's nearest is the hour: each hour's rain split in four)
    q_time, q_rain = [], []
    for r in hrs:
        if r["t"] + timedelta(hours=1) <= now or len(q_time) >= 12:
            continue
        for k in range(4):
            q_time.append((r["local"] + timedelta(minutes=15 * k)).strftime("%Y-%m-%dT%H:%M"))
            q_rain.append(round((r["rain1"] or 0.0) / 4.0, 2))
    out["minutely_15"] = {"time": q_time[:12], "precipitation": q_rain[:12]}

    # day by day, local dates from today
    today = now.astimezone(tz).date()
    by_day: Dict[date, List[dict]] = {}
    for r in rows:
        by_day.setdefault(r["local"].date(), []).append(r)
    d_time, d_code, d_max, d_min, d_pp, d_rise, d_set = [], [], [], [], [], [], []
    for i in range(max(1, days)):
        d = today + timedelta(days=i)
        rs = by_day.get(d) or []
        temps = [r["temp"] for r in rs if r["temp"] is not None]
        if not temps:
            break
        # the day's look: MET's 12-hour symbol from the step nearest 06:00 (06-18), else the most
        # telling 6-hour one
        code = None
        morning = sorted(rs, key=lambda r: abs(r["local"].hour - 6))
        for r in morning:
            if r["sym12"]:
                code = wmo(r["sym12"])
                break
        if code is None:
            codes = [wmo(r["sym6"] or r["sym"]) for r in rs if 6 <= r["local"].hour <= 18]
            codes = [x for x in codes if x is not None]
            code = max(codes) if codes else 3
        pps = [x for r in rs for x in (r["pp"], r["pp6"], r["pp12"]) if x is not None]
        rise, sset = sun_times(d, lat, lon)
        d_time.append(d.isoformat())
        d_code.append(code)
        d_max.append(temp(max(temps)))
        d_min.append(temp(min(temps)))
        d_pp.append(round(max(pps)) if pps else None)
        d_rise.append(rise.astimezone(tz).strftime("%Y-%m-%dT%H:%M") if rise else None)
        d_set.append(sset.astimezone(tz).strftime("%Y-%m-%dT%H:%M") if sset else None)
    out["daily"] = {"time": d_time, "weather_code": d_code, "temperature_2m_max": d_max,
                    "temperature_2m_min": d_min, "precipitation_probability_max": d_pp,
                    "sunrise": d_rise, "sunset": d_set}
    return out


# ----------------------------------------------------------------------- place search
_lock = threading.Lock()
_last = [0.0]
GAP = 1.1                                        # Nominatim: at most one request a second, from all of us

# one time zone for the whole country (countries with several are left to the Pi's own setting)
ZONES = {
    "gb": "Europe/London", "im": "Europe/Isle_of_Man", "je": "Europe/Jersey", "gg": "Europe/Guernsey",
    "ie": "Europe/Dublin", "fr": "Europe/Paris", "be": "Europe/Brussels", "nl": "Europe/Amsterdam",
    "lu": "Europe/Luxembourg", "de": "Europe/Berlin", "at": "Europe/Vienna", "ch": "Europe/Zurich",
    "it": "Europe/Rome", "mt": "Europe/Malta", "dk": "Europe/Copenhagen", "no": "Europe/Oslo",
    "se": "Europe/Stockholm", "fi": "Europe/Helsinki", "is": "Atlantic/Reykjavik", "pl": "Europe/Warsaw",
    "cz": "Europe/Prague", "gr": "Europe/Athens", "ro": "Europe/Bucharest", "ge": "Asia/Tbilisi",
    "za": "Africa/Johannesburg", "jp": "Asia/Tokyo", "ar": "America/Argentina/Buenos_Aires",
    "uy": "America/Montevideo", "fj": "Pacific/Fiji", "ws": "Pacific/Apia", "to": "Pacific/Tongatapu",
}


def _area(addr: dict) -> str:
    region = addr.get("county") or addr.get("state_district") or addr.get("state") or ""
    nation = addr.get("state") if addr.get("country_code") == "gb" else addr.get("country")
    parts = [p for p in (region, nation) if p]
    return ", ".join(dict.fromkeys(parts))


def places(ctx, q: str, n: int = 8, ttl: float = 86400 * 30) -> List[dict]:
    """Towns and villages called q: [{name, area, lat, lon, timezone}] ('' when the country spans zones)."""
    q = (q or "").strip()
    if len(q) < 2:
        return []
    params = {"q": q, "format": "jsonv2", "limit": str(n), "addressdetails": "1",
              "accept-language": "en", "layer": "address", "featureType": "settlement"}
    url = NOMINATIM
    cached = ctx.http.peek(url, params) if hasattr(ctx.http, "peek") else None
    if cached is None:
        with _lock:                               # spaced out, whoever asks
            wait = _last[0] + GAP - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            _last[0] = time.monotonic()
    data = cached if cached is not None else ctx.http.get_json(url, ttl=ttl, params=params,
                                                               headers={"User-Agent": user_agent()})
    out = []
    for r in data or []:
        try:
            addr = r.get("address") or {}
            name = (addr.get("city") or addr.get("town") or addr.get("village") or addr.get("hamlet")
                    or r.get("name") or str(r.get("display_name", "")).split(",")[0])
            out.append({"name": name, "area": _area(addr), "lat": round(float(r["lat"]), 4),
                        "lon": round(float(r["lon"]), 4),
                        "timezone": ZONES.get(str(addr.get("country_code") or "").lower(), ""),
                        "country": str(addr.get("country_code") or "").upper()[:2]})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    seen, uniq = set(), []
    for p in out:                                 # the same town twice (a town and its parish) once
        k = (p["name"], p["area"])
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def place(ctx, name: str) -> Optional[Tuple[float, float]]:
    """The first match for a place name, as (lat, lon)."""
    found = places(ctx, name, n=1)
    return (found[0]["lat"], found[0]["lon"]) if found else None
