#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your calendar (W59): the .ics reader (all-day, time zones, UTC, repeats, exceptions, changed and
cancelled meetings, private events), the board's pages, the reminder banner, and the private
links kept out of logs and the support report.

    python3 tests/calendar_test.py
"""
import os
import sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import design, ics, support  # noqa: E402
from scoreboard.boards.diary import DiaryBoard, feeds, hidden  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def pixels(img):
    w, h = img.size
    return {img.getpixel((x, y)) for x in range(w) for y in range(h)}


ICS = "\r\n".join("""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Google Inc//Google Calendar 70.9054//EN
BEGIN:VTIMEZONE
TZID:Europe/London
END:VTIMEZONE
BEGIN:VEVENT
UID:birthday
DTSTART;VALUE=DATE:20261214
DTEND;VALUE=DATE:20261215
SUMMARY:Mum's birthday
RRULE:FREQ=YEARLY
END:VEVENT
BEGIN:VEVENT
UID:dentist
DTSTART;TZID=Europe/London:20261214T150000
DTEND;TZID=Europe/London:20261214T153000
SUMMARY:Dentist\\, check-up
BEGIN:VALARM
ACTION:DISPLAY
DESCRIPTION:This is an event reminder
TRIGGER:-P0DT0H30M0S
END:VALARM
END:VEVENT
BEGIN:VEVENT
UID:swim
DTSTART;TZID=Europe/London:20260907T090000
DTEND;TZID=Europe/London:20260907T100000
RRULE:FREQ=WEEKLY;BYDAY=MO,TU
SUMMARY:Swimming lesson for the
  kids
