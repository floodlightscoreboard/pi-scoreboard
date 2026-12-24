# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Results and tables you can trust (audit P0.7).

ESPN's rugby data for 2026-27 went wrong in three ways (seen 21 Oct 2026; the first two came from an old
copy ESPN served for some addresses, while the Pi itself was getting the right answers):
- the Premiership fixture list kept every game since 25 Sep as "Scheduled 0-0",
  although each match page had the final score (Saints 59-26 Newcastle);
- the Premiership and URC tables showed every team on 0 games;
- the Top 14 table was still the 2022-23 season.

So the board no longer takes either list on trust:

1. Mending. A game ESPN's fixture list still calls "scheduled" a few minutes after
   kick-off (or "in progress" four hours after it) is read from its match page,
   which has the real status, minute, score and scoring plays. Live games are read
   at the live pace, so your game goes live on the board, TV Sync and celebrations
   work, even when the list is stuck. Finals are kept (data/results.json), so a
   finished game's match page is read once.

2. Checking. Every finished game the board sees is noted. Each table ESPN sends is
   checked against them before anything draws it:
   - a table from another season (Top 14: 2022-23 while 2026-27 is on);
   - every team on 0 games although the season's first round has been played;
   - a team with fewer games than the board has seen it finish (12 hours after
     the game, so ESPN gets time to update).
   A table that passes is used as it is (it has deductions and every tie-breaker).

