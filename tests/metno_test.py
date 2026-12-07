#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Weather from MET Norway and place search from OpenStreetMap (metno.py, 18 Nov 2026): the answers come
out in the shape the boards were written for, every request says who we are, and the usage rules are kept.

    python3 tests/metno_test.py
"""
import os
import sys
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import metno  # noqa: E402
import metno_fixture  # noqa: E402

FAILS = []


def check(name, ok):
    print("%s %s" % ("ok  " if ok else "FAIL", name))
    if not ok:
        FAILS.append(name)


LONDON = ZoneInfo("Europe/London")


class Clock:
    def __init__(self, now):
        self._now = now

    def now(self):
        return self._now


class Http:
    def __init__(self):
        self.calls, self.held = [], {}

    def get_json(self, url, ttl=60, params=None, headers=None, essential=None):
        self.calls.append((url, ttl, dict(params or {}), dict(headers or {})))
        key = (url, tuple(sorted((params or {}).items())))
        if key not in self.held:                  # the same answer object while it's fresh, like net.Http
            self.held[key] = metno_fixture.answer(url)
        return self.held[key]

    def peek(self, url, params=None):
        return None


class Ctx:
    def __init__(self, now):
        self.clock, self.http = Clock(now), Http()


# ---------------------------------------------------------------- symbols
check("symbols: partly cloudy by day is WMO 2", metno.wmo("partlycloudy_day") == 2)
check("...rain 63, light rain showers 80, heavy snow 75", (metno.wmo("rain"), metno.wmo("lightrainshowers_night"),
                                                         metno.wmo("heavysnow")) == (63, 80, 75))
check("...anything with thunder is 95", metno.wmo("heavyrainshowersandthunder_day") == 95)
check("...unknown is None", metno.wmo("") is None and metno.wmo("nonsense") is None)

# ---------------------------------------------------------------- sunrise and sunset (no request)
r, s = metno.sun_times(date(2026, 6, 21), 51.5074, -0.1278)
rl, sl = r.astimezone(LONDON), s.astimezone(LONDON)
check("London, midsummer: sunrise about 04:43, sunset about 21:21 (%s, %s)" % (rl.strftime("%H:%M"),
                                                                            sl.strftime("%H:%M")),
      abs((rl.hour * 60 + rl.minute) - (4 * 60 + 43)) <= 3 and abs((sl.hour * 60 + sl.minute) - (21 * 60 + 21)) <= 3)
r, s = metno.sun_times(date(2026, 12, 21), 51.5074, -0.1278)
check("London, midwinter: about 08:04 and 15:53", abs((r.hour * 60 + r.minute) - (8 * 60 + 4)) <= 3
      and abs((s.hour * 60 + s.minute) - (15 * 60 + 53)) <= 3)
check("Tromso in December: no sunrise at all", metno.sun_times(date(2026, 12, 21), 69.65, 18.96) == (None, None))

# ---------------------------------------------------------------- the forecast, in the boards' shape
now = datetime(2026, 10, 24, 15, 40, tzinfo=LONDON)
ctx = Ctx(now)
fc = metno.forecast(ctx, 52.24051, -0.90271, days=4)
url, ttl, params, headers = ctx.http.calls[-1]
check("asks MET's Locationforecast 2.0", url == metno.LOCATION)
check("...at 3 decimal places (MET's terms allow at most 4)", params == {"lat": "52.241", "lon": "-0.903"})
check("...kept for at least 30 minutes", ttl >= 1800)
check("...with a User-Agent naming the board and where to find it",
      headers.get("User-Agent", "").startswith("pi-floodlight-scoreboard/") and metno.HOME in headers["User-Agent"]
      and "floodlightscoreboard@gmail.com" in headers["User-Agent"])
cur, daily = fc["current"], fc["daily"]
check("now: 13.4 degrees, partly cloudy, daytime", (cur["temperature_2m"], cur["weather_code"], cur["is_day"]) ==
      (13.4, 2, 1))
check("...no wind given, so no 'feels like' and no wind line", cur["apparent_temperature"] is None
      and cur["wind_speed_10m"] is None)
check("days: from today, local dates", daily["time"] == ["2026-10-24", "2026-10-25", "2026-10-26", "2026-10-27"])
check("...the look of each day (MET's 12-hour symbol from 06:00)", daily["weather_code"] == [2, 63, 3, 0])
check("...highs and lows", daily["temperature_2m_max"] == [15, 13, 12, 14] and
      daily["temperature_2m_min"] == [8, 9, 6, 5])
check("...chance of rain", daily["precipitation_probability_max"] == [10, 80, 30, 0])
check("...sunrise and sunset worked out (24 Oct, Northampton: about 07:40 and 17:50)",
      daily["sunrise"][0][11:13] == "07" and daily["sunset"][0][11:13] == "17")
check("rain in quarters for the next three hours (none today)", len(fc["minutely_15"]["time"]) == 12
      and not any(fc["minutely_15"]["precipitation"]))
ctx2 = Ctx(datetime(2026, 10, 25, 11, 5, tzinfo=LONDON))
rain = metno.forecast(ctx2, 52.24, -0.90)["minutely_15"]
check("...and on the rainy day, the hour's rain split in four", rain["precipitation"][:4] == [0.25] * 4)
fah = metno.forecast(Ctx(now), 52.24, -0.90, metric=False)
check("Fahrenheit when the board isn't metric (13.4 C = 56.1 F)", fah["current"]["temperature_2m"] == 56.1)
check("the same minute asks once and works it out once", metno.forecast(ctx, 52.24051, -0.90271, days=4) is fc)

# ---------------------------------------------------------------- kick-off weather, in GMT
md = metno.convert(metno_fixture.matchday_weather(), 52.24, -0.90, days=3, tz=timezone.utc,
                   now=datetime(2026, 10, 27, 9, 0, tzinfo=timezone.utc))
i = md["hourly"]["time"].index("2026-10-27T15:00")
check("match day: 15:00 GMT is 13.5 degrees, light rain, 35%% rain, 14 mph (%s)" % [
    md["hourly"][k][i] for k in ("temperature_2m", "weather_code", "precipitation_probability", "wind_speed_10m")],
    (md["hourly"]["temperature_2m"][i], md["hourly"]["weather_code"][i], md["hourly"]["precipitation_probability"][i],
     md["hourly"]["wind_speed_10m"][i]) == (13.5, 61, 35, 14.0))
check("...feels like has wind to work with now (9 C, 22.5 km/h: about 6 C)",
      5.0 <= metno.feels_like(9.0, 6.2587, 85) <= 7.0)

# ---------------------------------------------------------------- place search
ctx = Ctx(now)
found = metno.places(ctx, "Northampton")
url, ttl, params, headers = ctx.http.calls[-1]
check("place search asks OpenStreetMap's Nominatim", url == metno.NOMINATIM)
check("...with our User-Agent (the usage policy asks for one that names the app)",
      metno.HOME in headers.get("User-Agent", ""))
check("...kept for 30 days", ttl >= 86400 * 30)
check("...towns and villages only, in English", params.get("featureType") == "settlement"
      and params.get("accept-language") == "en")
check("...Northampton, West Northamptonshire, England, in Europe/London", found == [
    {"name": "Northampton", "area": "West Northamptonshire, England", "lat": 52.2405, "lon": -0.9027,
     "timezone": "Europe/London", "country": "GB"}])
check("...one letter isn't searched", metno.places(ctx, "N") == [] and len(ctx.http.calls) == 1)
import time  # noqa: E402
t0 = time.monotonic()
metno.places(ctx, "Northampton")
metno.places(ctx, "Bath")
check("...never more than one request a second", time.monotonic() - t0 >= metno.GAP)

# ---------------------------------------------------------------- nothing left on Open-Meteo
ROOT = os.path.dirname(HERE)
left = []
for base in ("scoreboard", os.path.join("premium", "scoreboard")):
    for dp, _dn, fn in os.walk(os.path.join(ROOT, base)):
        for f in fn:
            if f.endswith(".py"):
                with open(os.path.join(dp, f), encoding="utf-8") as fh:
                    if "open-meteo.com" in fh.read():
                        left.append(f)
check("no code still asks Open-Meteo (%s)" % ", ".join(left), not left)

print("ALL GOOD" if not FAILS else "SOME CHECKS FAILED")
sys.exit(1 if FAILS else 0)
