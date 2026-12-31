# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Cricket (W27, Dec 2026): your county, England, or both, from ESPN's cricket pages.

What ESPN gives (checked 27 Dec 2026 against a Test, one-dayers, T20s and four-day games):

    the list     every match on now, in one answer: the teams, "106/4 (29 ov)", the day, and what's happening (Lunch,
                 Stumps, Live, Result). `LIST`
    a match      both batters and who's facing, the bowler, the last eighteen balls, every over's runs and wickets, and the
                 day's notes: the breaks, the close, the hours of play. `PAGE`
    a tour       the score of the match that's on, and its days (`calendar`), any one of which can be asked for: how the series
                 stands. `TOUR`

How soon (measured on 27 Dec 2026, over 40 balls of a Test): the tour's page has the score 15 to 35 seconds after a ball, the
list 40 to 70, and the match's page the ball itself 35 to 65. So the score is the tour's and the rest follows it. The match's page is
asked for plainly: with the language and the region in the address ESPN answers from a copy that can be hours old.

ESPN gives every tour, league and cup its own number, so a match is found by its teams' names, never by its league.

`Cricket` is the service: `look(keys)` asks ESPN, `view(keys)` is what the board may show (what TV Sync holds back is held
back here), and `tick()` works out what's just happened, once each: a wicket, a fifty or a hundred, a four or a six, a win.
The pictures are in cricketcards.py; the celebrations and the Test match pages are the pack's cricketshow.py."""
from __future__ import annotations

import logging
import re
import threading
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Sequence, Tuple

from . import statefile

log = logging.getLogger(__name__)

LIST = "https://site.api.espn.com/apis/personalized/v2/scoreboard/header"
PAGE = "https://site.web.api.espn.com/apis/site/v2/sports/cricket/%s/summary"
TOUR = "https://site.api.espn.com/apis/site/v2/sports/cricket/%s/scoreboard"
LIST_LIVE, LIST_TODAY, LIST_IDLE = 45.0, 300.0, 1200.0
SCORE = 9.0                      # the tour's page
PAGE_SOON, PAGE_LATER, PAGE_BREAK = 12.0, 40.0, 60.0         # a ball's been bowled that the match's page didn't have; or it hadn't; or lunch
HOLD = 45.0                      # with the celebrations, a wicket waits this long for the page to say whose it was
OLD_NEWS = 300.0                 # a ball bowled longer ago than this isn't news (ESPN has each one 80 to 110 seconds after it's bowled)
AGE = 15.0                       # nothing on ESPN's cricket pages is newer than this (measured 27 Dec 2026): that much of TV Sync's wait is done already
BEHIND = 7                       # the balls ESPN lists are this many behind the score, or more: an old copy of them
AFTER = 20 * 3600.0              # a result stays this long
SOON = 14 * 3600.0               # a match comes up this long before it starts
MOST_KEPT = 400

# the first-class counties: how else they're written, and what fits on the panel
COUNTIES: Dict[str, Tuple[str, Tuple[str, ...]]] = {
    "Derbyshire": ("DERBYSHIRE", ("derbys", "derbyshire falcons")), "Durham": ("DURHAM", ()), "Essex": ("ESSEX", ("essex eagles",)),
    "Glamorgan": ("GLAMORGAN", ("glam",)), "Gloucestershire": ("GLOUCS", ("gloucs", "glos")), "Hampshire": ("HAMPSHIRE", ("hants", "hampshire hawks")),
    "Kent": ("KENT", ("kent spitfires",)), "Lancashire": ("LANCASHIRE", ("lancs", "lancashire lightning")),
    "Leicestershire": ("LEICS", ("leics", "leicestershire foxes")), "Middlesex": ("MIDDLESEX", ("middx",)),
    "Northamptonshire": ("NORTHANTS", ("northants", "steelbacks")), "Nottinghamshire": ("NOTTS", ("notts", "notts outlaws")),
    "Somerset": ("SOMERSET", ()), "Surrey": ("SURREY", ()), "Sussex": ("SUSSEX", ("sussex sharks",)),
    "Warwickshire": ("WARWICKS", ("warwicks", "warks", "birmingham bears", "birmingham")),
    "Worcestershire": ("WORCS", ("worcs", "worcestershire rapids")), "Yorkshire": ("YORKSHIRE", ("yorks", "yorkshire vikings")),
}
SHORT = {"SOUTH AFRICA": "S AFRICA", "NEW ZEALAND": "N ZEALAND", "WEST INDIES": "W INDIES", "BANGLADESH": "B'DESH", "AFGHANISTAN": "AFGHAN'N",
         "NETHERLANDS": "DUTCH"}
SHORT.update({k.upper(): v[0] for k, v in COUNTIES.items()})
OTHERS = ("lions", "under-19s", "under-19", "u19", "u19s", "2nd xi", "second xi", "xi", "emerging", "legends", "masters", "invitational")
NTH = re.compile(r"\b(\d)(?:st|nd|rd|th)\b", re.I)


# ================================================================== small helpers: ESPN's numbers come as either sort
def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _l(x) -> list:
    return x if isinstance(x, list) else []


def _i(x, default: int = 0) -> int:
    try:
        return int(float(x))
    except (TypeError, ValueError, OverflowError):
        return default


def _f(x) -> float:
    try:
        v = float(x)
        return v if v == v and abs(v) < 1e15 else 0.0
    except (TypeError, ValueError):
        return 0.0


def _s(x) -> str:
    return x if isinstance(x, str) else ""


def _yes(x) -> bool:
    return x is True or str(x).lower() == "true"


def plain(s) -> str:
    """The panel's letters: upper case, no accents."""
    n = unicodedata.normalize("NFKD", str(s or ""))
    return " ".join("".join(ch for ch in n if not unicodedata.combining(ch)).upper().split())


def _clean(name) -> str:
    s = plain(name).lower().replace("(men)", "").replace("(women)", "women").replace("&", "and")
    return " ".join(re.sub(r"[^a-z0-9' \-]", " ", s).split())


def womens(name) -> bool:
    n = _clean(name)
    return n.endswith(" women") or n.endswith("-w") or " women " in n


def same_team(key: str, name: str) -> bool:
    """Is this ESPN's name for the team you chose? England is the men's side (England Women is its own), and never the Lions or
    the under-19s; a county is itself however ESPN writes it that day (Northamptonshire, Northants, Steelbacks)."""
    k, n = _clean(key), _clean(name)
    if not k or not n:
        return False
    if k == n:
        return True
    if womens(k) != womens(n):
        return False
    k, n = k.replace(" women", "").strip(), n.replace(" women", "").strip()
    if any((" " + n + " ").find(" " + o + " ") >= 0 and o not in k for o in OTHERS):
        return False
    if k == n:
        return True
    for full, (_, also) in COUNTIES.items():
        names = (full.lower(),) + also
        if k in names:
            return any(n == a or n.startswith(a + " ") for a in names)
    return False


