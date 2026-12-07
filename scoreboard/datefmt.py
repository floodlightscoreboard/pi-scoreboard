# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""How dates are written, on the panel and the control pages (18 Nov 2026): the UK way, day then month
("SAT 24 OCT", 24/10), or the US way, month then day ("SAT OCT 24", 10/24).

The setting is `dateFormat`, chosen in Setup (step 3) or Settings › Panel look:
- `auto` (the default) goes by where you are: the country saved with your place in Setup, or else
  your time zone's country. It's US-style for the US and its territories, and UK-style everywhere
  else. With no place set, it's UK-style.
- `uk` or `us` sets it whatever the place.

Times (24 or 12 hour) are a separate setting, per board."""
from __future__ import annotations

import os
from datetime import date, datetime
from typing import Optional, Union

D = Union[date, datetime]

MDY = {"US", "PR", "GU", "AS", "VI", "MP", "UM"}   # the US and its territories write month first
CHOICES = ("auto", "uk", "us")
_STATE = {"order": "dmy", "setting": "auto", "country": ""}
_ZONES = {}


def _zone_country(tz: str) -> str:
    """The country a time zone belongs to (zone1970.tab / zone.tab on the Pi), '' if unknown."""
    if not tz:
        return ""
    if not _ZONES:
        for name in ("zone.tab", "zone1970.tab"):
            try:
                with open(os.path.join("/usr/share/zoneinfo", name), encoding="utf-8") as f:
                    for line in f:
                        if line.startswith("#"):
                            continue
                        parts = line.rstrip("\n").split("\t")
                        if len(parts) >= 3:
                            _ZONES.setdefault(parts[2], parts[0].split(",")[0])
            except OSError:
                continue
        if not _ZONES:                           # no table (not a normal Linux): the common US zones
            for z in ("America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
                      "America/Phoenix", "America/Anchorage", "Pacific/Honolulu", "America/Detroit",
                      "America/Boise", "America/Indiana/Indianapolis", "America/Kentucky/Louisville"):
                _ZONES[z] = "US"
            _ZONES["_"] = ""
    return _ZONES.get(tz, "")


def order_for(cfg: Optional[dict]) -> str:
    """'mdy' or 'dmy' for these settings."""
    cfg = cfg or {}
    setting = str(cfg.get("dateFormat") or "auto").strip().lower()
    if setting == "us":
        return "mdy"
    if setting == "uk":
        return "dmy"
    country = str(cfg.get("country") or "").strip().upper() or _zone_country(str(cfg.get("timezone") or ""))
    return "mdy" if country in MDY else "dmy"


def configure(cfg: Optional[dict]) -> str:
    """Called when the settings load or change."""
    _STATE["setting"] = str((cfg or {}).get("dateFormat") or "auto").lower()
    _STATE["country"] = str((cfg or {}).get("country") or "").upper()
    _STATE["order"] = order_for(cfg)
    return _STATE["order"]


def us() -> bool:
    return _STATE["order"] == "mdy"


def _day(d: D, zero: bool) -> str:
    return "%02d" % d.day if zero else str(d.day)


def dm(d: D, zero: bool = False, month: str = "%b") -> str:
    """'24 Oct' or 'Oct 24'."""
    return ("%s %s" % (d.strftime(month), _day(d, zero))) if us() else ("%s %s" % (_day(d, zero), d.strftime(month)))


def wdm(d: D, zero: bool = True, month: str = "%b", weekday: str = "%a") -> str:
    """'Sat 24 Oct' or 'Sat Oct 24' (zero=True keeps '05', as the panel always has)."""
    return "%s %s" % (d.strftime(weekday), dm(d, zero, month))


def long(d: D) -> str:
    """'Saturday 24 October' or 'Saturday, October 24'."""
    return ("%s, %s %d" % (d.strftime("%A"), d.strftime("%B"), d.day)) if us() \
        else "%s %d %s" % (d.strftime("%A"), d.day, d.strftime("%B"))


def numeric(d: D) -> str:
    """'24/10' or '10/24'."""
    return d.strftime("%m/%d") if us() else d.strftime("%d/%m")


def span(a: D, b: D) -> str:
    """Two dates: 'Sat 24-Sun 25 Oct' / 'Sat Oct 24-Sun 25' in one month, '31 Oct-01 Nov' / 'Oct 31-Nov 01'
    across two."""
    if a.month == b.month:
        if us():
            return "%s %s %s-%s %s" % (a.strftime("%a"), a.strftime("%b"), _day(a, True), b.strftime("%a"),
                                       _day(b, True))
        return "%s-%s %s" % (a.strftime("%a %d"), b.strftime("%a"), dm(b, True))
    return "%s-%s" % (dm(a, True), dm(b, True))
