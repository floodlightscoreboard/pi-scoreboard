# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""US sports, the shared groundwork (claude/us-sports-design.md, approved 11 Nov 2026).

Built from real recordings (Bills @ Vikings and 13 NBA games, 9-10 Nov 2026):

- what a score is: NFL 6 a touchdown, 3 a field goal, 2 a safety or two-point try, 1 an extra
  point - ESPN's last play on the scoreboard says which ("Passing Touchdown", "Field Goal Good",
  "Extra Point Good", "Safety"...); NBA baskets of 1-3, celebrated only as runs, buzzer-beaters
  and the win (decided 11 Nov);
- the clock: ESPN's short detail ("10:08 - 2nd", "Halftime", "End of 3rd", "Final/OT") as the
  board writes it ("Q2 10:08", "HALF", "END Q3", "FINAL/OT"), game time elapsed, and "late";
- the walk-out's word (KICKOFF, TIP-OFF, PUCK DROP, FIRST PITCH);
- ESPN's game state for a live NFL game (down and distance, the ball, the red zone, timeouts),
  kept from the scoreboard's `situation` (espn._situation).

Sports here are ESPN's sport paths: "football" is American football (soccer is "soccer").
"""
from __future__ import annotations

import re
from typing import Optional

US_SPORTS = ("football", "basketball", "hockey", "baseball")

# length of a quarter / period in seconds, and how many there are
PERIOD = {"football": (900, 4), "basketball": (720, 4), "hockey": (1200, 3)}
COLLEGE_HALF = {"mens-college-basketball": 1200, "womens-college-basketball": 600}
LATE = {"football": 300, "basketball": 180, "hockey": 300}      # the last this-many seconds of regulation
WALKOUT = {"football": "KICKOFF", "basketball": "TIP-OFF", "hockey": "PUCK DROP", "baseball": "FIRST PITCH",
           "soccer": "KICK-OFF", "rugby": "KICK-OFF"}
ORD = {1: "1ST", 2: "2ND", 3: "3RD", 4: "4TH"}
RUN_MINE = 8           # an NBA run of yours this long is celebrated (small)
RUN_AGAINST = 10       # ...and one against you gets the sad ball
BUZZER = 3.0           # a basket with this little left in a quarter
GUESS_FROM = 30.0      # ...worth asking the match page about when the reading before had this little left


def is_us(sport: str) -> bool:
    return sport in US_SPORTS


def walkout_word(sport: str) -> str:
    return WALKOUT.get(sport, "KICK-OFF")


def starts(sport: str, at: str) -> str:
    """KO 15:00, or 19:30 by itself in the sports nobody kicks off."""
    return at if sport in ("basketball", "hockey", "baseball") else "KO " + at


# ------------------------------------------------------------------ the clock
def clock_secs(g) -> Optional[float]:
    """Seconds left in the period, from ESPN's display clock ("10:08", "36.4", "0.0")."""
    s = str(getattr(g, "clock", "") or "").strip()
    if not s:
        return None
    try:
        if ":" in s:
            m, sec = s.split(":", 1)
            return int(m) * 60 + float(sec)
        return float(s)
    except ValueError:
        return None


def _period_len(g, sport: str, league: str = "") -> int:
    if league in COLLEGE_HALF:
        return COLLEGE_HALF[league]
    return PERIOD.get(sport, (900, 4))[0]


def playoff(g) -> bool:
    """A best-of-seven (or five, or three) playoff game: ESPN gives its series."""
    return bool(getattr(g, "series", None))


def ot_len(g, sport: str) -> int:
    """An overtime period's length: hockey's is 5 minutes in the season, a full 20 in the playoffs."""
    if sport == "hockey" and playoff(g):
        return 1200
    return 600 if sport == "football" else 300


def shootout_time(g) -> bool:
    """An NHL game in (or decided by) a shootout: the fifth period, but never in the playoffs, where sudden
    death goes on period after period."""
    return int(getattr(g, "period", 0) or 0) >= 5 and not playoff(g)