# ================================================================== what a match is
@dataclass
class Side:
    id: str
    name: str                    # South Africa
    abbr: str                    # SA
    color: str = ""
    national: bool = False

    @property
    def women(self) -> bool:
        return womens(self.name) or self.abbr.upper().endswith("-W")

    @property
    def title(self) -> str:
        """SOUTH AFRICA (a women's side is just the country or county: the card says whose match it is)."""
        return re.sub(r"\s*(\(MEN\)|\(WOMEN\)|WOMEN)$", "", plain(self.name))

    @property
    def code(self) -> str:
        return re.sub(r"-[WM]$", "", plain(self.abbr)) or self.title[:3]

    def label(self, room: int, role: str = "data") -> str:
        """The most of its name there's room for."""
        from . import design
        f = design.font(role)
        words = self.title.split()
        last = [words[-1]] if len(words) > 1 and len(words[-1]) > 3 and not self.national else []       # MELBOURNE RENEGADES: RENEGADES
        for s in [self.title, SHORT.get(self.title, self.title)] + last:
            if f.width(s) <= room:
                return s
        return self.code if f.width(self.code) <= room else design.fit(self.code, role, room)


@dataclass
class Innings:
    side: int                    # whose: 0 or 1
    runs: int = 0
    wkts: int = 0
    overs: float = 0.0
    declared: bool = False
    all_out: bool = False
    target: int = 0
    balls: int = 0
    per_over: List[Tuple[int, int]] = field(default_factory=list)      # (runs, wickets) an over

    @property
    def total(self) -> str:
        """245-6, 247 (all out), 480-7D."""
        if self.all_out or self.wkts >= 10:
            return str(self.runs)
        return "%d-%d%s" % (self.runs, self.wkts, "D" if self.declared else "")


@dataclass
class Batter:
    name: str
    runs: int = 0
    balls: int = 0
    pos: int = 0
    facing: bool = False
    full: str = ""               # JE Root, as a scorecard has it


@dataclass
class Ball:
    seq: int
    over: int
    label: str                   # . 1 2 3 4 6 W WD NB
    runs: int = 0
    innings: int = 1
    batter: str = ""
    made: int = 0                # his score after it
    hit: int = 0                 # what he scored off it
    faced: int = 0
    bowler: str = ""
    out: str = ""                # who's out, and how: B REID, LBW REID, RUN OUT
    how: str = ""
    kind: str = ""               # bowled, caught, lbw, stumped, run out
    out_for: int = 0
    done: bool = False           # the over's finished
    overs: float = 0.0           # how many overs that made (45.4)
    total: Tuple[int, int] = (0, 0)      # and the score: runs, wickets
    at: float = 0.0              # when it was bowled (epoch), 0 when ESPN doesn't say


@dataclass
class Match:
    id: str
    series: str                  # ESPN's number for the tour or the league
    tour: str = ""               # Australia tour of England 2027
    title: str = ""              # 2ND TEST
    form: str = "fc"             # test, fc, odi, t20, hundred
    venue: str = ""
    city: str = ""
    start: Optional[datetime] = None
    state: str = "pre"           # pre, in, post
    word: str = ""               # LUNCH, TEA, STUMPS, RAIN... or nothing while they're playing
    say: str = ""                # ESPN's line on how it stands (read for the result, never shown)
    day: int = 0
    sides: List[Side] = field(default_factory=list)
    innings: List[Innings] = field(default_factory=list)
    winner: int = -1
    batters: List[Batter] = field(default_factory=list)
    bowler: str = ""
    figures: str = ""            # 2-61
    balls: List[Ball] = field(default_factory=list)
    left: int = 0                # balls left in the innings (one-day games)
    limit: int = 0               # balls in an innings
    bpo: int = 6
    notes: List[Tuple[int, str]] = field(default_factory=list)         # (day, "Lunch: England - 106/4 in 29.0 overs")
    hours: str = ""
    full: bool = False           # read from the match's own page
    tally: Dict[str, Tuple[int, int, int]] = field(default_factory=dict)      # JE Root -> which side, his runs and wickets in this match

    # -------------------------------------------------------------- how it stands
    @property
    def live(self) -> bool:
        return self.state == "in"

    @property
    def playing(self) -> bool:
        return self.live and not self.word and bool(self.innings)

    @property
    def women(self) -> bool:
        return any(s.women for s in self.sides)

    @property
    def long(self) -> bool:
        return self.form in ("test", "fc")

    @property
    def short(self) -> bool:
        """A T20 or the Hundred: where a four or a six is worth breaking in for."""
        return self.form in ("t20", "hundred")

    @property
    def now(self) -> Optional[Innings]:
        return self.innings[-1] if self.innings else None

    @property
    def bat(self) -> int:
        return self.innings[-1].side if self.innings else 0

    @property
    def nth(self) -> int:
        m = NTH.search(self.title)
        return int(m.group(1)) if m else 0

    @property
    def target(self) -> int:
        inn = self.now
        if inn is None:
            return 0
        if inn.target:
            return inn.target
        if self.long and len(self.innings) == 4:
            other = sum(i.runs for i in self.innings if i.side != inn.side)
            return other - sum(i.runs for i in self.innings[:-1] if i.side == inn.side) + 1
        return 0

    @property
    def need(self) -> int:
        """Runs still wanted by the side batting last; 0 when nobody's chasing."""
        return max(0, self.target - self.now.runs) if self.target else 0

    @property
    def chasing(self) -> bool:
        return self.live and not self.long and self.need > 0

    @property
    def lead(self) -> int:
        """How far the side batting is ahead in a long match (minus when it's behind)."""
        return sum(i.runs if i.side == self.bat else -i.runs for i in self.innings)

    def behind(self) -> str:
        """LEAD BY 47, TRAIL BY 141, or nothing in the first innings."""
        if not self.long or len(self.innings) < 2:
            return ""
        n = self.lead
        return "LEVEL" if n == 0 else "%s BY %d" % ("LEAD" if n > 0 else "TRAIL", abs(n))

    @property
    def overs(self) -> str:
        inn = self.now
        if inn is None:
            return ""
        if self.form == "hundred":
            return str(inn.balls or _balls(inn.overs, self.bpo))
        return "%d" % inn.overs if abs(inn.overs - round(inn.overs)) < 0.05 else "%.1f" % inn.overs

    @property
    def fresh(self) -> bool:
        """Do the balls go with the score? ESPN keeps the parts of a match's page separately, and after a quiet spell the balls can be
        hours behind the rest (27 Dec 2026: 188-7 in the 46th over, with the balls from before lunch)."""
        if not self.balls or not self.innings or self.balls[-1].innings != len(self.innings):
            return False
        return _balls(self.now.overs, self.bpo) - _balls(self.balls[-1].overs, self.bpo) < BEHIND

    @property
    def this_over(self) -> List[Ball]:
        return [b for b in self.balls if (b.innings, b.over) == (self.balls[-1].innings, self.balls[-1].over)] if self.fresh else []

    @property
    def between_overs(self) -> bool:
        return self.fresh and self.balls[-1].done

    def side_of(self, keys: Sequence[str]) -> int:
        """Your side in it: 0 or 1, or -1."""
        for k in keys:
            for i, s in enumerate(self.sides):
                if same_team(k, s.name):
                    return i
        return -1

    def result(self) -> str:
        """WON BY 5 WICKETS, DRAWN, TIED, NO RESULT: worked out from ESPN's line."""
        low = self.say.lower()
        m = re.search(r"won by ((?:an innings|inns?\.?) (?:and|&) )?(\d+) (run|wicket|wkt)s?", low)
        if m:
            n = int(m.group(2))
            return "WON BY %s%d %s%s" % ("INNS & " if m.group(1) else "", n, "RUN" if m.group(3) == "run" else "WICKET", "" if n == 1 else "S")
        for word, out in (("drawn", "DRAWN"), ("draw", "DRAWN"), ("tied", "TIED"), ("tie", "TIED"), ("no result", "NO RESULT"), ("abandon", "ABANDONED"), ("cancel", "CALLED OFF")):
            if word in low or word in self.word.lower():
                return out
        return "WON" if self.winner >= 0 else ""

    # -------------------------------------------------------------- the clock at the ground
    def _start_there(self) -> Optional[int]:
        m = re.search(r"(\d{1,2})(?:[.:](\d\d))?\s*(am|pm)?\s*start", self.hours, re.I)
        if not m:
            return None
        h = int(m.group(1)) + (12 if _s(m.group(3)).lower() == "pm" and int(m.group(1)) < 12 else 0)
        return h * 60 + int(m.group(2) or 0)

    def back(self, now: datetime) -> Optional[datetime]:
        """When they're due back after lunch or tea, from the hours of play; None once it's gone by, or when it isn't said."""
        want = {"LUNCH": "lunch", "TEA": "tea", "DINNER": "dinner", "INNINGS BREAK": "interval"}.get(self.word)
        there = self._start_there()
        if not want or there is None or self.start is None:
            return None
        m = re.search(want + r"\s+(\d{1,2})[.:](\d\d)\s*(?:-|to)\s*(\d{1,2})[.:](\d\d)", self.hours, re.I)
        if not m:
            return None
        end = int(m.group(3)) * 60 + int(m.group(4))
        if end < there:
            end += 720
        at = self.start + timedelta(minutes=end - there, days=max(0, self.day - 1) if self.long else 0)
        return at if now < at < now + timedelta(minutes=75) else None

    # -------------------------------------------------------------- today, over by over
    def marks(self) -> List[Tuple[int, str, int, float, str]]:
        """The day's breaks as ESPN notes them: (day, LUNCH, which innings, its overs then, "106-4")."""
        out, k = [], 0
        for day, s in self.notes:
            m = re.match(r"\s*(Innings Break|End Of Day|Lunch|Tea|Dinner)\s*:.*?-\s*(\d+)(?:/(\d+))?\s*d?\s*in\s+(\d+(?:\.\d)?)\s+overs", s, re.I)
            if not m:
                continue
            word = {"end of day": "STUMPS", "innings break": ""}.get(m.group(1).lower(), m.group(1).upper())
            w = _i(m.group(3), 10)
            if word:
                out.append((day, word, k, float(m.group(4)), m.group(2) if w >= 10 else "%s-%d" % (m.group(2), w)))
            else:
                k += 1
        return out

    def today(self) -> Optional["Day"]:
        """What's been bowled today. None when it can't be told apart from yesterday."""
        if not self.long or not self.innings or not self.day:
            return None
        marks = self.marks()
        k0, o0 = 0, 0.0
        if self.day > 1:
            was = [m for m in marks if m[0] == self.day - 1 and m[1] == "STUMPS"]
            if not was:
                return None
            k0, o0 = was[-1][2], was[-1][3]
        d, first = Day(self.day), {}
        for k in range(k0, len(self.innings)):
            inn = self.innings[k]
            skip = int(o0) if k == k0 else 0
            first[k] = len(d.bars) - skip
            d.bars += [(r, w, inn.side) for r, w in inn.per_over[skip:]]
        for day, word, k, overs, score in marks:
            if day == self.day and k in first:
                d.breaks.append((min(len(d.bars), first[k] + int(overs + 0.95)), word, score))
        d.runs, d.wkts = sum(b[0] for b in d.bars), sum(b[1] for b in d.bars)
        return d if d.bars else None


