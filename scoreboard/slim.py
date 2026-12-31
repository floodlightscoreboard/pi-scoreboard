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


FOOT = (("left footed", "LEFT FOOT"), ("right footed", "RIGHT FOOT"), ("header", "HEADER"))


def _num(v):
    try:
        return round(float(v), 1)
    except (TypeError, ValueError):
        return None


def shots(data: dict) -> list:
    """Every shot with a position, from the commentary (Dec 2026, the goal replay and shot map):
    [{'id', 'clock', 'period', 'team', 'kind' (goal / on / off / blocked / own_goal), 'x', 'y', 'x2',
    'y2', 'gy', 'player', 'athlete', 'foot', 'pen'}]. ESPN gives both teams attacking x = 100, y
    across the pitch, 0-100. Kept as the commentary itself is dropped; empty where ESPN has no
    positions (most leagues outside the big ones)."""
    out = []
    for c in data.get("commentary") or []:
        play = c.get("play") if isinstance(c, dict) else None
        if not isinstance(play, dict) or play.get("fieldPositionX") is None:
            continue
        kind_txt = _s((play.get("type") or {}).get("text") if isinstance(play.get("type"), dict) else "").lower()
        text = (_s(play.get("text")) or _s(c.get("text"))).lower()
        if "own goal" in kind_txt or "own goal" in text:
            kind = "own_goal"
        elif kind_txt.startswith("goal") or ("goal" in kind_txt and "scored" in kind_txt) or text.startswith("goal!"):
            kind = "goal"
        elif "block" in kind_txt:
            kind = "blocked"
        elif "on target" in kind_txt or "saved" in kind_txt:
            kind = "on"
        elif "shot" in kind_txt or "attempt" in kind_txt or "woodwork" in kind_txt or "post" in kind_txt:
            kind = "off"
        else:
            continue                                  # a foul, a corner: has a position, isn't a shot
        x, y = _num(play.get("fieldPositionX")), _num(play.get("fieldPositionY"))
        if x is None or y is None:
            continue
        who = (play.get("participants") or [{}])[0] if isinstance(play.get("participants"), list) else {}
        ath = who.get("athlete") if isinstance(who, dict) and isinstance(who.get("athlete"), dict) else {}
        clock = play.get("clock") if isinstance(play.get("clock"), dict) else {}
        period = play.get("period") if isinstance(play.get("period"), dict) else {}
        out.append({"id": str(play.get("id") or ""), "clock": _s(clock.get("displayValue")),
                    "period": int(period.get("number") or 0), "team": str((play.get("team") or {}).get("id") or ""),
                    "kind": kind, "x": x, "y": y, "x2": _num(play.get("fieldPosition2X")),
                    "y2": _num(play.get("fieldPosition2Y")), "gy": _num(play.get("goalPositionY")),
                    "player": _s(ath.get("displayName")), "athlete": str(ath.get("id") or ""),
                    "foot": next((w for k, w in FOOT if k in text), ""), "pen": "penalty" in kind_txt or
                    "converts the penalty" in text or "penalty saved" in text or "penalty missed" in text})
    out.sort(key=lambda s: (s["period"], _clock_secs(s["clock"])))
    return out


def _clock_secs(v: str) -> float:
    m = re.match(r"\s*(\d+)(?:'?\s*\+\s*(\d+))?", v or "")
    return (int(m.group(1)) + int(m.group(2) or 0)) * 60.0 if m else 0.0


VAR_WORDS = ("no goal", "goal", "no penalty", "penalty", "no red card", "red card", "yellow card", "card upgrade",
             "no card", "offside")


def var_calls(data: dict) -> list:
    """The VAR decisions ESPN's commentary reports (W05, checked 11 Dec 2026): an overturned call has
    its own entry ("VAR - Referee decision cancelled", "VAR Decision: Goal Manchester United 0-1
    Manchester City (Erling Haaland)."), and a goal checked and allowed says "Goal confirmed
    following VAR Review.". A check that changes nothing isn't reported, and neither is a check in
    progress. [{'id', 'clock', 'period', 'team', 'decision' (upper case), 'player'}], match order."""
    out, clocks = [], set()
    entries = [c for c in data.get("commentary") or [] if isinstance(c, dict)]
    for c in entries:
        play = c.get("play") if isinstance(c.get("play"), dict) else {}
        text = _s(play.get("text")) or _s(c.get("text"))
        kind = _s((play.get("type") or {}).get("text") if isinstance(play.get("type"), dict) else "").lower()
        low = text.lower()
        if "var decision:" in low:
            rest = low.split("var decision:", 1)[1].strip()
            word = next((w for w in VAR_WORDS if rest.startswith(w)), "")
            decision = word.upper() if word else "DECISION"
        elif "confirmed following var review" in low:
            decision = "GOAL STANDS"
        elif kind.startswith("var") and text:
            decision = "DECISION"
        else:
            continue
        m = re.search(r"\(([^()]+)\)\.?\s*$", text)
        clock = play.get("clock") if isinstance(play.get("clock"), dict) else (c.get("time") or {})
        period = play.get("period") if isinstance(play.get("period"), dict) else {}
        row = {"id": str(play.get("id") or c.get("sequence") or ""), "clock": _s((clock or {}).get("displayValue")),
               "period": int((period or {}).get("number") or 0), "team": str((play.get("team") or {}).get("id") or ""),
               "decision": decision, "player": m.group(1).strip() if m else ""}
        if row["clock"] in clocks and decision in ("DECISION",):
            continue
        clocks.add(row["clock"])
        out.append(row)
    out.sort(key=lambda s: (s["period"], _clock_secs(s["clock"])))
    return out