def elapsed(g, sport: str, league: str = "") -> Optional[float]:
    """Game time played, in seconds (overtime counts on from regulation)."""
    per = int(getattr(g, "period", 0) or 0)
    left = clock_secs(g)
    if per <= 0 or left is None:
        return None
    n = PERIOD.get(sport, (900, 4))[1]
    plen = _period_len(g, sport, league)
    if per <= n:
        return (per - 1) * plen + (plen - left)
    ot = ot_len(g, sport)
    return n * plen + (per - n - 1) * ot + (ot - left)


def length(sport: str, league: str = "") -> float:
    plen, n = PERIOD.get(sport, (900, 4))
    if league in COLLEGE_HALF:
        return COLLEGE_HALF[league] * 2
    return float(plen * n)


def is_late(g, sport: str) -> bool:
    """The 4th quarter's (3rd period's) last minutes, or overtime."""
    per = int(getattr(g, "period", 0) or 0)
    n = PERIOD.get(sport, (900, 4))[1]
    if per > n:
        return True
    left = clock_secs(g)
    return per == n and left is not None and left <= LATE.get(sport, 300)


def overtime(g, sport: str) -> bool:
    return int(getattr(g, "period", 0) or 0) > PERIOD.get(sport, (900, 4))[1]


def clock_text(g, sport: str) -> str:
    """'Q2 10:08', 'HALF', 'END Q3', 'OT 4:12', 'FINAL', 'FINAL/OT' (hockey: P2, baseball: ESPN's own)."""
    d = str(getattr(g, "detail", "") or "").strip()
    D = d.upper()
    if g.state == "post":
        return "FINAL/SO" if re.search(r"\bSO\b", D) else ("FINAL/OT" if "OT" in D else "FINAL")
    if g.state != "in":
        return D
    if sport == "hockey" and re.search(r"\bSO\b|SHOOTOUT", D):
        return "SHOOTOUT"
    if sport == "baseball":                         # "Top 7th", "Bot 3rd", "Mid 5th": ESPN's words are right
        return D.replace("BOTTOM", "BOT")
    if "HALF" in D:
        return "HALF"
    per = int(getattr(g, "period", 0) or 0)
    n = PERIOD.get(sport, (900, 4))[1]
    tag = ("OT" if per == n + 1 else "%dOT" % (per - n)) if per > n else (("P%d" if sport == "hockey" else "Q%d") % per)
    clk = str(getattr(g, "clock", "") or "")
    if D.startswith("END") or clk in ("0.0", "0:00", "0"):
        return "END " + tag                          # ("0.0 - 2nd": the quarter's over, the next not begun)
    return ("%s %s" % (tag, clk)).strip()


def game_frac(g, sport: str, league: str = "") -> float:
    """How far through the game it is, for the Rail (0-1; 1 at the final whistle)."""
    if g.state == "post":
        return 1.0
    secs = elapsed(g, sport, league)
    return min(1.0, secs / length(sport, league)) if secs else 0.0


def line_score(g, regulation: int = 4, extra: int = 1) -> Optional[tuple]:
    """Each side's points by quarter, (home, away), regulation then the rest: summed into one
    overtime column (extra=1: the NFL, the NBA), or kept apart up to `extra` columns (the NHL:
    overtime, then the shootout) - ([3, 7, 0, 0, None], ...). None when ESPN gave none, or when they
    don't add up to the score on the card - TV Sync holds the score back and the line score must
    never be ahead of it."""
    out = []
    for t in (g.home, g.away):
        ps = list(getattr(t, "periods", None) or [])
        try:
            sc = int(float(t.score or 0))
        except (TypeError, ValueError):
            return None
        if not ps or sum(ps) != sc:
            return None
        reg = ps[:regulation] + [None] * (regulation - len(ps[:regulation]))
        rest = ps[regulation:]
        if extra == 1:
            rest = [sum(rest)] if rest else []
        out.append(reg + rest[:extra])
    if len(out[0]) != len(out[1]):
        n = max(len(out[0]), len(out[1]))
        out = [x + [0] * (n - len(x)) for x in out]
    return out[0], out[1]