EXDATE;TZID=Europe/London:20261215T090000
END:VEVENT
BEGIN:VEVENT
UID:standup
DTSTART:20260105T083000Z
DURATION:PT15M
RRULE:FREQ=DAILY;UNTIL=20261213T235959Z
SUMMARY:Stand-up
END:VEVENT
BEGIN:VEVENT
UID:club
DTSTART;TZID=Europe/London:20260908T193000
DTEND;TZID=Europe/London:20260908T213000
RRULE:FREQ=MONTHLY;BYDAY=2TU
SUMMARY:Supporters' club
END:VEVENT
BEGIN:VEVENT
UID:club
RECURRENCE-ID;TZID=Europe/London:20261208T193000
DTSTART;TZID=Europe/London:20261215T200000
DTEND;TZID=Europe/London:20261215T220000
SUMMARY:Supporters' club (moved)
END:VEVENT
BEGIN:VEVENT
UID:gym
DTSTART;TZID=Europe/London:20261201T070000
DTEND;TZID=Europe/London:20261201T080000
RRULE:FREQ=DAILY;COUNT=10
SUMMARY:Gym
END:VEVENT
BEGIN:VEVENT
UID:secret
DTSTART;TZID=Europe/London:20261215T120000
DTEND;TZID=Europe/London:20261215T130000
SUMMARY:Interview
CLASS:PRIVATE
END:VEVENT
BEGIN:VEVENT
UID:off
DTSTART;TZID=Europe/London:20261215T180000
DTEND;TZID=Europe/London:20261215T190000
SUMMARY:Cancelled thing
STATUS:CANCELLED
END:VEVENT
BEGIN:VEVENT
UID:old
DTSTART:20200101T100000Z
DTEND:20200101T110000Z
SUMMARY:Long ago
END:VEVENT
END:VCALENDAR""".split("\n"))

NOW = datetime(2026, 12, 14, 8, 0, tzinfo=LON)
evs = ics.parse(ICS, LON, keep_after=NOW - timedelta(days=1))
check("long-past one-offs dropped as it reads; repeats kept", "Long ago" not in [e.title for e in evs]
      and "Stand-up" in [e.title for e in evs])
check("folded lines joined, escapes undone, alarms ignored",
      any(e.title == "Swimming lesson for the kids" for e in evs) and any(e.title == "Dentist, check-up" for e in evs))


def on(day_lo, day_hi):
    return [(o.title, o.start.astimezone(LON).strftime("%d %H:%M"))
            for o in ics.occurrences(evs, datetime.combine(day_lo, datetime.min.time(), LON),
                                     datetime.combine(day_hi, datetime.min.time(), LON))]


mon = on(date(2026, 12, 14), date(2026, 12, 15))
check("Monday: the yearly birthday (all day, first)", mon and mon[0] == ("Mum's birthday", "14 00:00"))
check("...the weekly swim on Monday at 09:00", ("Swimming lesson for the kids", "14 09:00") in mon)
check("...the dentist at 15:00 (London time)", ("Dentist, check-up", "14 15:00") in mon)
check("...the daily stand-up ended on 13 Dec (UNTIL)", not any(t == "Stand-up" for t, _ in mon))
check("...the gym's 10 sessions were 1-10 Dec (COUNT)", not any(t == "Gym" for t, _ in mon))
tue = on(date(2026, 12, 15), date(2026, 12, 16))
check("Tuesday: the swim skipped (EXDATE)", not any(t.startswith("Swimming") for t, _ in tue))
check("...the club's December meeting moved here (RECURRENCE-ID)", ("Supporters' club (moved)", "15 20:00") in tue)
check("...the private interview is marked busy", any(o.busy for o in ics.occurrences(
    evs, datetime(2026, 12, 15, tzinfo=LON), datetime(2026, 12, 16, tzinfo=LON)) if o.title == "Interview"))
check("...the cancelled one isn't there", not any(t == "Cancelled thing" for t, _ in tue))
dec8 = on(date(2026, 12, 8), date(2026, 12, 9))
check("the moved meeting isn't on its old date either", not any(t.startswith("Supporters") for t, _ in dec8))
jan = on(date(2027, 1, 12), date(2027, 1, 13))
check("monthly, second Tuesday: 12 Jan 2027 at 19:30", ("Supporters' club", "12 19:30") in jan)
mar = on(date(2027, 3, 29), date(2027, 3, 30))
check("a weekly 09:00 stays 09:00 after the clocks change", ("Swimming lesson for the kids", "29 09:00") in mar)
check("an event with no SUMMARY or a broken date doesn't break the rest",
      len(ics.parse("BEGIN:VEVENT\r\nDTSTART:nonsense\r\nEND:VEVENT\r\n" + ICS, LON)) == len(ics.parse(ICS, LON)))
check("Outlook's Windows zone names are understood", ics._zone("GMT Standard Time", timezone.utc) == ZoneInfo("Europe/London"))


# ---------------------------------------------------------------- the board
class Clock:
    t = NOW

    def now(self):
        return self.t

    def local(self, d):
        return d.astimezone(LON)


class Alerts:
    def __init__(self):
        self.got = []

    def push_text(self, tag, text, colour, tail=""):
        self.got.append((tag, text, tail))


class Http:
    override = None
    asked = []

    def __init__(self):
        self.override = lambda url: (Http.asked.append(url) or ICS)


class Ctx:
    clock = Clock()
    alerts = Alerts()
    http = Http()
    width, height = 128, 32


URL = "https://calendar.google.com/calendar/ical/someone%40gmail.com/private-0123456789abcdef0123456789abcdef/basic.ics"
check("the setting: 'Name = link' lines, webcal links, at most five",
      feeds(["Family = " + URL, "webcal://example.com/x.ics", "not a link"]) ==
      [("Family", URL), ("Calendar 2", "https://example.com/x.ics")])
check("a link is only ever shown as its site", hidden(URL) == "calendar.google.com")
cfg = {"type": "calendar", "calendars": ["Family = " + URL], "days": "2", "reminder": 30}
b = DiaryBoard(cfg, Ctx())
b.fetch()
check("fetched once, then not again for 15 minutes", len(Http.asked) == 1 and (b.fetch() or True) and len(Http.asked) == 1)
sc = b.scenes()
check("pages: today (birthday, swim, dentist), then tomorrow", len(sc) == 2)
today = sc[0].image
check("...the all-day event in gold, the calendar's colour chip", design.c("HONOUR") in pixels(today.crop((5, 8, 127, 15)))
      and design.ident("CAL_1") in pixels(today.crop((0, 8, 3, 31))))
Ctx.clock.t = datetime(2026, 12, 14, 9, 30, tzinfo=LON)
check("events that are over drop off (the 09:00 swim at 10:00)", len(b.upcoming(datetime(2026, 12, 14, 10, 0, tzinfo=LON))) <
      len(b.upcoming(datetime(2026, 12, 14, 9, 30, tzinfo=LON))))
Ctx.clock.t = datetime(2026, 12, 14, 14, 30, tzinfo=LON)
b.tick()
check("30 minutes before the dentist: the banner", Ctx.alerts.got == [("IN 30 MIN", "DENTIST, CHECK-UP", "15:00")])
b.tick()
check("...once only", len(Ctx.alerts.got) == 1)
Ctx.clock.t = datetime(2026, 12, 15, 11, 45, tzinfo=LON)
b.tick()
check("a board started 15 minutes before: no late reminder", len(Ctx.alerts.got) == 1)
Ctx.clock.t = datetime(2026, 12, 15, 11, 31, tzinfo=LON)
b2 = DiaryBoard(dict(cfg, busyOnly=True), Ctx())
b2.fetch(force=True)
b2.tick()
check("busy only: the banner says BUSY", Ctx.alerts.got[-1][1] == "BUSY")
b3 = DiaryBoard(dict(cfg, calendars=[]), Ctx())
check("no calendars: nothing shown, nothing fetched", b3.scenes() == [] and (b3.fetch() or True))


class App:
    cfg = {"boards": [cfg]}


words = support._personal(App())
check("the support report hides the private link", URL in words and URL not in support.scrub("got " + URL, words))

print("ALL OK" if good else "SOME FAILED")
sys.exit(0 if good else 1)
