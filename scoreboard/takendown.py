# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""A competition ESPN has stopped carrying is left alone, and asked after now and then.

On 22 Dec 2026, a month after its final, ESPN took the Nations Championship down: every address for it answers 400 or
404 ("League not found"). The board asked for every day of it again every five minutes, 330 times in three hours, filled
Recent problems with a warning that didn't say which competition, and marked the clock and Coming up as two days out of
date, from the copies it still held (the owner's log, 24 Dec 2026).

So, for ESPN's scores (net.py asks here first):

- three different days refused, another competition answered since the first of those, and no game of this one in the
  last two days or still to come among the answers held: it's left alone. Nothing of it is asked for, what's held is
  used without being called old, and the log says so once, by name.
- one request asks after it, 10 minutes later, then 30, then every hour. The first good answer brings all of it back.
- a competition with a game on or coming is never left alone: ESPN refusing it is ESPN's trouble, so the board keeps
  trying and shows the data's age, as before.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional
from urllib.parse import urlparse

from .leagues import of_address

log = logging.getLogger(__name__)

HOST = "site.api.espn.com"
DAYS = 3                                    # this many different days refused
RESTS = (600.0, 1800.0, 3600.0)             # left alone this long, then one request
ASKING = 60.0                               # the rest wait this long for that one's answer
JUST_PLAYED = timedelta(days=2)


def family(url: str) -> Optional[str]:
    """The competition an ESPN address is about ("rugby/17567"), or None."""
    p = urlparse(url)
    if p.netloc != HOST:
        return None
    bits = p.path.strip("/").split("/")     # apis/site/v2/sports/rugby/17567/scoreboard
    if "sports" not in bits:
        return None
    i = bits.index("sports")
    return "/".join(bits[i + 1:i + 3]) if len(bits) >= i + 4 else None


def _scores(url: str) -> bool:
    return urlparse(url).path.endswith("/scoreboard")


def _name(url: str) -> str:
    lg = of_address(url)
    return ("the " + lg.name if not lg.name.lower().startswith("the ") else lg.name) if lg else "one competition"


class TakenDown:
    def __init__(self):
        self._lock = threading.Lock()
        self._refused: Dict[str, dict] = {}     # competition -> {"since", "days", "code"}: refused since it last answered
        self._rest: Dict[str, dict] = {}        # competition -> {"until", "step"}: left alone
        self._latest: Dict[str, datetime] = {}  # competition -> its latest kick-off among the answers held
        self._good: Dict[str, float] = {}       # competition -> when ESPN last answered with its scores

    def games(self, fam: str, games) -> None:
        """espn.py: the games in an answer (held or new) about this competition."""
        starts = [g.start for g in games if g.start is not None]
        if starts:
            with self._lock:
                old = self._latest.get(fam)
                self._latest[fam] = max(starts + ([old] if old else []))

    def _wanted(self, fam: str) -> bool:
        at = self._latest.get(fam)
        return at is not None and at > datetime.fromtimestamp(time.time(), timezone.utc) - JUST_PLAYED

    def on(self, url: str) -> bool:
        """Is this address's competition being left alone? (Never lets a request through: see `leave`.)"""
        fam = family(url)
        return fam is not None and fam in self._rest

    def _start(self, url: str, fam: str) -> bool:
        """(locked) Refused often enough, while the rest of ESPN answers? Then it's left alone from now."""
        r = self._refused.get(fam)
        if r is None or len(r["days"]) < DAYS or self._wanted(fam) \
                or not any(f != fam and t > r["since"] for f, t in self._good.items()):
            return False
        self._rest[fam] = {"until": time.monotonic() + RESTS[0], "step": 0}
        log.info("ESPN isn't carrying %s at the moment (it answered %d). The board leaves it out and asks again every "
                 "hour or so", _name(url), r["code"])
        return True

    def leave(self, url: str) -> bool:
        """Should this request not be made? One goes through each time the wait is up."""
        fam = family(url)
        if fam is None or (fam not in self._rest and fam not in self._refused):
            return False
        with self._lock:
            st = self._rest.get(fam)
            if st is None:
                return self._start(url, fam)
            if self._wanted(fam):                      # a game has turned up among what's held: back to trying
                self._rest.pop(fam, None)
                return False
            if time.monotonic() < st["until"] or not _scores(url):
                return True
            st["until"], st["asking"] = time.monotonic() + ASKING, True      # this one asks; the others wait for its answer
            return False

    def refused(self, url: str, key: str, code: int) -> bool:
        """ESPN said it hasn't got this address (400, 404, 410). True: the competition is now being left alone."""
        fam = family(url)
        if fam is None or not _scores(url):
            return fam is not None and fam in self._rest
        now = time.monotonic()
        with self._lock:
            st = self._rest.get(fam)
            if st is not None:
                if st.pop("asking", False):            # (not the ones that were on their way when it was first left alone)
                    st["step"] = min(st["step"] + 1, len(RESTS) - 1)
                    st["until"] = now + RESTS[st["step"]]
                return True
            r = self._refused.setdefault(fam, {"since": now, "days": set()})
            r["code"] = code
            if len(r["days"]) < 100:
                r["days"].add(key)
            return self._start(url, fam)

    def answered(self, url: str) -> bool:
        """A good answer from ESPN. True: a competition that was left alone is back. Only the scores count: the table
        still answers, empty, when a competition's gone."""
        fam = family(url)
        if fam is None or not _scores(url):
            return False
        with self._lock:
            self._good[fam] = time.monotonic()
            self._refused.pop(fam, None)
            back = self._rest.pop(fam, None) is not None
        if back:
            log.info("ESPN is carrying %s again", _name(url))
        return back
