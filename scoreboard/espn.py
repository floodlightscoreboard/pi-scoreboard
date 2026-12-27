# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""ESPN's public (unofficial) site API: scoreboards, news and standings.

These endpoints aren't documented or guaranteed by ESPN. Everything here is
written defensively so a missing field shows less detail rather than crashing.
"""
from __future__ import annotations

import contextlib

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from . import slim
from .leagues import LEAGUES, League

log = logging.getLogger(__name__)

LEAGUE_KEYS = {lg: k for k, lg in reversed(list(LEAGUES.items()))}   # League -> its key (the first, if two share)
CLUBS: dict = {}            # club name (lower case) -> (crest address, league key, abbr, ESPN id), as ESPN reports them
WEEK_PACE = 0.15           # seconds between the week strip's requests, so it never bursts at ESPN

SITE = "https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/{resource}"
STANDINGS = "https://site.api.espn.com/apis/v2/sports/{sport}/{league}/standings"


# ESPN's region: from the owner's timezone (config `timezone`), or `espnRegion` in config.yaml.
# Asking with a region (and lang=en) gets ESPN's own edition for that country (TV channels,
# news) and, as a side effect, a fresh answer: on 21 Oct 2026 the plain addresses were being
# served an old copy in some places (every Premiership team on 0 games).
UK_ZONES = {"Europe/London", "Europe/Belfast", "Europe/Jersey", "Europe/Guernsey", "Europe/Isle_of_Man", "GB"}
US_ZONES = {"America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Phoenix",
            "America/Anchorage", "America/Boise", "America/Detroit", "America/Indiana/Indianapolis",
            "America/Kentucky/Louisville", "America/Adak", "Pacific/Honolulu", "EST5EDT", "CST6CDT", "MST7MDT",
            "PST8PDT"}


def region_for(tz: str, setting=None) -> str:
    """'gb', 'us', 'au' or '' (none). `setting` is config.yaml's espnRegion when it's there."""
    if setting is not None:
        if setting is False:                              # YAML reads `off` / `no` as false
            return ""
        s = str(setting).strip().lower()
        if s == "auto":
            return region_for(tz)
        return "" if s in ("", "off", "none", "no", "false") else s
    tz = str(tz or "").strip()
    if tz in UK_ZONES:
        return "gb"
    if tz in US_ZONES or tz.startswith("US/"):
        return "us"
    if tz.startswith("Australia/"):
        return "au"
    return ""


def parse_time(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    for fmt in ("%Y-%m-%dT%H:%MZ", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%fZ"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return None


@dataclass
class Team:
    id: str = ""
    abbr: str = ""
    name: str = ""
    short_name: str = ""
    logo: str = ""
    color: str = ""
    alt_color: str = ""
    score: str = ""
    record: str = ""
    rank: Optional[int] = None
    winner: bool = False
    stats: dict = field(default_factory=dict)       # football: possessionPct, totalShots, ...
    periods: list = field(default_factory=list)     # US sports: points in each quarter / period, in order
    sport: str = ""                                 # from ESPN's uid ("s:600~..." = soccer); "" if unknown
    shootout: Optional[int] = None                  # football: penalties scored in a shoot-out (ESPN's shootoutScore)

    def matches(self, key: str) -> bool:
        k = (key or "").strip().lower()
        if not k:
            return False              # an empty name (e.g. a table row without one) matches nobody
        want = getattr(key, "sport", "")              # one of your teams with its sport (TeamKey):
        if want and self.sport and want != self.sport:    # England (football) isn't England (rugby)
            return False
        return k in (self.abbr.lower(), self.name.lower(), self.short_name.lower(), self.id)


# ESPN's sport numbers in its uids ("s:600~l:700~t:359")
UID_SPORT = {"600": "soccer", "300": "rugby", "20": "football", "40": "basketball", "70": "hockey", "1": "baseball"}
SPORT_WORD = {"soccer": "football", "rugby": "rugby", "football": "NFL", "basketball": "NBA", "hockey": "NHL",
              "baseball": "MLB"}


class TeamKey(str):
    """One of your teams' names with its sport: "England" for football only. Behaves as the name
    everywhere; Team.matches uses the sport. Two TeamKeys of one name and different sports are
    different teams (both can be in your list); against a plain name it's the name."""
    __slots__ = ("sport",)

    def __new__(cls, name: str, sport: str = ""):
        o = str.__new__(cls, name)
        o.sport = sport or ""
        return o

    def __eq__(self, other):
        if isinstance(other, TeamKey) and self.sport and other.sport and self.sport != other.sport:
            return False
        return str.__eq__(self, other)

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = str.__hash__

    def __reduce__(self):
        return (TeamKey, (str(self), self.sport))

    def label(self) -> str:
        """'England (football)'."""
        return "%s (%s)" % (str(self), SPORT_WORD.get(self.sport, self.sport)) if self.sport else str(self)


def sport_of_uid(uid: str) -> str:
    m = re.match(r"s:(\d+)", uid or "")
    return UID_SPORT.get(m.group(1), "") if m else ""


@dataclass
class Game:
    id: str
    start: Optional[datetime]
    state: str              # pre / in / post
    detail: str             # ESPN shortDetail, e.g. "FT", "54'", "Q3 4:21"
    clock: str
    period: int
    home: Team
    away: Team
    completed: bool = False
    name: str = ""
    plays: List[dict] = field(default_factory=list)   # scoring plays, oldest first
    clock_secs: Optional[float] = None                 # match clock in seconds, when ESPN gives it
    clock_est: bool = False                            # True: ESPN's clock was stuck, minute worked out from kick-off
    note: str = ""                                     # ESPN's match note, e.g. "Final", "Semifinal", "Round 5"
    hidden: bool = False                               # recorded (recording.py): score blanked until Watched
    mended: bool = False                               # ESPN's list was stuck: status and score from the match page (results.py)
    stale: bool = False                                # ESPN stopped answering: this reading is out of date (P0.4)
    situation: dict = field(default_factory=dict)     # US sports: down and distance, the ball, last play (_situation)
    agg: dict = field(default_factory=dict)           # a second leg: {"home", "away": the aggregate, "through": id} (_agg)
    round: str = ""                                    # football: ESPN's round, e.g. "promotion-semifinals", "final"
    series: dict = field(default_factory=dict)        # US playoffs: {"best": 7, "wins": {team id: n}} (_series)
    called_off: bool = False                           # abandoned, postponed, suspended or cancelled: not a result (_off)
    women: bool = False                                # a women's competition or side (touchline.py)
    city: str = ""                                     # where it's being played, when ESPN says ("Belo Horizonte")

    def last_play(self, team_id: str, plays: Optional[List[dict]] = None) -> Optional[dict]:
        """Most recent score by this team (goal, try, kick)."""
        for p in reversed(self.plays if plays is None else plays):
            if p.get("team") == team_id and p.get("kind") not in ("yellow", "red", "shootout"):
                return p
        return None

    @property
    def live(self) -> bool:
        return self.state == "in"

    def involves(self, keys: List[str]) -> bool:
        return any(self.home.matches(k) or self.away.matches(k) for k in keys)


@dataclass
class Scoreboard:
    games: List[Game] = field(default_factory=list)
    league_name: str = ""
    league_logo: str = ""
    ok: bool = False  # False when ESPN couldn't be reached


def _s(v) -> str:
    """Text ESPN sent, as text (a number or true where a name should be never reaches the drawing code)."""
    return v if isinstance(v, str) else ("" if v is None or isinstance(v, (bool, dict, list)) else str(v))


def _team(c: dict) -> Team:
    t = c.get("team") or {}
    logo = _s(t.get("logo"))
    if not logo:
        for l in t.get("logos") or []:
            logo = _s(l.get("href")) if isinstance(l, dict) else ""
            if logo:
                break
    rec = ""
    form = c.get("form")
    for r in c.get("records") or []:
        if r.get("type") in ("total", None) or r.get("name") == "overall":
            rec = r.get("summary") or ""
            break
    if not rec and form:
        rec = form
    rank = None
    cr = c.get("curatedRank") or {}
    if isinstance(cr.get("current"), int) and 0 < cr["current"] <= 25:
        rank = cr["current"]
    score = c.get("score")
    if isinstance(score, dict):                      # (some of ESPN's lists give {"value": 2.0, "displayValue": "2"})
        score = score.get("displayValue", score.get("value"))
    return Team(
        id=_s(t.get("id") or c.get("id")),
        abbr=(_s(t.get("abbreviation")) or _s(t.get("shortDisplayName")) or "?")[:5].upper(),
        name=_s(t.get("displayName")) or _s(t.get("name")),
        short_name=_s(t.get("shortDisplayName")) or _s(t.get("name")),
        logo=logo,
        color=_s(t.get("color")),
        alt_color=_s(t.get("alternateColor")),
        score=_s(score),
        record=_s(rec),
        rank=rank,
        winner=bool(c.get("winner")),
        stats=_stats(c),
        periods=_periods(c.get("linescores")),
        sport=sport_of_uid(t.get("uid") or c.get("uid") or ""),
        shootout=_int_or_none(c.get("shootoutScore")),
    )


