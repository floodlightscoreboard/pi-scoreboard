#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The tidy-up after the audit of 24 Dec 2026 (findings 8 to 14 and 19): saves a power cut can't spoil, faults that show,
sites Health hears about, a panel that never waits for a crest or for Spotify, and a first page that comes up at once.

    python3 tests/tidyup_test.py
"""
import http.server
import io
import json
import logging
import os
import sys
import tempfile
import threading
import time
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from scoreboard import app as appmod, bootguard, faults, health, licence, logos, membership, net, statefile  # noqa: E402
from scoreboard.boards import diary, spotify  # noqa: E402
from scoreboard.espn import parse_scoreboard  # noqa: E402
from scoreboard.web import NEEDS_CODE  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


class Lines(logging.Handler):
    def __init__(self):
        super().__init__()
        self.said = []

    def emit(self, r):
        self.said.append((r.levelname, r.getMessage()))


lines = Lines()
logging.getLogger("scoreboard").addHandler(lines)
logging.getLogger("scoreboard").setLevel(logging.INFO)
tmp = tempfile.mkdtemp(prefix="sbtidy_")

# ------------------------------------------------------------------ 9. saves
p = os.path.join(tmp, "token.json")
statefile.save(p, {"a": 1})
os.chmod(p, 0o600)
statefile.save(p, {"a": 2})
check("saved, and still only its owner can read it", json.load(open(p)) == {"a": 2} and os.stat(p).st_mode & 0o777 == 0o600)
real, os.replace = os.replace, lambda a, b: (_ for _ in ()).throw(OSError("the power went"))
try:
    statefile.save(p, {"a": 3})
except OSError:
    pass
os.replace = real
check("cut off half-way: what was there is still there", json.load(open(p)) == {"a": 2})

# ------------------------------------------------------------------ 12. faults that show
log = logging.getLogger("scoreboard.testing")
for _ in range(5):
    faults.fault(log, "zone lines", KeyError("rows"))
seen = [m for lv, m in lines.said if lv == "WARNING" and "zone lines" in m]
check("a job that breaks is said once, where Health lists it: %s" % (seen or [""])[0], len(seen) == 1)
faults.fault(log, "zone lines", ValueError("something else"))
check("...a different fault is said too", len([m for lv, m in lines.said if lv == "WARNING" and "zone lines" in m]) == 2)
faults.fault(log, "results", ConnectionError("offline"))
check("...a site not answering isn't a fault", not any("results" in m for _, m in lines.said))

# ------------------------------------------------------------------ a small site to fetch from
HITS, STATUS, BODY = [], {"code": 200, "wait": 0.0, "headers": {}}, {"b": b"{}"}


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        HITS.append((self.path, threading.current_thread().name))
        time.sleep(STATUS["wait"])
        self.send_response(STATUS["code"])
        for k, v in STATUS["headers"].items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(BODY["b"])))
        self.end_headers()
        self.wfile.write(BODY["b"])

    def log_message(self, *a):
        pass


site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=site.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d" % site.server_port


def until(what, secs=10.0):
    end = time.monotonic() + secs
    while time.monotonic() < end and not what():
        time.sleep(0.02)
    return what()


# ------------------------------------------------------------------ 10. two fetchers, not one
h = net.Http()
STATUS["wait"] = 0.25
t0 = time.monotonic()
for i in range(8):
    h._later("k%d" % i, ("%s/j%d" % (URL, i), 60.0, None, None, False))
until(lambda: not h._bg_want and not h._bg_now)
took = time.monotonic() - t0
check("eight answers of a quarter of a second, two at a time: %.1f s (it was 2 s)" % took, len(HITS) == 8 and took < 1.7)
HITS.clear()
for _ in range(20):
    h._later("same", (URL + "/same", 60.0, None, None, False))
until(lambda: not h._bg_want and not h._bg_now)
check("...the same one asked for twenty times is fetched once", len(HITS) == 1)

# ---- a crest the panel's own thread hasn't got
png = io.BytesIO()
Image.new("RGBA", (40, 40), (200, 20, 20, 255)).save(png, "PNG")
BODY["b"], STATUS["wait"] = png.getvalue(), 0.5
store = logos.LogoStore(h, os.path.join(tmp, "logos"), os.path.join(tmp, "own"), prefer_dark=False)
h.display_thread = threading.current_thread()
t0 = time.monotonic()
first = store.get(URL + "/crest.png", (30, 30), "epl", "HAR", "1")
quick = time.monotonic() - t0
check("a crest that isn't on the Pi: the panel carries on without it (%.0f ms)" % (quick * 1000), first is None and quick < 0.2)
check("...and has it the next time", until(lambda: store.get(URL + "/crest.png", (30, 30), "epl", "HAR", "1") is not None))
h.display_thread = None
check("...anything else still waits for it", store.get(URL + "/other.png", (30, 30), "epl", "IRO", "2") is not None)

# ---- Spotify
tok = os.path.join(tmp, "spotify.json")
statefile.save(tok, {"client_id": "a", "client_secret": "b", "refresh_token": "c"})
spotify.NOW_URL = URL + "/now"
b = spotify.SpotifyBoard.__new__(spotify.SpotifyBoard)
b.ctx, b.token_file, b.poll = NS(http=h, logos=store), tok, 10.0
b._access, b._expires, b._now, b._fetched, b._done, b._wait, b._warned = "t", time.time() + 3600, None, 0.0, -1e9, 0.0, False
b._lock = threading.Lock()
BODY["b"] = json.dumps({"is_playing": True, "item": {"name": "Song", "artists": [{"name": "Band"}]}}).encode()
h.display_thread = threading.current_thread()
STATUS["wait"] = 0.4
check("Spotify answers in a moment: it's shown", (b.now_playing() or {}).get("title") == "Song")
STATUS["wait"] = 3.0
b._fetched, b._done = 0.0, b._done - 20
t0 = time.monotonic()
check("...slow, with a recent answer held: that's shown, with no wait", (b.now_playing() or {}).get("title") == "Song" and time.monotonic() - t0 < 0.2)
until(lambda: not h._bg_want and not h._bg_now)
b._fetched, b._done = 0.0, b._done - 200
t0 = time.monotonic()
check("...slow, with nothing recent: a second at most, and what was playing minutes ago isn't shown as now",
      b.now_playing() is None and time.monotonic() - t0 < 1.4)
h.display_thread = None
until(lambda: not h._bg_want and not h._bg_now)
STATUS.update(code=429, wait=0.0, headers={"Retry-After": "120"})
b._fetched, before = 0.0, len(HITS)
b.now_playing()
b._fetched = 0.0
b.now_playing()
host = URL.split("//")[1]
check("Spotify says too many: a miss on Health, and left alone for as long as it asked",
      len(HITS) == before + 1 and h.status[host].get("fail_at", 0) >= h.status[host].get("ok_at", 0) and 100 < b._wait - time.monotonic() <= 120)
STATUS.update(code=200, headers={})

# ------------------------------------------------------------------ 14. a week with no internet
h2 = net.Http()
disk = os.path.join(tmp, "http")
os.makedirs(disk)
h2._disk = disk
old = time.time() - (h2._keep_days + 3) * 86400
for i, age in enumerate((0, 3600)):
    f = os.path.join(disk, "%d.json" % i)
    open(f, "w").write("{}")
    os.utime(f, (old - age, old - age))
h2._tidy_disk()
check("offline for longer than answers are kept: they're kept", len(os.listdir(disk)) == 2)
open(os.path.join(disk, "new.json"), "w").write("{}")
h2._tidy_disk()
check("...back online: the old ones go", os.listdir(disk) == ["new.json"])

# ------------------------------------------------------------------ 11, 19. what Health hears about
cal = diary.DiaryBoard.__new__(diary.DiaryBoard)
cal.ctx = NS(http=h)
secret = URL + "/private-abc123.ics"
BODY["b"] = b"BEGIN:VCALENDAR"
cal._get(secret)
check("a calendar that answers: Health says so, without its address", h.status["Your calendars"]["ok"] == 1 and "abc123" not in json.dumps(h.status))
STATUS["code"] = 404
try:
    cal._get(secret)
except Exception:
    pass
check("...and when it doesn't", h.status["Your calendars"]["failed"] == 1 and "abc123" not in json.dumps(h.status))
STATUS["code"] = 200
srcs = [{"name": "x", "short": "Your calendars", "host": "Your calendars", "state": "fail", "ok_ago": 900, "fail_ago": 5}]
top = health.headline({"sources": srcs})
check("...at the top of Health: %s" % top.get("text", top), "Your calendars: no answer" in json.dumps(top))
for gb, lv in ((5.0, None), (0.3, "warn"), (0.05, "fail")):
    s = json.dumps(health.headline({"disk_free_gb": gb}))
    check("%.2f GB left on the card: %s" % (gb, lv or "nothing to say"), ("SD card nearly full" in s) == bool(lv) and (not lv or '"%s"' % lv in s))

# ------------------------------------------------------------------ the first page after a start
a = appmod.App.__new__(appmod.App)
gate = threading.Event()
a.ctx = NS(http=net.Http(), tvsync=NS(favs=[]), clock=NS(now=lambda: (gate.wait(5), __import__("datetime").datetime.now())[1]), events=NS(lock=threading.Lock(), _comps={}))
a.boards = []
t0 = time.monotonic()
got = a.recordable()
check("games to record, asked for before ESPN has answered: an empty list at once", got == [] and time.monotonic() - t0 < 0.3)
job = a._recordable_job
a.recordable()
check("...one job looks for them, however often the page asks", a._recordable_job is job)
gate.set()
check("...and then they're there", until(lambda: getattr(a, "_recordable", None) is not None))

# ------------------------------------------------------------------ a game that was stopped


def status(name, state, completed=False):
    side = lambda t, ha: {"homeAway": ha, "score": "1", "team": {"id": t, "abbreviation": t, "displayName": t}}  # noqa: E731
    return parse_scoreboard({"events": [{"id": "1", "date": "2026-12-20T15:00Z", "competitions": [{
        "date": "2026-12-20T15:00Z", "competitors": [side("A", "home"), side("B", "away")],
        "status": {"type": {"name": "STATUS_" + name, "description": name.title(), "shortDetail": name.title(), "state": state, "completed": completed}}}]}]}).games[0].called_off


check("abandoned, postponed, suspended and cancelled aren't results",
      all(status(n, "post") for n in ("ABANDONED", "POSTPONED", "SUSPENDED", "CANCELED")) and status("POSTPONED", "post", True))
check("...full time is, and a delay is still on", not status("FULL_TIME", "post", True) and not status("RAIN_DELAY", "in"))

# ------------------------------------------------------------------ the licence server's side
membership.PATH = os.path.join(tmp, "premium_status.json")
licence.key, licence.server = (lambda: "k" * 40), (lambda cfg: URL)
BODY["b"] = json.dumps({"error": "unchecked", "message": "It's a fault at our end"}).encode()
STATUS["code"] = 503
membership.note(200)
try:
    licence.latest({})
    said = ""
except licence.LicenceError as e:
    said = str(e)
check("the server can't check memberships: said in its own words, and never 'paused'", said == "It's a fault at our end" and not membership.paused())
STATUS["code"] = 200
BODY["b"] = json.dumps({"version": "1", "url": "x", "sha256": "y", "owner_note": "The licence server's Patreon sign-in needs you"}).encode()
licence.latest({})
check("something for the person who runs it: on their own board's Health", "needs you" in membership.health()["owner_note"])
BODY["b"] = json.dumps({"version": "1", "url": "x", "sha256": "y"}).encode()
licence.latest({})
check("...gone once it's put right", membership.health()["owner_note"] == "")

# ------------------------------------------------------------------ odds and ends
check("deleting from the Almanac, and importing into it, ask for the code", {"/api/almanac/forget", "/api/almanac/import"} <= set(NEEDS_CODE))
root = os.path.join(tmp, "board")
os.makedirs(os.path.join(root, "premium.old"))
bootguard._clear_pack(root, keep_old=True)
kept = os.path.isdir(os.path.join(root, "premium.old"))
bootguard._clear_pack(root)
check("putting the old pack back failed: its copy isn't thrown away", kept and not os.path.isdir(os.path.join(root, "premium.old")))

site.shutdown()
print("All good." if good else "PROBLEMS")
sys.exit(0 if good else 1)
