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


def _summary(data: dict) -> None:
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