@dataclass
class Day:
    n: int
    bars: List[Tuple[int, int, int]] = field(default_factory=list)     # (runs, wickets, whose innings) an over
    breaks: List[Tuple[int, str, str]] = field(default_factory=list)   # (after this many overs, LUNCH, "106-4")
    runs: int = 0
    wkts: int = 0


@dataclass
class Moment:
    kind: str                    # wicket, fifty, hundred, four, six, won, over (finished, and you didn't win it)
    yours: bool = True           # good for your side
    name: str = ""
    runs: int = 0
    balls: int = 0
    how: str = ""
    out: str = ""                # bowled, caught, lbw, stumped, run out
    match: Optional[Match] = None
    side: int = 0                # yours


def _balls(overs: float, bpo: int = 6) -> int:
    return int(overs) * bpo + int(round((overs - int(overs)) * 10))


# ================================================================== reading ESPN's answers
BREAKS = (("stumps", "STUMPS"), ("lunch", "LUNCH"), ("tea", "TEA"), ("dinner", "DINNER"), ("supper", "DINNER"), ("innings break", "INNINGS BREAK"),
          ("drinks", "DRINKS"), ("strategic", "TIME OUT"), ("rain", "RAIN"), ("wet", "WET GROUND"), ("bad light", "BAD LIGHT"),
          ("delay", "DELAYED"), ("abandon", "ABANDONED"), ("no result", "NO RESULT"), ("cancel", "CALLED OFF"), ("postpone", "POSTPONED"))


def word_for(desc: str, state: str) -> str:
    low = str(desc or "").lower()
    hit = next((w for k, w in BREAKS if k in low), "")
    if hit:
        return hit
    if state != "in" or any(k in low for k in ("live", "progress", "play")) or not low:
        return ""
    return plain(low)[:14].strip()


def _state(kind: dict, state: str) -> str:
    """ESPN goes on calling a match live for a while after its result is in."""
    return "post" if state == "in" and _s(kind.get("description")).lower() == "result" else state if state in ("pre", "in", "post") else "pre"


def _day_of(said: dict) -> int:
    """2, from "Day 2" (at lunch) or "Day 2  Session 2" (while they're playing)."""
    m = re.search(r"day\s*(\d+)", _s(said.get("session")), re.I)
    return int(m.group(1)) if m else 0


def form_of(cls: dict, event_type: str, tour: str, balls: int = 0) -> str:
    kind = " ".join((_s(cls.get("generalClassCard")), _s(cls.get("name")), event_type)).lower()
    if "hundred" in (kind + " " + tour.lower()) or balls == 100:
        return "hundred"
    if "t20" in kind or "twenty20" in kind:
        return "t20"
    if "test" in _s(cls.get("generalClassCard")).lower() or _i(cls.get("internationalClassId")) in (1, 8):
        return "test"
    if "first-class" in kind or "first class" in kind or event_type.lower().endswith("test"):
        return "fc"
    return "odi"