# ------------------------------------------------------------------ what a score is
NFL_KINDS = (
    ("TD", ("touchdown",)),
    ("FG", ("field goal good",)),
    ("PAT", ("extra point good",)),
    ("SAFETY", ("safety",)),
    ("2PT", ("two-point", "two point", "2pt", "conversion")),
)
WORDS = {"TD": "TOUCHDOWN!", "FG": "FIELD GOAL", "SAFETY": "SAFETY", "2PT": "2-PT GOOD", "PAT": "EXTRA POINT"}
SHORT = {"TD": "TD", "FG": "FG", "SAFETY": "SAFETY", "2PT": "2-PT", "PAT": "PAT"}


def nfl_kind(delta: int, play_type: str = "") -> str:
    """What an NFL score was: TD, FG, PAT, SAFETY or 2PT (from the last play, else the points)."""
    t = (play_type or "").lower()
    for kind, words in NFL_KINDS:
        if any(w in t for w in words):
            if kind == "TD" and delta in (7, 8):
                return "TD"                            # a reading that caught the extra point too
            return kind
    return {6: "TD", 7: "TD", 8: "TD", 3: "FG", 2: "SAFETY", 1: "PAT"}.get(delta, "TD" if delta >= 6 else "FG")


def pat_result(text: str) -> Optional[str]:
    """From a touchdown's scoring-play text on the match page: what happened after it.
    'good' ("(Tyler Bass Kick)"), 'missed' ("(PAT failed)", "(Kick blocked)"), '2pt' (a two-point
    try that worked), '2pt_failed', or None (not known yet)."""
    s = (text or "").lower()
    if "two-point" in s or "two point" in s or "2pt" in s:
        return "2pt_failed" if "fail" in s else "2pt"
    if "(pass failed)" in s or "(run failed)" in s or "(rush failed)" in s:
        return "2pt_failed"                    # ESPN's older wording for a two-point try that didn't work
    if "kick)" in s and "fail" not in s and "block" not in s:
        return "good"
    if "pat failed" in s or "kick failed" in s or "blocked" in s or "missed" in s or "no good" in s:
        return "missed"
    return None


# ------------------------------------------------------------------ the NBA: runs and the buzzer
class Runs:
    """Each game's current scoring run, from score readings (not plays: the scoreboard is the
    fresher source, and a 10 s reading sees every point even when it misses plays)."""

    def __init__(self):
        self._last = {}     # game id -> (home, away)
        self._run = {}      # game id -> [side, points, celebrated]

    def update(self, gid: str, home: int, away: int) -> Optional[tuple]:
        """A reading: returns (side, run) when a run grows, side 'home' / 'away'."""
        prev = self._last.get(gid)
        self._last[gid] = (home, away)
        if prev is None:
            return None
        dh, da = home - prev[0], away - prev[1]
        if dh < 0 or da < 0 or (dh == 0 and da == 0):
            return None
        run = self._run.get(gid)
        if dh > 0 and da > 0:                       # both scored between readings: no run either way
            self._run[gid] = None
            return None
        side, pts = ("home", dh) if dh > 0 else ("away", da)
        if run and run[0] == side:
            run[1] += pts
        else:
            run = [side, pts, False]
            self._run[gid] = run
        return side, run[1]

    def celebrate(self, gid: str, side: str, at_least: int) -> Optional[int]:
        """The run's length if it has just reached at_least for this side and wasn't celebrated."""
        run = self._run.get(gid)
        if not run or run[0] != side or run[2] or run[1] < at_least:
            return None
        run[2] = True
        return run[1]


