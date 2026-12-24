# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The live event engine (strategy step 2.1): one live stream for everything.

One background poller looks at every competition the board cares about (league
boards with your teams, alert leagues, your countdown teams' competitions) at a
pace that follows what's on:

- every 10 s while one of your teams is playing (or about to kick off),
- every 30 s while other games in it are live (alert leagues only: elsewhere nothing
  reacts to other people's games, and the league boards fetch their own scores),
- every 60 s when something kicks off within 30 minutes (yours, or in an alert league),
- every 10 minutes when nothing's on.

Each reading goes through one memory of every game, which turns changes into
events: kickoff, score (side and points, only when a score goes past the best
seen, so an ESPN glitch that drops a score and puts it back never fires twice),
card, halftime, period, final - plus a "reading" for every look at a live game.
Boards that fetch scores for themselves hand their readings in too
(`feed`), so whichever sees a change first fires it, once.

Subscribers: celebrations (your teams), goal/try alerts (everyone else), the
Pulse's readings, and the Health page's recent events. TV Sync is applied at
the source (the ESPN client), so every subscriber sees the game as your TV does.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from .faults import fault

log = logging.getLogger(__name__)

FAST, LIVE, SOON, IDLE = 10.0, 30.0, 60.0, 600.0
RETRY = 20.0               # a competition whose reading failed unexpectedly is tried again this soon
LIVE_GRACE = 60.0          # Health: no answer for the pace plus this long = ESPN isn't answering
CONFIRM = 4.0       # a score going down counts when read again this many seconds later (P1.5)
# ...the NHL: ESPN takes a goal off while it's looked at and puts it back (11 Nov 2026: twice, for
# 17 s and 81 s, both goals stood), so a drop has to last this long before it's NO GOAL
CONFIRM_SPORT = {"hockey": 150.0}
KINDS = ("kickoff", "score", "card", "halftime", "period", "final", "reading", "ruled_out", "correction")


@dataclass
class Event:
    kind: str
    game: object
    key: str                     # league key, e.g. prem
    lg: object
    side: Optional[str] = None   # "home" / "away" for score and card
    delta: int = 0               # points (score)
    prev_state: str = ""
    play: Optional[dict] = None  # the card
    at: float = field(default_factory=time.time)
    mine: bool = False           # involves one of your teams


def _int(v) -> Optional[int]:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _half_time(g) -> bool:
    d = (g.detail or "").upper().replace(" ", "").replace("-", "")
    return d in ("HT", "HALFTIME") or "HALFTIME" in d


class EventEngine:
    def __init__(self, ctx):
        self.ctx = ctx
        self.lock = threading.Lock()
        self.favs: List[str] = []
        self.watching = None                  # TV Sync's watching(game): national teams, party game, marked
        self.tv_pace = None                   # TV Sync's pace(): 5 s with a delay set
        self.rivals: List[str] = []
        self._subs: List[Tuple[Callable[[Event], None], Tuple[str, ...]]] = []
        self._seen: Dict[str, dict] = {}                 # game id -> memory
        self._results: set = set()                        # finished games already reported
        self._comps: Dict[str, dict] = {}                # league key -> {'lg', 'next', 'last', 'pace', 'why'}
        self.recent: deque = deque(maxlen=40)            # for the Health page
        self._live_yesterday: Dict[str, bool] = {}        # league key -> a live game is filed under yesterday

    # ------------------------------------------------------------- set-up
    def subscribe(self, fn: Callable[[Event], None], kinds: Sequence[str] = KINDS):
        self._subs.append((fn, tuple(kinds)))

    def watch(self, key: str, lg, why: str):
        """Look after this competition (why: 'board', 'alerts', 'countdown')."""
        with self.lock:
            c = self._comps.setdefault(key, {"lg": lg, "next": 0.0, "last": None, "pace": IDLE, "why": set()})
            c["why"].add(why)

    def reset_watch(self):
        with self.lock:
            self._comps.clear()

    # ------------------------------------------------------------- polling
    def due(self) -> float:
        """Seconds until the next competition is due."""
        now = time.monotonic()
        with self.lock:
            nxt = [c["next"] for c in self._comps.values()]
        return max(0.0, min(nxt) - now) if nxt else IDLE

    def poll(self, force: bool = False) -> int:
        """Look at every competition that's due; returns how many were read."""
        now = time.monotonic()
        with self.lock:
            due = [(k, c) for k, c in self._comps.items() if force or now >= c["next"]]
        for key, c in due:
            try:
                self.poll_league(key, c["lg"])
            except Exception as e:
                # one competition's reading failed somewhere nobody expected: the others (your game's
                # among them) are still read, and this one is tried again in a while rather than at
                # once, for ever (code review, 16 Nov 2026)
                self.failed = getattr(self, "failed", 0) + 1
                log.warning("events %s: %s: %s - trying again in %d s", key, type(e).__name__, e, int(RETRY),
                            exc_info=log.isEnabledFor(logging.DEBUG))
                with self.lock:
                    cc = self._comps.get(key)
                    if cc is not None:
                        cc["next"] = time.monotonic() + RETRY
        return len(due)

    def poll_league(self, key: str, lg) -> list:
        espn = self.ctx.espn
        clock = self.ctx.clock
        today = clock.now().date()
        games, seen = [], set()
        with self.lock:
            c = self._comps.get(key)
            cur = c["pace"] if c else LIVE
        pace = cur if cur <= FAST else LIVE                  # your game: 10 s, or 5 s with TV Sync's delay
        # the NFL and college football: the week's list, as their boards read it. ESPN's dated list for
        # the NFL was minutes behind (up to 7.5 min, Bills @ Vikings, 9 Nov recording); the NBA's is fresh
        days = [None] if getattr(lg, "weekly", False) else [today - timedelta(days=1), today]
        for day in days:
            # a little under the pace, so every look is a fresh reading (worst case ~10 s behind ESPN).
            # Yesterday's list is only re-read every 5 minutes - unless a game in it is live: ESPN files
            # games by US Eastern date, so an overnight kick-off here (a World Cup game at 02:15) is
            # under "yesterday" and must be read at the live pace too
            fresh = max(5.0, pace - 1.0)
            ttl = fresh if day == today or self._live_yesterday.get(key) else 300.0
            try:
                http = getattr(self.ctx, "http", None)
                if day is None:
                    read = lambda: espn.scoreboard(lg, live_ttl=fresh, idle_ttl=fresh)    # noqa: E731
                else:
                    read = lambda: espn.day(lg, day, ttl)                                   # noqa: E731
                if cur <= FAST and hasattr(http, "essential"):      # your game is on: this poll is kept going if ESPN asks us to slow down
                    with http.essential():
                        sb = read()
                else:
                    sb = read()
            except Exception as e:
                fault(log, "events %s" % key, e)
                continue
            if day is not None and day != today:
                now = clock.now()
                self._live_yesterday[key] = any(
                    g.state == "in" or (g.state == "pre" and g.start is not None and
                                        -3 * 3600 < (g.start - now).total_seconds() < 15 * 60) for g in sb.games)
            for g in sb.games:
                if g.id not in seen:
                    seen.add(g.id)
                    games.append(g)
        if getattr(lg, "sport", "") == "hockey":          # the NHL: the scoreboard's last play, while it's there
            from . import ussports
            for g in games:
                try:
                    ussports.observe(g)
                except Exception as e:
                    fault(log, "nhl last play", e)
        self.feed(key, lg, games)
        self._schedule(key, games)
        return games

    def _fast_now(self, key, lg) -> bool:
        with self.lock:
            c = self._comps.get(key)
            return bool(c) and c["pace"] <= FAST

    def _schedule(self, key: str, games):
        now = self.ctx.clock.now()
        mine = [g for g in games if (self.favs and g.involves(self.favs)) or (self.watching and self.watching(g))]
        fast = FAST
        if self.tv_pace is not None:
            try:
                fast = min(FAST, float(self.tv_pace()))
            except Exception:
                pass

        def soon(g, mins):
            return g.state == "pre" and g.start and (g.start - now).total_seconds() < mins * 60
        with self.lock:
            c = self._comps.get(key)
            alerts = bool(c) and "alerts" in c["why"]
        # other people's games only matter where alerts are on (league boards fetch their
        # own scores as they come round), so elsewhere only your games speed things up
        if any(g.live for g in mine) or any(soon(g, 15) for g in mine):
            pace = fast
        elif any(g.live and (alerts or (self.rivals and g.involves(self.rivals))) for g in games):
            pace = LIVE
        elif any(soon(g, 30) for g in (games if alerts else mine)):
            pace = SOON
        else:
            pace = IDLE
        with self.lock:
            c = self._comps.get(key)
            if c is not None:
                c["pace"], c["last"], c["next"] = pace, time.time(), time.monotonic() + pace

    # ------------------------------------------------------------- the memory
    def feed(self, key: str, lg, games: Sequence):
        """A reading of these games (from the poller or a board): fire what changed."""
        out: List[Event] = []
        with self.lock:
            for g in games:
                out += self._diff(key, lg, g)
                if self._new_result(g):
                    out.append(Event("result", g, key, lg, mine=bool(self.favs) and g.involves(self.favs)))
        for ev in out:
            self._emit(ev)

    def _new_result(self, g) -> bool:
        """A finished game not reported yet (the Almanac logs every result the board sees)."""
        if g.state != "post" or not getattr(g, "completed", False) or getattr(g, "hidden", False):
            return False
        if _int(g.home.score) is None or _int(g.away.score) is None:
            return False
        done = self._results
        if g.id in done:
            return False
        if len(done) > 20000:
            done.clear()
        done.add(g.id)
        return True

    def _diff(self, key, lg, g) -> List[Event]:
        mine = bool(self.favs) and g.involves(self.favs)
        hs, as_ = _int(g.home.score), _int(g.away.score)
        cards = [p for p in (g.plays or []) if p.get("kind") in ("yellow", "red")]
        m = self._seen.get(g.id)
        if m is None:                                   # first sighting: just remember it
            self._seen[g.id] = {"state": g.state, "best": [hs, as_], "period": g.period, "ht": _half_time(g),
                                "cards": len(cards), "t": time.time(), "mine": mine, "start": g.start,
                                "label": "%s-%s" % (g.home.abbr, g.away.abbr)}
            return [Event("reading", g, key, lg, mine=mine)] if g.state == "in" else []
        evs: List[Event] = []

        def ev(kind, **kw):
            evs.append(Event(kind, g, key, lg, prev_state=m["state"], mine=mine, **kw))
        if m["state"] == "pre" and g.state == "in":
            ev("kickoff")
        if g.state == "in" or m["state"] == "in":
            up = [now is not None and best is not None and now > best
                  for now, best in ((hs, m["best"][0]), (as_, m["best"][1]))]
            drops = m.setdefault("drop", {})
            t_now = time.time()
            for i, (side, now) in enumerate((("home", hs), ("away", as_))):
                best = m["best"][i]
                if now is not None and best is not None and now > best:
                    ev("score", side=side, delta=now - best)
                if now is None or best is None or now >= best:
                    drops.pop(i, None)
                    continue
                # the score went down (audit P1.5): a goal or try ruled out (VAR, TMO) - or, when the other
                # side went up at the same time, ESPN moving a score to the right team. ESPN sometimes
                # sends one wrong reading (a score dropping and coming straight back), so it has to be
                # read again, a few seconds later, before it counts
                d = drops.get(i)
                if d is None or d["to"] != now:
                    drops[i] = {"to": now, "t": t_now, "swap": up[1 - i]}
                elif t_now - d["t"] >= CONFIRM_SPORT.get(getattr(lg, "sport", ""), CONFIRM):
                    drops.pop(i)
                    ev("correction" if d["swap"] else "ruled_out", side=side, delta=best - now)
                    m["best"][i] = now                   # the next goal is a goal again
            if len(cards) > m["cards"]:
                for p in cards[m["cards"]:]:
                    ev("card", side="home" if p.get("team") == g.home.id else "away", play=p)
        if g.state == "in" and g.period != m["period"] and m["period"]:
            ev("period")
        ht = _half_time(g)
        if ht and not m["ht"] and g.state == "in":
            ev("halftime")
        if m["state"] == "in" and g.state == "post":
            ev("final")
        if g.state == "in":
            ev("reading")
        for i, now in enumerate((hs, as_)):
            if now is not None and (m["best"][i] is None or now > m["best"][i]):
                m["best"][i] = now
        m.update(state=g.state, period=g.period, ht=ht, cards=max(m["cards"], len(cards)), t=time.time())
        return evs

    def _emit(self, ev: Event):
        if ev.kind not in ("reading", "result"):
            self.recent.append(ev)
            log.info("event: %s %s %s %s-%s %s%s", ev.key, ev.kind, ev.game.home.abbr, ev.game.home.score,
                     ev.game.away.score, ev.game.away.abbr, (" " + ev.side) if ev.side else "")
        for fn, kinds in list(self._subs):
            if ev.kind in kinds:
                try:
                    fn(ev)
                except Exception as e:
                    log.warning("event subscriber %s: %s", getattr(fn, "__name__", fn), e)

    def mine_now(self) -> List[str]:
        """Your games that are on now, or kick off within 20 minutes (the match recorder's cue)."""
        now = self.ctx.clock.now()
        with self.lock:
            live = [m.get("label", "") for m in self._seen.values() if m.get("mine") and m["state"] == "in"]
            if live:
                return live
            return [m.get("label", "") for m in self._seen.values()
                    if m.get("mine") and m["state"] == "pre" and m.get("start") is not None
                    and 0 <= (m["start"] - now).total_seconds() <= 20 * 60]

    def forget(self, older_than: float = 2 * 86400):
        cut = time.time() - older_than
        with self.lock:
            self._seen = {k: v for k, v in self._seen.items() if v["t"] > cut}

    # ------------------------------------------------------------- Health page
    def info(self) -> dict:
        names = {LIVE: "every 30 s (live games, for alerts)", SOON: "every minute (kick-off soon)",
                 IDLE: "every 10 minutes"}
        now = time.time()
        espn = getattr(self.ctx, "espn", None)

        def pace(p):
            return "every %d s (your game)" % p if p <= FAST else names.get(p, "every %d s" % p)

        def comp(k, c):
            # honest (audit P0.4): when ESPN last answered with this competition's scores - not when
            # the board last asked - and whether that's longer ago than the pace allows
            ok = espn.answered(c["lg"]) if espn is not None and hasattr(espn, "answered") else None
            asked = c["last"]
            late = asked is not None and (ok is None or ok > c["pace"] + LIVE_GRACE)
            if espn is not None and hasattr(espn, "taken_down") and espn.taken_down(c["lg"]):
                return {"league": getattr(c["lg"], "short", k), "pace": "", "ago": None, "asked": None, "state": "off"}
            return {"league": getattr(c["lg"], "short", k), "pace": pace(c["pace"]),
                    "ago": round(ok) if ok is not None else None,
                    "asked": round(now - asked) if asked else None,
                    "state": "fail" if late else ("ok" if ok is not None else "wait")}
        with self.lock:
            comps = [comp(k, c) for k, c in sorted(self._comps.items())]
        evs = [{"at": time.strftime("%H:%M:%S", time.localtime(e.at)), "league": getattr(e.lg, "short", e.key),
                "what": "%s %s %s-%s %s%s" % (e.kind.upper().replace("_", " "), e.game.home.abbr, e.game.home.score or 0,
                                              e.game.away.score or 0, e.game.away.abbr,
                                              " (+%d)" % e.delta if e.kind == "score" else
                                              " (-%d)" % e.delta if e.kind in ("ruled_out", "correction") else "")}
               for e in reversed(self.recent)][:12]
        return {"competitions": comps, "events": evs}


# ===================================================================== subscribers
def celebrations(ctx) -> Callable[[Event], None]:
    """Your teams' scores, conceded scores, conversions and wins -> the celebrations queue."""
    def on(ev: Event):
        cel = getattr(ctx, "celebrations", None)
        if cel is None or not ev.mine or getattr(ev.game, "hidden", False):
            return
        if ev.kind in ("ruled_out", "correction"):        # P1.5: nothing left waiting to celebrate it
            cel.ruled_out(ev.game, ev.side == "home")
            return
        board = _league_board(ctx, ev.key)
        favs = (board.favs if board is not None and board.favs else ctx.events.favs)
        yt = getattr(ctx, "yourteams", None)
        if yt is not None:                        # Your teams: a team with Celebrations off gets none
            favs = [f for f in favs if yt.on(f, "celebrate")]
        if board is not None and getattr(board, "_hide_cfg", False):
            return
        g, lg = ev.game, ev.lg
        fav_home = any(g.home.matches(k) for k in favs)
        fav_away = any(g.away.matches(k) for k in favs)
        if fav_home == fav_away:                  # not one of yours (or both are)
            return
        if ev.kind == "reading":
            cel.remember(g, ev.key, lg.sport, lg.home_first, fav_home)
            cel.check_conversions(g, ev.key, lg.sport, lg.home_first, fav_home,
                                  summary=lambda: ctx.espn.summary(lg, g.id, ttl=10))
        elif ev.kind == "score":
            cel.remember(g, ev.key, lg.sport, lg.home_first, fav_home)
            cel.scored(g, ev.key, lg.sport, lg.home_first, fav_home, ev.side == "home", ev.delta,
                       summary=lambda: ctx.espn.summary(lg, g.id, ttl=10))
        elif ev.kind == "final" and g.completed and not getattr(g, "called_off", False):
            cel.finished(g, ev.key, lg.sport, lg.home_first, fav_home)
    on.__name__ = "celebrations"
    return on


def pulse_readings(ctx) -> Callable[[Event], None]:
    def on(ev: Event):
        p = getattr(ctx, "pulse", None)
        if p is not None and ev.kind == "reading":
            p.note([ev.game])
    on.__name__ = "pulse"
    return on


def _league_board(ctx, key: str):
    for b in getattr(ctx, "boards", []) or []:
        if getattr(b, "kind", "") == "league" and getattr(b, "key", "") == key and getattr(b, "enabled", True):
            return b
    return None
