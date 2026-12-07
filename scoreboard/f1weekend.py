# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The F1 weekend card (audit P3, #23).

From the day before a race weekend's first session until the day after the race, the
F1 board leads with the weekend:

1. the race and every session in your time - FP1 FRI 12:30, QUALI SAT 16:00, RACE SUN
   14:00 (sprint weekends: SPRINT QUALI and SPRINT) - the next one bold, finished ones grey;
2. the grid after qualifying: the top 10, four a frame, with team colours;
3. the standings after the race: drivers' top 6 and constructors' top 4, the leader's
   points and everyone else's gap;

then the live timing tower as before. The race also gets a line on Friday evening's
THIS WEEKEND card (the Programme).

ESPN's F1 feed gives the running order but no session times, teams or standings, so
these come from Jolpica (api.jolpi.ca), the free, open F1 data service that replaced
Ergast. It's asked rarely and cached: the season's schedule twice a day, qualifying
every 10 minutes from the end of qualifying, standings hourly after the race - a few
dozen requests a weekend, far inside its 500-an-hour limit. If Jolpica doesn't answer,
the card shows what it has, and the tower carries on from ESPN. `weekendCard: true` on
the F1 board (on by default).
"""
from __future__ import annotations

import contextlib
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from . import design, render
from .design import box, c, text, text_right

log = logging.getLogger(__name__)

BASE = "https://api.jolpi.ca/ergast/f1"
SESSIONS = [("FirstPractice", "FP1"), ("SecondPractice", "FP2"), ("ThirdPractice", "FP3"),
            ("SprintQualifying", "SPRINT QUALI"), ("SprintShootout", "SPRINT QUALI"), ("Sprint", "SPRINT"),
            ("Qualifying", "QUALI")]
TEAM_CODE = [("mclaren", "MCL"), ("ferrari", "FER"), ("red bull", "RBR"), ("mercedes", "MER"),
             ("aston", "AMR"), ("alpine", "ALP"), ("williams", "WIL"), ("haas", "HAA"),
             ("racing bulls", "RB"), ("rb f1", "RB"), ("sauber", "AUD"), ("audi", "AUD"), ("cadillac", "CAD")]
FRAME = 4.0
SHORT = {"SPRINT QUALI": "SPRINT Q"}
F1_RED = design.ident("F1_RED")


def _dt(d: dict) -> Optional[datetime]:
    if not d or not d.get("date"):
        return None
    t = (d.get("time") or "00:00:00Z").replace("Z", "+00:00")
    try:
        out = datetime.fromisoformat("%sT%s" % (d["date"], t))
    except ValueError:
        return None
    return out if out.tzinfo else out.replace(tzinfo=timezone.utc)


def short_name(race: dict) -> str:
    """'São Paulo Grand Prix' -> 'SAO PAULO GP' (the panel fonts are plain ASCII)."""
    import unicodedata
    n = unicodedata.normalize("NFKD", str(race.get("raceName") or "")).encode("ascii", "ignore").decode()
    return " ".join(n.upper().replace("GRAND PRIX", "GP").split())


def sessions(race: dict) -> List[Tuple[str, datetime]]:
    """[(label, start in UTC)], in order, the race last."""
    out, seen = [], set()
    for key, label in SESSIONS:
        t = _dt(race.get(key) or {})
        if t is not None and label not in seen:
            seen.add(label)
            out.append((label, t))
    t = _dt({"date": race.get("date"), "time": race.get("time")})
    if t is not None:
        out.append(("RACE", t))
    return sorted(out, key=lambda x: x[1])


def team_code(name: str) -> str:
    n = " ".join(str(name or "").lower().split()) + " "
    return next((code for key, code in TEAM_CODE if key in n), (name or "?")[:3].upper())


def team_colour(name: str):
    from .boards.leaderboard import _match_team
    return _match_team(name) or render.GREY


class F1Weekend:
    def __init__(self, ctx):
        self.ctx = ctx

    def _get(self, path: str, ttl: float) -> dict:
        """Jolpica's answer, kept out of the F1 board's age tag: a timetable fetched 12 hours ago
        is still right, so a refresh that fails mustn't mark the tower out of date (live check,
        8 Nov). Health still shows whether Jolpica is answering."""
        http = self.ctx.http
        try:
            with (http.aside() if hasattr(http, "aside") else contextlib.nullcontext()):
                return http.get_json(BASE + path, ttl=ttl) or {}
        except Exception as e:
            log.debug("jolpica %s: %s", path, e)
            return {}

    # ------------------------------------------------------------- data
    def races(self) -> List[dict]:
        d = self._get("/current/races.json", 12 * 3600.0)
        return ((d.get("MRData") or {}).get("RaceTable") or {}).get("Races") or []

    def weekend(self) -> Optional[dict]:
        """This weekend's race: from the day before its first session to the day after the race."""
        clock = self.ctx.clock
        today = clock.local(clock.now()).date()
        for r in self.races():
            ss = sessions(r)
            if not ss:
                continue
            first = clock.local(ss[0][1]).date() - timedelta(days=1)
            last = clock.local(ss[-1][1]).date() + timedelta(days=1)
            if first <= today <= last:
                return r
        return None

    def grid(self, race: dict) -> List[dict]:
        rnd = race.get("round")
        q = next((t for label, t in sessions(race) if label == "QUALI"), None)
        if not rnd or q is None or self.ctx.clock.now() < q + timedelta(minutes=60):
            return []
        d = self._get("/current/%s/qualifying.json" % rnd, 600.0)
        races = ((d.get("MRData") or {}).get("RaceTable") or {}).get("Races") or []
        return (races[0].get("QualifyingResults") or [])[:10] if races else []

    def standings(self, race: dict) -> Tuple[List[dict], List[dict]]:
        t = _dt({"date": race.get("date"), "time": race.get("time")})
        if t is None or self.ctx.clock.now() < t + timedelta(hours=2, minutes=30):
            return [], []
        dr = self._get("/current/driverStandings.json", 3600.0)
        co = self._get("/current/constructorStandings.json", 3600.0)
        dl = ((dr.get("MRData") or {}).get("StandingsTable") or {}).get("StandingsLists") or []
        cl = ((co.get("MRData") or {}).get("StandingsTable") or {}).get("StandingsLists") or []
        return ((dl[0].get("DriverStandings") or [])[:6] if dl else [],
                (cl[0].get("ConstructorStandings") or [])[:4] if cl else [])

    # ------------------------------------------------------------- frames
    def _head(self, img, left: str, right: str = ""):
        W = img.width
        text(img, 1, 0, "F1", "label", F1_RED)
        text(img, 11, 0, design.fit(left, "label", W - 14 - (design.font("label").width(right) + 4 if right else 0)),
             "label", c("QUIET"))
        if right:
            text_right(img, W - 2, 0, right, "label", c("QUIET"))

    def session_frames(self, race: dict, W: int = 128, H: int = 32) -> List:
        ss = sessions(race)
        clock = self.ctx.clock
        now = clock.now()
        nxt = next((i for i, (_, t) in enumerate(ss) if t + timedelta(hours=2) > now), None)
        per = 3
        pages = [ss[i:i + per] for i in range(0, len(ss), per)]
        out = []
        for k, page in enumerate(pages):
            img = render.canvas(W, H)
            self._head(img, short_name(race), "%d/%d" % (k + 1, len(pages)) if len(pages) > 1 else "")
            for j, (label, t) in enumerate(page):
                i = ss.index((label, t))
                local = clock.local(t)
                when = "%s %s" % (local.strftime("%a").upper(), local.strftime("%H:%M"))
                done = t + timedelta(hours=2) <= now
                role = "data_bold" if i == nxt else "data"
                col = c("QUIET") if done else c("INK")
                y = 8 + j * 8
                room = W - 2 - design.font(role).width(when) - 5
                name = label if design.font(role).width(label) <= room else SHORT.get(label, label)
                text(img, 1, y, design.fit(name, role, room), role, col)
                text_right(img, W - 2, y, when, role, col)
            out.append(img)
        return out

    def _grid4(self, title: str, rows: List[Tuple[str, str, str, tuple]], W: int, H: int, page: str):
        """Four a frame, two columns: position, team chip, code, value."""
        img = render.canvas(W, H)
        self._head(img, title, page)
        half = W // 2                    # 128 wide: position 1-6, chip 8-9, code 11-30, points to 57; +64
        for k, (pos, code, val, col) in enumerate(rows[:4]):
            x0 = 1 + (k % 2) * half
            y = 9 + (k // 2) * 11
            text_right(img, x0 + 5, y, pos, "data_bold", c("QUIET"))
            box(img, x0 + 7, y, x0 + 8, y + 6, col)
            text(img, x0 + 10, y, code, "data_bold", c("INK"))
            if val:
                text_right(img, x0 + half - 8, y, val, "data", c("QUIET"))
        return img

    def grid_frames(self, race: dict, rows: List[dict], W: int = 128, H: int = 32) -> List:
        items = []
        for r in rows:
            d = r.get("Driver") or {}
            code = (d.get("code") or str(d.get("familyName") or "")[:3]).upper()
            items.append((str(r.get("position") or ""), code, "", team_colour((r.get("Constructor") or {}).get("name"))))
        pages = [items[i:i + 4] for i in range(0, len(items), 4)]
        return [self._grid4("GRID · " + short_name(race), p, W, H, "%d/%d" % (k + 1, len(pages)))
                for k, p in enumerate(pages)]

    def standings_frames(self, drivers: List[dict], teams: List[dict], W: int = 128, H: int = 32) -> List:
        out = []

        def pts(v) -> float:
            try:
                return float(v)
            except (TypeError, ValueError):
                return 0.0

        def fmt(lead, p, k):
            v = pts(p)
            return ("%g" % v) if k == 0 else ("-%g" % (pts(lead) - v))
        if drivers:
            lead = drivers[0].get("points")
            items = []
            for k, r in enumerate(drivers):
                d = r.get("Driver") or {}
                team = ((r.get("Constructors") or [{}])[-1] or {}).get("name", "")
                items.append((str(r.get("position") or k + 1), (d.get("code") or "?").upper(), fmt(lead, r.get("points"), k),
                              team_colour(team)))
            pages = [items[i:i + 4] for i in range(0, len(items), 4)]
            out += [self._grid4("DRIVERS", p, W, H, "%d/%d" % (k + 1, len(pages))) for k, p in enumerate(pages)]
        if teams:
            lead = teams[0].get("points")
            items = []
            for k, r in enumerate(teams):
                name = (r.get("Constructor") or {}).get("name", "")
                items.append((str(r.get("position") or k + 1), team_code(name), fmt(lead, r.get("points"), k),
                              team_colour(name)))
            out.append(self._grid4("CONSTRUCTORS", items, W, H, ""))
        return out

    def scenes(self, W: int = 128, H: int = 32) -> List:
        """The weekend card, or [] outside a race weekend (or when Jolpica has nothing)."""
        from .scenes import Static
        if not design.floodlight() or W < 128:
            return []
        race = self.weekend()
        if race is None:
            return []
        frames = self.session_frames(race, W, H)
        try:
            frames += self.grid_frames(race, self.grid(race), W, H)
            frames += self.standings_frames(*self.standings(race), W=W, H=H)
        except Exception as e:
            log.debug("f1 weekend: %s", e)
        return [Static(f, FRAME) for f in frames]

    def programme_line(self, days) -> Optional[Tuple[str, str]]:
        """For THIS WEEKEND: ("LAS VEGAS GP", "RACE SAT 04:00") when the race is on one of `days`."""
        race = self.weekend()
        if race is None:
            return None
        ss = sessions(race)
        r = next((t for label, t in ss if label == "RACE"), None)
        if r is None:
            return None
        local = self.ctx.clock.local(r)
        if local.date() not in days:
            return None
        return short_name(race), "RACE %s %s" % (local.strftime("%a").upper(), local.strftime("%H:%M"))