def buzzer(prev_clock: Optional[float], prev_period: int, g, sport: str) -> bool:
    """Maybe a basket that beat the buzzer: the score went up and the period was over by this reading
    (its clock 0 or a new period / half time / full time), while the reading before had 30 s or less
    left - or this reading itself shows 3 s or less. The match page decides."""
    left = clock_secs(g)
    per = int(getattr(g, "period", 0) or 0)
    d = str(getattr(g, "detail", "") or "").upper()
    over = (left is not None and left <= 0.05) or per > prev_period or "END" in d or "HALF" in d or g.state == "post"
    if left is not None and 0 < left <= BUZZER and per == prev_period:
        return True
    # (the reading before can be well back: 11 Nov, 10.7 s left, then a three with 0.6 s; and 26.2 s
    # left through free throws, then two baskets in one gap. A guess costs only a match-page look:
    # nothing plays until the page shows the basket with 3 s or less to go)
    return bool(over and prev_clock is not None and prev_clock <= GUESS_FROM)


# ------------------------------------------------------------------ for the Director and moments
CLOSE = {"football": 8, "basketball": 5, "hockey": 1, "baseball": 2}       # one score / a couple of baskets
DECIDED = {"football": 17, "basketball": 20, "hockey": 3, "baseball": 6}


def close_late(g, sport: str, margin: int) -> bool:
    return margin <= CLOSE.get(sport, 1) and is_late(g, sport)


def decided(g, sport: str, margin: int) -> bool:
    """Out of reach: in the last quarter (period) with this margin or more."""
    per = int(getattr(g, "period", 0) or 0)
    return margin >= DECIDED.get(sport, 99) and per >= PERIOD.get(sport, (900, 4))[1]


# ------------------------------------------------------------------ before and after the game
def _ord(n: int) -> str:
    return "%d%s" % (n, "TH" if 10 <= n % 100 <= 20 else {1: "ST", 2: "ND", 3: "RD"}.get(n % 10, "TH"))


def _wl(record: str):
    m = re.match(r"^\s*(\d+)-(\d+)(?:-(\d+))?\s*$", record or "")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def _pct(w: int, l: int, t: int = 0) -> float:
    n = w + l + t
    return (w + 0.5 * t) / n if n else 0.0


def division(summ: dict, team) -> Optional[tuple]:
    """(place, division name, record) for this team from the match page's division table, its
    record taken from the scoreboard when that's ahead (ESPN updates it at the final whistle,
    the table a little later): (1, 'AFC EAST', '7-1')."""
    for grp in summ.get("us_division") or []:
        rows = grp.get("rows") or []
        me = next((r for r in rows if r.get("id") == team.id), None)
        if me is None:
            continue
        rec = _wl(getattr(team, "record", "") or "")
        w, l, t = (me["w"], me["l"], me["t"])
        if rec is not None and sum(rec) >= w + l + t:
            w, l, t = rec
        if any(r.get("pts") is not None for r in rows):      # the NHL: by points, OT losses a point each
            mine = 2 * w + t
            place = 1 + sum(1 for r in rows if r is not me and
                            (r["pts"] if r.get("pts") is not None else 2 * r["w"] + r["t"]) > mine)
            return place, grp.get("name") or "", "%d-%d-%d" % (w, l, t)
        mine = _pct(w, l, t)
        place = 1 + sum(1 for r in rows if r is not me and _pct(r["w"], r["l"], r["t"]) > mine)
        return place, grp.get("name") or "", ("%d-%d" % (w, l)) + ("-%d" % t if t else "")
    rec = _wl(getattr(team, "record", "") or "")
    return (None, "", "%d-%d" % rec[:2]) if rec else None


def standing_line(summ: dict, team) -> str:
    """'7-1 · 1ST AFC EAST' (or just the record when the division isn't known)."""
    opts = standing_options(summ, team)
    return opts[0] if opts else ""


