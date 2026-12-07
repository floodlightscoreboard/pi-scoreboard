# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Pretend answers from MET Norway (Locationforecast 2.0, complete) and OpenStreetMap's Nominatim, for
the demos and tests. They say the same as the Open-Meteo pretend answers they replaced (18 Nov 2026)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")
BASE = date(2026, 10, 24)
# the demo's four days, repeating: (symbol, high, low, chance of rain)
DAYS = [("partlycloudy", 15, 8, 10), ("rain", 13, 9, 80), ("cloudy", 12, 6, 30), ("clearsky", 14, 5, 0)]
RAINY = {"rain", "lightrain", "heavyrain", "rainshowers", "lightrainshowers"}


def entry(t: datetime, temp, symbol, pp=None, rain=0.0, wind=None, hum=None, symbol12=None, pp12=None):
    inst = {"air_temperature": temp}
    if wind is not None:
        inst["wind_speed"] = wind
    if hum is not None:
        inst["relative_humidity"] = hum
    d1 = {"precipitation_amount": rain}
    if pp is not None:
        d1["probability_of_precipitation"] = pp
    data = {"instant": {"details": inst},
            "next_1_hours": {"summary": {"symbol_code": symbol}, "details": d1},
            "next_6_hours": {"summary": {"symbol_code": symbol},
                             "details": dict({"precipitation_amount": rain * 6},
                                             **({"probability_of_precipitation": pp} if pp is not None else {}))}}
    if symbol12:
        data["next_12_hours"] = {"summary": {"symbol_code": symbol12},
                                 "details": {"probability_of_precipitation": pp12} if pp12 is not None else {}}
    return {"time": t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "data": data}


def wrap(series):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-0.903, 52.24, 70]},
            "properties": {"meta": {"updated_at": "2026-10-24T12:00:00Z"}, "timeseries": series}}


def demo_weather(start: date = date(2026, 10, 20), days: int = 20):
    """The weather board's demo: a partly cloudy 13 degrees on 24 Oct at 15:40, then rain, cloud and
    sun, the same four days round and round so every demo's 'today' has a forecast."""
    series = []
    for k in range(days):
        d = start + timedelta(days=k)
        sym, hi, lo, pp = DAYS[(d - BASE).days % len(DAYS)]
        for h in range(24):
            local = datetime(d.year, d.month, d.day, h, tzinfo=LONDON)
            f = (h - 5) / 9.0 if 5 <= h <= 14 else ((29 - h) / 15.0 if h > 14 else 0.0)
            temp = round(lo + (hi - lo) * max(0.0, min(1.0, f)), 1)
            if d == BASE and h == 15:
                temp = 13.4                       # the demo's "now"
            part = "_day" if 7 <= h < 18 else "_night"
            series.append(entry(local, temp, sym + ("" if sym == "cloudy" or sym in RAINY else part), pp,
                                rain=1.0 if sym in RAINY else 0.0,
                                symbol12=sym + ("" if sym == "cloudy" or sym in RAINY else "_day") if h == 6 else None,
                                pp12=pp if h == 6 else None))
    return wrap(series)


def matchday_weather():
    """Kick-off weather at the ground, 27 Oct (hours in GMT): light rain, 9 degrees rising 0.3 an hour,
    rain chance 20% rising 1 an hour, 14 mph wind."""
    series = []
    for h in range(24):
        t = datetime(2026, 10, 27, h, tzinfo=timezone.utc)
        series.append(entry(t, round(9 + h * 0.3, 1), "lightrain", 20 + h, rain=0.4, wind=6.2587, hum=85))
    return wrap(series)


PLACE = [{"lat": "52.2405", "lon": "-0.9027", "name": "Northampton", "display_name": "Northampton, England",
          "address": {"town": "Northampton", "county": "West Northamptonshire", "state": "England",
                      "country": "United Kingdom", "country_code": "gb"}}]


def answer(key: str):
    """The pretend answer for a request key, or None when it isn't MET's or Nominatim's."""
    if "api.met.no" in key:
        return demo_weather()
    if "nominatim.openstreetmap.org" in key:
        return PLACE
    return None
