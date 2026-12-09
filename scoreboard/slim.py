# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""ESPN's answers, without the parts the board never reads (memory, 16 Nov 2026).

A live NFL match page is about 600 KB, three quarters of it every play of every drive; an NBA
one carries its videos and win-probability chart; every game in a list of scores comes with
links, highlights and headlines. The board reads none of that, but it kept all of it in memory
(as Python objects, several times the size) for every game it had looked at in the last six
hours, and read it afresh every 10-30 seconds during a game. On a Sunday evening of US sport
that was most of the board's memory, and the constant churn is what left the Pi's memory in
pieces (the 72-hour runs of 8-16 Nov: +24% to +41%).

`answer(key, data)` takes those parts out, in place, as the answer arrives (net.Http.slim).
Only parts that nothing in the board reads are listed here: tests/review_test.py checks that
match pages and lists read the same with and without it, and two real games (Bills @ Jets and
Spain v England, 15 Nov 2026) replayed identically, event for event and frame for frame. The match recorder still
gets every answer whole (recordings are for building new features, too).
"""
from __future__ import annotations

import re
from typing import Any

# a match page (…/summary?event=…)
SUMMARY_DROP = ("drives", "news", "videos", "winprobability", "commentary", "odds", "pickcenter",
                "againstTheSpread", "article", "predictor", "ticketsInfo", "shop")
ATHLETE_DROP = ("jerseyImages", "links", "headshot", "flag")
# a list of scores (…/scoreboard)
EVENT_DROP = ("links",)
COMPETITION_DROP = ("highlights", "headlines", "tickets", "odds")
COMPETITOR_DROP = ("leaders", "probables")


def _drop(d: Any, names) -> None:
    if isinstance(d, dict):
        for n in names:
            d.pop(n, None)


ADDED = re.compile(r"announced\s+(\d+)\s+minutes?\s+of\s+added\s+time", re.I)


def added_time(data: dict) -> list:
    """The fourth official's announcements, from the commentary ("Fourth official has announced 4
    minutes of added time.", at 45' and 90'): [{'minutes', 'clock', 'period'}]. Kept as the
    commentary itself is dropped (Dec 2026, the fourth official's board)."""
    out = []
    for c in data.get("commentary") or []:
        if not isinstance(c, dict):
            continue
        m = ADDED.search(_s(c.get("text")))
        if not m:
            continue
        clock = _s((c.get("time") or {}).get("displayValue")) if isinstance(c.get("time"), dict) else ""
        play = c.get("play") if isinstance(c.get("play"), dict) else {}
        period = (play.get("period") or {}).get("number") if isinstance(play.get("period"), dict) else None
        mins = re.match(r"\s*(\d+)", clock)
        if not period:
            period = 1 if mins and int(mins.group(1)) <= 45 else 2
        out.append({"minutes": int(m.group(1)), "clock": clock, "period": int(period)})
    return out


def _s(v) -> str:
    return v if isinstance(v, str) else ""


def current_drive(data: dict) -> dict:
    """The NFL drive in progress from the match page (Dec 2026, the drive tracker): where it started
    ("KC 25"), whose it is, its plays and yards. {} between drives or for other sports."""
    cur = (data.get("drives") or {}).get("current") if isinstance(data.get("drives"), dict) else None
    if not isinstance(cur, dict) or not cur:
        return {}
    st = cur.get("start") or {}
    return {"start": _s(st.get("text")), "team": str((cur.get("team") or {}).get("id") or ""),
            "plays": cur.get("offensivePlays") or 0, "yards": cur.get("yards") or 0, "id": str(cur.get("id") or "")}


def _summary(data: dict) -> None:
    if data.get("commentary") and "_addedTime" not in data:
        data["_addedTime"] = added_time(data)
    if data.get("drives") and "_drive" not in data:
        data["_drive"] = current_drive(data)
    _drop(data, SUMMARY_DROP)
    for r in data.get("rosters") or []:                  # line-ups: the name, number and place are all that's read
        if not isinstance(r, dict):
            continue
        for p in r.get("roster") or []:
            if isinstance(p, dict):
                p.pop("stats", None)
                _drop(p.get("athlete"), ATHLETE_DROP)
        team = r.get("team")
        if isinstance(team, dict):
            team.pop("links", None)
    for c in ((data.get("header") or {}).get("competitions") or []) if isinstance(data.get("header"), dict) else []:
        _competition(c)


def _competition(c: Any) -> None:
    if not isinstance(c, dict):
        return
    _drop(c, COMPETITION_DROP)
    st = c.get("status")
    if isinstance(st, dict):
        st.pop("featuredAthletes", None)
    for side in c.get("competitors") or []:
        if isinstance(side, dict):
            _drop(side, COMPETITOR_DROP)
            team = side.get("team")
            if isinstance(team, dict):
                team.pop("links", None)


def _scoreboard(data: dict) -> None:
    events = data.get("events")
    for ev in events if isinstance(events, list) else []:
        if not isinstance(ev, dict):
            continue
        _drop(ev, EVENT_DROP)
        comps = ev.get("competitions")
        for c in comps if isinstance(comps, list) else []:
            _competition(c)


def answer(key: str, data: Any) -> Any:
    """`data` (ESPN's answer for the address `key`) without what the board never reads. Changes
    it in place and returns it; anything that isn't one of ESPN's lists or match pages is left alone."""
    if not isinstance(data, dict) or "espn.com" not in key:
        return data
    path = key.split("?", 1)[0]
    try:
        if path.endswith("/summary"):
            _summary(data)
        elif path.endswith("/scoreboard") and "/golf/" not in path and "/racing/" not in path:
            _scoreboard(data)
    except Exception:            # (never the reason an answer is lost: leave it as it came)
        pass
    return data
