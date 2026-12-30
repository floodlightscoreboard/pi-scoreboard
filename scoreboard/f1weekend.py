# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The F1 weekend card (audit P3, #23).

From the day before a race weekend's first session until the day after the race, the
F1 board leads with the weekend:

1. every session in your time, a page a day - FRI: FP1 12:30, FP2 16:00... (sprint weekends: PRACTICE,
   SPRINT Q and SPRINT) - the next one bold, finished ones grey;
2. the grid after qualifying: the top 10, four a frame, with team colours;
3. once the race is in, instead of those: how it was won (f1story.py, 30 Dec 2026), in full the first time round and
   then once an hour. Everybody's place on every lap is Jolpica's too: about a dozen requests, asked once;
   ...and the standings: drivers' top 6 and constructors' top 4, the leader's points and everyone else's gap;

4. the tyres after the race (Dec 2026, wishlist W32): the winner's strategy with the laps they
   pitted on, then every driver's stints as a strip, three a frame in finishing order - red
   soft, yellow medium, white hard, green intermediate, blue wet, a gap at each stop;

The board opens with its title page, then these, then the live timing tower.

Free, and it stays free: Jolpica's and OpenF1's terms are for non-commercial use, so nothing in the Premium pack
may use this file (tests/free_data_test.py).

ESPN's F1 feed gives the running order but no session times, teams or standings, so
these come from Jolpica (api.jolpi.ca), the free, open F1 data service that replaced
Ergast. As it asks: each request says which program and version it is (`agent`), and answers
are kept, on the card too. The season's schedule is asked for twice a day. Qualifying is asked
for every 10 minutes from the end of qualifying, and the results and standings hourly from the
end of the race, only until they're in; then once more when the stewards are done, and never
again (`_after`). It used to go on asking until the day after the race: 291 requests in a race
week, now 39 (tests/f1_manners_test.py, 28 Dec 2026). If Jolpica doesn't answer, the card shows what it has, and
the tower carries on from ESPN. `weekendCard: true` on the F1 board (on by default).

The tyres come from OpenF1 (api.openf1.org), whose race data is free once the session is over:
the season's races (to find the race's session), then its stints, from two and a half hours
after the start. It's asked as Jolpica is: hourly until the answer's in, once more a day after
the race, and not again - six requests a race in the same test, where it was 19. Jolpica's finishing order
gives each car's number and laps. `tyreStints: false` on the F1 board leaves them out.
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
OPENF1 = "https://api.openf1.org/v1"
TYRES = {"SOFT": ("S", "TYRE_SOFT"), "MEDIUM": ("M", "TYRE_MEDIUM"), "HARD": ("H", "TYRE_HARD"),
         "INTERMEDIATE": ("I", "TYRE_INTER"), "WET": ("W", "TYRE_WET")}
AFTER_RACE = timedelta(hours=2, minutes=30)
KEPT = 12 * 3600.0                      # the calendar, and a result that's in but the stewards may still change
GRID_FINAL = timedelta(hours=12)        # from the session's start: an answer from after this is the last word
RACE_FINAL = timedelta(hours=24)
SESSIONS = [("FirstPractice", "FP1"), ("SecondPractice", "FP2"), ("ThirdPractice", "FP3"),
            ("SprintQualifying", "SPRINT QUALI"), ("SprintShootout", "SPRINT QUALI"), ("Sprint", "SPRINT"),
            ("Qualifying", "QUALI")]
TEAM_CODE = [("mclaren", "MCL"), ("ferrari", "FER"), ("red bull", "RBR"), ("mercedes", "MER"),
             ("aston", "AMR"), ("alpine", "ALP"), ("williams", "WIL"), ("haas", "HAA"),
             ("racing bulls", "RB"), ("rb f1", "RB"), ("sauber", "AUD"), ("audi", "AUD"), ("cadillac", "CAD")]
FRAME, DAY = 4.0, 3.0
PAGE, PAGES_A_TURN = 100, 3             # Jolpica's rows an answer; and how many of a race's laps are asked for each time round
SHORT = {"SPRINT QUALI": "SPRINT Q"}
STORY_EVERY = 3600.0                    # the race's story is told in full once an hour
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


