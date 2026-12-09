# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Kick-off moved (Dec 2026, wishlist W16): when one of your teams' fixtures changes its kick-off
time (a TV pick, a police request), a banner: "MOVED NOR V BAT  SUN 16:30".

The fixtures come from the lists the countdown and Coming up boards already read (no new
requests). The board remembers each upcoming game of yours and its kick-off in
data/kickoffs.json; a later reading at least 10 minutes different, still in the future, is a
move. Times at midnight are ESPN's "not set yet", so a game moving from midnight isn't called a
move, and the first time the board sees a game it only remembers it. Games over two days old
are forgotten. `alerts.kickOffMoved` (on); the banner goes through the alerts, so it follows
their switch too.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

log = logging.getLogger(__name__)

MOVE = 600.0          # seconds: smaller changes are ESPN tidying, not a move
FORGET = timedelta(days=2)


class Kickoffs:
    def __init__(self, ctx, path: str):
        self.ctx, self.path = ctx, path
        self.enabled = True
        self._lock = threading.Lock()
        self._known: Dict[str, dict] = {}
        self._dirty = False
        try:
            with open(path) as f:
                data = json.load(f)
            self._known = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self._known = {}

    def configure(self, cfg: Optional[dict]):
        self.enabled = (cfg or {}).get("kickOffMoved", True) is not False

    def note(self, g, key: str = ""):
        """A game of yours as a fixtures list has it now. Says so if its kick-off has moved."""
        start = getattr(g, "start", None)
        gid = str(getattr(g, "id", "") or "")
        if not gid or start is None or getattr(g, "state", "") != "pre":
            return
        now = self.ctx.clock.now()
        if start <= now:
            return
        iso = start.astimezone(timezone.utc).isoformat()
        with self._lock:
            old = self._known.get(gid)
            self._known[gid] = {"start": iso, "key": key}
            if old is None or old.get("start") == iso:
                self._dirty = self._dirty or old is None
                return
            self._dirty = True
        try:
            was = datetime.fromisoformat(old["start"])
        except (KeyError, ValueError):
            return
        if abs((start - was).total_seconds()) < MOVE or self._unset(was):
            return
        self._moved(g, was, start)

    def _unset(self, t: datetime) -> bool:
        local = self.ctx.clock.local(t)
        return local.hour == 0 and local.minute == 0

    def _moved(self, g, was: datetime, now_at: datetime):
        local = self.ctx.clock.local(now_at)
        when = local.strftime("%a %H:%M").upper()
        teams = "%s V %s" % (g.home.abbr, g.away.abbr)
        log.info("kick-off moved: %s from %s to %s", teams,
                 self.ctx.clock.local(was).strftime("%a %d %b %H:%M"), local.strftime("%a %d %b %H:%M"))
        al = getattr(self.ctx, "alerts", None)
        if self.enabled and al is not None:
            from . import design
            al.push_text("MOVED", teams, design.c("HONOUR"), when)

    def save(self):
        """Forget games long gone and write the file if anything changed (the poller, now and then)."""
        cutoff = self.ctx.clock.now() - FORGET
        with self._lock:
            for gid in list(self._known):
                try:
                    if datetime.fromisoformat(self._known[gid]["start"]) < cutoff:
                        self._known.pop(gid)
                        self._dirty = True
                except (KeyError, ValueError):
                    self._known.pop(gid)
            if not self._dirty:
                return
            data, self._dirty = dict(self._known), False
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w") as f:
                json.dump(data, f)
            os.replace(tmp, self.path)
        except OSError as e:
            log.debug("kick-offs: %s", e)