def kits(data: dict) -> dict:
    """The kit each side wore: {team id: {'type': home / away / ..., 'color': '#rrggbb', 'alt': ...}}."""
    out = {}
    for r in data.get("rosters") or []:
        if not isinstance(r, dict) or not isinstance(r.get("uniform"), dict):
            continue
        u = r["uniform"]
        tid = str((r.get("team") or {}).get("id") or "")
        col, alt = _s(u.get("color")).strip("#"), _s(u.get("alternateColor")).strip("#")
        if tid and re.match(r"^[0-9a-fA-F]{6}$", col):
            out[tid] = {"type": _s(u.get("type")).lower(), "color": "#" + col.lower(),
                        "alt": ("#" + alt.lower()) if re.match(r"^[0-9a-fA-F]{6}$", alt) else ""}
    return out


def current_drive(data: dict) -> dict:
    """The NFL drive in progress from the match page (Dec 2026, the drive tracker): where it started
    ("KC 25"), whose it is, its plays and yards. {} between drives or for other sports."""
    cur = (data.get("drives") or {}).get("current") if isinstance(data.get("drives"), dict) else None
    if not isinstance(cur, dict) or not cur:
        return {}
    st = cur.get("start") or {}
    return {"start": _s(st.get("text")), "team": str((cur.get("team") or {}).get("id") or ""),
            "plays": cur.get("offensivePlays") or 0, "yards": cur.get("yards") or 0, "id": str(cur.get("id") or "")}


# how a drive ended, from ESPN's word for it: what the half-time picture marks (Dec 2026)
_ENDS = (("TOUCHDOWN", "TD"), ("TD", "TD"), ("FIELD GOAL", "FG"), ("FG", "FG"), ("INT", "TO"), ("FUMBLE", "TO"),
         ("SAFETY", "TO"), ("PUNT", "P"), ("DOWNS", "TO"))


def _drive_end(d: dict) -> str:
    word = (_s(d.get("displayResult")) or _s(d.get("result"))).upper()
    if "MISS" in word or "BLOCK" in word:
        return "P"
    return next((v for k, v in _ENDS if k in word), "")


def _yard(v):
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 100 else None


def all_drives(data: dict) -> list:
    """Every finished NFL drive on the match page (Dec 2026): whose, the quarter it began, the yard lines it
    ran between (0 is the home side's goal line, 100 the away side's), its plays and yards and how it ended.
    A scoring drive keeps the spots after each play and its last play's words, for the drive replay."""
    dr = data.get("drives")
    out = []
    for d in (dr.get("previous") or []) if isinstance(dr, dict) else []:
        if not isinstance(d, dict):
            continue
        st, en = d.get("start") or {}, d.get("end") or {}
        a, b = _yard(st.get("yardLine")), _yard(en.get("yardLine"))
        team = str((d.get("team") or {}).get("id") or "")
        if a is None or not team:
            continue
        row = {"id": str(d.get("id") or ""), "team": team, "from": a, "to": b, "yards": d.get("yards") or 0,
               "plays": d.get("offensivePlays") or 0, "period": int(((st.get("period") or {}).get("number")) or 0),
               "end": _drive_end(d)}
        plays = [p for p in d.get("plays") or [] if isinstance(p, dict)]
        if row["end"] in ("TD", "FG"):
            row["spots"] = [v for v in (_yard((p.get("end") or {}).get("yardLine")) for p in plays) if v is not None][:24]
            last = next((p for p in reversed(plays) if p.get("scoringPlay")), plays[-1] if plays else {})
            row["text"] = _s(last.get("text"))[:120]
            row["home"], row["away"] = last.get("homeScore"), last.get("awayScore")
        out.append(row)
    return out


MLB_KEEP = 120


def _baseball(plays: list) -> bool:
    last = plays[-1] if plays else None
    return isinstance(last, dict) and ("atBatId" in last or "pitchCount" in last or "pitchCoordinate" in last)


def _summary(data: dict) -> None:
    if data.get("commentary") and "_addedTime" not in data:
        data["_addedTime"] = added_time(data)
    if data.get("commentary") and "_shots" not in data:
        data["_shots"] = shots(data)
    if data.get("commentary") and "_var" not in data:
        data["_var"] = var_calls(data)
    if data.get("drives") and "_drive" not in data:
        data["_drive"] = current_drive(data)
    if data.get("drives") and "_drives" not in data:
        data["_drives"] = all_drives(data)
    _drop(data, SUMMARY_DROP)
    plays = data.get("plays")
    if isinstance(plays, list) and len(plays) > MLB_KEEP and _baseball(plays):
        del plays[:-MLB_KEEP]                            # MLB: every pitch of the game; the diamond reads the last at-bat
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