def when(s) -> Optional[datetime]:
    from .espn import parse_time
    return parse_time(_s(s)) if s else None


def _title(s) -> str:
    return re.sub(r"\s*\((D/N|N|D)\)$", "", plain(s))


def _score(s: str, side: int) -> List[Innings]:
    """"247 & 106/4d (29 ov)" as innings; the overs and the target belong to the last."""
    text_, tail = s, ""
    m = re.search(r"\(([^()]*\d[^()]*)\)\s*$", s)
    if m:
        text_, tail = s[:m.start()], m.group(1)
    out = []
    for part in text_.split("&"):
        m = re.match(r"\s*(\d+)(?:/(\d+))?\s*(d\b|dec)?", part)
        if m:
            w = _i(m.group(2), 10) if m.group(2) is not None else 10
            out.append(Innings(side, int(m.group(1)), w, declared=bool(m.group(3)), all_out=w >= 10))
    if out and tail:
        m = re.search(r"(\d+(?:\.\d)?)(?:/\d+)?\s*(?:ov|b)", tail)
        out[-1].overs = _f(m.group(1)) if m else 0.0
        m = re.search(r"target\s+(\d+)", tail)
        out[-1].target = int(m.group(1)) if m else 0
    return out


def from_list(lg: dict, ev: dict) -> Optional[Match]:
    """A match as the list has it: enough for the total, the overs and the result."""
    cs = sorted((c for c in _l(ev.get("competitors")) if isinstance(c, dict)), key=lambda c: _i(c.get("order"), 9))
    if len(cs) != 2 or not ev.get("id"):
        return None
    full, state = _d(ev.get("fullStatus")), _s(ev.get("status"))
    kind = _d(full.get("type"))
    tour, place = _s(lg.get("name")), [x.strip() for x in _s(ev.get("location")).split(",")]
    m = Match(str(ev["id"]), str(lg.get("id") or ""), tour, _title(ev.get("title")), form_of(_d(ev.get("class")), _s(ev.get("eventType")), tour),
              plain(place[0]), plain(place[-1]) if len(place) > 1 else "", when(ev.get("date")), _state(kind, state))
    m.bpo = 5 if m.form == "hundred" else 6
    m.word = word_for(kind.get("description") or ev.get("summary"), m.state)
    m.say = _s(full.get("longSummary")) or _s(full.get("summary"))
    m.day = _i(full.get("dayNumber")) or _day_of(full)
    parts = []
    for i, c in enumerate(cs):
        m.sides.append(Side(str(c.get("id") or ""), _s(c.get("displayName")), _s(c.get("abbreviation")), _s(c.get("color")).strip("#"), _yes(c.get("isNational"))))
        parts.append(_score(_s(c.get("score")), i))
        if _yes(c.get("winner")):
            m.winner = i
    for k in range(max(len(p) for p in parts)):
        m.innings += [p[k] for p in parts if len(p) > k]
    tail = next((re.search(r"/(\d+)\s*(ov|b)", _s(c.get("score"))) for c in cs if re.search(r"/(\d+)\s*(ov|b)", _s(c.get("score")))), None)
    if tail:
        m.limit = int(tail.group(1)) * (m.bpo if tail.group(2) == "ov" else 1)
    if m.innings and m.limit:
        m.left = max(0, m.limit - _balls(m.now.overs, m.bpo))
    m.notes, m.hours = _notes(ev.get("notes"))
    if m.live and not m.innings and m.start is None:
        m.state = "pre"
    return m


def _notes(rows) -> Tuple[List[Tuple[int, str]], str]:
    out, hours = [], ""
    for n in _l(rows):
        n = _d(n)
        if n.get("type") == "matchnote":
            out.append((_i(n.get("dayNumber")), _s(n.get("text"))))
        elif n.get("type") == "hoursofplay":
            hours = _s(n.get("text"))
    return out, hours


def _name(p) -> str:
    a = _d(_d(p).get("athlete"))
    s = _s(a.get("lastName")) or _s(a.get("shortName")) or _s(a.get("displayName")) or _s(a.get("name"))
    return plain(s)


def label_for(c: dict) -> str:
    """One ball in a letter or two: . 1 2 3 4 6 W WD NB."""
    if _yes(_d(c.get("dismissal")).get("dismissal")):
        return "W"
    said = _s(c.get("shortText")).rsplit(",", 1)[-1].strip().upper()
    if said == "OUT":
        return "W"
    if "WIDE" in said:
        return "WD"
    if "NO BALL" in said:
        return "NB"
    if said.startswith("SIX"):
        return "6"
    if said.startswith("FOUR"):
        return "4"
    m = re.match(r"\(?(\d+)", said)
    n = int(m.group(1)) if m else 0 if "NO RUN" in said else _i(c.get("scoreValue"))
    return str(n) if n else "."


HOW = re.compile(r"\b(run out|retired|lbw|st|c|b|hit wicket)\b")


def _dismissal(c: dict, bowler: str) -> Tuple[str, str, str]:
    """(who, how it's written, the kind)"""
    d = _d(c.get("dismissal"))
    who = _name(d.get("batsman")) or _name(c.get("batsman"))
    first = _s(_d(_d(d.get("batsman")).get("athlete")).get("name")).split(" ")[-1]
    text_ = _s(d.get("text")).replace("&dagger;", "").replace("\u2020", "")
    after = text_.split(first, 1)[1] if first and first in text_ else text_
    m = HOW.search(after)
    kind = {"c": "caught", "b": "bowled", "lbw": "lbw", "st": "stumped", "run out": "run out", "hit wicket": "hit wicket", "retired": "retired"}.get(m.group(1) if m else "", "")
    if kind in ("run out", "retired"):
        return who, kind.upper(), kind
    return who, ("LBW " if kind == "lbw" else "B ") + bowler if bowler else "", kind


def _ball(c: dict) -> Optional[Ball]:
    seq = _i(c.get("sequence"))
    if not seq:
        return None
    ov, bat, bowl = _d(c.get("over")), _d(c.get("batsman")), _d(c.get("bowler"))
    b = Ball(seq, _i(ov.get("number")), label_for(c), _i(c.get("scoreValue")), _i(c.get("period"), 1), _name(bat), _i(bat.get("totalRuns")), _i(bat.get("runs")),
             _i(bat.get("faced")), _name(bowl))
    b.at = _f(c.get("bbbTimestamp")) / 1000.0
    b.overs = _f(ov.get("overs"))
    inn = _d(c.get("innings"))
    b.total = (_i(inn.get("runs")), _i(inn.get("wickets")))
    b.done = _yes(ov.get("complete")) or int(round((b.overs - int(b.overs)) * 10)) >= 6
    if b.label == "W":
        b.out, b.how, b.kind = _dismissal(c, b.bowler)
        other = _d(c.get("otherBatsman"))
        b.out_for = _i(other.get("totalRuns")) if b.out and b.out == _name(other) and b.out != b.batter else b.made
    return b