3. Working it out. A table that fails is replaced by one worked out from the
   season's results with the board's own table maths (livetable.py: 4/2/0 and
   bonus points from tries, each competition's tie-breakers). The season's days
   come from ESPN's calendar and are read in the background, one at a time; tries
   come from the match pages. Until every result is in, the table isn't shown at all:
   no table is better than a wrong one. When ESPN's own table agrees with the results
   again it's used again.

The Health page card "Results and tables" says, for each competition, which table is
in use and why, and lists the games read from match pages.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from .faults import fault

log = logging.getLogger(__name__)

STUCK_AFTER = 60.0             # s after kick-off with the list still saying "scheduled"
OVERRUN = 4 * 3600.0           # "in progress" this long after kick-off: the list has stopped moving
SETTLE = 12 * 3600.0           # a result counts against ESPN's table once the game is this old
KEEP_DAYS = 400                # results kept (a season and a bit)
STEP_GAP = 3.0                 # background work: one ESPN request every 3 s at most
RECENT_DAYS = 2                # days this recent are read again until every game in them is over
SPORTS = ("rugby", "soccer")


class Table(list):
    """ESPN's table groups, or the board's own: `source` is "espn", "results" or "hidden"."""
    source = "espn"
    note = ""
    note_games = 0


def _num(v, default: int = 0) -> int:
    try:
        return int(float(str(v).replace("+", "")))
    except (TypeError, ValueError):
        return default


KNOCKOUT = ("final", "semi", "quarter", "round of", "play-off", "playoff", "knockout", "third place", "3rd place",
            "1st leg", "2nd leg", "on aggregate", "eliminator")


def knockout(note: str) -> bool:
    """A cup tie or play-off (ESPN's match note): not part of the league table."""
    n = (note or "").lower()
    return any(k in n for k in KNOCKOUT)


def season_start(days: List[str], today: str, gap_days: int = 60) -> Optional[str]:
    """The first match day after the last break of `gap_days` or more (the summer), up to today."""
    past = sorted(d for d in days if d <= today)
    if not past:
        return None
    start = past[0]
    for a, b in zip(past, past[1:]):
        try:
            if (datetime.strptime(b, "%Y-%m-%d") - datetime.strptime(a, "%Y-%m-%d")).days >= gap_days:
                start = b
        except ValueError:
            continue
    return start


def _date(s) -> Optional[str]:
    s = str(s or "")[:10]
    return s if len(s) == 10 and s[4] == "-" else None


class ResultBook:
    def __init__(self, ctx, data_dir: Optional[str] = None):
        self.ctx = ctx
        self.path = os.path.join(data_dir, "results.json") if data_dir else None
        self.lock = threading.RLock()
        self.enabled = True
        self.finals: Dict[str, dict] = {}          # game id -> the final from its match page
        self.games: Dict[str, Dict[str, dict]] = {}   # league id -> game id -> finished game
        self.teams: Dict[str, Dict[str, dict]] = {}   # league id -> team id -> names, crest, colours
        self.days: Dict[str, Dict[str, dict]] = {}    # league id -> ESPN day -> {'t': read at, 'over': all games over}
        self.need: Dict[str, object] = {}             # league id -> League: ESPN's table failed the check
        self.want: Dict[str, object] = {}             # league id -> League: read the season anyway (the season chart, W22)
        self.meta: Dict[str, dict] = {}               # league id -> season year, start, groups (from ESPN's table)
        self.verdicts: Dict[str, dict] = {}           # league id -> what the Health page says
        self.seasons: Dict[str, tuple] = {}           # league id -> (fetched, season_info)
        self.mended = deque(maxlen=40)                # recent mends, newest last
        self.no_page: Dict[str, float] = {}           # game id -> when its match page had nothing either
        self.version = 0
        self._vet_cache: Dict[str, tuple] = {}
        self._dirty = False
        self._saved = 0.0
        self._step_t = 0.0
        self._load()

    # ------------------------------------------------------------- memory
    def _load(self):
        if not self.path:
            return
        from . import statefile as sf
        d = sf.read(self.path)
        self.finals = sf.dicts(d.get("finals"))
        self.games = {lg: sf.dicts(v) for lg, v in sf.dicts(d.get("games")).items()}
        self.teams = sf.dict_of(d.get("teams"))
        self.days = sf.dicts(d.get("days"))

    def save(self, force: bool = False):
        if not self.path or not (self._dirty or force):
            return
        cut = self._ts() - KEEP_DAYS * 86400
        with self.lock:
            self.finals = {k: v for k, v in self.finals.items() if v.get("t", 0) > cut}
            for lg in list(self.games):
                self.games[lg] = {k: v for k, v in self.games[lg].items() if v.get("t", 0) > cut}
            cut_day = datetime.fromtimestamp(cut, timezone.utc).strftime("%Y-%m-%d")
            for lg in list(self.days):
                self.days[lg] = {k: v for k, v in self.days[lg].items() if k >= cut_day}
            body = {"v": 1, "finals": self.finals, "games": self.games, "teams": self.teams, "days": self.days}
            self._dirty = False
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(body, f, separators=(",", ":"))
            os.replace(tmp, self.path)
            self._saved = time.monotonic()
        except OSError as e:
            log.debug("results: couldn't save: %s", e)

    def _changed(self):
        self._dirty = True
        self.version += 1

    # ------------------------------------------------------------- 1. mending
    def mend(self, lg, games, ttl: float, now: datetime):
        """Put right, in place, the games ESPN's fixture list has stopped updating."""
        if not self.enabled:
            return
        espn = getattr(self.ctx, "espn", None)
        for g in games:
            if g.start is None:
                continue
            age = (now - g.start).total_seconds()
            stuck = (g.state == "pre" and age > STUCK_AFTER) or (g.state == "in" and age > OVERRUN)
            if not stuck:
                continue
            fin = self.finals.get(g.id)
            if fin is not None:
                self._apply(g, fin, fin.get("plays") or [])
                continue
            if espn is None:
                continue
            # a game that may be on now: the caller's (live) pace; older ones every 30 minutes until final
            page_ttl = ttl if age < OVERRUN else max(ttl, 1800.0)
            try:
                m, plays = espn.match_page(lg, g.id, page_ttl)
            except Exception as e:
                fault(log, "match page", e)
                m, plays = None, []
            if m is None or (m.state == "pre" and g.state == "pre"):
                if g.id not in self.no_page:
                    log.info("%s %s: the fixture list and the match page both say not started", lg.short, g.name or g.id)
                self.no_page[g.id] = time.time()
                continue
            if m.state == g.state and m.home.score == g.home.score and m.away.score == g.away.score and g.state != "pre":
                continue                                   # the match page agrees: nothing to mend
            info = {"state": m.state, "detail": m.detail, "clock": m.clock, "period": m.period,
                    "completed": m.completed, "hs": m.home.score, "as": m.away.score,
                    "hw": m.home.winner, "aw": m.away.winner, "secs": m.clock_secs,
                    "hp": list(getattr(m.home, "periods", None) or []), "ap": list(getattr(m.away, "periods", None) or [])}
            self._apply(g, info, plays)
            self.no_page.pop(g.id, None)
            with self.lock:
                if m.state == "post" and m.completed:
                    keep = dict(info, lg=lg.espn, t=g.start.timestamp(),
                                plays=[p for p in plays if p.get("kind") == "try"] if lg.sport == "rugby" else [],
                                tries=lg.sport == "rugby" and bool(plays))
                    self.finals[g.id] = keep
                    self._changed()
                self._note_mend(lg, g, m.state)

    @staticmethod
    def _apply(g, info: dict, plays):
        g.state = info.get("state") or g.state
        g.detail = info.get("detail") or g.detail
        g.clock = info.get("clock") or ""
        g.period = int(info.get("period") or 0)
        g.completed = bool(info.get("completed"))
        g.home.score = str(info.get("hs") if info.get("hs") is not None else g.home.score)
        g.away.score = str(info.get("as") if info.get("as") is not None else g.away.score)
        g.home.winner = bool(info.get("hw"))
        g.away.winner = bool(info.get("aw"))
        g.clock_secs = info.get("secs")
        if info.get("hp") or info.get("ap"):              # US sports: the line score, from the same page
            g.home.periods, g.away.periods = list(info.get("hp") or []), list(info.get("ap") or [])
        if plays:
            g.plays = list(plays)
        g.mended = True

    def _note_mend(self, lg, g, state: str):
        key = (g.id, state)
        if any((m.get("id"), m.get("state")) == key for m in self.mended):
            return
        self.mended.append({"t": time.time(), "id": g.id, "league": lg.short, "state": state,
                            "game": "%s %s-%s %s" % (g.home.abbr, g.home.score, g.away.score, g.away.abbr)})
        log.info("%s: %s read from its match page (%s)", lg.short, g.name or g.id,
                 "full time" if state == "post" else "live" if state == "in" else state)

    # ------------------------------------------------------------- 2. noting results
    def observe(self, lg, games, now: datetime):
        """Every finished game, as your TV has it (TV Sync and Recording mode already applied)."""
        if not self.enabled or lg.sport not in SPORTS:
            return
        with self.lock:
            book = self.games.setdefault(lg.espn, {})
            teams = self.teams.setdefault(lg.espn, {})
            for g in games:
                if g.state != "post" or not g.completed or getattr(g, "called_off", False) or getattr(g, "hidden", False) or g.start is None:
                    continue
                hs, as_ = _num(g.home.score, -1), _num(g.away.score, -1)
                if hs < 0 or as_ < 0:
                    continue
                old = book.get(g.id)
                ht = at = None
                if lg.sport == "rugby":
                    fin = self.finals.get(g.id)
                    tries_known = bool(getattr(g, "mended", False) and g.plays) or bool(fin and fin.get("tries"))
                    if tries_known:
                        tr: Dict[str, int] = {}
                        for p in (g.plays if g.plays else (fin or {}).get("plays") or []):
                            if p.get("kind") == "try":
                                tr[p.get("team", "")] = tr.get(p.get("team", ""), 0) + 1
                        ht, at = tr.get(g.home.id, 0), tr.get(g.away.id, 0)
                    elif old is not None:
                        ht, at = old.get("ht"), old.get("at")
                day = (g.start - timedelta(hours=5)).strftime("%Y-%m-%d")      # ESPN files games by US Eastern date
                rec = {"d": day, "t": g.start.timestamp(), "h": g.home.id, "a": g.away.id, "hs": hs, "as": as_,
                       "ht": ht, "at": at}
                if knockout(getattr(g, "note", "")):
                    rec["ko"] = True                 # semi-finals, finals, play-offs: not in the table
                if old == rec:
                    continue
                book[g.id] = rec
                for t in (g.home, g.away):
                    if t.id and t.id not in teams:
                        teams[t.id] = {"abbr": t.abbr, "name": t.short_name or t.name, "full_name": t.name,
                                       "logo": t.logo, "color": t.color, "alt_color": t.alt_color}
                self._changed()

    # ------------------------------------------------------------- 3. checking ESPN's table
    def vet(self, lg, groups: List[dict], data: dict) -> List[dict]:
        """ESPN's table if it agrees with the results; else the board's own; else nothing."""
        if not self.enabled or lg.sport not in SPORTS or not groups:
            return groups
        key = lg.espn
        cached = self._vet_cache.get(key)
        if cached and cached[0] is data and cached[1] == self.version and time.monotonic() - cached[2] < 120:
            return _copy(cached[3])
        out = self._vet(lg, groups, data or {})
        self._vet_cache[key] = (data, self.version, time.monotonic(), out)
        return _copy(out)

    def _vet(self, lg, groups, data) -> List[dict]:
        key = lg.espn
        season = data.get("season") or {}
        year = season.get("year")
        start = _date(season.get("startDate"))
        today = self._today().isoformat()
        if not start or start > today or start < (self._today() - timedelta(days=330)).isoformat():
            # no believable season dates in the table (ESPN's Top 14 says it starts in June 2027):
            # the season began after the last long break in ESPN's calendar
            start = season_start(self._season(lg).get("days") or [], today)
        olds = sorted({g.get("season") for g in groups if isinstance(g.get("season"), int)})
        wrong_season = bool(year) and any(s < int(year) for s in olds)
        rows = [r for grp in groups for r in grp["rows"]]
        meta = {"year": year, "start": start, "groups": len(groups), "wrong": wrong_season,
                "shown": season.get("displayName") or "", "table_season": ""}
        if wrong_season:
            meta["table_season"] = next((str(ch.get("standings", {}).get("seasonDisplayName") or "")
                                         for ch in (data.get("children") or []) if isinstance(ch, dict)), "") \
                or str(olds[0])
        self.meta[key] = meta
        reasons: List[str] = []
        if wrong_season and not self._new_season_started(lg, data, olds[0]):
            # last season's final table, and this season hasn't begun (the Six Nations in October): fine
            self.need.pop(key, None)
            self._verdict(lg, "espn", "ESPN's table is last season's (%s); this season hasn't started yet" % (
                meta["table_season"] or olds[0]))
            return groups
        if wrong_season:
            reasons.append("ESPN's table is from %s" % (meta["table_season"] or "another season"))
        elif not any(str(r.get("played", "")).strip() for r in rows):
            if key not in self.need:
                self._verdict(lg, "espn", "ESPN's table (it has no games-played column to check)")
                return groups
        else:
            known = self.counts(key, start)
            zero = all(_num(r.get("played")) == 0 for r in rows)
            if zero and (sum(known.values()) > 0 or self._first_round_played(lg)):
                reasons.append("ESPN's table has every team on 0 games")
            else:
                behind = [r for r in rows if _num(r.get("played")) < known.get(str(r.get("id") or ""), 0)]
                if behind:
                    reasons.append("ESPN's table is missing games (%s)" % ", ".join(
                        "%s %d of %d" % (r.get("abbr"), _num(r.get("played")), known.get(str(r.get("id")), 0))
                        for r in behind[:3]))
        own = self.derive(lg, None if wrong_season else groups) if (reasons or key in self.need) else None
        if not reasons and own is not None and own.source == "results":
            # ESPN's table passed the quick checks and the board has the whole season: compare properly
            mine = {str(r.get("id")): r for grp in own for r in grp["rows"]}
            off = [r for r in rows if str(r.get("id")) in mine
                   and _num(r.get("played")) != _num(mine[str(r.get("id"))].get("played"))]
            if off:
                reasons.append("ESPN's table disagrees with the results (%s)" % ", ".join(
                    "%s %s games, not %s" % (r.get("abbr"), mine[str(r.get("id"))].get("played"), _num(r.get("played")))
                    for r in off[:3]))
        if not reasons:
            if key in self.need:
                log.info("%s: ESPN's table agrees with the results again", lg.short)
            self.need.pop(key, None)
            pts = ""
            if own is not None and own.source == "results":
                mine = {str(r.get("id")): r for grp in own for r in grp["rows"]}
                diff = [r.get("abbr") for r in rows if str(r.get("id")) in mine
                        and _num(r.get("points")) != _num(mine[str(r.get("id"))].get("points"))]
                if diff:
                    pts = " (points differ for %s: deductions?)" % ", ".join(diff[:4])
            n = sum(self.counts(key, start).values()) // 2
            self._verdict(lg, "espn", ("ESPN's table, checked against %d result%s%s" % (n, "" if n == 1 else "s", pts))
                          if n else "ESPN's table (no finished games seen yet to check it against)")
            return groups
        if key not in self.need:          # (information, not a fault: the board's own table is the fix - 13 Dec 2026)
            log.info("%s: %s - working the table out from the results instead", lg.short, reasons[0])
        self.need[key] = lg
        if own is None:
            own = self.derive(lg, None if wrong_season else groups)
        if own is not None and own.source == "results":
            self._verdict(lg, "results", "%s, so the table is worked out from %d results%s" % (
                reasons[0], own.note_games, own.note))
            return own
        self._verdict(lg, "hidden", "%s. Not shown until every result is in (%s)" % (
            reasons[0], (own.note if own is not None else "") or "reading the season"))
        t = Table()
        t.source = "hidden"
        return t

    def _new_season_started(self, lg, data: dict, table_year: int) -> bool:
        """Has a game been played since the season of ESPN's table ended? (ESPN's season list gives the
        end; failing that, the end of July in the table's year.)"""
        end = next((_date(s.get("endDate")) for s in (data.get("seasons") or [])
                    if isinstance(s, dict) and s.get("year") == table_year), None) or "%d-07-31" % table_year
        today = self._today().isoformat()
        days = set(self._season(lg).get("days") or [])
        with self.lock:
            days |= {g.get("d", "") for g in (self.games.get(lg.espn) or {}).values()}
        return any(end < d <= today for d in days if d)

    def _verdict(self, lg, state: str, text: str):
        self.verdicts[lg.espn] = {"t": time.time(), "league": lg.short, "state": state, "text": text}

    def counts(self, key: str, start: Optional[str]) -> Dict[str, int]:
        """Games each team has been seen to finish this season, 12 hours or more ago."""
        cut = self._ts() - SETTLE
        out: Dict[str, int] = {}
        with self.lock:
            for g in (self.games.get(key) or {}).values():
                if g.get("t", 0) > cut or (start and g.get("d", "") < start) or g.get("ko"):
                    continue
                for side in ("h", "a"):
                    out[str(g[side])] = out.get(str(g[side]), 0) + 1
        return out

    def _first_round_played(self, lg) -> bool:
        info = self._season(lg)
        if not info:
            return False
        yday = (self._today() - timedelta(days=1)).isoformat()
        return any(d < yday for d in info.get("days") or [])

    def _season(self, lg) -> dict:
        got = self.seasons.get(lg.espn)
        if got and time.time() - got[0] < 6 * 3600:
            return got[1]
        espn = getattr(self.ctx, "espn", None)
        info = {}
        if espn is not None:
            try:
                info = espn.season_info(lg) or {}
            except Exception as e:
                fault(log, "season %s" % lg.short, e)
        if info.get("ok"):
            self.seasons[lg.espn] = (time.time(), info)
        return info

    def _ts(self) -> float:
        """Now, on the board's clock (so replays and tests can set it)."""
        clock = getattr(self.ctx, "clock", None)
        try:
            return clock.now().timestamp() if clock is not None else time.time()
        except Exception:
            return time.time()

    def _today(self):
        clock = getattr(self.ctx, "clock", None)
        now = clock.now() if clock is not None else datetime.now(timezone.utc)
        return (now.astimezone(timezone.utc) - timedelta(hours=5)).date()          # ESPN's date (US Eastern)

    # ------------------------------------------------------------- 4. the board's own table
    def season_days(self, lg) -> List[str]:
        """Every ESPN day of the season so far (ESPN's calendar can miss rounds - the Top 14's stopped at
        11 Oct 2026 with games on the 24th - so every day is read, not just the calendar's)."""
        meta = self.meta.get(lg.espn) or {}
        start = meta.get("start") or ""
        today = self._today().isoformat()
        days: List[str] = []
        if not start:
            info = self._season(lg)
            return [d for d in info.get("days") or [] if d <= today]
        if start:
            d = datetime.strptime(start, "%Y-%m-%d").date()
            end = self._today()
            while d <= end and len(days) < 330:
                days.append(d.isoformat())
                d += timedelta(days=1)
        return days

    def season_games(self, lg) -> Optional[List[dict]]:
        """This season's league games in the order they were played, once every day of it has been read; None until
        then. Asking for them is what gets them read (the season chart, wishlist W22)."""
        if lg.sport not in SPORTS:
            return None
        self.want[lg.espn] = lg
        start = (self.meta.get(lg.espn) or {}).get("start") or ""
        if not start:
            return None                                  # the table hasn't been read yet: it has the season's dates
        miss = self.missing(lg)
        if [d for d in miss["days"] if d not in (self.days.get(lg.espn) or {})] or miss["tries"]:
            return None
        with self.lock:
            return sorted((dict(g) for g in (self.games.get(lg.espn) or {}).values()
                           if g.get("d", "") >= start and not g.get("ko")), key=lambda g: g.get("t", 0))

    def missing(self, lg) -> dict:
        """What the board still has to read for its own table: {'days': [...], 'tries': [game ids]}."""
        key = lg.espn
        done = self.days.get(key) or {}
        days = []
        for d in self.season_days(lg):
            got = done.get(d)
            if not isinstance(got, dict) or (not got.get("over") and self._ts() - got.get("t", 0) > 600):
                days.append(d)
        tries = []
        if lg.sport == "rugby":
            start = (self.meta.get(key) or {}).get("start") or ""
            with self.lock:
                for gid, g in (self.games.get(key) or {}).items():
                    if g.get("d", "") >= start and g.get("ht") is None and max(g["hs"], g["as"]) >= 15 \
                            and not g.get("no_tries") and not g.get("ko"):
                        tries.append(gid)
        return {"days": days, "tries": tries}

    def derive(self, lg, groups: Optional[List[dict]]) -> Optional[Table]:
        """The table worked out from the season's results (None while the board can't say yet)."""
        from .tablerules import match_points, rules_for
        key = lg.espn
        meta = self.meta.get(key) or {}
        start = meta.get("start") or ""
        miss = self.missing(lg)
        days_needed = [d for d in miss["days"] if d not in (self.days.get(key) or {})]
        if days_needed or miss["tries"]:
            t = Table()
            t.source = "hidden"
            t.note = "%d days and %d match pages still to read" % (len(days_needed), len(miss["tries"])) \
                if days_needed or miss["tries"] else ""
            return t
        if groups is None and int(meta.get("groups") or 1) > 1:
            t = Table()
            t.source = "hidden"
            t.note = "ESPN's pools are from another season"
            return t
        rules = rules_for(lg)
        with self.lock:
            played = sorted((g for g in (self.games.get(key) or {}).values()
                             if g.get("d", "") >= start and not g.get("ko")), key=lambda g: g.get("t", 0))
            teams = dict(self.teams.get(key) or {})
        out = Table()
        out.source = "results"
        rows_by_id: Dict[str, dict] = {}
        if groups:
            for grp in groups:
                rows = []
                for r in grp["rows"]:
                    nr = dict(r)
                    rows.append(nr)
                    rows_by_id[str(r.get("id") or "")] = nr
                out.append({"name": grp.get("name", ""), "rows": rows, "season": grp.get("season")})
        else:
            out.append({"name": "", "rows": [], "season": meta.get("year")})
        for tid, t in sorted(teams.items(), key=lambda kv: kv[1].get("name", "")):
            if tid not in rows_by_id and (len(out) == 1) and any(tid in (g["h"], g["a"]) for g in played):
                nr = {"abbr": (t.get("abbr") or "?")[:4].upper(), "name": t.get("name", ""),
                      "full_name": t.get("full_name", ""), "id": tid, "logo": t.get("logo", ""),
                      "color": t.get("color", ""), "alt_color": t.get("alt_color", "")}
                out[0]["rows"].append(nr)
                rows_by_id[tid] = nr
        for r in rows_by_id.values():
            for k in ("points", "played", "won", "drawn", "lost", "diff", "pf", "pa", "bp", "tries"):
                r[k + "_n"] = 0
        unknown = 0
        for g in played:
            for tid, f, a, tf, ta in ((g["h"], g["hs"], g["as"], g.get("ht"), g.get("at")),
                                      (g["a"], g["as"], g["hs"], g.get("at"), g.get("ht"))):
                r = rows_by_id.get(str(tid))
                if r is None:
                    continue
                pts, tb, lb = match_points(rules, lg.sport, f, a, tf, ta)
                if rules.get("grand_slam") and f > a and r["won_n"] + 1 == rules.get("games") \
                        and r["lost_n"] == 0 and r["drawn_n"] == 0:
                    pts += int(rules["grand_slam"])
                r["points_n"] += pts
                r["played_n"] += 1
                r["won_n" if f > a else "drawn_n" if f == a else "lost_n"] += 1
                r["diff_n"] += f - a
                r["pf_n"] += f
                r["pa_n"] += a
                r["bp_n"] += tb + lb
                if tf is not None:
                    r["tries_n"] += tf
            if lg.sport == "rugby" and g.get("ht") is None and max(g["hs"], g["as"]) >= 15:
                unknown += 1
        order = rules.get("order") or ["points"]
        for grp in out:
            grp["rows"].sort(key=lambda r: tuple(-r[k + "_n"] for k in order))      # stable: ESPN's order breaks the rest
            for i, r in enumerate(grp["rows"]):
                r["rank"] = i + 1
                for k in ("points", "played", "won", "drawn", "lost", "pf", "pa", "tries"):
                    r[k] = str(r[k + "_n"])
                r["bp"] = str(r["bp_n"]) if lg.sport == "rugby" else ""
                r["diff"] = ("+%d" if r["diff_n"] > 0 else "%d") % r["diff_n"]
                for k in list(r):
                    if k.endswith("_n"):
                        del r[k]
        if not any(grp["rows"] for grp in out):
            t = Table()
            t.source = "hidden"
            t.note = "no results this season yet"
            return t
        out.note_games = len(played)
        out.note = " (try bonus unknown for %d game%s: no match events)" % (unknown, "" if unknown == 1 else "s") \
            if unknown else ""
        return out

    # ------------------------------------------------------------- background reading
    def step(self) -> Optional[str]:
        """One ESPN request towards the tables that need working out (the app calls this every few
        seconds). Returns what it read."""
        if not self.enabled:
            return None
        if self._dirty and time.monotonic() - self._saved > 30:
            self.save()
        if not (self.need or self.want) or time.monotonic() - self._step_t < STEP_GAP:
            return None
        http = getattr(self.ctx, "http", None)
        if http is not None and hasattr(http, "easing") and http.easing("site.api.espn.com"):
            return None                                  # ESPN asked us to slow down: table work can wait
        espn = getattr(self.ctx, "espn", None)
        if espn is None:
            return None
        for key, lg in list({**self.want, **self.need}.items()):
            miss = self.missing(lg)
            if miss["days"]:
                day = miss["days"][0]
                self._step_t = time.monotonic()
                when = datetime.strptime(day, "%Y-%m-%d").date()
                recent = when >= self._today() - timedelta(days=RECENT_DAYS)
                try:
                    sb = espn.day(lg, when, 300.0 if recent else 86400.0)
                except Exception as e:
                    fault(log, "results %s" % lg.short, e)
                    return None
                if not getattr(sb, "ok", False):
                    self._step_t = time.monotonic() + 60            # ESPN not answering: wait a minute
                    return None
                over = (all(g.state == "post" for g in sb.games)
                        and not any(getattr(g, "hidden", False) for g in sb.games)) or not recent
                with self.lock:
                    self.days.setdefault(key, {})[day] = {"t": self._ts(), "over": over}
                    self._changed()
                return "%s %s" % (lg.short, day)
            if miss["tries"]:
                gid = miss["tries"][0]
                self._step_t = time.monotonic()
                try:
                    m, plays = espn.match_page(lg, gid, 86400.0)
                except Exception:
                    m, plays = None, []
                with self.lock:
                    g = (self.games.get(key) or {}).get(gid)
                    if g is not None:
                        if m is not None and plays:
                            home = m.home.id
                            tr = [p for p in plays if p.get("kind") == "try"]
                            g["ht"] = sum(1 for p in tr if p.get("team") == home)
                            g["at"] = len(tr) - g["ht"]
                        else:
                            g["no_tries"] = True                    # ESPN has no match events for it
                        self._changed()
                return "%s tries %s" % (lg.short, gid)
        return None

    # ------------------------------------------------------------- Health
    def info(self) -> dict:
        verdicts = sorted(self.verdicts.values(), key=lambda v: v["league"])
        return {"tables": [{"league": v["league"], "state": v["state"], "text": v["text"],
                            "at": time.strftime("%d %b %H:%M", time.localtime(v["t"]))} for v in verdicts],
                "mended": [{"at": time.strftime("%d %b %H:%M", time.localtime(m["t"])), "league": m["league"],
                            "game": m["game"], "state": {"post": "full time", "in": "live"}.get(m["state"], m["state"])}
                           for m in reversed(self.mended)][:12],
                "finals": len(self.finals),
                "reading": [lg.short for lg in self.need.values() if self.missing(lg)["days"] or self.missing(lg)["tries"]]}


def _copy(groups):
    out = Table(dict(g, rows=[dict(r) for r in g.get("rows") or []]) for g in groups)
    out.source = getattr(groups, "source", "espn")
    out.note = getattr(groups, "note", "")
    if hasattr(groups, "note_games"):
        out.note_games = groups.note_games
    return out
