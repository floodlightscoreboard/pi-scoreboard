# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""A small iCalendar (.ics) reader for the calendar board (W59): enough of RFC 5545 for the
calendars people share by a private link (Google, Apple, Outlook).

It reads VEVENTs: the title, the start and end (all-day dates, times in a named time zone, UTC
or floating), DURATION, STATUS:CANCELLED, CLASS:PRIVATE/CONFIDENTIAL (shown as busy), and
repeats: RRULE with FREQ DAILY / WEEKLY / MONTHLY / YEARLY, INTERVAL, COUNT, UNTIL, BYDAY
(with 2TU / -1FR in a monthly rule) and BYMONTHDAY, EXDATE, and RECURRENCE-ID (one changed or
cancelled meeting in a series). Repeats are worked out on wall-clock dates in the event's own
time zone, so a 09:00 weekly meeting stays at 09:00 across the clocks changing.

Only what's needed is kept: one-off events that ended over a day ago are dropped as the file is
read, so a calendar with years of history stays small in memory.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Dict, Iterator, List, Optional, Tuple

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

log = logging.getLogger(__name__)

DAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
MAX_STEPS = 3000           # repeats worked through per event, at most
_DUR = re.compile(r"^([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


@dataclass
class Event:
    uid: str
    title: str
    start: datetime                     # aware; an all-day event starts at local midnight
    end: datetime
    all_day: bool = False
    busy: bool = False                  # private: shown as BUSY
    rrule: Dict[str, str] = field(default_factory=dict)
    exdates: List[datetime] = field(default_factory=list)
    recurrence_id: Optional[datetime] = None
    cancelled: bool = False
    free: bool = False                  # shown as free: it doesn't light On a call (oncall.py)
    tz: Optional[tzinfo] = None          # the zone its wall-clock repeats are worked in


@dataclass
class Occurrence:
    title: str
    start: datetime
    end: datetime
    all_day: bool
    busy: bool
    uid: str
    free: bool = False


def _unescape(s: str) -> str:
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), s)


def _lines(text: str) -> Iterator[str]:
    """Unfold: a line starting with a space or a tab carries on the one before."""
    cur = None
    for raw in text.splitlines():
        if raw[:1] in (" ", "\t") and cur is not None:
            cur += raw[1:]
            continue
        if cur is not None:
            yield cur
        cur = raw
    if cur is not None:
        yield cur


def _split(line: str) -> Tuple[str, Dict[str, str], str]:
    """NAME;PARAM=V;PARAM="V":value -> (NAME, {PARAM: V}, value)."""
    head, val, inq = [], None, False
    for i, ch in enumerate(line):
        if ch == '"':
            inq = not inq
        elif ch == ":" and not inq:
            head, val = line[:i], line[i + 1:]
            break
    if val is None:
        return line.upper(), {}, ""
    parts = head.split(";")
    params = {}
    for p in parts[1:]:
        k, _, v = p.partition("=")
        params[k.upper()] = v.strip('"')
    return parts[0].upper(), params, val


def _zone(name: str, default: tzinfo) -> tzinfo:
    if not name or ZoneInfo is None:
        return default
    try:
        return ZoneInfo(name)
    except Exception:
        # Outlook writes Windows names ("GMT Standard Time"); those few are mapped, the rest use the board's zone
        return {"GMT Standard Time": _try("Europe/London"), "W. Europe Standard Time": _try("Europe/Berlin"),
                "Romance Standard Time": _try("Europe/Paris"), "Eastern Standard Time": _try("America/New_York"),
                "Pacific Standard Time": _try("America/Los_Angeles"),
                "UTC": timezone.utc}.get(name) or default


def _try(name):
    try:
        return ZoneInfo(name)
    except Exception:
        return None