# cricket (cricket.py): a match page is 450 KB, most of it players' profiles, pictures and the news
CRICKET_PAGE = ("header", "notes", "rosters", "gameInfo")
CRICKET_STATS = {"runs", "ballsFaced", "battingPosition", "wickets", "conceded", "overs", "balls", "bpo", "ballLimit", "overLimit", "target"}
CRICKET_EVENT = {"id", "date", "name", "title", "location", "status", "summary", "eventType", "class", "fullStatus", "competitors", "notes"}


def _keep(d: Any, names) -> None:
    if isinstance(d, dict):
        for k in [k for k in d if k not in names]:
            d.pop(k)


def _cricket_stats(rows: Any) -> None:
    for a in rows if isinstance(rows, list) else ():
        if not isinstance(a, dict):
            continue
        _cricket_stats(a.get("linescores"))
        _drop(a, ("source", "partnerships", "fow", "reviews"))
        st = a.get("statistics")
        for cat in (st.get("categories") or []) if isinstance(st, dict) else ():
            if isinstance(cat, dict) and isinstance(cat.get("stats"), list):
                cat["stats"] = [{"name": x.get("name"), "value": x.get("value")} for x in cat["stats"] if isinstance(x, dict) and x.get("name") in CRICKET_STATS]
        for ov in (st.get("overs") or []) if isinstance(st, dict) else ():
            for o in ov if isinstance(ov, list) else [ov]:
                if isinstance(o, dict) and isinstance(o.get("wicket"), list):
                    o["wicket"] = [1] * len(o["wicket"])


def _off_the_field(p: dict) -> dict:
    """A player who isn't batting or bowling just now: his name on the scorecard, and his runs and wickets in each innings."""
    a = p.get("athlete") if isinstance(p.get("athlete"), dict) else {}
    rows = []
    for ls in p.get("linescores") or []:
        for b in (ls.get("linescores") or []) if isinstance(ls, dict) else []:
            st = b.get("statistics") if isinstance(b, dict) else None
            got = [{"name": x.get("name"), "value": x.get("value")} for cat in ((st.get("categories") or []) if isinstance(st, dict) else []) if isinstance(cat, dict)
                   for x in cat.get("stats") or [] if isinstance(x, dict) and x.get("name") in ("runs", "wickets") and x.get("value") not in (0, "0", None)]
            if got:
                rows.append({"period": ls.get("period"), "linescores": [{"statistics": {"categories": [{"stats": got}]}}]})
    return {"active": False, "activeName": "player", "athlete": {k: a.get(k) for k in ("battingName", "displayName") if a.get(k)}, "linescores": rows}


def _cricket(path: str, data: dict) -> None:
    """The list of matches, or one match's own page: the scores, who's in, the last few balls and the day's notes."""
    if path.endswith("/header"):
        for sp in data.get("sports") or []:
            for lg in sp.get("leagues") or []:
                for ev in lg.get("events") or []:
                    _keep(ev, CRICKET_EVENT)
                    for co in ev.get("competitors") or []:
                        _drop(co, ("links", "logo", "logoDark"))
    elif path.endswith("/summary"):
        _keep(data, CRICKET_PAGE)
        for r in data.get("rosters") or []:
            everybody = [p for p in r.get("roster") or [] if isinstance(p, dict)]
            r["roster"] = [p if p.get("active") else _off_the_field(p) for p in everybody]
            for p in everybody:
                _cricket_stats(p.get("linescores"))
                _drop(p.get("athlete"), ("headshot", "links", "style", "position"))
        for comp in (data.get("header") or {}).get("competitions") or []:
            com = comp.get("commentaries")
            for x in (com.values() if isinstance(com, dict) else com or []):
                _drop(x, ("text", "preText", "postText", "otherBowler", "media"))
                _keep(x.get("innings") if isinstance(x, dict) else None, ("runs", "wickets"))
            for co in comp.get("competitors") or []:
                _cricket_stats(co.get("linescores"))
                _drop(co.get("team"), ("links", "logos", "logo"))


def answer(key: str, data: Any) -> Any:
    """`data` (ESPN's answer for the address `key`) without what the board never reads. Changes
    it in place and returns it; anything that isn't one of ESPN's lists or match pages is left alone."""
    if not isinstance(data, dict) or "espn.com" not in key:
        return data
    path = key.split("?", 1)[0]
    try:
        if "cricket" in key:
            _cricket(path, data)
        elif path.endswith("/summary"):
            _summary(data)
        elif path.endswith("/scoreboard") and "/golf/" not in path and "/racing/" not in path:
            _scoreboard(data)
    except Exception:            # (never the reason an answer is lost: leave it as it came)
        pass
    return data
