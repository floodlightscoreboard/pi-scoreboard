#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Fixes from a board's log (13 Dec 2026):

- a calendar's secret link was written to the log in full when it was saved, and the log
  download (Health › Download the log) wasn't scrubbed of personal details;
- a league ESPN keeps no scorers list for was asked again on every refresh, a "404" warning
  every 15-25 minutes;
- Top 14 and Super Rugby showed "data is 5745 minutes old" after a restart, and again 90 minutes
  later: an answer that came back the same never moved its copy on disk on from the day it last
  changed, so reading that copy again counted the data as days old.

    python3 tests/logfix_test.py
"""
import json
import logging
import os
import sys
import tempfile
import time
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import net, scorers, settings, support  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ------------------------------------------------------------------ 1. private settings never logged
SECRET = "https://calendar.example.com/ical/someone%40example.com/private-" + "ab12" * 10 + "/basic.ics"
line = settings.loggable(["boards", 45, "calendars"], ["Family = " + SECRET, "Work = " + SECRET])
check("a calendar's links are hidden in the settings log line: %r" % line,
      line == "boards.45.calendars = [hidden: 2 items]")
for path, value in ((["boards", 3, "teamId"], 1234567), (["boards", 2, "location"], "Somewhere, UK"),
                    (["alerts", "webhookUrl"], "https://hooks.example.com/x"), (["boards", 9, "text"], "Hello|There")):
    out = settings.loggable(path, value)
    check("%s is hidden in the log (%s)" % (".".join(map(str, path)), out), out.endswith("= [hidden]"))
check("an ordinary setting is still logged as it is",
      settings.loggable(["display", "brightness"], 60) == "display.brightness = 60")
check("...and a list of leagues", settings.loggable(["alerts", "leagues"], ["eng.1"]) == "alerts.leagues = ['eng.1']")
out = settings.loggable(["boards", 4, "extra"], {"feed": SECRET})
check("a link hidden inside some other setting is left out too (%s)" % out, "private-" not in out and "@" not in out
      and "%40" not in out)

# the log download is scrubbed like the support report
from scoreboard import health  # noqa: E402

app = SimpleNamespace(cfg={"boards": [{"type": "calendar", "calendars": ["Family = " + SECRET]}]})
words = support._personal(app)
text = support.scrub("12:00 INFO scoreboard.web: settings: x = %r\n" % SECRET, words)
check("the log download's scrub takes the calendar link out", "private-" not in text and "[private]" in text)
src = open(os.path.join(ROOT, "scoreboard", "web.py"), encoding="utf-8").read()
at = src.index('path == "/log.txt"')
check("Download the log runs the support report's scrub", "support.scrub(" in src[at:at + 900])
check("the settings log line goes through settings.loggable",
      'log.info("settings: %s", settings.loggable(path, written))' in src and '= %r", ".".join' not in src)

# ------------------------------------------------------------------ 2. no scorers list: asked once a day
calls = []


class FakeHttp:
    def __init__(self):
        self.gone = set()

    def get_json(self, url, ttl=60):
        calls.append(url)
        if "leaders" in url:
            self.gone.add(url)
            return None
        return {}

    def not_there(self, url, params=None):
        return url in self.gone


lg = SimpleNamespace(espn="uefa.champions", name="Champions League", short="UCL", sport="soccer")
ctx = SimpleNamespace(http=FakeHttp(), espn=SimpleNamespace(season_info=lambda lg: {"year": 2026}))
sc = scorers.Scorers(ctx)
records = []


class Grab(logging.Handler):
    def emit(self, record):
        records.append(record)


grab = Grab(logging.DEBUG)
logging.getLogger("scoreboard.scorers").addHandler(grab)
logging.getLogger("scoreboard.scorers").setLevel(logging.DEBUG)
for _ in range(6):                                # six refreshes of the board, an hour's worth
    sc.refresh(lg)
asked = [u for u in calls if "leaders" in u]
check("a league ESPN has no scorers list for is asked once, not on every refresh (%d)" % len(asked), len(asked) == 1)
said = [r for r in records if "no scorers list" in r.getMessage()]
check("...and it's noted once, as information", len(said) == 1 and said[0].levelno == logging.INFO)
real = time.monotonic
try:
    time.monotonic = lambda: real() + scorers.NONE_TTL + 1
    sc.refresh(lg)
finally:
    time.monotonic = real
check("...asked again the next day", len([u for u in calls if "leaders" in u]) == 2)
check("the board shows nothing for it", sc.top(lg) == [])

# the client says which address was "not found"
h = net.Http()
h.override = lambda key: {}
h._gone["https://x.example/a"] = time.monotonic() + 60
check("Http.not_there: true for an address the site hasn't got", h.not_there("https://x.example/a"))
check("...false for one it has", not h.not_there("https://x.example/b"))

# ------------------------------------------------------------------ 3. an unchanged answer is checked, not days old
BODY = {"children": [{"name": "Top 14", "standings": {"entries": []}}]}


class Reply:
    status_code = 200
    headers = {}
    content = json.dumps(BODY).encode()

    def raise_for_status(self):
        pass

    def json(self):
        return json.loads(self.content)


with tempfile.TemporaryDirectory() as folder:
    h = net.Http()
    h.set_disk(folder)
    h.session.get = lambda *a, **k: Reply()
    URL = "https://site.api.espn.com/apis/v2/sports/rugby/270559/standings"
    h.get_json(URL, ttl=1800)
    path = h._path(URL)
    four_days = time.time() - 4 * 86400                 # the table last changed four days ago...
    with open(path) as f:
        d = json.load(f)
    d["t"] = four_days
    with open(path, "w") as f:
        json.dump(d, f)
    os.utime(path, (four_days, four_days))
    h._cache[URL] = (time.monotonic() - 7200, BODY)       # ...and the board asks again: the same answer
    h.get_json(URL, ttl=1800)
    h2 = net.Http()                                       # a restart, or the answer dropped after 45 minutes
    h2.set_disk(folder)
    t, data = h2._load(URL)
    check("an answer that came back the same counts as checked now, not as when it last changed (%.0f min old)"
          % ((time.time() - t) / 60), time.time() - t < 120 and data == BODY)
    with open(path) as f:
        check("...without rewriting the copy (the SD card is spared)", json.load(f)["t"] == four_days)
    h._cache[URL] = (time.monotonic() - 7200, BODY)
    os.utime(path, (four_days, four_days))
    h.get_json(URL, ttl=1800)
    check("...and at most every half hour", os.path.getmtime(path) < time.time() - 86400)

# the table fallback is information, not a warning
src = open(os.path.join(ROOT, "scoreboard", "results.py"), encoding="utf-8").read()
check("'working the table out from the results' is logged as information",
      'log.info("%s: %s - working the table out from the results instead"' in src)

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