def standing_options(summ: dict, team) -> list:
    """The same, longest first, for narrow spaces: '7-1 · 1ST AFC EAST', '1ST AFC EAST', '7-1 · 1ST'."""
    d = division(summ, team)
    if d is None:
        return []
    place, name, rec = d
    if not (place and name):
        return [rec]
    return ["%s · %s %s" % (rec, _ord(place), name), "%s %s" % (_ord(place), name), "%s · %s" % (rec, _ord(place))]


# a third of the season before a conference place means anything (as the Director's stakes tags)
SEASON_GAMES = {"nfl": 17, "nba": 82, "nhl": 82, "mlb": 162}
CONF_SHORT = (("american football", "AFC"), ("national football", "NFC"), ("eastern", "EAST"),
              ("western", "WEST"), ("american league", "AL"), ("national league", "NL"))


def _conf_name(name: str) -> str:
    n = (name or "").lower()
    return next((s for k, s in CONF_SHORT if k in n), (name or "").upper())


def conference(groups: list, team, league: str) -> Optional[tuple]:
    """(place, conference) from ESPN's full standings - (3, 'AFC'): the NFL's playoff seed (the
    division winners are seeded 1-4 whatever their record, so it's ESPN's order, never one worked
    out here), the NBA's place in the East or West. None until a third of the season is played,
    when ESPN didn't give its order, or while the table is behind the scoreboard's record (ESPN
    updates the standings a while after the final whistle)."""
    for grp in groups or []:
        me = next((r for r in grp.get("rows") or [] if r.get("id") and r.get("id") == team.id), None)
        if me is None:
            continue
        if not me.get("ranked"):
            return None
        try:
            w, l = int(me.get("won") or 0), int(me.get("lost") or 0)
            t = next((int(me[k]) for k in ("drawn", "otl") if str(me.get(k) or "").isdigit()), 0)   # (NHL: OT losses)
        except (TypeError, ValueError):
            return None
        rec = _wl(getattr(team, "record", "") or "")
        if rec is not None and sum(rec) != w + l + t:
            return None
        if w + l + t < SEASON_GAMES.get(league, 82) / 3.0:
            return None
        return int(me["rank"]), _conf_name(grp.get("name") or "")
    return None


def _surname(name: str) -> str:
    parts = (name or "").split()
    while len(parts) > 1 and parts[-1].upper().rstrip(".") in ("JR", "SR", "II", "III", "IV", "V"):
        parts.pop()
    return parts[-1].upper() if parts else ""


# ------------------------------------------------------------------ the NHL (decided 12 Nov 2026)
# What ESPN's scoreboard showed as its last play, kept per game: it's gone by the next poll, and
# the match page has it a minute or two later (last night: 35 of 40 penalties caught this way).
_SEEN: dict = {}
NO_PP = ("misconduct", "match", "shot")       # misconducts and penalty shots leave the sides even
PP_MINUTES = frozenset([2, 4, 5])             # a minor, a double minor, a major


def _at(period: int, clock: str, ot: int = 300) -> Optional[float]:
    """Game time of an NHL play from the match page's period and clock. The page counts UP in each
    period ("3:28" is three and a half minutes in), unlike the scoreboard's clock, which counts down
    as on TV (20-minute periods, a 5-minute overtime; ot=1200 in the playoffs)."""
    try:
        m, sec = (clock or "").split(":") if ":" in (clock or "") else ("0", clock or "")
        into = int(m) * 60 + float(sec)
    except ValueError:
        return None
    if period <= 3:
        return (period - 1) * 1200 + into
    return 3600 + (period - 4) * ot + into