def _latest(m: Match) -> None:
    """The score from whichever part of the page is furthest on: the total, the overs' own runs, or the score after the last ball."""
    inn = m.now
    if inn.per_over and len(inn.per_over) >= int(inn.overs + 0.95):
        inn.runs = max(inn.runs, sum(r for r, _ in inn.per_over))
    b = m.balls[-1] if m.balls else None
    if b is not None and b.innings == len(m.innings) and b.total[0] and (b.overs, b.total[0]) > (inn.overs, inn.runs):
        inn.runs, inn.wkts = b.total
        n = _balls(b.overs, m.bpo)
        inn.overs, inn.balls = n // m.bpo + (n % m.bpo) / 10.0, n                        # (45.6 is 46)
        if inn.wkts >= 10:
            inn.all_out = True


def from_page(data: dict, light: Match) -> Optional[Match]:
    """The match's own page, over what the list said."""
    comps = _l(_d(data.get("header")).get("competitions"))
    comp = _d(comps[0]) if comps else {}
    cs = {str(_d(c.get("team")).get("id") or c.get("id")): c for c in _l(comp.get("competitors")) if isinstance(c, dict)}
    if len(cs) != 2 or not all(s.id in cs for s in light.sides):
        return None
    ours = [cs[s.id] for s in light.sides]
    st = _d(comp.get("status"))
    kind = _d(st.get("type"))
    m = Match(light.id, light.series, light.tour, light.title or _title(comp.get("description")), light.form, light.venue, "", light.start or when(comp.get("date")),
              _state(kind, _s(kind.get("state")) or light.state), sides=light.sides, winner=light.winner, limit=light.limit, full=True)
    m.word = word_for(kind.get("description"), m.state)
    m.say = _s(st.get("summary")) or light.say
    m.day = _day_of(st) or light.day
    m.notes, m.hours = _notes(data.get("notes"))
    if not m.notes:
        m.notes = light.notes
    m.hours = m.hours or light.hours
    venue = _d(_d(data.get("gameInfo")).get("venue"))
    m.venue = plain(_s(venue.get("fullName")).split(",")[0]) or light.venue
    m.city = plain(_d(venue.get("address")).get("city"))
    m.winner = next((i for i, c in enumerate(ours) if _yes(c.get("winner"))), m.winner)
    for i, ls in _batted(ours):
        stats = {}
        for cat in _l(_d(ls.get("statistics")).get("categories")):
            stats.update({_s(x.get("name")): x.get("value") for x in _l(_d(cat).get("stats")) if isinstance(x, dict)})
        inn = _innings(i, ls)
        inn.target, inn.balls = inn.target or _i(stats.get("target")), _i(stats.get("balls"))
        ov = _l(_d(ls.get("statistics")).get("overs"))
        ov = ov[0] if ov and isinstance(ov[0], list) else ov
        inn.per_over = [(_i(o.get("runs")), len(_l(o.get("wicket")))) for o in ov if isinstance(o, dict)]
        m.innings.append(inn)
        m.bpo = _i(stats.get("bpo"), 6) or 6
        limit = _i(stats.get("ballLimit")) or _balls(_f(stats.get("overLimit")), m.bpo)
        if not m.long and limit:
            m.limit = limit
    com = comp.get("commentaries")
    com = list(com.values()) if isinstance(com, dict) else _l(com)
    m.balls = sorted((b for b in (_ball(c) for c in com if isinstance(c, dict)) if b), key=lambda b: b.seq)
    if m.innings:
        _latest(m)
    if m.innings and m.limit:
        m.left = max(0, m.limit - (m.now.balls or _balls(m.now.overs, m.bpo)))
    _at_the_crease(data, m)
    m.tally = _tally(data, [s.id for s in m.sides])
    if m.form == "odi" and m.limit == 100:
        m.form = "hundred"
    return m


def _at_the_crease(data: dict, m: Match) -> None:
    """Who's batting and who's bowling: ESPN marks them on the team sheets (striker, non-striker, current bowler)."""
    if not m.innings:
        return
    n = len(m.innings)
    for r in _l(data.get("rosters")):
        for p in _l(_d(r).get("roster")):
            role = _s(_d(p).get("activeName")).lower() if _yes(_d(p).get("active")) else ""
            if not role or role == "player":
                continue
            stats = _stats(p, n)
            if "striker" in role:
                m.batters.append(Batter(_name(p), _i(stats.get("runs")), _i(stats.get("ballsFaced")), _i(stats.get("battingPosition")), role == "striker", _on_card(p)))
            elif role == "current bowler":
                m.bowler, m.figures = _name(p), "%d-%d" % (_i(stats.get("wickets")), _i(stats.get("conceded")))
    m.batters.sort(key=lambda b: (b.pos or 99, b.name))
    if m.balls and not m.bowler:
        m.bowler = m.balls[-1].bowler


def _on_card(p: dict) -> str:
    a = _d(_d(p).get("athlete"))
    return _s(a.get("battingName")) or _s(a.get("displayName"))


def _tally(data: dict, sides: Sequence[str]) -> Dict[str, Tuple[int, int, int]]:
    """Everybody in the match: which side, and the runs and wickets they've made and taken in it so far."""
    out = {}
    for r in _l(data.get("rosters")):
        tid = str(_d(_d(r).get("team")).get("id") or "")
        if tid not in sides:
            continue
        for p in _l(_d(r).get("roster")):
            runs = wkts = 0
            for a in _l(_d(p).get("linescores")):
                got = _stats(p, _i(_d(a).get("period")))
                runs, wkts = runs + _i(got.get("runs")), wkts + _i(got.get("wickets"))
            if _on_card(p):
                out[_on_card(p)] = (list(sides).index(tid), runs, wkts)
    return out


def _stats(p: dict, innings: int) -> dict:
    for a in _l(p.get("linescores")):
        if _i(_d(a).get("period")) != innings:
            continue
        out = {}
        for b in _l(a.get("linescores")):
            for cat in _l(_d(_d(b).get("statistics")).get("categories")):
                out.update({_s(x.get("name")): x.get("value") for x in _l(_d(cat).get("stats")) if isinstance(x, dict)})
        return out
    return {}


def from_tour(lg_id: str, data: dict) -> List[Match]:
    """One day of a tour (its own page): each match, its score, its result if it has one, and when it is."""
    out, tour = [], _s(_d((_l(data.get("leagues")) or [{}])[0]).get("name"))
    for ev in _l(data.get("events")):
        comp = _d((_l(_d(ev).get("competitions")) or [{}])[0])
        cs = sorted((c for c in _l(comp.get("competitors")) if isinstance(c, dict)), key=lambda c: _i(c.get("order"), 9))
        if len(cs) != 2:
            continue
        st = _d(comp.get("status")) or _d(ev.get("status"))
        kind = _d(st.get("type"))
        cls = _d(comp.get("class"))
        m = Match(str(ev.get("id") or ""), lg_id, tour, _title(comp.get("description")), form_of(cls, _s(cls.get("eventType")), tour), start=when(ev.get("date")),
                  state=_state(kind, _s(kind.get("state"))))
        venue = _d(comp.get("venue"))
        m.venue, m.city = plain(_s(venue.get("fullName")).split(",")[0]), plain(_d(venue.get("address")).get("city"))
        m.bpo = 5 if m.form == "hundred" else 6
        m.say, m.word = _s(st.get("summary")), word_for(kind.get("description"), m.state)
        for i, c in enumerate(cs):
            t = _d(c.get("team"))
            m.sides.append(Side(str(t.get("id") or c.get("id") or ""), _s(t.get("displayName")), _s(t.get("abbreviation")), _s(t.get("color")).strip("#")))
            if _yes(c.get("winner")):
                m.winner = i
        m.innings = [_innings(i, ls) for i, ls in _batted(cs)]
        out.append(m)
    return out