def _when(val: str, params: Dict[str, str], local: tzinfo) -> Tuple[datetime, bool, tzinfo]:
    """A DTSTART-style value -> (aware datetime, all day?, its zone)."""
    val = val.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", val):
        d = datetime.strptime(val[:8], "%Y%m%d")
        return d.replace(tzinfo=local), True, local
    if val.endswith("Z"):
        return datetime.strptime(val[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc), False, timezone.utc
    tz = _zone(params.get("TZID", ""), local)
    return datetime.strptime(val[:15], "%Y%m%dT%H%M%S").replace(tzinfo=tz), False, tz


def _duration(v: str) -> Optional[timedelta]:
    m = _DUR.match(v.strip())
    if not m:
        return None
    sign, w, d, h, mi, s = m.groups()
    td = timedelta(weeks=int(w or 0), days=int(d or 0), hours=int(h or 0), minutes=int(mi or 0), seconds=int(s or 0))
    return -td if sign == "-" else td


def parse(text: str, local: tzinfo, keep_after: Optional[datetime] = None) -> List[Event]:
    """The VEVENTs in an .ics file. With keep_after, one-off events that end before it are dropped."""
    out: List[Event] = []
    cur: Optional[dict] = None
    depth = 0
    for line in _lines(text):
        name, params, val = _split(line)
        if name == "BEGIN":
            if val.upper() == "VEVENT":
                cur = {"ex": []}
            elif cur is not None:
                depth += 1                       # a VALARM inside the event
            continue
        if name == "END":
            if val.upper() == "VEVENT" and cur is not None:
                ev = _build(cur, local)
                if ev is not None and (keep_after is None or ev.rrule or ev.recurrence_id or ev.end >= keep_after):
                    out.append(ev)
                cur, depth = None, 0
            elif cur is not None and depth:
                depth -= 1
            continue
        if cur is None or depth:
            continue
        if name == "EXDATE":
            for v in val.split(","):
                try:
                    cur["ex"].append(_when(v, params, local)[0])
                except ValueError:
                    pass
        elif name in ("SUMMARY", "DTSTART", "DTEND", "DURATION", "RRULE", "UID", "STATUS", "CLASS",
                      "RECURRENCE-ID", "TRANSP", "X-MICROSOFT-CDO-BUSYSTATUS"):
            cur[name] = (val, params)
    return out


def _build(c: dict, local: tzinfo) -> Optional[Event]:
    if "DTSTART" not in c:
        return None
    try:
        start, all_day, tz = _when(c["DTSTART"][0], c["DTSTART"][1], local)
        if "DTEND" in c:
            end = _when(c["DTEND"][0], c["DTEND"][1], local)[0]
        elif "DURATION" in c and _duration(c["DURATION"][0]) is not None:
            end = start + _duration(c["DURATION"][0])
        else:
            end = start + (timedelta(days=1) if all_day else timedelta(0))
        rid = _when(c["RECURRENCE-ID"][0], c["RECURRENCE-ID"][1], local)[0] if "RECURRENCE-ID" in c else None
    except ValueError:
        return None
    rule = {}
    if "RRULE" in c:
        for part in c["RRULE"][0].split(";"):
            k, _, v = part.partition("=")
            rule[k.upper()] = v.upper()
    cls = c.get("CLASS", ("", {}))[0].upper()
    free = c.get("TRANSP", ("", {}))[0].upper() == "TRANSPARENT" \
        or c.get("X-MICROSOFT-CDO-BUSYSTATUS", ("", {}))[0].upper() == "FREE"
    return Event(uid=c.get("UID", ("", {}))[0], title=_unescape(c.get("SUMMARY", ("", {}))[0]).strip(),
                 start=start, end=max(end, start), all_day=all_day, busy=cls in ("PRIVATE", "CONFIDENTIAL"),
                 rrule=rule, exdates=c["ex"], recurrence_id=rid,
                 cancelled=c.get("STATUS", ("", {}))[0].upper() == "CANCELLED", free=free, tz=tz)


# ---------------------------------------------------------------- repeats
def _at(d: date, ev: Event) -> datetime:
    """The event's wall-clock time on another day, in its own zone."""
    t = ev.start.timetz().replace(tzinfo=None)
    return datetime.combine(d, t).replace(tzinfo=ev.tz or ev.start.tzinfo)


def _months(d: date, n: int) -> Tuple[int, int]:
    m = d.month - 1 + n
    return d.year + m // 12, m % 12 + 1


def _nth_weekday(y: int, m: int, wd: int, n: int) -> Optional[date]:
    first = date(y, m, 1)
    last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
    if n > 0:
        d = first + timedelta(days=(wd - first.weekday()) % 7 + 7 * (n - 1))
        return d if d.month == m else None
    d = last - timedelta(days=(last.weekday() - wd) % 7 + 7 * (-n - 1))
    return d if d.month == m else None


def _starts(ev: Event, hi: datetime) -> Iterator[datetime]:
    """The repeat's start times in order, from the first, until after hi (or COUNT / UNTIL)."""
    r = ev.rrule
    freq = r.get("FREQ", "")
    try:
        step = max(1, int(r.get("INTERVAL", "1")))
    except ValueError:
        step = 1
    count = int(r["COUNT"]) if r.get("COUNT", "").isdigit() else None
    until = None
    if r.get("UNTIL"):
        try:
            until = _when(r["UNTIL"], {}, ev.start.tzinfo)[0]
            if len(r["UNTIL"]) == 8:
                until += timedelta(days=1) - timedelta(seconds=1)
        except ValueError:
            pass
    byday = [x for x in r.get("BYDAY", "").split(",") if x]
    bymd = [int(x) for x in r.get("BYMONTHDAY", "").split(",") if re.fullmatch(r"-?\d+", x)]
    d0 = ev.start.date()
    n, steps = 0, 0
    # without COUNT, long-running daily and weekly repeats jump straight to near the window
    k0 = 0
    if count is None and freq in ("DAILY", "WEEKLY"):
        span = 1 if freq == "DAILY" else 7
        lead = (hi.date() - d0).days - 400
        if lead > 0:
            k0 = lead // (span * step)
    k = k0
    while steps < MAX_STEPS:
        steps += 1
        if freq == "DAILY":
            days = [d0 + timedelta(days=k * step)]
        elif freq == "WEEKLY":
            monday = d0 - timedelta(days=d0.weekday()) + timedelta(weeks=k * step)
            wds = sorted(DAYS[x[-2:]] for x in byday if x[-2:] in DAYS) or [d0.weekday()]
            days = [monday + timedelta(days=w) for w in wds]
        elif freq == "MONTHLY":
            y, m = _months(d0, k * step)
            days = []
            if bymd:
                for md in bymd:
                    last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).day
                    dd = md if md > 0 else last + 1 + md
                    if 1 <= dd <= last:
                        days.append(date(y, m, dd))
            elif byday:
                for x in byday:
                    mm = re.fullmatch(r"([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)", x)
                    if mm and mm.group(1):
                        dd = _nth_weekday(y, m, DAYS[mm.group(2)], int(mm.group(1)))
                        if dd:
                            days.append(dd)
            else:
                try:
                    days = [date(y, m, d0.day)]
                except ValueError:
                    days = []                    # the 31st in a short month: skipped, as RFC 5545 says
            days.sort()
        elif freq == "YEARLY":
            try:
                days = [date(d0.year + k * step, d0.month, d0.day)]
            except ValueError:
                days = []                        # 29 February
        else:
            yield ev.start
            return
        for d in days:
            if d < d0:
                continue
            s = _at(d, ev)
            if until is not None and s > until:
                return
            n += 1
            if count is not None and n > count:
                return
            yield s
        if days and _at(days[0], ev) > hi:
            return
        k += 1


def occurrences(events: List[Event], lo: datetime, hi: datetime) -> List[Occurrence]:
    """Everything on between lo and hi, repeats worked out, changes and cancellations applied."""
    moved: Dict[Tuple[str, datetime], Event] = {}
    for ev in events:
        if ev.recurrence_id is not None:
            moved[(ev.uid, ev.recurrence_id)] = ev
    out = []

    def add(e: Event, s: datetime):
        e_end = s + (e.end - e.start)
        if s < hi and e_end > lo and not e.cancelled:
            out.append(Occurrence(e.title, s, e_end, e.all_day, e.busy, e.uid, e.free))
    for ev in events:
        if ev.recurrence_id is not None:
            continue
        if not ev.rrule:
            add(ev, ev.start)
            continue
        ex = set(ev.exdates)
        for s in _starts(ev, hi):
            if s > hi:
                break
            if s in ex:
                continue
            if (ev.uid, s) in moved:
                continue                         # this one was changed: the change is added below
            add(ev, s)
    for ev in moved.values():
        add(ev, ev.start)
    out.sort(key=lambda o: (not o.all_day, o.start))
    return out