def tv_clock(period: int, clock: str, ot: int = 300) -> str:
    """A match-page time as the TV clock showed it then: 3:28 into the 3rd -> "P3 16:32"."""
    at = _at(period, clock, ot)
    if at is None:
        return ""
    plen = 1200 if period <= 3 else ot
    left = max(0, int(round(plen - (at - ((period - 1) * 1200 if period <= 3 else 3600 + (period - 4) * ot)))))
    tag = ("P%d" % period) if period <= 3 else ("OT" if period == 4 else "%dOT" % (period - 3))
    return "%s %d:%02d" % (tag, left // 60, left % 60)


def _goal_player(lp: dict) -> str:
    if lp.get("player"):
        return lp["player"]
    m = re.match(r"^(.+?) Goal\b", lp.get("text") or "")
    return m.group(1).strip() if m else ""


def observe(g):
    """The scoreboard's last play for an NHL game, noted as it's seen: a penalty (timed by the game
    clock - play has stopped for it), a goal and its scorer, a shootout attempt."""
    lp = (getattr(g, "situation", None) or {}).get("lastPlay") or {}
    if not lp or g.state != "in" or not lp.get("id"):
        return
    gid = str(g.id)
    if gid not in _SEEN and len(_SEEN) >= 60:
        _SEEN.pop(next(iter(_SEEN)))
    st = _SEEN.setdefault(gid, {"pens": {}, "so": [], "goals": {}})
    per = int(getattr(g, "period", 0) or 0)
    if lp.get("minutes"):
        at = elapsed(g, "hockey")
        if at is not None and lp["id"] not in st["pens"]:
            try:
                mins = int(float(lp["minutes"]))
            except ValueError:
                return
            st["pens"][lp["id"]] = {"id": lp["id"], "team": lp.get("team", ""), "minutes": mins,
                                    "ptype": lp.get("ptype", ""), "at": at, "player": lp.get("player", "")}
        return
    typ = (lp.get("type") or "").lower()
    if shootout_time(g):
        if typ in ("goal", "shot", "missed") or "attempt" in typ:
            if not any(a["id"] == lp["id"] for a in st["so"]):
                team = lp.get("team", "")
                if not team and st["so"]:                 # (no team given: the side whose turn it was)
                    team = g.home.id if st["so"][-1]["team"] == g.away.id else g.away.id
                st["so"].append({"id": lp["id"], "team": team, "scored": typ == "goal",
                                 "player": _goal_player(lp) if typ == "goal" else ""})
        return
    if typ == "goal":
        key = (str(g.home.score), str(g.away.score))      # (the score it made: shown with it)
        at = elapsed(g, "hockey")                     # (kept as the match page has it: time into the period)
        into = (at - ((per - 1) * 1200 if per <= 3 else 3600 + (per - 4) * ot_len(g, "hockey"))) if at is not None \
            else None
        st["goals"].setdefault(lp["id"], {"id": lp["id"], "team": lp.get("team", ""), "player": _goal_player(lp),
                                          "period": per, "home": key[0], "away": key[1], "strength": "",
                                          "clock": ("%d:%02d" % divmod(int(into), 60)) if into is not None else ""})


def _hockey(summ: dict) -> dict:
    return (summ or {}).get("us_hockey") or {}


def _not_ahead(g, home, away) -> bool:
    try:
        return int(home) <= int(float(g.home.score or 0)) and int(away) <= int(float(g.away.score or 0))
    except (TypeError, ValueError):
        return False


def goals(g, summ: dict) -> list:
    """The game's goals as the card's (delayed) score has them: the match page's, then any the
    scoreboard named that the page hasn't caught up with."""
    out = [dict(x) for x in _hockey(summ).get("goals") or [] if _not_ahead(g, x.get("home"), x.get("away"))]
    have = {x.get("id") for x in out}
    for x in sorted(((_SEEN.get(str(g.id)) or {}).get("goals") or {}).values(),
                    key=lambda x: int(x.get("home") or 0) + int(x.get("away") or 0)):
        if x["id"] not in have and _not_ahead(g, x["home"], x["away"]):
            out.append(dict(x))
    return out


def seen_goal(g) -> Optional[dict]:
    """The goal the scoreboard named that made the score as it is now (for the celebration)."""
    for x in ((_SEEN.get(str(g.id)) or {}).get("goals") or {}).values():
        if (x["home"], x["away"]) == (str(g.home.score), str(g.away.score)):
            return x
    return None


def penalties(g, summ: dict) -> list:
    """Every penalty so far (none past the card's clock): the match page's, and the ones the
    scoreboard showed that the page doesn't have yet."""
    now = elapsed(g, "hockey")
    out = []
    for p in _hockey(summ).get("penalties") or []:
        at = _at(int(p.get("period") or 0), p.get("clock") or "", ot_len(g, "hockey"))
        if at is not None and (now is None or at <= now + 1):
            out.append(dict(p, at=at))
    for p in ((_SEEN.get(str(g.id)) or {}).get("pens") or {}).values():
        if not any(q["team"] == p["team"] and abs(q["at"] - p["at"]) <= 45 for q in out):
            out.append(dict(p))
    return sorted(out, key=lambda p: p["at"])


def power_play(g, summ: dict) -> Optional[dict]:
    """The power play on now: {"team": the side with the extra skater ("" at 4 on 4), "left": seconds
    to the first penalty ending, "extra": 1 or 2}. A minor ends early when the other side scores
    on it; a major runs its full five minutes."""
    now = elapsed(g, "hockey")
    if now is None or g.state != "in" or shootout_time(g):
        return None
    ot = ot_len(g, "hockey")
    scored = [(_at(int(x.get("period") or 0), x.get("clock") or "", ot), x.get("team")) for x in goals(g, summ)]
    active = {g.home.id: [], g.away.id: []}
    for p in penalties(g, summ):
        if p["team"] not in active or any(k in (p.get("ptype") or "").lower() for k in NO_PP) or p["minutes"] not in PP_MINUTES:
            continue
        start, end = p["at"], p["at"] + p["minutes"] * 60
        if p["minutes"] in (2, 4):
            hit = next((t for t, tm in scored if t is not None and tm != p["team"] and start < t <= end), None)
            if hit is not None:
                end = (hit + 120) if (p["minutes"] == 4 and hit < start + 120) else hit
        if start <= now < end:
            active[p["team"]].append(end)
    nh, na = len(active[g.home.id]), len(active[g.away.id])
    if not nh and not na:
        return None
    if nh == na:
        return {"team": "", "left": min(active[g.home.id] + active[g.away.id]) - now, "extra": 0,
                "label": "%d ON %d" % (5 - nh, 5 - na)}
    short = g.home.id if nh > na else g.away.id
    pp = g.away.id if short == g.home.id else g.home.id
    return {"team": pp, "left": min(active[short]) - now, "extra": abs(nh - na),
            "label": "5 ON 3" if abs(nh - na) >= 2 else "PP"}


def shootout(g, summ: dict) -> list:
    """The shootout's attempts in order: [{"team", "scored"}]."""
    page = _hockey(summ).get("shootout") or []
    seen = (_SEEN.get(str(g.id)) or {}).get("so") or []
    return list(page if len(page) >= len(seen) else seen)


# ------------------------------------------------------------------ a playoff series (W73-W79, 23 Dec 2026)
def game_no(note: str) -> int:
    """'East Semifinals - Game 5' -> 5 (0 when the note doesn't say)."""
    m = re.search(r"\bgame\s*(\d)\b", note or "", re.I)
    return int(m.group(1)) if m else 0


def _leader(g) -> str:
    """The id of the side ahead on the card's score, "" when level or unread."""
    try:
        h, a = float(g.home.score or 0), float(g.away.score or 0)
    except (TypeError, ValueError):
        return ""
    return "" if h == a else (g.home.id if h > a else g.away.id)


def series_state(g) -> Optional[dict]:
    """Where a playoff game's series stood before it, and after it once it's over:
    {"best": 7, "need": 4, "game": 5, "before": {id: wins}, "after": {id: wins}, "later": False}, or None.
    ESPN sends the standing as it is now and adds a finished game a while after the whistle; the game's
    number (from its note) says whether this one is counted yet."""
    s = getattr(g, "series", None) or {}
    wins = s.get("wins") or {}
    if g.home.id not in wins or g.away.id not in wins:
        return None
    now = {g.home.id: int(wins[g.home.id]), g.away.id: int(wins[g.away.id])}
    total = sum(now.values())
    n = game_no(getattr(g, "note", "")) or (total if g.state == "post" else total + 1)
    ahead = "" if getattr(g, "called_off", False) else _leader(g)       # (a suspended game has no winner yet)
    before = dict(now)
    if total >= n and ahead and before[ahead] > 0:       # this game is in ESPN's count already
        before[ahead] -= 1
    after = dict(before)
    if g.state == "post" and ahead:
        after[ahead] += 1
    if g.state == "post" and total > n:                  # an earlier game, read back after later ones
        before = after = dict(now)
    return {"best": s["best"], "need": s["best"] // 2 + 1, "game": n, "before": before, "after": after,
            "later": total > n}


def one_away(g) -> list:
    """The ids of the sides that take the series by winning this game: none, one, or both (a Game 7)."""
    s = series_state(g)
    return [t.id for t in (g.home, g.away) if s and not s["later"] and s["before"][t.id] == s["need"] - 1]


def series_won(g) -> str:
    """The id of the side whose win in this game took the series, "" if it isn't over."""
    s = series_state(g)
    if s is None or g.state != "post" or s["later"]:
        return ""
    ahead = _leader(g)
    return ahead if ahead and s["after"][ahead] >= s["need"] else ""


def title_game(g) -> bool:
    """False for a Finals game that didn't settle it: the side a win short lost. True for everything else
    (a one-off final, a Game 7, a game without its series)."""
    return series_state(g) is None or g.state != "post" or bool(series_won(g))


def occasion(note: str, g=None):
    """A US game's big day from ESPN's match note: (kind, title, finale word or "").
    'final' (one game for the title: the Super Bowl; a Finals or World Series Game 7) gets the
    gold Rail and the champions' finale; 'playoff' (any other playoff game) the gold Rail only.
    ESPN's notes look like "Super Bowl LXI", "AFC Wild Card Playoffs", "NBA Finals - Game 4",
    "East First Round - Game 7", "Play-In Tournament". With the game (g), its series is used too: any
    Finals game that can win the title is the final, not just a Game 7 (W73), and a game that can end a
    series is an ELIMINATION GAME (W76)."""
    n = (note or "").lower()
    if not n:
        return None
    if "super bowl" in n:
        num = re.search(r"super bowl\s+([lxvi]+)\b", n)
        return "final", "SUPER BOWL" + (" " + num.group(1).upper() if num else ""), "CHAMPIONS"
    big = next((t for k, t in (("nba finals", "NBA FINALS"), ("stanley cup final", "STANLEY CUP FINAL"),
                               ("world series", "WORLD SERIES"), ("wnba finals", "WNBA FINALS")) if k in n), "")
    game7 = re.search(r"game\s*7\b", n) is not None
    close = one_away(g) if g is not None else []
    if big and close:
        return "final", "%s · GAME %d" % (big, series_state(g)["game"]), "CHAMPIONS"
    if big:
        return ("final", big + (" · GAME 7" if game7 else ""), "CHAMPIONS") if game7 else ("playoff", big, "")
    if game7:
        return "playoff", "GAME 7", ""
    if close:
        return "playoff", "ELIMINATION GAME", ""
    if (g is not None and playoff(g)) or any(w in n for w in (
            "playoff", "wild card", "divisional", "championship", "conference", "first round", "1st round",
            "2nd round", "semifinal", "play-in", "finals")):
        return "playoff", "PLAYOFFS", ""
    return None