def _batted(cs: Sequence[dict]) -> List[Tuple[int, dict]]:
    """(whose, ESPN's row) for each innings, in order."""
    rows = [(_i(ls.get("period"), 9), i, ls) for i, c in enumerate(cs) for ls in _l(c.get("linescores")) if isinstance(ls, dict) and _yes(ls.get("isBatting"))]
    return [(i, ls) for _, i, ls in sorted(rows, key=lambda r: r[0])]


def _innings(side: int, ls: dict) -> Innings:
    said = _s(ls.get("description")).lower()
    return Innings(side, _i(ls.get("runs")), _i(ls.get("wickets")), _f(ls.get("overs")), "declared" in said, "all out" in said, _i(ls.get("target")))


def where(m: Match) -> Tuple[int, int, int]:
    """How far a match has got: innings, balls, runs."""
    return (len(m.innings), _balls(m.now.overs, m.bpo), m.now.runs) if m.innings else (0, 0, 0)


def quicker(light: Match, score: Match) -> Match:
    """The list's match with the tour's score in it, when that's further on."""
    if [s.id for s in light.sides] != [s.id for s in score.sides] or not (score.state == "post" or where(score) >= where(light)):
        return light
    inns = [replace(inn, target=inn.target or (light.innings[k].target if k < len(light.innings) else 0)) for k, inn in enumerate(score.innings)] or light.innings
    m = replace(light, state=score.state, word=score.word, innings=inns, winner=score.winner if score.winner >= 0 else light.winner, say=score.say or light.say)
    if m.innings and m.limit:
        m.left = max(0, m.limit - _balls(m.now.overs, m.bpo))
    return m


def catch_up(m: Match, light: Match) -> None:
    """The match's page brought up to the score: same innings, a ball or two further on."""
    if len(light.innings) != len(m.innings) or where(light) < where(m):
        return
    a, b = light.now, m.now
    b.runs, b.wkts, b.overs, b.balls = a.runs, a.wkts, a.overs, _balls(a.overs, m.bpo)
    b.all_out, b.declared = b.all_out or a.all_out, b.declared or a.declared
    m.state, m.word = light.state, light.word
    if m.limit:
        m.left = max(0, m.limit - b.balls)


# ================================================================== the series
@dataclass
class Series:
    """How a series stands: its matches in order, each won by one side (its name), drawn, or still to come."""
    sides: List[Side]
    games: List[dict] = field(default_factory=list)      # {"title", "form", "won": 0/1/-1, "done", "at", "id"}
    sure: bool = True                                    # every match before this one is known

    def wins(self, i: int) -> int:
        return sum(1 for g in self.games if g["done"] and g["won"] == i)

    def points(self, i: int) -> int:
        """The women's Ashes: four for a Test and two for each short game, shared when nobody wins."""
        n = 0
        for g in self.games:
            if g["done"]:
                worth = 4 if g["form"] == "test" else 2
                n += worth if g["won"] == i else worth // 2 if g["won"] < 0 else 0
        return n