def agent() -> str:
    """Who's asking: Jolpica wants an app's name and its version in every request. OpenF1 gets the same."""
    from .version import version
    return "FloodlightScoreboard/%s" % version()


def _races(d: Optional[dict]) -> List[dict]:
    return (((d or {}).get("MRData") or {}).get("RaceTable") or {}).get("Races") or []


def _tables(d: Optional[dict]) -> List[dict]:
    return (((d or {}).get("MRData") or {}).get("StandingsTable") or {}).get("StandingsLists") or []


def team_colour(name: str):
    from .boards.leaderboard import _match_team
    return _match_team(name) or render.GREY


class F1Weekend:
    def __init__(self, ctx, tyres: bool = True, story: bool = True, memo: Optional[dict] = None):
        self.ctx = ctx
        self.tyres = tyres
        self.story_on = story
        self.memo = {} if memo is None else memo        # the race that's been worked out, and when it was last told (the board's)

    def _ask(self, url: str, ttl: float, params: Optional[dict] = None):
        """An answer, kept out of the F1 board's age tag: a timetable fetched 12 hours ago is still right, so a refresh
        that fails mustn't mark the tower out of date (live check, 8 Nov). Health still shows whether the site is
        answering."""
        http = self.ctx.http
        try:
            with (http.aside() if hasattr(http, "aside") else contextlib.nullcontext()):
                self._kept(url, params)
                return http.get_json(url, ttl=ttl, params=params, headers={"User-Agent": agent()})
        except Exception as e:
            log.debug("%s: %s", url, e)
            return None

    def _kept(self, url: str, params: Optional[dict] = None):
        """The answer the board already has, in memory or on the card. Never a request."""
        recall = getattr(self.ctx.http, "recall", None)
        return recall(url, params) if recall is not None else None

    def _after(self, url: str, start: datetime, soon: float, final: timedelta, whole, params: Optional[dict] = None):
        """The answer about a session that's over. Until it's in (`whole` says), asked for every `soon` seconds, or
        hourly once six hours have gone. Then once more after `final`, when the stewards are done with it, and not again:
        an answer is only out of date if it's older than that moment."""
        since = (self.ctx.clock.now() - start).total_seconds()
        kept = self._kept(url, params)
        if not kept or not whole(kept):
            return self._ask(url, soon if since < 6 * 3600 else max(soon, 3600.0), params)
        late = since - final.total_seconds()
        return self._ask(url, KEPT if late < 0 else max(600.0, late), params)

    # ------------------------------------------------------------- data
    def races(self) -> List[dict]:
        return _races(self._ask(BASE + "/current/races.json", KEPT))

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

    def qualifying(self, race: dict) -> List[dict]:
        """The whole of qualifying, from an hour after it starts."""
        rnd = race.get("round")
        q = next((t for label, t in sessions(race) if label == "QUALI"), None)
        if not rnd or q is None or self.ctx.clock.now() < q + timedelta(minutes=60):
            return []
        rows = lambda d: next((r.get("QualifyingResults") or [] for r in _races(d)), [])       # noqa: E731
        return rows(self._after(BASE + "/current/%s/qualifying.json" % rnd, q, 600.0, GRID_FINAL, lambda d: len(rows(d)) >= 10))

    def grid(self, race: dict) -> List[dict]:
        return self.qualifying(race)[:10]

    def standings(self, race: dict) -> Tuple[List[dict], List[dict]]:
        t = self._race_over(race)
        if t is None:
            return [], []
        # (in once it's this race's: the address is the same all season)
        mine = lambda d: any(str(x.get("round")) == str(race.get("round")) for x in _tables(d))       # noqa: E731
        dl, cl = (_tables(self._after(BASE + "/current/%sStandings.json" % who, t, 3600.0, RACE_FINAL, mine)) for who in ("driver", "constructor"))
        return ((dl[0].get("DriverStandings") or [])[:6] if dl else [],
                (cl[0].get("ConstructorStandings") or [])[:4] if cl else [])

    def _race_over(self, race: dict) -> Optional[datetime]:
        """When it started, once it's been over for a while."""
        t = _dt({"date": race.get("date"), "time": race.get("time")})
        return t if t is not None and self.ctx.clock.now() >= t + AFTER_RACE else None

    def results(self, race: dict) -> List[dict]:
        """The finishing order (Jolpica): each car's number, code, team and laps."""
        rnd = race.get("round")
        t = self._race_over(race)
        if not rnd or t is None:
            return []
        rows = lambda d: next((r.get("Results") or [] for r in _races(d)), [])       # noqa: E731
        return rows(self._after(BASE + "/current/%s/results.json" % rnd, t, 3600.0, RACE_FINAL, lambda d: len(rows(d)) >= 10))

    def laps(self, race: dict, whole: int = 0) -> List[dict]:
        """Every car's place on every lap, [{number, Timings: [{driverId, position, time}]}], once the whole race is in. Jolpica
        gives a hundred rows at a time, about a dozen pages a race: three at most each time the board comes round, each kept
        and not asked for again. `whole` is how many laps there were: a race that's only part way in is looked at hourly."""
        rnd, t, part = race.get("round"), self._race_over(race), self.memo.setdefault("part", {})
        if not rnd or t is None:
            return []
        url, out, asked, off, total = BASE + "/current/%s/laps.json" % rnd, {}, 0, 0, 0
        while True:
            params = {"limit": PAGE, "offset": off}
            got = self._kept(url, params)
            n = self._rows(got)
            if n < PAGE and (got is None or part.get(rnd) or not n):          # (a full page never changes)
                if asked >= PAGES_A_TURN:
                    return []
                asked += 1
                got = self._ask(url, 3600.0, params)
                n = self._rows(got)
            if got is None:
                return []
            total = max(total, self._total(got))
            for lap in next((r.get("Laps") or [] for r in _races(got)), []):
                out.setdefault(str(lap.get("number")), []).extend(lap.get("Timings") or [])
            off += PAGE
            if n < PAGE or (off >= total and not part.get(rnd)):
                break
        rows = [{"number": k, "Timings": v} for k, v in sorted(out.items(), key=lambda kv: int(kv[0]))]
        part[rnd] = not rows or len(rows) < whole
        return [] if part[rnd] else rows

    @staticmethod
    def _rows(d) -> int:
        return sum(len(lap.get("Timings") or []) for r in _races(d) for lap in r.get("Laps") or [])

    @staticmethod
    def _total(d) -> int:
        try:
            return int(((d or {}).get("MRData") or {}).get("total") or 0)
        except (TypeError, ValueError):
            return 0

    def pits(self, race: dict) -> List[dict]:
        """Who stopped on which lap (Jolpica)."""
        rnd, t = race.get("round"), self._race_over(race)
        if not rnd or t is None:
            return []
        rows = lambda d: next((r.get("PitStops") or [] for r in _races(d)), [])       # noqa: E731
        return rows(self._after(BASE + "/current/%s/pitstops.json" % rnd, t, 3600.0, timedelta(days=30), lambda d: len(rows(d)) > 0, {"limit": PAGE}))

    @staticmethod
    def _session(races, t: datetime):
        """OpenF1's number for the race that started at `t`, or None."""
        for s in races if isinstance(races, list) else []:
            try:
                start = datetime.fromisoformat(str(s.get("date_start")))
            except ValueError:
                continue
            if abs((start - t).total_seconds()) < 3 * 3600:
                return s.get("session_key")
        return None

    def stints(self, race: dict) -> dict:
        """{car number: [(compound, first lap, last lap)...]} from OpenF1, after the race."""
        t = self._race_over(race)
        if t is None:
            return {}
        which = OPENF1 + "/sessions", {"session_name": "Race", "year": t.year}
        key = self._session(self._kept(*which), t)             # (once it's on the list there's nothing more to ask)
        if key is None:
            key = self._session(self._ask(which[0], 3600.0, which[1]), t)
        if key is None:
            return {}
        rows = lambda d: d if isinstance(d, list) else []       # noqa: E731
        got = self._after(OPENF1 + "/stints", t, 3600.0, RACE_FINAL, lambda d: len({s.get("driver_number") for s in rows(d)}) >= 10,
                          {"session_key": key})
        out: dict = {}
        for s in sorted(rows(got),
                        key=lambda s: (s.get("driver_number") or 0, s.get("stint_number") or 0)):
            try:
                n, a = int(s["driver_number"]), int(s["lap_start"])
                b = int(s["lap_end"]) if s.get("lap_end") is not None else None
            except (KeyError, TypeError, ValueError):
                continue
            out.setdefault(n, []).append((str(s.get("compound") or "").upper(), a, b))
        return out

    # ------------------------------------------------------------- frames
    def _head(self, img, left: str, right: str = ""):
        W = img.width
        text(img, 1, 0, "F1", "label", F1_RED)
        text(img, 11, 0, design.fit(left, "label", W - 14 - (design.font("label").width(right) + 4 if right else 0)),
             "label", c("QUIET"))
        if right:
            text_right(img, W - 2, 0, right, "label", c("QUIET"))

    def session_frames(self, race: dict, W: int = 128, H: int = 32) -> List:
        """A page a day, in your time: the day big, what's on beside it, the next one bold and finished ones grey."""
        clock = self.ctx.clock
        now, days = clock.now(), []
        ss = sessions(race)
        nxt = next((label for label, t in ss if t + timedelta(hours=2) > now), None)
        one = not any(label == "FP2" for label, _ in ss)         # a sprint weekend has one practice
        for label, t in ss:
            local = clock.local(t)
            if not days or days[-1][0] != local.date():
                days.append((local.date(), []))
            days[-1][1].append((label, local, t + timedelta(hours=2) <= now))
        out = []
        for k, (day, rows) in enumerate(days):
            img = render.canvas(W, H)
            over = all(done for _, _, done in rows)
            text(img, 2, 7, day.strftime("%a").upper(), "display_xl", c("QUIET") if over else c("YOU") if any(r[0] == "RACE" for r in rows) else c("INK"))
            rows = rows[:3]
            top = {1: 11, 2: 5, 3: 1}[len(rows)]
            for j, (label, local, done) in enumerate(rows):
                y = top + j * (14 if len(rows) < 3 else 11)
                when, role = local.strftime("%H:%M"), "data_bold" if label == nxt else "data"
                name = "PRACTICE" if label == "FP1" and one else SHORT.get(label, label)
                text(img, 44, y, design.fit(name, role if design.font(role).width(name) <= 50 else "data", 50), role if design.font(role).width(name) <= 50 else "data",
                     c("QUIET") if done else c("INK"))
                text_right(img, W - 2, y, when, role, c("QUIET") if done else c("YOU"))
            for j in range(len(days)):
                box(img, 2 + j * 5, H - 4, 5 + j * 5, H - 3, c("YOU") if j == k else c("RULE"))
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

    @staticmethod
    def _strip(img, x0: int, x1: int, y: int, h: int, stints, laps: int, letters: bool = True):
        """One car's tyres: a block of colour per stint, a dark gap at each stop."""
        span = x1 - x0 + 1
        for k, (cmp_, a, b) in enumerate(stints):
            letter, tok = TYRES.get(cmp_, ("?", None))
            col = design.ident(tok) if tok else c("QUIET")
            sx = x0 + round((a - 1) * span / laps)
            ex = min(x1, x0 + round(b * span / laps) - 1) - (1 if k < len(stints) - 1 else 0)
            if ex < sx:
                continue
            box(img, sx, y, ex, y + h - 1, col)
            if letters and ex - sx >= 5:
                text(img, sx + 1, y + (h - 5) // 2, letter, "label", (0, 0, 0))

    def _cars(self, results: List[dict], stints: dict) -> Tuple[List[tuple], int]:
        """[(position, code, team colour, stints)] in finishing order, and the race's laps."""
        try:
            laps = max(int(r.get("laps") or 0) for r in results) if results else 0
        except ValueError:
            laps = 0
        cars = []
        for r in results:
            try:
                n = int(r.get("number"))
            except (TypeError, ValueError):
                continue
            st = stints.get(n)
            if not st:
                continue
            last = int(r.get("laps") or 0) or laps
            st = [(cmp_, a, b if b is not None else last) for cmp_, a, b in st]
            d = r.get("Driver") or {}
            pos = str(r.get("positionText") or r.get("position") or "")
            pos = pos if pos.isdigit() else "R"
            cars.append((pos, (d.get("code") or str(d.get("familyName") or "?")[:3]).upper(),
                         team_colour((r.get("Constructor") or {}).get("name")), st, str(d.get("familyName") or "")))
        return cars, laps

    def tyre_frames(self, race: dict, results: List[dict], stints: dict, W: int = 128, H: int = 32) -> List:
        cars, laps = self._cars(results, stints)
        if not cars or laps <= 0:
            return []
        out = []
        pos, code, col, st, family = cars[0]
        img = render.canvas(W, H)
        stops = len(st) - 1
        from .boards.leaderboard import _plain
        self._head(img, "%s · WINNER · %d STOP%s" % (_plain(family) or code, stops, "" if stops == 1 else "S"))
        self._strip(img, 1, W - 2, 9, 9, st, laps)
        text(img, 1, 22, "PIT", "label", c("QUIET"))
        span = W - 2
        for _, a, _b in st[1:]:
            gx = 1 + round((a - 1) * span / laps) - 1
            box(img, gx, 18, gx, 19, c("QUIET"))
            text(img, max(14, min(W - 14, gx - 6)), 21, str(a - 1), "data", c("INK"))
        out.append(img)
        pages = [cars[i:i + 3] for i in range(0, len(cars), 3)]
        for k, page in enumerate(pages):
            img = render.canvas(W, H)
            self._head(img, "TYRES · " + short_name(race), "%d/%d" % (k + 1, len(pages)))
            for j, (pos, code, col, st, _f) in enumerate(page):
                y = design.row(j)
                text_right(img, 6, y, pos, "data", c("QUIET"))
                box(img, 8, y, 9, y + 6, col)
                text(img, 11, y, code, "data_bold", c("INK"))
                self._strip(img, 34, W - 3, y, 7, st, laps)
            design.rail_pages(img, len(pages), k)
            out.append(img)
        return out

    def scenes(self, W: int = 128, H: int = 32) -> List:
        """The weekend card, or [] outside a race weekend (or when Jolpica has nothing)."""
        from .scenes import Static
        if not design.floodlight() or W < 128:
            return []
        race = self.weekend()
        if race is None:
            return []
        told, frames = [], []
        tables: Tuple[List[dict], List[dict]] = ([], [])
        try:
            told = self.story_scenes(race, W, H)
            tables = self.standings(race)
        except Exception as e:
            log.warning("f1 story: %s: %s", type(e).__name__, e)
        if not tables[0]:                               # (once the race is in, when it all was is old news)
            frames += [(f, DAY) for f in self.session_frames(race, W, H)]
        try:
            if not tables[0]:
                frames += [(f, FRAME) for f in self.grid_frames(race, self.grid(race), W, H)]
            frames += [(f, FRAME) for f in self.standings_frames(*tables, W=W, H=H)]
        except Exception as e:
            log.debug("f1 weekend: %s", e)
        if self.tyres:
            try:
                frames += [(f, FRAME) for f in self.tyre_frames(race, self.results(race), self.stints(race), W, H)]
            except Exception as e:
                log.debug("f1 tyres: %s", e)
        return told + [Static(f, secs) for f, secs in frames]

    # ------------------------------------------------------------- how it was won
    def story(self, race: dict):
        """The race told afterwards (f1story.py), or None: before it's in, or when it doesn't add up. Worked out once."""
        from . import f1story
        from .boards.leaderboard import _plain
        from .f1draw import circuit
        key = (race.get("season"), race.get("round"))
        if self.memo.get("race") == key:
            return self.memo.get("story")
        results = self.results(race)
        if len(results) < 10 or not results[0].get("laps"):
            return None
        laps = self.laps(race, f1story._int(results[0].get("laps")))
        if not laps:
            return None
        at = (race.get("Circuit") or {}).get("Location") or {}
        s = f1story.tell(results, laps, self.pits(race), team_colour, _plain, circuit(at.get("lat"), at.get("long")))
        self.memo.update(race=key, story=s, told=None)
        return s

    def story_scenes(self, race: dict, W: int = 128, H: int = 32) -> List:
        """All of it the first time round and then once an hour. Not while scores are hidden: it waits until they aren't."""
        hidden = getattr(self.ctx, "spoiler", None)
        if not self.story_on or (callable(hidden) and hidden()):
            return []
        s = self.story(race)
        now, last = self.ctx.clock.now(), self.memo.get("told")
        if s is None or (last is not None and (now - last).total_seconds() < STORY_EVERY):
            return []
        from . import f1story
        self.memo["told"] = now
        return f1story.scenes(s, W, H)
