# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Stand-ins for the premium pack's shared services, used when the pack isn't installed.

Four premium services are woven through the board (TV Sync in the data path, the Director in the
rotation, Profiles in the settings, Recording mode in every result), so free code calls them in many
places. Without the pack each is one of these: same names, and the answer that means "not in use".
The other premium services are simply None in the free board, and their callers check.

tests/free_test.py checks that every attribute free code uses on these
services exists here, so a new use can't break the free board unnoticed.
"""
from __future__ import annotations

from typing import List, Optional


class TVSync:
    """No delay: every score as ESPN has it."""
    premium = True
    favs: List[str] = []
    marked: dict = {}
    party = None
    note = None

    def __init__(self, *a, **k):
        self.favs, self.marked = [], {}

    def set(self, *a, **k):
        return None

    def set_favourites(self, favs):
        self.favs = [f for f in favs if f]

    def set_watching(self, teams):
        return None

    def mark(self, *a, **k):
        return None

    def unmark(self, *a, **k):
        return None

    def delay(self, comp: str = "") -> float:
        return 0.0

    def watching(self, g) -> bool:
        return False

    def fast(self) -> bool:
        return False

    def pace(self) -> float:
        return 10.0

    def apply(self, games, lg=None):
        return None

    def filter_plays(self, g, plays: list) -> list:
        return plays

    def table_for_tv(self, lg, groups: list) -> list:
        return groups

    def active_for(self, g) -> bool:
        return False

    def _premium(self, *a, **k) -> dict:
        return {"ok": False, "text": "TV Sync is part of Premium."}

    pause = resume = catch_up = back = _premium

    def save_history(self):
        return None

    def saw_it(self) -> dict:
        return {"ok": False, "text": "TV Sync is part of Premium."}

    def info(self) -> dict:
        return {"premium": True, "source": "off", "label": "Off", "delay": 0, "everything": False, "sources": {},
                "last": None, "taps": [], "comps": [], "pending": 0, "paused": False, "shift": 0, "pausedFor": 0,
                "watching": [], "marked": []}


class Director:
    """Off: the rotation runs in your order, nothing is split or badged."""
    premium = True
    enabled = False
    bug = None

    def configure(self, *a, **k):
        return None

    def on(self) -> bool:
        return False

    def note(self, what: str, kind: str = "decision"):
        return None

    def keep_board(self, board) -> bool:
        return True

    def keep_matchday(self, board) -> bool:
        return True

    def on_event(self, ev):
        return None

    def corner(self, img):
        return img

    def order(self, games: list, pause: float):
        return games, None                       # your order, the board's own pauses

    def split_partner(self, g):
        return None

    def score_of(self, g):
        return None

    known = score_of

    def rate(self, *a, **k):
        return None

    def spot(self, *a, **k):
        return None

    def airtime(self, *a, **k) -> float:
        return 0.0

    def shown(self, *a, **k):
        return None

    def break_games(self, *a, **k) -> list:
        return []

    def rank(self, *a, **k) -> list:
        return []

    def stale(self, g) -> bool:
        return False

    def info(self) -> dict:
        return {"premium": True, "enabled": False, "games": [], "log": [], "skipped": {"today": 0, "recent": []}}


class Profiles:
    """Always Normal: your own settings, every board allowed."""
    premium = True
    profiles: dict = {}

    def configure(self, cfg: Optional[dict]):
        return None

    def choose(self, key, seconds: float = 0.0) -> bool:
        return False

    def current(self):
        return None

    def allows(self, board) -> bool:
        return True

    def setting(self, name: str, default):
        return default

    def set_auto(self, *a, **k) -> bool:
        return False

    def tick(self, *a, **k):
        return None

    def info(self) -> dict:
        return {"premium": True, "current": "normal", "name": "Normal", "manual": False, "until": 0, "scheduled": "",
                "auto": "", "why": "", "profiles": [{"key": "normal", "name": "Normal"}]}


class Recording:
    """Nothing recorded."""
    premium = True

    def __init__(self, *a, **k):
        self.games = {}

    def record(self, *a, **k):
        return None

    def watched(self, game_id: str) -> bool:
        return False

    def has(self, game_id: str) -> bool:
        return False

    def hides_league(self, key_or_lg) -> bool:
        return False

    def mask(self, games):
        return None

    def info(self) -> list:
        return []
