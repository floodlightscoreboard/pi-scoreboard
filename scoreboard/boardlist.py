# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Add, duplicate and remove boards from Settings (review W5), so a new competition,
a second countdown or a weather board for somewhere else doesn't need config.yaml.

New boards start from the matching board in config.starter.yaml (so they get the
same sensible settings a new install gets), then take your answers. Every change is
checked by building the boards before config.yaml is written, the previous file is
kept as config.yaml.bak, and the last removal can be undone for ten minutes."""
from __future__ import annotations

import copy
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional

import yaml

from . import settings, teamfinder, yamledit
from .leagues import LEADERBOARDS, LEAGUES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STARTER = os.path.join(ROOT, "config.starter.yaml")

# What can be added, in the order the page lists them. "ask" is what the form asks for.
TYPES = [
    {"kind": "league", "group": "Sport", "label": "A league or cup",
     "note": "Results, fixtures, live scores and the table", "ask": ["league"]},
    {"kind": "countdown", "group": "Sport", "label": "Countdown to a team's next match",
     "note": "Also starts the match-day show for that team", "ask": ["team"]},
    {"kind": "leaderboard", "group": "Sport", "label": "Golf or racing",
     "note": "The leaderboard or timing tower while an event is on", "ask": ["leaderboard"]},
    {"kind": "fights", "group": "Sport", "label": "Fight night (UFC)",
     "note": "In fight week: the main event, live rounds and the results", "ask": []},
    {"kind": "tennis", "group": "Sport", "label": "Tennis",
     "note": "Live set scores and results from the Grand Slams (or every tournament)", "ask": []},
    {"kind": "cricket", "group": "Sport", "label": "Cricket",
     "note": "England, your county or both: live scores ball by ball", "ask": []},
    {"kind": "fixtures", "group": "Sport", "label": "Coming up",
     "note": "Your teams' results today and every fixture this week", "ask": []},
    {"kind": "clock", "group": "Everyday", "label": "Clock",
     "note": "Time and date, with your next match underneath", "ask": []},
    {"kind": "calendar", "group": "Everyday", "label": "Your calendar",
     "note": "Today's and tomorrow's events from Google, Apple or Outlook, with a reminder before each", "ask": []},
    {"kind": "weather", "group": "Everyday", "label": "Weather",
     "note": "Now and the next few days, for a place you choose", "ask": ["place"]},
    {"kind": "text", "group": "Everyday", "label": "A message",
     "note": "Two lines of your own, e.g. a welcome", "ask": ["text"]},
    {"kind": "stocks", "group": "Everyday", "label": "Stocks",
     "note": "Indices or shares (Yahoo Finance symbols)", "ask": ["symbols"]},
    {"kind": "gifs", "group": "Everyday", "label": "Your GIFs",
     "note": "Plays the .gif files in the pi-scoreboard/gifs folder", "ask": []},
    {"kind": "fpl", "group": "Accounts", "label": "Fantasy Premier League",
     "note": "Your gameweek, mini-leagues and team", "ask": ["teamId"]},
    {"kind": "spotify", "group": "Accounts", "label": "Spotify",
     "note": "What's playing. Needs tools/spotify_auth.py run once on the Pi (see the Guide)", "ask": []},
]
KINDS = {t["kind"]: t for t in TYPES}

LEAGUE_GROUPS = [("Rugby", "rugby"), ("Football", "soccer"), ("US sports", None)]
_NAME = re.compile(r"^[A-Za-z0-9 .&'()\-]{2,60}$")
_SYMBOL = re.compile(r"^[A-Za-z0-9.^=&\-]{1,20}$")
UNDO_FOR = 600.0

_undo: Dict[str, Any] = {}               # the last removal: {"at", "index", "block", "title"}
_undo_lock = threading.Lock()


# --------------------------------------------------------------------- what the page needs
def catalogue(cfg: dict) -> dict:
    groups = []
    for title, sport in LEAGUE_GROUPS:
        keys = [k for k, lg in LEAGUES.items()
                if (lg.sport == sport if sport else lg.sport not in ("rugby", "soccer"))]
        groups.append({"group": title, "leagues": [{"key": k, "name": LEAGUES[k].name} for k in keys]})
    have = {str(b.get("league", "")).lower() for b in cfg.get("boards") or []
            if isinstance(b, dict) and str(b.get("type", "")).lower() == "league"}
    from .yourteams import from_config
    favs = from_config(cfg).mine() if isinstance(cfg.get("yourTeams"), list) else \
        [str(t) for t in (cfg.get("sportsDefaults") or {}).get("favoriteTeams") or []]
    return {"types": TYPES, "leagues": groups, "have": sorted(have),
            "leaderboards": [{"key": k, "name": lg.name} for k, lg in LEADERBOARDS.items()],
            "countdownLeagues": {k: teamfinder.countdown_leagues(k) for k in LEAGUES},
            "favourites": favs}


# --------------------------------------------------------------------- building a new board
def _starter() -> List[dict]:
    try:
        with open(STARTER, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return [b for b in data.get("boards") or [] if isinstance(b, dict)]
    except (OSError, yaml.YAMLError):
        return []


def _template(kind: str, league: str = "") -> dict:
    for b in _starter():
        if str(b.get("type", "")).lower() != kind:
            continue
        if kind in ("league", "leaderboard") and str(b.get("league", "")).lower() != league:
            continue
        out = copy.deepcopy(b)
        out.pop("enabled", None)
        return out
    base = {"type": kind}
    if league:
        base["league"] = league
    if kind == "leaderboard":
        golf = LEADERBOARDS[league].sport == "golf"
        base.update({"layout": "table" if golf else "tower", "scrollDelay": "30ms", "horizontal": True})
    if kind == "clock":
        base.update({"style": "nextUp", "rainWarning": True})
    if kind == "fights":
        base.update({"league": "ufc", "daysAhead": 5})
    if kind == "tennis":
        base.update({"tours": ["atp", "wta"], "majorsOnly": True})
    if kind == "cricket":
        base.update({"england": True, "englandWomen": True, "county": ""})
    if kind == "calendar":
        base.update({"calendars": [], "days": "2", "reminder": 30})
    if kind == "countdown":
        base.update({"style": "crests", "lookAheadDays": 14, "boardDelay": "8s"})
    return base


def new_board(body: dict) -> dict:
    """The new board's settings from the page's answers (raises ValueError if they won't do)."""
    kind = str(body.get("kind") or "")
    if kind not in KINDS:
        raise ValueError("pick what kind of board to add")
    if kind == "league":
        key = str(body.get("league") or "").lower()
        if key not in LEAGUES:
            raise ValueError("pick a competition")
        return _template("league", key)
    if kind == "leaderboard":
        key = str(body.get("league") or "").lower()
        if key not in LEADERBOARDS:
            raise ValueError("pick golf or racing")
        return _template("leaderboard", key)
    b = _template(kind)
    if kind == "countdown":
        team = str(body.get("team") or "").strip()
        if not _NAME.match(team):
            raise ValueError("type the team's name")
        key = str(body.get("league") or "").lower()
        if key not in LEAGUES:
            raise ValueError("pick the team's league")
        b.update({"team": team, "leagues": teamfinder.countdown_leagues(key) or [key]})
    elif kind == "weather":
        place = body.get("place") or {}
        label = str(place.get("label") or "").strip()[:20]
        if not label:
            raise ValueError("pick a place")
        b.pop("location", None)
        b["label"] = label
        try:
            lat, lon = float(place["lat"]), float(place["lon"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
            b.update({"latitude": round(lat, 4), "longitude": round(lon, 4)})
        except (KeyError, TypeError, ValueError):
            if not _NAME.match(label):
                raise ValueError("pick a place from the list")
            b["location"] = label                   # the board looks it up itself
    elif kind == "text":
        text = str(body.get("text") or "").strip()
        if not text or len(text) > 80:
            raise ValueError("type a message (up to 80 letters)")
        b["text"] = text
    elif kind == "stocks":
        syms = body.get("symbols")
        syms = syms if isinstance(syms, list) else str(syms or "").split(",")
        syms = [str(s).strip() for s in syms if str(s).strip()]
        if not syms or len(syms) > 12 or not all(_SYMBOL.match(s) for s in syms):
            raise ValueError("type one to twelve symbols, e.g. FTSE, S&P500, AAPL")
        b["symbols"] = syms
    elif kind == "fpl":
        tid = str(body.get("teamId") or "").strip()
        if not tid.isdigit() or not 1 <= len(tid) <= 10:
            raise ValueError("your FPL team ID is the number in the address of your Points page")
        b["teamId"] = int(tid)
    return b


def block(board: dict, indent: int, comment: str = "") -> str:
    """A board as a ready-indented YAML list item."""
    pad = " " * indent
    lines = []
    if comment:
        lines.append("%s# %s" % (pad, comment))
    first = True
    for k, v in board.items():
        if isinstance(v, dict):
            v = "{" + ", ".join("%s: %s" % (kk, yamledit.fmt(vv)) for kk, vv in v.items()) + "}"
        else:
            v = yamledit.fmt(v)
        lines.append("%s%s%s: %s" % (pad, "- " if first else "  ", k, v))
        first = False
    return "\n".join(lines) + "\n"


def _group(b: dict) -> str:
    from .setup import _group as g
    return g(b)


# --------------------------------------------------------------------- the changes
def _read(config_path: str):
    text = open(config_path, encoding="utf-8").read()
    return text, (yaml.safe_load(text) or {})


def add(config_path: str, body: dict, validate=None) -> dict:
    """Add a board after the last one of its sort (rugby with rugby...). Returns {index, title}."""
    board = new_board(body)
    with settings._lock:
        text, cfg = _read(config_path)
        boards = cfg.get("boards") or []
        grp = _group(board)
        kind = lambda b: str(b.get("type", "")).lower() if isinstance(b, dict) else ""    # noqa: E731
        if board["type"] == "countdown":             # with the other countdowns, or under the clock
            same = ([i for i, b in enumerate(boards) if kind(b) == "countdown"] or
                    [i for i, b in enumerate(boards) if kind(b) in ("clock", "fixtures")][:1])
        else:
            same = [i for i, b in enumerate(boards) if isinstance(b, dict) and kind(b) != "countdown" and
                    _group(b) == grp]
        at = (same[-1] + 1) if same else len(boards)
        if not boards:
            raise ValueError("config.yaml has no boards list to add to")
        ind = yamledit.item_indent(text, ["boards"])
        title = settings.board_title(board)
        new = yamledit.insert_item(text, ["boards"], at, block(board, ind, "%s (added in Settings)" % title),
                                   follow=bool(same))
        if validate is not None:
            validate(yaml.safe_load(new))
        settings._write(config_path, new)
        return {"index": at, "title": title}


def duplicate(config_path: str, index: int, validate=None) -> dict:
    """A copy of a board, just below it, with all its settings (then change the copy)."""
    with settings._lock:
        text, cfg = _read(config_path)
        boards = cfg.get("boards") or []
        if not isinstance(index, int) or not 0 <= index < len(boards) or not isinstance(boards[index], dict):
            raise ValueError("no such board")
        board = copy.deepcopy(boards[index])
        ind = yamledit.item_indent(text, ["boards"])
        title = settings.board_title(board)
        new = yamledit.insert_item(text, ["boards"], index + 1, block(board, ind, "Copy of %s" % title), follow=True)
        if validate is not None:
            validate(yaml.safe_load(new))
        settings._write(config_path, new)
        return {"index": index + 1, "title": title}


def remove(config_path: str, index: int, validate=None) -> dict:
    """Remove a board. The last removal can be put back with undo() for ten minutes."""
    with settings._lock:
        text, cfg = _read(config_path)
        boards = cfg.get("boards") or []
        if not isinstance(index, int) or not 0 <= index < len(boards):
            raise ValueError("no such board")
        if len(boards) == 1:
            raise ValueError("that's the only board - switch it off instead")
        node = yamledit._sequence(text, ["boards"])
        s, e = yamledit._item_blocks(text, node)[index]
        lines = text[s:e].splitlines(True)
        while lines and (not lines[-1].strip() or yamledit._divider(lines[-1])):
            lines.pop()                                  # spacing and dividers stay put
        removed = "".join(lines)
        new = yamledit.remove_items(text, ["boards"], [index])
        if validate is not None:
            validate(yaml.safe_load(new))
        settings._write(config_path, new)
        title = settings.board_title(boards[index]) if isinstance(boards[index], dict) else "board"
        with _undo_lock:
            _undo.clear()
            _undo.update({"at": time.monotonic(), "index": index, "block": removed, "title": title})
        return {"title": title}


def undo(config_path: str, validate=None) -> dict:
    with _undo_lock:
        u = dict(_undo)
    if not u or time.monotonic() - u["at"] > UNDO_FOR:
        raise ValueError("nothing to undo")
    with settings._lock:
        text, cfg = _read(config_path)
        n = len(cfg.get("boards") or [])
        at = min(u["index"], n)
        new = yamledit.insert_item(text, ["boards"], at, u["block"])     # back exactly where it was
        if validate is not None:
            validate(yaml.safe_load(new))
        settings._write(config_path, new)
    with _undo_lock:
        _undo.clear()
    return {"index": at, "title": u["title"]}


def undo_title() -> Optional[str]:
    with _undo_lock:
        if _undo and time.monotonic() - _undo["at"] <= UNDO_FOR:
            return _undo["title"]
    return None


def warning(cfg: dict, index: int) -> str:
    """What else changes if this board goes (shown before you confirm)."""
    boards = cfg.get("boards") or []
    if not 0 <= index < len(boards) or not isinstance(boards[index], dict):
        return ""
    b = boards[index]
    kind = str(b.get("type", "")).lower()
    if kind == "countdown":
        return "The match-day show and the clock's next match for %s come from this board." % (b.get("team") or "this team")
    if kind == "weather" and sum(1 for x in boards if isinstance(x, dict) and
                                 str(x.get("type", "")).lower() == "weather") == 1:
        return "The clock's weather and rain warnings come from this board."
    if kind == "league" and str(b.get("league", "")).lower() in ("sixnations", "rwc", "wwc", "euro", "euroq"):
        return "It only shows around the tournament anyway - switching it off keeps it for next time."
    return ""