def _stats(c: dict) -> dict:
    out = {s.get("name"): s.get("displayValue") for s in c.get("statistics") or []
           if isinstance(s, dict) and s.get("name")}
    for k in ("hits", "errors"):                     # MLB: R H E for the line score (W34)
        if c.get(k) not in (None, "") and k not in out:
            out[k] = str(c.get(k))
    return out


def _int_or_none(v) -> Optional[int]:
    try:
        return None if v is None or v == "" or isinstance(v, bool) else int(float(v))
    except (TypeError, ValueError):
        return None


def _periods(ls) -> list:
    """ESPN's linescores as points a period, in order: [3, 7, 0]."""
    out = []
    for i, x in enumerate(sorted((x for x in ls or [] if isinstance(x, dict)), key=lambda x: x.get("period") or 0)):
        try:
            out.append(int(float(x.get("value", x.get("displayValue", 0)) or 0)))
        except (TypeError, ValueError):
            out.append(0)
    return out


def classify(d: dict) -> str:
    """What a match event is: goal, own_goal, try, conversion, penalty, drop_goal,
    yellow, red - or "" for anything else (subs, kick-off, misses...)."""
    t = ((d.get("type") or {}).get("text") or "").lower()
    if d.get("redCard") or "red card" in t or "second yellow" in t:
        return "red"
    if d.get("yellowCard") or "yellow" in t:
        return "yellow"
    if any(k in t for k in ("miss", "saved", "goal kick", "disallowed", "no goal", "attempt")):
        return ""
    if "penalty try" in t or t == "try" or t.startswith("try"):
        return "try"
    if "conversion" in t:
        return "conversion"
    if "drop" in t:
        return "drop_goal"
    if "penalty goal" in t:
        return "penalty"
    if d.get("ownGoal") or "own goal" in t:
        return "own_goal"
    if "goal" in t or "penalty - scored" in t or d.get("scoringPlay"):
        return "goal"
    return ""


def _player(d: dict) -> str:
    for key in ("athletesInvolved", "participants"):
        for a in d.get(key) or []:
            a = a.get("athlete", a) if isinstance(a, dict) else {}
            name = a.get("displayName") or a.get("shortName") or ""
            if name:
                return name
    return ""


def _num(v) -> Optional[float]:
    try:
        return float(v) if v is not None and v != "" else None
    except (TypeError, ValueError):
        return None


def _bp_sum(a, b) -> str:
    """Bonus points when ESPN only gives the try and losing bonuses separately."""
    x, y = _num(a), _num(b)
    return "" if x is None and y is None else str(int((x or 0) + (y or 0)))


def _plays(comp: dict) -> List[dict]:
    """Goals, tries, kicks and cards from a competition's 'details' / 'keyEvents'."""
    out = []
    for d in comp.get("details") or comp.get("keyEvents") or []:
        if d.get("shootout") is True:
            # a penalty shoot-out kick (code review, 16 Nov 2026): its own kind - "Penalty - Scored" used to be
            # read as a goal, so the match feed, the stats card and the Pulse counted shoot-out kicks as goals
            text = ((d.get("type") or {}).get("text") or "").lower()
            out.append({"team": str((d.get("team") or {}).get("id") or ""), "type": (d.get("type") or {}).get("text") or "",
                        "kind": "shootout", "scored": bool(d.get("scoringPlay")) or ("scored" in text and "miss" not in text),
                        "clock": "", "secs": None, "period": 5, "player": _player(d), "own_goal": False, "penalty": True})
            continue
        kind = classify(d)
        if not kind:
            continue
        out.append({
            "team": str((d.get("team") or {}).get("id") or ""),
            "type": (d.get("type") or {}).get("text") or "",
            "kind": kind,
            "clock": ((d.get("clock") or {}).get("displayValue") or ""),
            "secs": _num((d.get("clock") or {}).get("value")),
            "period": int(((d.get("period") or {}).get("number")) or 0),
            "player": _player(d),
            "own_goal": kind == "own_goal",
            "penalty": bool(d.get("penaltyKick")),
        })
    return out


def _subs(data: dict) -> List[dict]:
    """Substitutions, from the line-ups (each player taken off says who came on, and when):
    [{'team', 'kind': 'sub', 'on', 'on_no', 'off', 'off_no', 'clock', 'secs', 'period'}], in
    match order. Shaped like a play, so TV Sync's filter_plays holds back one the TV hasn't
    shown yet."""
    out = []
    for r in data.get("rosters") or []:
        if not isinstance(r, dict):
            continue
        tid = str((r.get("team") or {}).get("id") or "")
        for p in r.get("roster") or []:
            if not isinstance(p, dict) or not p.get("subbedOut"):
                continue
            came = p.get("subbedOutFor") if isinstance(p.get("subbedOutFor"), dict) else {}
            plays = [x for x in p.get("plays") or [] if isinstance(x, dict)]
            play = next((x for x in plays if x.get("substitution")), plays[0] if plays else {})
            clock = ((play.get("clock") or {}).get("displayValue") or "") if isinstance(play.get("clock"), dict) else ""
            on = ((came.get("athlete") or {}).get("displayName") or "") if isinstance(came.get("athlete"), dict) else ""
            off = ((p.get("athlete") or {}).get("displayName") or "") if isinstance(p.get("athlete"), dict) else ""
            if not on or not off:
                continue
            mins = re.match(r"\s*(\d+)(?:'?\s*\+\s*(\d+))?", clock)
            secs = (int(mins.group(1)) - 1 + int(mins.group(2) or 0)) * 60.0 + 30 if mins else None
            out.append({"team": tid, "kind": "sub", "on": on, "on_no": _jersey(came.get("jersey")),
                        "off": off, "off_no": _jersey(p.get("jersey")), "clock": clock, "secs": secs,
                        "period": 1 if secs is not None and secs < 45 * 60 else 2, "player": on})
    out.sort(key=lambda x: (x["secs"] is None, x["secs"] or 0))
    return out


def _jersey(v) -> str:
    try:
        n = int(str(v).strip())
        return str(n) if 0 < n < 100 else ""
    except (TypeError, ValueError):
        return ""


def _officials(data: dict) -> dict:
    """The attendance (None when ESPN has none, or 0) and the referee's name (or "")."""
    gi = data.get("gameInfo") if isinstance(data.get("gameInfo"), dict) else {}
    try:
        crowd = int(str(gi.get("attendance") or "0").replace(",", ""))
    except ValueError:
        crowd = 0
    ref = ""
    for o in gi.get("officials") or []:
        if not isinstance(o, dict):
            continue
        pos = o.get("position") if isinstance(o.get("position"), dict) else {}
        if "referee" == (pos.get("name") or pos.get("displayName") or "").strip().lower():
            ref = o.get("displayName") or o.get("fullName") or ""
            break
    return {"attendance": crowd or None, "referee": ref}


def _lineups(data: dict, sport: str) -> dict:
    """team id -> {'formation': str, 'starters': [...], 'subs': [...]}; each player
    is {'jersey', 'name', 'captain'}. Empty until the teams are announced."""
    out = {}
    for r in data.get("rosters") or []:
        tid = str((r.get("team") or {}).get("id") or "")
        roster = r.get("roster") or []
        players = []
        for p in roster:
            a = p.get("athlete") or {}
            name = a.get("lastName") or (a.get("displayName") or "").split(" ")[-1]
            try:
                jersey = int(p.get("jersey") or 0)
            except ValueError:
                jersey = 0
            pos = p.get("position") or {}
            try:
                place = int(p.get("formationPlace") or 0)
            except (TypeError, ValueError):
                place = 0
            players.append({"jersey": jersey, "name": name.upper(), "id": str(a.get("id") or ""),
                            "captain": bool(p.get("captain")),
                            "starter": bool(p.get("starter")),
                            "pos": str(pos.get("abbreviation") or "") if isinstance(pos, dict) else "",
                            "place": place})
        starters = [p for p in players if p["starter"]]
        if not starters and sport == "rugby" and 15 <= len(players) <= 25:
            starters = [p for p in players if 1 <= p["jersey"] <= 15]     # rugby: shirts 1-15 start
        if not starters or len(starters) > 15:
            continue                                                     # a squad list, not a team sheet
        subs = [p for p in players if p not in starters]
        if sport == "rugby":
            starters.sort(key=lambda p: p["jersey"])
            subs.sort(key=lambda p: p["jersey"])
        out[tid] = {"formation": str(r.get("formation") or ""), "starters": starters, "subs": subs}
    return out


