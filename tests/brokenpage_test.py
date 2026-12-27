#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""From the owner's log, Christmas morning 2026.

- ESPN's page for a rugby club's fixtures answers 500 every time, and each one stopped the board asking ESPN for
  anything at all for up to 20 seconds, live scores included. Now only that page waits.
- A slow calendar put its private address in the log (the lines about trying a site again), and so in the download.
- Golf, F1 and stocks came up marked 20 minutes old: only the very next board was got ready, and it often had
  nothing to show.

    python3 tests/brokenpage_test.py
"""
import json
import logging
import os
import sys
import time
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import requests  # noqa: E402

from scoreboard import health, net, support  # noqa: E402
from scoreboard.app import COMING_MOST, App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


shift = [0.0]
real_mono, real_time = time.monotonic, time.time
m0, t0 = real_mono() + 1e6, real_time()
time.monotonic = lambda: m0 + shift[0]
time.time = lambda: t0 + shift[0]
log = logging.getLogger("scoreboard")
log.setLevel(logging.INFO)
log.addHandler(health.BUFFER)

# ------------------------------------------------------------------ 1. one page that breaks
E = "https://site.api.espn.com/apis/site/v2/sports/"
CLUB, LIVE = E + "rugby/271937/teams/25907/schedule", E + "rugby/267979/scoreboard"
codes, asked = {}, []


class Reply:
    def __init__(self, code):
        self.status_code, self.headers, self.content = code, {}, b'{"events": []}'

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError("%d Server Error" % self.status_code, response=self)

    def json(self):
        return json.loads(self.content)


def answer(url, params=None, **_):
    asked.append((shift[0], url))
    return Reply(codes.get(url, 200))


def fresh():
    h = net.Http()
    h.session.get = answer
    asked.clear()
    health.BUFFER.lines.clear()
    return h


def count(url, since=0.0):
    return sum(1 for t, u in asked if u == url and t >= since)


def warned():
    return [m for _, lv, _, m in health.BUFFER.lines if lv == "WARNING"]


http = fresh()
codes[CLUB] = 500
at = shift[0]
http.get_json(CLUB, ttl=840.0)
got = http.get_json(LIVE, ttl=10.0)
check("a club's fixtures page breaks: the live scores are still asked for, at once", got is not None and count(LIVE) == 1)

http = fresh()
at = shift[0]
while shift[0] < at + 6 * 3600.0:                     # six hours, a live game read every 10 s and the broken page every 15 s
    http.get_json(LIVE, ttl=9.0)
    if int(shift[0] - at) % 15 == 0:
        http.get_json(CLUB, ttl=840.0)
    shift[0] += 5.0
n, live = count(CLUB, at), count(LIVE, at)
check("six hours of it: the broken page is asked for %d times, not hundreds" % n, 20 <= n <= 35)
check("...the live game's scores never miss a reading (%d)" % live, live >= 6 * 360 - 2)
check("...and one warning says which page: %s" % warned(), len(warned()) == 1
      and "Champions Cup" in warned()[0] and "club's fixtures" in warned()[0])

http = fresh()
codes[LIVE] = 500
at = shift[0]
while shift[0] < at + 600.0:
    http.get_json(E + "soccer/eng.1/scoreboard", ttl=9.0)
    http.get_json(LIVE, ttl=9.0)
    shift[0] += 5.0
check("a live game's own scores breaking: still asked for every 20 seconds (%d in ten minutes)" % count(LIVE, at),
      25 <= count(LIVE, at) <= 31)
codes.pop(LIVE)
http.get_json(LIVE, ttl=9.0)
shift[0] += 20.0
check("...and used as soon as it's back", http.get_json(LIVE, ttl=9.0) is not None)

# ESPN itself in trouble: everything answers 500
http = fresh()
pages = [E + "rugby/%d/scoreboard" % k for k in range(1, 21)]
for p in pages:
    codes[p] = 500
at = shift[0]
while shift[0] < at + 300.0:
    for p in pages:
        http.get_json(p, ttl=20.0)
    shift[0] += 5.0
check("ESPN in trouble: the board waits as it always has (%d requests in five minutes, not %d)" % (len(asked), 20 * 15),
      len(asked) <= 60)
check("...one warning, about ESPN: %s" % warned(), len(warned()) == 1 and "(500)" in warned()[0] and "scores, tables and news:" in warned()[0])
for p in pages:
    codes.pop(p)
shift[0] += 25.0
check("...and all of it is read again when ESPN is back", sum(http.get_json(p, ttl=20.0) is not None for p in pages) == 20)
check("a page that breaks isn't one ESPN hasn't got", not http.not_there(CLUB))

# ------------------------------------------------------------------ 2. private addresses in the log
from urllib3.connection import HTTPSConnection  # noqa: E402
from urllib3.exceptions import NewConnectionError, ReadTimeoutError  # noqa: E402

TOKEN = "private-" + "0123456789abcdef" * 2
PATH = "/calendar/ical/someone10%40gmail.com/" + TOKEN + "/basic.ics"
pool = logging.getLogger("urllib3.connectionpool")
pool.addHandler(health.BUFFER)
pool.setLevel(logging.INFO)
health.BUFFER.lines.clear()


class Pool:
    def __str__(self):
        return "HTTPSConnectionPool(host='calendar.google.com', port=443)"


slow = ReadTimeoutError(Pool(), PATH, "Read timed out. (read timeout=10.0)")
gone = NewConnectionError(HTTPSConnection("calendar.google.com"), "Failed to establish a new connection: [Errno -3] "
                          "Temporary failure in name resolution")
for err in (slow, gone):
    pool.warning("Retrying (%r) after connection broken by '%r': %s", "Retry(total=1)", err, PATH)
said = [(lv, m) for _, lv, _, m in health.BUFFER.lines]
check("trying a site again is one short line, with no address: %s" % said,
      len(said) == 2 and all(lv == "INFO" and "calendar.google.com" in m and "/calendar/" not in m and "private" not in m
                             for lv, m in said))
for name, line in (("Google's, cut short by the log", "x: " + PATH[:60]), ("Google's email", "x: /calendar/ical/someone10%40gm"),
                   ("iCloud's", "https://p42-caldav.icloud.com/published/2/MTIzNDU2Nzg5MDEyMzQ1Njc4OTAx"),
                   ("Outlook's", "https://outlook.office365.com/owa/calendar/abc@example.com/def456/calendar.ics"),
                   ("any other", "webcal: https://example.org/feeds/9f8e7d6c5b4a/family.ics?key=1")):
    out = support.scrub(line)
    check("the download hides %s calendar address (%s)" % (name, out),
          not any(w in out for w in ("private-", "someone", "MTIz", "def456", "9f8e", "%40", "abc@")))
check("...and leaves ordinary lines alone", support.scrub("settings: calendar on, 17 events kept") ==
      "settings: calendar on, 17 events kept")

# ------------------------------------------------------------------ 3. the boards got ready ahead of their turn


def b(name, kind="", enabled=True):
    return NS(name=name, kind=kind, enabled=enabled)


app = App.__new__(App)
app._passed = {"LIV Golf", "UFC"}
rota = [b("clock"), b("NFL", "league"), b("NBA", "league"), b("PGA Tour"), b("LIV Golf"), b("off", enabled=False), b("UFC"),
        b("stocks"), b("weather")]
names = lambda i: [x.name for x in app._coming(rota, i)]      # noqa: E731
check("a league board next can be left out, so the one after is got ready too: %s" % names(0),
      names(0) == ["NFL", "NBA", "PGA Tour"])
check("boards with nothing to show last time round: on to the next that has %s" % names(3),
      names(3) == ["LIV Golf", "UFC", "stocks"])
check("an ordinary board next: only that one %s" % names(7), names(7) == ["weather"])
check("the last board gets the first ready %s" % names(8), names(8) == ["clock"])
check("waking up: the first board, before it's shown %s" % names(-1), names(-1) == ["clock"])
app._passed = {x.name for x in rota}
check("never more than %d" % COMING_MOST, len(names(0)) <= COMING_MOST)

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