# ================================================================== the service
class Cricket:
    def __init__(self, ctx, data_dir: str):
        import os
        self.ctx = ctx
        self.file = os.path.join(data_dir, "cricket.json")
        self.lock = threading.RLock()
        self.hist: Dict[str, deque] = {}                 # match id -> (when, Match), oldest first
        self.raw: Dict[str, int] = {}
        self.seen: Dict[str, int] = {}                   # match id -> the last ball that's been looked at
        self.had: Dict[str, tuple] = {}                  # match id -> how far its page had got (`where`, by its last ball)
        self.held: Dict[tuple, float] = {}               # a wicket the score has and the page hasn't -> since when
        self.won: set = set()
        self.waiting: List[Moment] = []
        self.tins: Dict[str, tuple] = {}                 # what the old scoreboard last said (the board's)
        d = statefile.dict_of(statefile.read(self.file))
        self.ended: Dict[str, float] = {str(k): _f(v) for k, v in _d(d.get("ended")).items()}
        self.tours: Dict[str, dict] = {str(k): v for k, v in _d(d.get("tours")).items() if isinstance(v, dict)}
        self.read: List[List[str]] = [x for x in _l(d.get("read")) if isinstance(x, list) and len(x) == 2]     # the days the list's been read, as runs of them

    def _save(self) -> None:
        try:
            statefile.save(self.file, {"ended": self.ended, "tours": self.tours, "read": self.read[-8:]})
        except OSError as e:
            log.debug("cricket.json: %s", e)

    # -------------------------------------------------------------- asking ESPN
    def boards(self) -> list:
        return [b for b in getattr(self.ctx, "boards", None) or [] if getattr(b, "kind", "") == "cricket" and b.enabled]

    def keys(self) -> List[str]:
        return list(dict.fromkeys(k for b in self.boards() for k in b.keys))

    def look(self, keys: Sequence[str]) -> None:
        """Read the list, and the page of each of your matches that's on, as often as each needs."""
        if not keys:
            return
        ttl = self.__dict__.get("_list_ttl", LIST_TODAY)
        data = self.ctx.http.get_json(LIST, ttl=ttl, params={"sport": "cricket", "region": "gb", "lang": "en"})
        got = self._of(data, keys)
        now = self.ctx.clock.now()
        if _l(_d(data).get("sports")):
            self._was_read(now)
        near = [m for m in got if m.live or (m.start and abs((m.start - now).total_seconds()) < 1200)]
        self._list_ttl = LIST_LIVE if near else LIST_TODAY if got else LIST_IDLE
        for light in got:
            self._keep(self._now(light) if light.live else light)

    def _was_read(self, now: datetime) -> None:
        """Keep which days the board's been watching: a match can't have come and gone unseen in a run of them."""
        day = now.strftime("%Y-%m-%d")
        if self.read and self.read[-1][1] == day:
            return
        if self.read and (now.date() - datetime.strptime(self.read[-1][1], "%Y-%m-%d").date()).days <= 3:
            self.read[-1][1] = day                       # (a Test lasts longer than that, so it was still on the list)
        else:
            self.read.append([day, day])
        self._save()

    def _now(self, light: Match) -> Match:
        """A match that's on: the score from the tour's page, then its own page, as often as there's something new on it."""
        tour = self.ctx.http.get_json(TOUR % light.series, ttl=SCORE if not light.word else PAGE_BREAK)
        score = next((g for g in from_tour(light.series, tour) if g.id == light.id), None) if isinstance(tour, dict) else None
        light = quicker(light, score) if score is not None else light
        if not light.live:
            return light
        ttl = PAGE_SOON if where(light) > self.had.get(light.id, (0, 0, 0)) else PAGE_BREAK if light.word else PAGE_LATER
        m = self._read(self.ctx.http.get_json(PAGE % light.series, ttl=ttl, params={"event": light.id}), light)
        if m is None:
            return light
        b = m.balls[-1] if m.fresh else None
        self.had[light.id] = (b.innings, _balls(b.overs, m.bpo), b.total[0] or m.now.runs) if b is not None else (0, 0, 0)
        if not self._wait_for_it(m, light):
            catch_up(m, light)
        return m

    def _wait_for_it(self, m: Match, light: Match) -> bool:
        """A wicket's gone down that the page doesn't have yet. With the celebrations, the score stays as it was until it does, so the
        total doesn't give the wicket away before the celebration."""
        from . import premium
        if len(light.innings) != len(m.innings) or light.now.wkts <= m.now.wkts or not m.fresh or not premium.installed() or not any(b.moments for b in self.boards()):
            return False
        key = (m.id, len(m.innings), light.now.wkts)
        if len(self.held) > 40:
            self.held.clear()
        return time.monotonic() - self.held.setdefault(key, time.monotonic()) < HOLD

    def _of(self, data, keys) -> List[Match]:
        out, seen = [], set()
        for sp in _l(_d(data).get("sports")):
            for lg in _l(_d(sp).get("leagues")):
                for ev in _l(_d(lg).get("events")):
                    names = [_s(_d(c).get("displayName")) for c in _l(_d(ev).get("competitors"))]
                    if not any(same_team(k, n) for k in keys for n in names) or _d(ev).get("id") in seen:
                        continue
                    try:
                        m = from_list(lg, ev)
                    except Exception as e:               # one match that can't be read isn't every match
                        log.warning("cricket: %s couldn't be read: %s: %s", _d(ev).get("name"), type(e).__name__, e)
                        continue
                    if m:
                        seen.add(ev.get("id"))
                        out.append(m)
        return out

    def _read(self, page, light: Match) -> Optional[Match]:
        """The match's page, unless it can't be read, or it's behind the list (ESPN's two don't always agree)."""
        if not isinstance(page, dict):
            return None
        try:
            m = from_page(page, light)
        except Exception as e:
            log.warning("cricket: the page for %s couldn't be read: %s: %s", light.title, type(e).__name__, e)
            return None
        if m is None or not m.innings:
            return None
        a, b = light.now, m.now
        if len(light.innings) > len(m.innings) or (a is not None and len(light.innings) == len(m.innings) and a.overs > b.overs + 1.0):
            return None                                  # the page is behind the list (the first read after a gap can be hours old)
        return m

    def _keep(self, m: Match) -> None:
        with self.lock:
            h = self.hist.setdefault(m.id, deque(maxlen=MOST_KEPT))
            if not h or _stamp(h[-1][1]) != _stamp(m):
                if h and h[-1][1].full and not m.full and m.live and h[-1][1].live and time.monotonic() - h[-1][0] < 300 \
                        and len(m.innings) == len(h[-1][1].innings) and m.word == h[-1][1].word:
                    return                               # one read of the page failed: keep what it said last
                h.append((time.monotonic(), m))
            if m.state == "post" and m.id not in self.ended:
                self.ended[m.id] = time.time()
                for k in sorted(self.ended, key=lambda k: self.ended[k])[:-60]:
                    self.ended.pop(k)
                self._save()
            for k in list(self.hist)[:-30]:
                self.hist.pop(k, None)

    # -------------------------------------------------------------- what may be shown
    def delay(self) -> float:
        tv = getattr(self.ctx, "tvsync", None)
        try:
            return max(0.0, float(tv.delay("cricket")) - AGE) if tv is not None else 0.0
        except (TypeError, ValueError):
            return 0.0

    def shown(self, match_id: str) -> Optional[Match]:
        """The match as your TV has it; None while there's nothing old enough to show yet."""
        d, now = self.delay(), time.monotonic()
        with self.lock:
            h = self.hist.get(match_id)
            if not h:
                return None
            if d <= 0:
                return h[-1][1]
            ripe = [m for t, m in h if t <= now - d]
            if ripe:
                while len(h) > 1 and h[1][0] <= now - d:
                    h.popleft()
                return ripe[-1]
            return h[0][1] if h[0][1].state == "pre" or time.time() - self.ended.get(h[0][1].id, time.time()) > 3600 else None

    def view(self, keys: Sequence[str]) -> List[Match]:
        """Your matches now, one for each of your teams: the one that's on, else today's, else the last result."""
        now, wall = self.ctx.clock.now(), time.time()
        have = [m for m in (self.shown(k) for k in list(self.hist)) if m is not None]
        out = []
        for key in keys:
            mine = [m for m in have if m.side_of([key]) >= 0 and not self._recorded(m)]
            live = [m for m in mine if m.live and m.innings]
            pre = [m for m in mine if m not in live and m.state != "post" and m.start and -6 * 3600 < (m.start - now).total_seconds() < SOON]
            post = [m for m in mine if m.state == "post" and wall - self.ended.get(m.id, 0.0) < AFTER]
            pick = (sorted(live, key=lambda m: bool(m.word)) or sorted(pre, key=lambda m: m.start) or sorted(post, key=lambda m: -self.ended.get(m.id, 0.0)))[:1]
            pick = pick or self._tomorrow(key, now)
            out += [m for m in pick if m.id not in {x.id for x in out}]
        return out

    def _tomorrow(self, key: str, now: datetime) -> List[Match]:
        """A Test of yours that starts tomorrow, from the tour's own dates: ESPN's list only has today's."""
        local = self.ctx.clock.local
        for series, t in self.tours.items():
            for gid, g in _d(t.get("games")).items():
                at, teams = when(g.get("at")), _l(g.get("teams"))
                if g.get("form") != "test" or g.get("done") or at is None or len(teams) != 2 or at <= now or (local(at).date() - local(now).date()).days > 1:
                    continue
                m = Match(gid, series, _s(t.get("name")), _s(g.get("title")), "test", _s(g.get("venue")), _s(g.get("city")), at)
                m.sides = [Side(str(x[0]), _s(x[1]), _s(x[2]), _s(x[3]), True) for x in teams if isinstance(x, list) and len(x) == 4]
                if len(m.sides) == 2 and m.side_of([key]) >= 0 and not self._recorded(m):
                    return [m]
        return []

    def _recorded(self, m: Match) -> bool:
        return self.ctx.recording.has(m.id)              # (you're watching it later: 3.2)

    # -------------------------------------------------------------- what's just happened
    def tick(self) -> None:
        """In the background: read ESPN, then see what's new since last time."""
        keys = self.keys()
        if not keys:
            return
        self.look(keys)
        for mid in list(self.hist):
            m = self.shown(mid)
            if m is not None:
                self._news(m, keys)
        live = [m for m in self.view(keys) if m.sides and all(s.national or s.name for s in m.sides)]
        for m in live:
            if self._catch_up(m):
                break                                    # one question a time round

    def _news(self, m: Match, keys: Sequence[str]) -> None:
        me = m.side_of(keys)
        if me < 0:
            return
        last = self.seen.get(m.id)
        top = m.balls[-1].seq if m.balls else 0
        if m.state == "post":
            if last is not None and m.id not in self.won:
                self._push([Moment("won" if m.winner == me else "over", True, m.sides[me].title, match=m, side=me)])
            self.won.add(m.id)
        if m.live and not m.fresh:
            return                                       # no balls, or old ones
        if last is None:
            if m.full or m.state != "in":
                self.seen[m.id] = top                    # it was under way when the board first saw it
            return
        if top <= last:
            return
        self.seen[m.id] = top
        out = []
        for b in m.balls:
            if b.seq <= last or (b.at and time.time() - self.delay() - b.at > OLD_NEWS):
                continue
            ours = b.innings <= len(m.innings) and m.innings[b.innings - 1].side == me
            if b.label in ("4", "6") and b.hit >= 4 and ours and m.short:
                out.append(Moment("six" if b.label == "6" else "four", True, b.batter, b.made, b.faced, match=m))
            for mark in (300, 250, 200, 150, 100, 50):
                if b.made - b.hit < mark <= b.made:
                    if ours or mark >= 100:
                        out.append(Moment("hundred" if mark >= 100 else "fifty", ours, b.batter, mark, b.faced, match=m))
                    break
            if b.label == "W" and b.kind != "retired":
                out.append(Moment("wicket", not ours, b.out or b.batter, b.out_for, b.faced, b.how, b.kind, m))
        self._push(out)

    def _push(self, out: List[Moment]) -> None:
        with self.lock:
            self.waiting = (self.waiting + out)[-6:]

    def take(self) -> List[Moment]:
        with self.lock:
            out, self.waiting = self.waiting, []
        return out

    # -------------------------------------------------------------- the series so far
    def _catch_up(self, m: Match) -> bool:
        """The rest of the tour: its days are on ESPN's page for it, and each day's matches are asked for once (again a day
        later for the ones still to come). True when ESPN was asked something."""
        if not m.series or not all(s.national for s in m.sides) or not re.search(r"\btour of\b|\bashes\b", m.tour, re.I):
            return False
        t = self.tours.setdefault(m.series, {"games": {}, "days": {}, "at": 0.0})
        t["used"], t["name"] = time.time(), m.tour
        now = self.ctx.clock.now()
        if m.state == "post" and _d(t["games"].get(m.id)).get("done") is not True:
            self._note(t, m)
        if time.time() - _f(t.get("at")) > 20 * 3600:
            data = self.ctx.http.get_json(TOUR % m.series, ttl=3600.0)
            if isinstance(data, dict):
                cal = _l(_d((_l(data.get("leagues")) or [{}])[0]).get("calendar"))
                days = sorted({_s(d)[:10] for d in cal if re.match(r"\d{4}-\d\d-\d\d", _s(d))})[:60]
                t["days"] = {d: 1 if _d(t.get("days")).get(d) == 1 and d < now.strftime("%Y-%m-%d") else 0 for d in days}
            t["at"] = time.time()
            for k in sorted(self.tours, key=lambda k: _f(self.tours[k].get("used")))[:-6]:
                self.tours.pop(k)
            self._save()
            return True
        for d, done in sorted(_d(t.get("days")).items()):
            if done:
                continue
            data = self.ctx.http.get_json(TOUR % m.series, ttl=3600.0, params={"dates": d.replace("-", "")})
            games = from_tour(m.series, data) if isinstance(data, dict) else []
            t["days"][d] = 1 if games and all(g.state == "post" for g in games) else 2      # 2: asked, but not over: again tomorrow
            for g in games:
                if g.id != m.id or g.state == "post":
                    self._note(t, g)
            self._save()
            return True
        return False

    @staticmethod
    def _note(t: dict, g: Match) -> None:
        t["games"][g.id] = {"title": g.title, "form": g.form, "at": g.start.strftime("%Y-%m-%dT%H:%MZ") if g.start else "", "done": g.state == "post", "sides": [s.name for s in g.sides],
                            "won": _clean(g.sides[g.winner].name) if g.state == "post" and g.winner >= 0 else "", "void": g.result() in ("ABANDONED", "CALLED OFF", "NO RESULT"),
                            "venue": g.venue, "city": g.city, "teams": [[s.id, s.name, s.abbr, s.color] for s in g.sides],
                            **({"card": _d(t["games"].get(g.id))["card"]} if "card" in _d(t["games"].get(g.id)) else {})}

    def card(self, series: str, game: str) -> Optional[Dict[str, List[int]]]:
        """Everybody's runs and wickets in a Test that's over: {JE Root: [side, runs, wickets]}. Its page is asked for once, and
        only when somebody wants to know (the pack's cricketpast.py). None until it's here."""
        g = _d(_d(_d(self.tours.get(series)).get("games")).get(game))
        if not g.get("done") or "card" in g:
            return g.get("card")
        data = self.ctx.http.get_json(PAGE % series, ttl=3600.0, params={"event": game})
        got = _tally(data, [str(x[0]) for x in _l(g.get("teams")) if x]) if isinstance(data, dict) else {}
        if len(got) < 22:
            return None
        g["card"] = {k: list(v) for k, v in got.items()}
        self._save()
        return g["card"]

    def series(self, m: Match) -> Series:
        """The matches of this tour between these two sides, as far as the board knows them."""
        out, names = Series(m.sides), [_clean(s.name) for s in m.sides]
        games = _d(_d(self.tours.get(m.series)).get("games"))
        for gid, g in games.items():
            if sorted(_clean(n) for n in _l(g.get("sides"))) != sorted(names) or gid == m.id:
                continue
            out.games.append({"id": gid, "title": _s(g.get("title")), "form": _s(g.get("form")), "done": bool(g.get("done")), "at": when(g.get("at")),
                              "won": names.index(g["won"]) if g.get("won") in names else -1})
        over = m.state == "post" and m.result() not in ("", "CALLED OFF")
        out.games.append({"id": m.id, "title": m.title, "form": m.form, "done": over, "at": m.start, "won": m.winner if over else -1})
        out.games.sort(key=lambda g: (g["at"].timestamp() if g["at"] else 0.0, g["title"]))
        same = [g for g in out.games if g["form"] == m.form]
        before = [g for g in same if g["id"] != m.id and NTH.search(g["title"]) and int(NTH.search(g["title"]).group(1)) < m.nth]
        out.sure = m.nth > 0 and len(before) == m.nth - 1 and all(g["done"] for g in before)
        return out


def _stamp(m: Match) -> tuple:
    inn = m.now
    return (m.state, m.word, m.day, len(m.innings), (inn.runs, inn.wkts, inn.overs) if inn else None, m.balls[-1].seq if m.balls else 0,
            tuple((b.name, b.runs, b.facing) for b in m.batters), m.winner, m.full)