def _recent(blocks) -> dict:
    """lastFiveGames / headToHeadGames -> team id -> [{date, score, result, home, opp,
    opp_abbr, league, mine, theirs}] newest first."""
    out = {}
    for b in blocks or []:
        if not isinstance(b, dict):
            continue
        tid = str((b.get("team") or {}).get("id") or "")
        games = []
        for e in b.get("events") or []:
            opp = e.get("opponent") or {}
            score = str(e.get("score") or "")
            mine = theirs = None
            try:
                hs, as_ = int(e.get("homeTeamScore")), int(e.get("awayTeamScore"))
                home = str(e.get("homeTeamId") or "") == tid if e.get("homeTeamId") else e.get("atVs") != "@"
                mine, theirs = (hs, as_) if home else (as_, hs)
            except (TypeError, ValueError):
                home = e.get("atVs") != "@"
                if "-" in score:
                    try:
                        a, c = [int(x) for x in score.split("-", 1)]
                        # ESPN writes the winner's score first
                        res = str(e.get("gameResult") or "")
                        mine, theirs = (max(a, c), min(a, c)) if res == "W" else (
                            (min(a, c), max(a, c)) if res == "L" else (a, c))
                    except ValueError:
                        pass
            games.append({"date": parse_time(e.get("gameDate")), "score": score,
                          "result": str(e.get("gameResult") or "").upper()[:1], "home": home,
                          "opp": opp.get("displayName") or "", "opp_abbr": (opp.get("abbreviation") or "")[:4].upper(),
                          "league": e.get("leagueAbbreviation") or e.get("leagueName") or "",
                          "mine": mine, "theirs": theirs})
        games.sort(key=lambda g: g["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        if tid:
            out[tid] = games
    return out


def _league_logo(lg: dict) -> str:
    logos = lg.get("logos") or []
    best = ""
    for l in logos:
        href = l.get("href") or ""
        if "ESPN-icon" in href:  # generic placeholder, not a real league logo
            continue
        rel = l.get("rel") or []
        if "dark" in rel:
            return href
        best = best or href
    return best


ODD = {"games": 0, "last": "", "at": 0.0}       # games ESPN sent that couldn't be read (Health)

# ESPN early warning (code review, 16 Nov 2026): the fields the board relies on in each game ESPN
# sends. ESPN's site API is unofficial and changes without notice; when one of these starts going
# missing, Health says so ("ESPN changed something") before it turns into odd boards on the panel.
SHAPE_FIELDS = ("id", "date", "state", "teams", "abbreviation", "name", "score", "clock")
SHAPE_DAY = 86400.0
SHAPE = {"since": time.time(), "games": 0, "missing": {}, "where": {}}     # field -> count; field -> competition


def _shape(ev: dict, comp: dict, competitors: list, state: str, where: str):
    """Note which of the fields the board relies on this game lacks (a day at a time)."""
    now = time.time()
    if now - SHAPE["since"] > SHAPE_DAY:
        SHAPE.update(since=now, games=0, missing={}, where={})
    SHAPE["games"] += 1
    gone = []
    if not ev.get("id"):
        gone.append("id")
    if not (comp.get("date") or ev.get("date")):
        gone.append("date")
    st = comp.get("status") or ev.get("status") or {}
    if not isinstance(st, dict) or not (st.get("type") or {}).get("state"):
        gone.append("state")
    if len(competitors) < 2:
        gone.append("teams")
    else:
        teams = [c.get("team") if isinstance(c, dict) else None for c in competitors[:2]]
        if any(not isinstance(t, dict) or not t.get("abbreviation") for t in teams):
            gone.append("abbreviation")
        if any(not isinstance(t, dict) or not (t.get("displayName") or t.get("name")) for t in teams):
            gone.append("name")
        if state in ("in", "post") and any(not isinstance(c, dict) or c.get("score") in (None, "") for c in competitors[:2]):
            gone.append("score")
    if state == "in" and isinstance(st, dict) and not st.get("displayClock") and st.get("clock") is None:
        gone.append("clock")
    for f in gone:
        SHAPE["missing"][f] = SHAPE["missing"].get(f, 0) + 1
        SHAPE["where"][f] = where


def shape_report(min_games: int = 20, share: float = 0.2) -> list:
    """[(field, games without it, games read, a competition it was missing in)] for every field the
    board relies on that went missing from more than `share` of today's games."""
    n = SHAPE["games"]
    if n < min_games:
        return []
    return [(f, c, n, SHAPE["where"].get(f, "")) for f, c in sorted(SHAPE["missing"].items(), key=lambda x: -x[1])
            if c / float(n) > share]
def _odd(ev, e):
    """A game in ESPN's list that can't be read is left out - and said, at most once a minute - so
    the other games (yours among them) still show (code review, 16 Nov 2026: one odd entry used
    to take the whole competition's list with it)."""
    ODD["games"] += 1
    now = time.time()
    ODD["last"] = "%s: %s" % (type(e).__name__, str(e)[:100])
    if now - ODD["at"] >= 60:
        ODD["at"] = now
        eid = ev.get("id") if isinstance(ev, dict) else None
        log.warning("ESPN sent a game the board can't read (id %s): %s: %s - left out", eid, type(e).__name__, str(e)[:120])


_WHERE = {"league": ""}


def _game(ev: dict) -> Optional[Game]:
    """One of ESPN's events as a Game; None for one that isn't a two-sided game."""
    comps = ev.get("competitions") or []
    if not comps:
        return None
    comp = comps[0]
    competitors = comp.get("competitors") or []
    if len(competitors) < 2:
        return None
    home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
    away = next((c for c in competitors if c is not home), competitors[1])
    st = comp.get("status") or ev.get("status") or {}
    stype = st.get("type") or {}
    state = stype.get("state") or "pre"
    if not isinstance(state, str):
        raise ValueError("state %r" % (state,))
    try:
        _shape(ev, comp, competitors, state, _WHERE.get("league", ""))
    except Exception as e:
        log.debug("espn shape: %s", e)
    try:
        plays = _plays(comp)
    except Exception as e:                # the game's events can't be read: the game itself still can
        _odd(ev, e)
        plays = []
    return Game(
        id=str(ev.get("id")),
        start=parse_time(comp.get("date") or ev.get("date")),
        state=state,
        detail=str(stype.get("shortDetail") or stype.get("detail") or ""),
        clock=str(st.get("displayClock") or ""),
        period=int(st.get("period") or 0),
        home=_team(home),
        away=_team(away),
        completed=bool(stype.get("completed")),
        name=str(ev.get("shortName") or ev.get("name") or ""),
        plays=plays,
        clock_secs=_num(st.get("clock")),
        note=" · ".join(str(n.get("headline") or "") for n in (comp.get("notes") or ev.get("notes") or [])
                        if isinstance(n, dict) and n.get("headline")),
        situation=_situation(comp),
        series=_series(comp),
        agg=_agg(comp, home, away),
        round=str(((ev.get("season") or {}).get("slug") if isinstance(ev.get("season"), dict) else "") or "").lower(),
        called_off=_off(stype),
        city=_city(comp),
    )


def _city(comp: dict) -> str:
    """The town a game's in: "Belo Horizonte", '' when ESPN doesn't say."""
    v = comp.get("venue")
    a = v.get("address") if isinstance(v, dict) else None
    return str((a if isinstance(a, dict) else {}).get("city") or "")


_OFF = re.compile(r"abandon|postpon|suspend|cancell?ed", re.I)


def _off(stype: dict) -> bool:
    """The game was stopped or never played: ESPN gives it the state "post", like a finished one, with the score as it
    stood. (Read from the kind of status it is; a delayed game isn't one: it's still on.)"""
    return stype.get("state") == "post" and any(_OFF.search(str(stype.get(k) or "")) for k in
                                                 ("name", "description", "detail", "shortDetail"))


_ADVANCE = re.compile(r"([^·]+?)\s+(?:advance|advances|advanced|win|wins)\b", re.I)


def _agg(comp: dict, home: dict, away: dict) -> dict:
    """A second leg's aggregate score: {"home": 2, "away": 3} with "through" (a team id) once ESPN says who
    advanced; {} for any other game. ESPN sends aggregateScore for each side on second legs only."""
    h, a = _num(home.get("aggregateScore")), _num(away.get("aggregateScore"))
    if h is None or a is None:
        return {}
    out = {"home": int(h), "away": int(a)}
    for x in (home, away):
        if x.get("advance") is True:
            out["through"] = _s((x.get("team") or {}).get("id") or x.get("id"))
    if "through" not in out:
        # "2nd Leg - Hull City advance 2-0 on aggregate", "2nd Leg - Tied on aggregate - Cartaginés advance 4-2 on penalties"
        for n in comp.get("notes") or []:
            m = _ADVANCE.search(str(n.get("headline") or "").split(" - ")[-1]) if isinstance(n, dict) else None
            who = m.group(1).strip().lower() if m else ""
            for x in (home, away) if who else ():
                t = x.get("team") or {}
                if who in {_s(t.get(k)).lower() for k in ("displayName", "name", "shortDisplayName", "location")}:
                    out["through"] = _s(t.get("id") or x.get("id"))
    return out


def _series(comp: dict) -> dict:
    """A US playoff game's best-of series from the scoreboard: {"best": 7, "wins": {team id: n}}; {} for any
    other game. ESPN sends {"type": "playoff", "summary": "VGK leads series 1-0", "totalCompetitions": 7,
    "competitors": [{"id", "wins"}]} - the standing now, so a finished game is in it once ESPN has caught up
    (ussports.series_state works out which)."""
    s = comp.get("series")
    if not isinstance(s, dict) or s.get("type") != "playoff":
        return {}
    wins = {}
    for x in s.get("competitors") or []:
        n = _num(x.get("wins")) if isinstance(x, dict) else None
        if n is None or not x.get("id"):
            return {}
        wins[str(x["id"])] = int(n)
    best = int(_num(s.get("totalCompetitions")) or 0)
    return {"best": best, "wins": wins} if len(wins) == 2 and best >= 3 else {}


def parse_scoreboard(data: Optional[dict]) -> Scoreboard:
    sb = Scoreboard()
    if not data or not isinstance(data, dict):
        return sb
    sb.ok = True
    try:
        leagues = data.get("leagues") or []
        if leagues:
            sb.league_name = str(leagues[0].get("name") or "")
            sb.league_logo = _league_logo(leagues[0])
    except Exception as e:                # (the competition's own name and logo: the games don't need them)
        log.debug("espn league header: %s", e)
        sb.league_name = sb.league_name if isinstance(sb.league_name, str) else ""
        sb.league_logo = ""
    events = data.get("events")
    _WHERE["league"] = sb.league_name or ""
    for ev in events if isinstance(events, list) else []:
        try:
            g = _game(ev)
        except Exception as e:
            _odd(ev, e)
            continue
        if g is not None:
            sb.games.append(g)
    sb.games.sort(key=lambda g: (g.start or datetime.max.replace(tzinfo=timezone.utc), g.id))
    return sb


_YARDS = re.compile(r"^(.*?)\s+(\d+)\s+yd\s+(pass|run|field goal|fumble return|interception return|"
                    r"punt return|kickoff return|return)?", re.I)


def _us_scoring(data: dict) -> List[dict]:
    """The NFL match page's scoring plays: who, how far, and what followed the touchdown.
    "Keleki Latu 25 Yd pass from Josh Allen (Tyler Bass Kick)" -> player Keleki Latu, yards "25 YD PASS",
    pat "good"; "Tyler Bass 39 Yd Field Goal" -> yards "39 YD"."""
    from .ussports import nfl_kind, pat_result
    out = []
    for sp in data.get("scoringPlays") or []:
        if not isinstance(sp, dict):
            continue
        text = (sp.get("text") or "").strip()
        typ = ((sp.get("type") or {}).get("text") or "")
        kind = nfl_kind(0, typ) if typ else "TD"
        m = _YARDS.match(text)
        player, yards = (m.group(1).strip(), ("%s YD %s" % (m.group(2), (m.group(3) or "").upper())).strip()) if m else ("", "")
        if kind == "FG":
            yards = yards.replace(" FIELD GOAL", "")
        out.append({"kind": kind, "team": str((sp.get("team") or {}).get("id") or ""), "player": player, "yards": yards,
                    "period": int(((sp.get("period") or {}).get("number")) or 0),
                    "clock": ((sp.get("clock") or {}).get("displayValue") or ""), "pat": pat_result(text) if kind == "TD" else None,
                    "home": sp.get("homeScore"), "away": sp.get("awayScore"), "text": text[:120]})
    return out


def _us_hockey(data: dict) -> dict:
    """The NHL match page (us-sports-design.md, NHL): goals with the scorer and strength ("PP",
    "SH", "EV"), penalties with their minutes, and the shootout's attempts in order (ESPN leaves
    the team off a "failed shot attempt": the shooters take turns, so it's the side that didn't
    shoot last). In the playoffs there's no shootout: overtime goes on, so its goals are goals."""
    goals, pens, so = [], [], []
    playoffs = str((((data.get("header") or {}).get("season") or {}).get("type")) or "") == "3"
    plays = sorted((p for p in data.get("plays") or [] if isinstance(p, dict)),
                   key=lambda p: int(p.get("sequenceNumber") or 0) if str(p.get("sequenceNumber") or "").isdigit() else 0)
    for p in plays:
        ty = p.get("type") or {}
        per = int(((p.get("period") or {}).get("number")) or 0)
        clock = ((p.get("clock") or {}).get("displayValue") or "")
        team = str((p.get("team") or {}).get("id") or "")
        who = _player(p)
        if per >= 5 and p.get("shootingPlay") and not playoffs:
            if not team and so:
                prev = so[-1]["team"]
                ids = [str((c.get("team") or {}).get("id") or c.get("id") or "") for c in
                       ((((data.get("header") or {}).get("competitions") or [{}])[0]).get("competitors") or [])]
                team = next((i for i in ids if i and i != prev), "")
            so.append({"team": team, "player": who, "scored": bool(p.get("scoringPlay"))})
            continue
        if p.get("scoringPlay") and (per < 5 or playoffs):
            st = ((p.get("strength") or {}).get("abbreviation") or "")
            goals.append({"id": str(p.get("id") or ""), "team": team, "player": who, "period": per, "clock": clock,
                          "strength": {"power-play": "PP", "short-handed": "SH"}.get(st, "EV"),
                          "home": p.get("homeScore"), "away": p.get("awayScore")})
        elif ty.get("penaltyMinutes"):
            try:
                mins = int(float(ty.get("penaltyMinutes")))
            except (TypeError, ValueError):
                continue
            pens.append({"id": str(p.get("id") or ""), "team": team, "player": who, "what": str(ty.get("text") or ""),
                         "minutes": mins, "ptype": str(ty.get("penaltyType") or ""), "period": per, "clock": clock})
    return {"goals": goals, "penalties": pens, "shootout": so}


_US_BOX: Dict[str, dict] = {}            # game id -> {team id: {stat: value}} from the latest match page


def us_box(gid: str) -> dict:
    """A US game's box score as the board last read it (the stats card's NFL rows: ESPN's NFL
    scoreboard has no team stats)."""
    return _US_BOX.get(str(gid)) or {}


def _us_extras(data: dict) -> dict:
    """The US match page's pre- and after-game material (us-sports-design.md):
    us_division  each team's division as ESPN sends it: {"name": "AFC EAST", "rows": [{id, w, l, t, pct, gb}]}
    us_injuries  {team id: [(status, short name)]}, Out and Doubtful only (injured reserve is old news)
    us_series    the NBA's season series: "DAL LEADS 1-0"
    us_leaders   {team id: {category: (name, display value)}}
    us_people    the same leaders with their shirt and position, for the player cards (Dec 2026):
                 {team id: {category: {"name", "value", "num", "jersey", "pos"}}}
    us_out       {team id: [(surname, position)]}: who's out, for TEAM NEWS"""
    out = {"us_division": [], "us_injuries": {}, "us_series": "", "us_leaders": {}, "us_people": {}, "us_out": {}}
    box = {}
    for t in ((data.get("boxscore") or {}).get("teams") or []):
        tid = str((t.get("team") or {}).get("id") or "")
        if tid:
            box[tid] = {x.get("name"): x.get("displayValue") for x in t.get("statistics") or [] if isinstance(x, dict)}
    gid = str((((data.get("header") or {}).get("id")) or ""))
    if gid and box:
        if len(_US_BOX) > 200:
            _US_BOX.clear()
        _US_BOX[gid] = box
    st = data.get("standings") or {}
    for grp in st.get("groups") or []:
        head = str(grp.get("header") or "")
        name = re.sub(r"^\d{4}(-\d{2})?\s+", "", head).replace(" Standings", "").strip().upper()
        name = re.sub(r"\s+DIVISION$", "", name).replace("METROPOLITAN", "METRO")     # (NHL: "PACIFIC")
        rows = []
        for e in ((grp.get("standings") or {}).get("entries") or []):
            vals = {(x.get("name") or x.get("type") or ""): x.get("displayValue") for x in e.get("stats") or []}
            try:
                w, l = int(vals.get("wins") or 0), int(vals.get("losses") or 0)
                t = int(vals.get("ties") or vals.get("otLosses") or 0)       # (the NHL: overtime losses)
                pts = int(vals["points"]) if str(vals.get("points") or "").isdigit() else None
            except ValueError:
                continue
            rows.append({"id": str(e.get("id") or ""), "team": e.get("team") or "", "w": w, "l": l, "t": t,
                         "gb": vals.get("gamesBehind") or "", "pts": pts})
        if rows:
            out["us_division"].append({"name": name, "rows": rows})
    for team in data.get("injuries") or []:
        tid = str((team.get("team") or {}).get("id") or "")
        hurt = [(str(i.get("status") or "").upper(), ((i.get("athlete") or {}).get("shortName") or ""))
                for i in team.get("injuries") or [] if str(i.get("status") or "").lower() in ("out", "doubtful")]
        if tid and hurt:
            out["us_injuries"][tid] = [h for h in hurt if h[1]]
            out["us_out"][tid] = _who_out(team.get("injuries") or [])
    ser = data.get("seasonseries") or []
    if ser and isinstance(ser[0], dict):
        out["us_series"] = str(ser[0].get("summary") or "").upper().replace(" SERIES", "")
    for team in data.get("leaders") or []:
        tid = str((team.get("team") or {}).get("id") or "")
        cats, people = {}, {}
        for cat in team.get("leaders") or []:
            if cat.get("leaders"):
                top = cat["leaders"][0]
                who = top.get("athlete") or {}
                cats[cat.get("name") or ""] = ((who.get("displayName") or ""), str(top.get("displayValue") or ""))
                pos = who.get("position") or {}
                people[cat.get("name") or ""] = {
                    "name": who.get("displayName") or "", "value": str(top.get("displayValue") or ""),
                    "num": top.get("value"), "jersey": _jersey(who.get("jersey")),
                    "pos": str(pos.get("abbreviation") or "").upper() if isinstance(pos, dict) else ""}
        if tid:
            out["us_leaders"][tid], out["us_people"][tid] = cats, people
    return out


def _who_out(rows) -> List[tuple]:
    """(surname, position) of the players listed Out or Doubtful, Out first."""
    got = []
    for i in rows:
        st = str(i.get("status") or "").lower()
        who = i.get("athlete") or {}
        name = who.get("displayName") or who.get("shortName") or ""
        if st in ("out", "doubtful") and name:
            pos = who.get("position") or {}
            got.append((st != "out", name, str(pos.get("abbreviation") or "").upper() if isinstance(pos, dict) else ""))
    from .ussports import _surname
    return [(_surname(n), p) for _, n, p in sorted(got, key=lambda g: g[0])]


def _us_flow(data: dict) -> List[tuple]:
    """The NBA game as (seconds played, home score, away score) after every basket, for the game flow."""
    out = []
    for pl in data.get("plays") or []:
        if not isinstance(pl, dict) or not pl.get("scoringPlay"):
            continue
        per = int(((pl.get("period") or {}).get("number")) or 0)
        try:
            h, a = int(pl.get("homeScore")), int(pl.get("awayScore"))
        except (TypeError, ValueError):
            continue
        left = _clock_left((pl.get("clock") or {}).get("displayValue"))
        if not per or left is None:
            continue
        length = 720 if per <= 4 else 300
        out.append((720 * min(per - 1, 4) + 300 * max(0, per - 5) + max(0, length - left), h, a))
    return out


def _clock_left(v) -> Optional[float]:
    s = str(v or "").strip()
    try:
        if ":" in s:
            m, sec = s.split(":", 1)
            return int(m) * 60 + float(sec)
        return float(s)
    except ValueError:
        return None


def _basket_player(pl: dict) -> str:
    """Who scored: the athlete's name if ESPN gives it, else from "Tari Eason makes 25-foot ..."."""
    name = ((((pl.get("participants") or [{}])[0] or {}).get("athlete") or {}).get("displayName") or "")
    text = pl.get("text") or ""
    if not name and " makes " in text:
        name = text.split(" makes ")[0].strip()
    return name


def _us_baskets(data: dict) -> List[dict]:
    """The NBA match page's baskets (2 and 3 points) with the quarter and clock: buzzer-beaters are
    confirmed from these, and the page's last play shows how far it has got."""
    out = []
    plays = data.get("plays") or []
    for pl in plays:
        if not isinstance(pl, dict) or not pl.get("scoringPlay") or (pl.get("scoreValue") or 0) < 2:
            continue
        out.append({"period": int(((pl.get("period") or {}).get("number")) or 0),
                    "clock": ((pl.get("clock") or {}).get("displayValue") or ""),
                    "team": str((pl.get("team") or {}).get("id") or ""), "points": pl.get("scoreValue") or 0,
                    "player": _basket_player(pl),
                    "text": (pl.get("text") or "")[:80]})
    if plays and isinstance(plays[-1], dict):           # how far the page has got
        out.append({"period": int(((plays[-1].get("period") or {}).get("number")) or 0), "last": True,
                    "clock": ((plays[-1].get("clock") or {}).get("displayValue") or "")})
    return out


def _situation(comp: dict) -> dict:
    """A live US game's state from the scoreboard (us-sports-design.md): the NFL's down and
    distance, spot, ball, red zone and timeouts; any sport's last play (type, points, team, text).
    Only what the board uses is kept (ESPN's whole block is a few KB a game)."""
    si = comp.get("situation") or {}
    if not isinstance(si, dict) or not si:
        return {}
    out = {}
    for k in ("down", "distance", "yardLine", "shortDownDistanceText", "downDistanceText", "possessionText",
              "possession", "isRedZone", "homeTimeouts", "awayTimeouts", "balls", "strikes", "outs",
              "onFirst", "onSecond", "onThird"):
        if k in si:
            out[k] = si[k]
    lp = si.get("lastPlay") or {}
    if isinstance(lp, dict) and lp:
        out["lastPlay"] = {"id": str(lp.get("id") or ""), "type": ((lp.get("type") or {}).get("text") or ""),
                           "points": lp.get("scoreValue") or 0, "team": str((lp.get("team") or {}).get("id") or ""),
                           "text": (lp.get("text") or "").strip()[:160]}
        ty = lp.get("type") or {}
        if ty.get("penaltyMinutes"):           # the NHL: a penalty (whatever ESPN's scoreboard calls it)
            out["lastPlay"]["minutes"] = str(ty.get("penaltyMinutes"))
            out["lastPlay"]["ptype"] = str(ty.get("penaltyType") or "")
        who = [a.get("displayName") for a in lp.get("athletesInvolved") or [] if isinstance(a, dict) and a.get("displayName")]
        if who:
            out["lastPlay"]["player"] = who[0]
    for k in ("batter", "pitcher"):                  # MLB: who's up and who's pitching (the diamond, W34)
        a = si.get(k)
        ath = (a.get("athlete") or {}) if isinstance(a, dict) else {}
        name = ath.get("displayName") or ath.get("shortName") or ""
        if name:
            out[k] = str(name)
    return out


_MINUTE = re.compile(r"^\s*(\d+)(?:'?\s*\+\s*(\d+))?'?\s*$")
HALF_MIN = {"rugby": 40, "soccer": 45}
BREAK_MIN = 15                 # half-time interval, roughly


def _minutes(s: str) -> Optional[float]:
    m = _MINUTE.match(s or "")
    if not m:
        return None
    return float(int(m.group(1)) + int(m.group(2) or 0))


def _half_time(g: "Game") -> bool:
    d = (g.detail or "").upper().replace(" ", "").replace("-", "")
    return d in ("HT", "HALFTIME") or "HALFTIME" in d


def sport_half(half: float) -> bool:
    """Rugby (40-minute halves), whose extra time is 20 minutes; football's is 30."""
    return half <= 40


class ClockFixer:
    """ESPN's rugby feeds (Champions Cup, Premiership...) sometimes leave the match
    clock at 1' for the whole game. For rugby and football, a minute that can't be
    right (1' in the second half) or that hasn't moved for 3 minutes is replaced by
    one worked out from the kick-off time, the half and the half-time break.

    Not while ESPN has stopped answering (audit P0.4): a reading that is out of date
    (`Game.stale`) keeps the minute last shown, so a frozen score doesn't sit beside
    a minute that carries on - the card shows its age instead."""

    STUCK = 180.0

    def __init__(self, clock):
        self.clock = clock
        self._seen: Dict[str, tuple] = {}            # game id -> (minute ESPN gave, when first seen)
        self._shown: Dict[str, tuple] = {}           # game id -> (clock, clock_secs, period, detail, clock_est)

    def fix(self, games: List["Game"], sport: str):
        half = HALF_MIN.get(sport)
        if not half:
            return
        for g in games:
            if g.state != "in" or not g.start or _half_time(g):
                continue
            if g.stale:
                last = self._shown.get(g.id)
                if last is not None:
                    g.clock, g.clock_secs, g.period, g.detail, g.clock_est = last
                continue                                       # frozen where it was
            self._fix(g, half)
            self._shown[g.id] = (g.clock, g.clock_secs, g.period, g.detail, g.clock_est)
        if len(self._shown) > 200:
            self._shown = dict(list(self._shown.items())[-100:])

    def _fix(self, g: "Game", half: float):
        now = self.clock.now()
        mono = time.monotonic()
        elapsed = (now - g.start).total_seconds() / 60.0
        if g.period >= 2 or (g.period == 0 and elapsed > half + 3 + BREAK_MIN):
            est = min(max(half + 1.0, elapsed - BREAK_MIN - 3), 2 * half + 10)
            if g.period in (3, 4):                             # extra time: another break, then it runs on
                est = min(max(2 * half + 1.0, elapsed - BREAK_MIN - 8), 2 * half + (20 if sport_half(half) else 30))
            period = g.period or 2
        else:
            est = max(1.0, min(elapsed, half + 3.0))
            period = g.period or 1
        v = _minutes(g.clock)
        if v is None and g.clock_secs:
            v = g.clock_secs / 60.0 + 1
        if v is not None and g.clock_secs == 0 and v <= 1 and elapsed > 3:
            v = None                                       # 0 seconds / 1' long after kick-off
        ok = v is not None
        if ok and period >= 2 and v < half - 1:
            ok = False                                     # 1' in the second half
        if ok and period == 1 and v > half + 15:
            ok = False
        if ok:
            seen = self._seen.get(g.id)
            if seen is None or seen[0] != v:
                self._seen[g.id] = (v, mono)
            elif mono - seen[1] > self.STUCK:
                est = min(v + (mono - seen[1]) / 60.0, est + 5)   # carry on from ESPN's last minute
                ok = False
        if ok:
            return
        g.clock = "%d'" % int(est)
        g.clock_secs = (int(est) - 1) * 60.0 + 30
        g.period = period
        g.clock_est = True
        if "EXTRA" not in (g.detail or "").upper():          # "2nd Half", "1'": show the minute instead
            g.detail = g.clock


class ESPN:
    def __init__(self, http, clock):
        self.http = http
        self.clock = clock
        self._live: dict = {}
        self._mine_live: dict = {}        # competition -> when one of your games was last seen live (monotonic)
        self._quiet: dict = {}            # today's list -> (next kick-off, anything on or just over) from its last reading
        self.clocks = ClockFixer(clock)
        self.tvsync = None                # TV Sync (tvsync.py): your games shown as your TV has them
        from .freshest import Freshest
        self.freshest = Freshest()        # without TV Sync: an older reading never replaces a newer one
        self.recording = None             # Recording mode (recording.py): recorded games hidden
        self.results = None               # results.py: stuck fixtures mended from match pages, tables vetted
        self.region = ""                  # 'gb', 'us', 'au' or '' (region_for)
        self.live_limit = 60.0            # live data this long past due = stale (freshness.limits; 0 = never)

    def _watch(self):
        """Time the answers read inside the block (freshness, audit P0.4)."""
        collect = getattr(self.http, "collect", None)
        return collect() if collect is not None else contextlib.nullcontext(
            {"late": 0.0, "age": 0.0, "live_late": 0.0, "live_age": 0.0, "missed": 0})

    def _stale(self, rec, games):
        """ESPN stopped answering: mark these readings out of date (their minute stays put)."""
        if self.live_limit and rec["live_late"] > self.live_limit:
            for g in games:
                g.stale = True

    def q(self, params: Optional[dict] = None) -> Optional[dict]:
        """Request parameters, with the owner's region and lang=en when there is one."""
        out = dict(params or {})
        if self.region:
            out.setdefault("region", self.region)
            out.setdefault("lang", "en")
        return out or None

    def _mend(self, lg: League, games, ttl: float):
        """Games ESPN's list still calls "scheduled" after kick-off (or "in progress" hours
        later) are read from their match pages instead (audit P0.7)."""
        if self.results is not None and games:
            try:
                self.results.mend(lg, games, ttl, self.clock.now())
            except Exception as e:
                log.warning("mending %s: %s", lg.short, e)

    def _observe(self, lg: League, games):
        """Every finished game, as your TV has it (after TV Sync and Recording mode), for the table check."""
        if self.results is not None and games:
            try:
                self.results.observe(lg, games, self.clock.now())
            except Exception as e:
                log.debug("results %s: %s", lg.short, e)

    def _delay(self, games, lg: Optional[League] = None):
        if self.tvsync is not None:
            self.tvsync.apply(games, lg)               # (TV Sync keeps the freshest reading itself)
        else:
            self.freshest.apply(games, lg)
        if self.recording is not None:
            self.recording.mask(games)

    def _note_clubs(self, lg: League, games):
        """Remember each club's crest address by its names, so the control page can show your teams' crests
        (Setup › Teams, the title page) without asking ESPN again."""
        key = LEAGUE_KEYS.get(lg)
        if not key:
            return
        for g in games:
            for t in (g.home, g.away):
                if t.logo and t.name:
                    v = (t.logo, key, t.abbr, t.id)
                    for n in (t.name, t.short_name):
                        if n:
                            CLUBS[n.strip().lower()] = v
                            CLUBS["%s|%s" % (n.strip().lower(), lg.sport)] = v     # (England football's crest, not rugby's)
        if len(CLUBS) > 4000:
            CLUBS.clear()

    def _note_games(self, lg: League, games):
        """A competition with a game on or coming is never left alone, whatever ESPN says (takendown.py)."""
        down = getattr(self.http, "takendown", None)
        if down is not None and games:
            down.games("%s/%s" % (lg.sport, lg.espn), games)

    def _note_mine(self, lg: League, games):
        """Remember which competitions have one of your games live (the watching set: your teams, your
        national team, the watch-party game, games you marked)."""
        watching = getattr(self.tvsync, "watching", None)
        if watching is None:
            return
        try:
            if any(g.state == "in" and watching(g) for g in games):
                self._mine_live[lg.espn] = time.monotonic()
        except Exception as e:
            log.debug("watching %s: %s", lg.short, e)

    def _ess(self, lg: League, ttl: float) -> bool:
        """A live-rate request (under a minute) in a competition where one of your games is on: while ESPN
        is asking us to slow down, these are the ones kept going (net.py, `essential`); other live
        leagues, tables, fixtures and the rest are held back."""
        return ttl < 60.0 and time.monotonic() - self._mine_live.get(lg.espn, -1e9) < 300.0

    def _fast(self, ttl: float, lg: Optional[League] = None) -> float:
        """Poll every 10 s while one of your games is on (sharper TV Sync and celebrations); every 5 s
        while a delay is set, so a score's arrival is known to within 5 s (TV Sync v2). Only the
        competition your game is in (`lg`): until Dec 2026 every competition's list for today was
        read at your game's pace while it was on - the La Liga list every 40 s or so on a Saturday
        afternoon with United playing (the request count, 11 Dec 2026)."""
        if self.tvsync is None or not self.tvsync.fast():
            return ttl
        if lg is not None and time.monotonic() - self._mine_live.get(lg.espn, -1e9) >= 300.0:
            return ttl
        return min(ttl, self.tvsync.pace())

    QUIET_TTL = 900.0       # today's list with nothing on: every 15 minutes...
    QUIET_LEAD = 45 * 60.0  # ...until 45 minutes before the next kick-off
    JUST_OVER = 3 * 3600.0  # a game that kicked off in the last 3 hours keeps the usual pace

    def _quiet_ttl(self, key: str, ttl: float) -> float:
        """Today's list for a competition with nothing live, nothing about to start and nothing just
        finished is read every 15 minutes, not every 2 (the request count, 11 Dec 2026: 20 quiet
        competitions were most of a Saturday's 3,000 requests an hour)."""
        q = self._quiet.get(key)
        if q is None:
            return ttl
        nxt, busy = q
        if busy:
            return ttl
        if nxt is None:
            return max(ttl, self.QUIET_TTL)
        secs = (nxt - self.clock.now()).total_seconds() - self.QUIET_LEAD
        return max(ttl, min(self.QUIET_TTL, secs))

    def _note_quiet(self, key: str, games) -> None:
        now = self.clock.now()
        busy = any(g.live or g.state == "in" or (g.start is not None and 0 <= (now - g.start).total_seconds() < self.JUST_OVER)
                   or (g.state == "pre" and g.start is not None and g.start <= now) for g in games)
        ahead = [g.start for g in games if g.state == "pre" and g.start is not None and g.start > now]
        self._quiet[key] = (min(ahead) if ahead else None, busy)

    def scoreboard(self, lg: League, previous_days: int = 0, advance_days: int = 0,
                   live_ttl: float = 20.0, idle_ttl: float = 120.0) -> Scoreboard:
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="scoreboard")
        if lg.weekly and previous_days == 0 and advance_days == 0:
            # NFL / college football: ESPN's default is the current week
            ttl = self._fast(live_ttl, lg) if self._live.get(url) else self._quiet_ttl(url, idle_ttl)
            with self._watch() as rec:
                sb = parse_scoreboard(self.http.get_json(url, ttl=ttl, params=self.q({"limit": "300"}),
                                                          essential=self._ess(lg, ttl)))
                self._mend(lg, sb.games, ttl)
            self._note_games(lg, sb.games)
            if sb.ok:
                self._note_quiet(url, sb.games)       # a week with nothing on until Sunday: every 15 minutes
            self._note_mine(lg, sb.games)
            self._stale(rec, sb.games)
            self._live[url] = any(g.live for g in sb.games)
            self.clocks.fix(sb.games, lg.sport)
            self._delay(sb.games, lg)
            self._observe(lg, sb.games)
            return sb

        # ESPN no longer accepts date ranges (400 Bad Request), so ask for one day
        # at a time. Its days run on US Eastern time, so also fetch the day before
        # the window to catch UK evening / Australian early-morning kick-offs.
        today = self.clock.now().date()
        lo = today - timedelta(days=previous_days)
        hi = today + timedelta(days=advance_days)
        sb = Scoreboard()
        seen = set()
        day = lo - timedelta(days=1)
        while day <= hi:
            key = "%s|%s" % (url, day)
            if self._live.get(key) or day == today:
                ttl = self._fast(live_ttl, lg) if self._live.get(key) else self._quiet_ttl(key, idle_ttl)
            elif day < today:
                ttl = 1800.0      # finished days rarely change
            else:
                ttl = 900.0       # fixtures for the coming days
            with self._watch() as rec:
                part = parse_scoreboard(self.http.get_json(
                    url, ttl=ttl, params=self.q({"limit": "300", "dates": day.strftime("%Y%m%d")}),
                    essential=self._ess(lg, ttl)))
                self._mend(lg, part.games, self._fast(live_ttl, lg) if day >= today - timedelta(days=1) else ttl)
            self._note_games(lg, part.games)
            self._note_mine(lg, part.games)
            if day == today and part.ok:
                self._note_quiet(key, part.games)
            self._stale(rec, part.games)
            self._live[key] = any(g.live for g in part.games)
            if part.ok:
                sb.ok = True
                sb.league_name = sb.league_name or part.league_name
                sb.league_logo = sb.league_logo or part.league_logo
            for g in part.games:
                if g.id not in seen:
                    seen.add(g.id)
                    sb.games.append(g)
            day += timedelta(days=1)
        sb.games = [g for g in sb.games if g.live or g.start is None
                    or lo <= self.clock.local(g.start).date() <= hi]
        sb.games.sort(key=lambda g: (g.start or datetime.max.replace(tzinfo=timezone.utc), g.id))
        self.clocks.fix(sb.games, lg.sport)
        self._delay(sb.games, lg)
        self._observe(lg, sb.games)
        return sb

    def day(self, lg: League, day, ttl: float) -> Scoreboard:
        """One ESPN day of fixtures/results (ESPN days run on US Eastern time)."""
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="scoreboard")
        key = "%s|%s" % (url, day)
        today = day == self.clock.now().date()
        if today:
            fast = self._fast(ttl, lg)
            # a quiet day is quiet whoever asks: the alerts, Coming up, the countdown and the
            # league boards all read this list, and the one asking most often used to set the pace
            ttl = fast if fast < ttl else self._quiet_ttl(key, ttl)
        with self._watch() as rec:
            sb = parse_scoreboard(self.http.get_json(
                url, ttl=ttl, params=self.q({"limit": "300", "dates": day.strftime("%Y%m%d")}),
                essential=self._ess(lg, ttl)))
            self._mend(lg, sb.games, ttl)
        self._note_games(lg, sb.games)
        if today and sb.ok:
            self._note_quiet(key, sb.games)
        self._note_mine(lg, sb.games)
        self._note_clubs(lg, sb.games)
        self._stale(rec, sb.games)
        self.clocks.fix(sb.games, lg.sport)
        self._delay(sb.games, lg)
        self._observe(lg, sb.games)
        return sb

    def week(self, lg: League, first, days: int = 7, ttl: float = 6 * 3600.0, pace: Optional[float] = None) -> Tuple[list, int]:
        """A week of fixtures for Home's week strip: (games, days ESPN didn't answer for). One request a day, the
        same requests the league boards make (so most are already cached), a little apart; fixtures only - the
        strip never shows a score, so TV Sync and spoilers don't come into it."""
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="scoreboard")
        out, seen, missed = [], set(), 0
        for d in range(days):
            day = first + timedelta(days=d)
            data = self.http.get_json(url, ttl=600.0 if d == 0 else ttl,
                                      params=self.q({"limit": "300", "dates": day.strftime("%Y%m%d")}))
            if data is None:
                if self.taken_down(lg):                   # nothing's missing: there's none of it to have
                    break
                missed += 1
                continue
            games = parse_scoreboard(data).games
            self._note_games(lg, games)
            self._note_clubs(lg, games)
            for g in games:
                if g.id not in seen:
                    seen.add(g.id)
                    out.append(g)
            if WEEK_PACE if pace is None else pace:
                time.sleep(WEEK_PACE if pace is None else pace)
        return out, missed

    def answered(self, lg: League) -> Optional[float]:
        """Seconds since ESPN last answered with this competition's scores (any day), or None
        (Health, audit P0.4: a reading served from the cache because ESPN didn't answer doesn't count)."""
        return self.http.age(SITE.format(sport=lg.sport, league=lg.espn, resource="scoreboard"))

    def taken_down(self, lg: League) -> bool:
        """ESPN has stopped carrying this competition, so the board isn't asking for it (takendown.py)."""
        alone = getattr(self.http, "left_alone", None)
        return bool(alone and alone(SITE.format(sport=lg.sport, league=lg.espn, resource="scoreboard")))

    def season_info(self, lg: League, ttl: float = 6 * 3600.0) -> dict:
        """The competition's calendar from ESPN's default scoreboard: {'year', 'days': ['2026-09-25', ...]}
        (ESPN's dates, US Eastern). Empty when ESPN doesn't say."""
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="scoreboard")
        data = self.http.get_json(url, ttl=ttl, params=self.q({"limit": "300"})) or {}
        lgs = data.get("leagues") or [{}]
        l0 = lgs[0] if isinstance(lgs[0], dict) else {}
        days = set()
        for c in l0.get("calendar") or []:
            if isinstance(c, str):
                days.add(c[:10])
            elif isinstance(c, dict):
                for e in c.get("entries") or [c]:
                    if isinstance(e, dict):
                        a, b = (e.get("startDate") or "")[:10], (e.get("endDate") or "")[:10]
                        if a:
                            days.add(a)
                        if a and b and a < b:
                            try:
                                d, end = datetime.strptime(a, "%Y-%m-%d"), datetime.strptime(b, "%Y-%m-%d")
                            except ValueError:
                                continue
                            while d < end and len(days) < 400:
                                d += timedelta(days=1)
                                days.add(d.strftime("%Y-%m-%d"))
        season = l0.get("season") or {}
        return {"ok": bool(data), "year": season.get("year"), "days": sorted(days)}

    def match_page(self, lg: League, event_id: str, ttl: float = 30.0):
        """A game as its match page has it: (Game, scoring plays), or (None, []) if ESPN didn't say.
        Same address as summary(), so the two share one fetch."""
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="summary")
        data = self.http.get_json(url, ttl=ttl, params=self.q({"event": str(event_id)}),
                                  essential=self._ess(lg, ttl)) or {}
        comps = (data.get("header") or {}).get("competitions") or []
        comp = comps[0] if comps and isinstance(comps[0], dict) else {}
        if not comp:
            return None, []
        sb = parse_scoreboard({"events": [{"id": str(event_id), "competitions": [comp], "date": comp.get("date")}]})
        if not sb.games:
            return None, []
        src = {"keyEvents": data.get("keyEvents")} if data.get("keyEvents") else comp
        return sb.games[0], _plays(src)

    def summary_held(self, lg: League, event_id: str) -> dict:
        """The match summary already fetched (by the match-day show or the live card), or {} -
        never a request."""
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="summary")
        peek = getattr(self.http, "peek", None)
        return (peek(url, self.q({"event": str(event_id)})) if peek else None) or {}

    def summary(self, lg: League, event_id: str, ttl: float = 30.0) -> dict:
        """Match detail: scoring plays and cards, line-ups, (US) TV channels."""
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="summary")
        data = self.http.get_json(url, ttl=ttl, params=self.q({"event": str(event_id)}),
                                  essential=self._ess(lg, ttl)) or {}
        comp = (((data.get("header") or {}).get("competitions") or [{}])[0]) or {}
        src = {"keyEvents": data.get("keyEvents")} if data.get("keyEvents") else comp
        tv = []
        for b in (data.get("broadcasts") or []) + (comp.get("broadcasts") or []):
            name = ((b.get("media") or {}).get("shortName") or "") if isinstance(b, dict) else ""
            if name and name not in tv:
                tv.append(name)
        venue = ((data.get("gameInfo") or {}).get("venue") or {})
        addr = venue.get("address") or {}
        return {"ok": bool(data), "plays": _plays(src), "lineups": _lineups(data, lg.sport), "tv": tv,
                "us_scoring": _us_scoring(data) if lg.sport == "football" else [],
                "us_baskets": _us_baskets(data) if lg.sport == "basketball" else [],
                "us_hockey": _us_hockey(data) if lg.sport == "hockey" else {},
                "us_flow": _us_flow(data) if lg.sport == "basketball" else [],
                **(_us_extras(data) if lg.sport in ("football", "basketball", "hockey", "baseball") else {}),
                "venue": {"name": venue.get("fullName") or venue.get("shortName") or "",
                          "short": venue.get("shortName") or "", "city": addr.get("city") or "",
                          "country": addr.get("country") or addr.get("state") or ""},
                "last5": _recent(data.get("lastFiveGames")),
                "h2h": _recent(data.get("headToHeadGames")),
                "subs": _subs(data),
                "added_time": (slim.added_time(data) if data.get("commentary") else data.get("_addedTime")) or [],
                "drive": (slim.current_drive(data) if data.get("drives") else data.get("_drive")) or {},
                "drives": (slim.all_drives(data) if data.get("drives") else data.get("_drives")) or [],
                "shots": (slim.shots(data) if data.get("commentary") else data.get("_shots")) or [],
                "kits": slim.kits(data),
                "var": (slim.var_calls(data) if data.get("commentary") else data.get("_var")) or [],
                **_officials(data)}

    def teams(self, lg: League, ttl: float = 86400.0) -> List[Team]:
        """Every team in a competition (for the Setup page), sorted by name."""
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="teams")
        data = self.http.get_json(url, ttl=ttl, params=self.q({"limit": "400"})) or {}
        out: List[Team] = []
        for sp in data.get("sports") or []:
            for l in sp.get("leagues") or []:
                for t in l.get("teams") or []:
                    if isinstance(t, dict) and isinstance(t.get("team"), dict):
                        out.append(_team(t))
        out.sort(key=lambda t: t.name.lower())
        return out

    def headlines(self, lg: League, limit: int = 3) -> List[str]:
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="news")
        data = self.http.get_json(url, ttl=1800, params=self.q({"limit": str(max(limit, 5))})) or {}
        out = []
        arts = data.get("articles") if isinstance(data, dict) else None
        for a in arts if isinstance(arts, list) else []:
            h = _s(a.get("headline")).strip() if isinstance(a, dict) else ""
            if h and h not in out:
                out.append(h)
            if len(out) >= limit:
                break
        return out

    def standings_held(self, lg: League) -> List[dict]:
        """The table already fetched (by a league board or the match-day show), or [] - never a request."""
        url = STANDINGS.format(sport=lg.sport, league=lg.espn)
        peek = getattr(self.http, "peek", None)
        return self._as_your_tv(lg, self._standings(lg, (peek(url, self.q()) if peek else None) or {}))

    def standings(self, lg: League, ttl: float = 1800) -> List[dict]:
        """List of groups: {'name': str, 'rows': [{'rank','abbr','name','played','diff','points','logo'}]}"""
        url = STANDINGS.format(sport=lg.sport, league=lg.espn)
        return self._as_your_tv(lg, self._standings(lg, self.http.get_json(url, ttl=ttl, params=self.q()) or {}))

    def _as_your_tv(self, lg: League, groups: List[dict]) -> List[dict]:
        """The table held back with your TV (TV Sync, Pause and Rewind): ESPN counts a game the moment it's over, which
        can be before you've seen the end. The scores were held and the table wasn't (audit, 25 Dec 2026)."""
        held = getattr(self.tvsync, "table_for_tv", None)
        if held is None or not groups:
            return groups
        try:
            return held(lg, groups)
        except Exception as e:
            log.warning("%s table for your TV: %s: %s", lg.short, type(e).__name__, str(e)[:120])
            return []                          # (no table, rather than one that gives the score away)

    def _standings(self, lg: League, data: dict) -> List[dict]:
        try:
            return self._standings_read(lg, data if isinstance(data, dict) else {})
        except Exception as e:                # a table ESPN sent that can't be read: no table, rather than no board
            log.warning("%s table: %s: %s", lg.short, type(e).__name__, str(e)[:120])
            return []

    def _standings_read(self, lg: League, data: dict) -> List[dict]:
        groups = []
        children = data.get("children") or ([data] if data.get("standings") else [])
        for ch in children:
            st = ch.get("standings") or {}
            rows = []
            for i, e in enumerate(st.get("entries") or []):
                t = e.get("team") or {}
                stats = {s.get("name"): s for s in e.get("stats") or [] if s.get("name")}

                def val(*names, default=""):
                    for n in names:
                        if n in stats:
                            return stats[n].get("displayValue", stats[n].get("value", default))
                    return default

                rank = val("rank", "playoffSeed", default=str(i + 1))
                logos = t.get("logos") or []
                rows.append({
                    "rank": int(float(rank)) if str(rank).replace(".", "", 1).isdigit() else i + 1,
                    "ranked": "rank" in stats or "playoffSeed" in stats,   # ESPN's order, not just the list's
                    "abbr": (t.get("abbreviation") or t.get("shortDisplayName") or "?")[:4].upper(),
                    "name": t.get("shortDisplayName") or t.get("displayName") or "",
                    "full_name": t.get("displayName") or "",
                    "played": val("gamesPlayed"),
                    "won": val("wins", "gamesWon"),
                    "lost": val("losses", "gamesLost"),
                    "drawn": val("ties", "draws", "gamesDrawn", "gamesTied"),
                    "otl": val("otLosses"),
                    "color": t.get("color") or "",
                    "alt_color": t.get("alternateColor") or "",
                    "diff": val("pointDifferential", "pointsDifference", "differential"),
                    "points": val("points"),
                    "bp": val("bonusPoints") or _bp_sum(val("bonusPointsTry"), val("bonusPointsLosing")),
                    "tries": val("triesFor"),
                    "pf": val("pointsFor"),
                    "pa": val("pointsAgainst"),
                    "apf": val("avgPointsFor"),            # (the NBA's table has the averages)
                    "apa": val("avgPointsAgainst"),
                    "id": str(t.get("id") or ""),
                    "logo": logos[0].get("href", "") if logos else "",
                    "note": str((e.get("note") or {}).get("description") or ""),   # ESPN's zone: "Relegation" (W21)
                })
            rows.sort(key=lambda r: r["rank"])
            if rows:
                groups.append({"name": ch.get("name") or ch.get("abbreviation") or "", "rows": rows,
                               "season": st.get("season")})
        if self.results is not None:
            try:
                return self.results.vet(lg, groups, data)       # never a table that disagrees with the results
            except Exception as e:
                log.warning("table check %s: %s", lg.short, e)
        return groups

    def leaderboard(self, lg: League, ttl: float = 120) -> dict:
        url = SITE.format(sport=lg.sport, league=lg.espn, resource="scoreboard")
        return self.http.get_json(url, ttl=ttl, params=self.q()) or {}
