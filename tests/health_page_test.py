#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Health (control-page redesign step 4) and the fixes that came with it: the headline says why and what the board
does meanwhile for every kind of problem; the status lamp in every masthead (via /api/status); Updates inside
Health (/update lands there, the updater's steps can be read while it runs); the log download; the Gallery's
frames at the panel's own size; and Home's real crests, served only for clubs the board knows.

    python3 tests/health_page_test.py
"""
import http.client
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from scoreboard import premium as _premium  # noqa: E402
from scoreboard import health, home, updater  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import Team  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ------------------------------------------------------------------ the headline: what, and why
base = {"sources": [], "events": {}, "smooth": {}, "throttled": {"now": [], "since_boot": []}, "boot": {}}
h = health.headline(dict(base))
check("all good says so, and why", h["text"] == "All good" and h["level"] == "ok" and "answered recently" in h["why"])
quiet = dict(base, sources=[{"name": "ESPN scores", "short": "ESPN", "host": "site.api.espn.com", "state": "fail",
                             "ok_ago": 400, "fail_ago": 5}])
h = health.headline(quiet)
check("ESPN quiet: %r" % h["text"], h["text"] == "ESPN: no answer for 6 min" and h["level"] == "fail")
check("...why: what it means and what the board does meanwhile", "keeps showing what it last had" in h["why"] and
      "keeps asking" in h["why"])
h = health.headline(dict(base, temp_c=72))
check("Pi warm: %r, %s" % (h["text"], h["why"][:40]), h["text"] == "Pi warm (72°C)" and "80°C" in h["why"])
h = health.headline(dict(quiet, temp_c=72, config_error="bad indent"))
check("several things: the worst first, each with its own why", h["items"][0]["text"] == "config.yaml has a problem"
      and h["why"] == h["items"][0]["why"] and all(i["why"] for i in h["items"]) and len(h["items"]) == 3)
h = health.headline(dict(base, throttled={"now": ["under-voltage"], "since_boot": []}))
check("power: says what fixes it", "power supply" in h["why"])

# ------------------------------------------------------------------ the updater can be watched
seen = []
ok, steps = updater.install(b"not a zip", "/nonexistent/config.yaml", steps=seen)
check("install(steps=...) reports into the list it's given (or says what's wrong)", not ok and steps)

# ------------------------------------------------------------------ a real preview board
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
shutil.copy(os.path.join(ROOT, "config.starter.yaml"), cfg)
with open(cfg, "a") as f:
    f.write("dataDir: %s\n" % os.path.join(tmp, "data"))
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]; s.close()
from scoreboard import pin  # noqa: E402
KNOWN = "sb_session=" + pin.Gate(os.path.join(tmp, "data")).new_session()      # a phone that has typed the code (panelcode_test.py)
app = App(cfg, preview=True)
app.cfg.setdefault("webUI", {})["port"] = PORT
fetched = []


def source(url, league="", abbr="", team_id=""):
    fetched.append(url)
    return Image.new("RGBA", (200, 260), (15, 127, 60, 255)) if abbr == "NOR" else None


app.ctx.logos.source = source
app.start_web()


def req(method, path, body=None, headers=None):
    for _ in range(60):
        try:
            c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=15)
            c.request(method, path, body, headers or {})
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        except OSError:
            time.sleep(0.25)
    raise SystemExit("the board never answered")


st, _h, body = req("GET", "/api/status")
lamp = json.loads(body).get("health") or {}
check("/api/status carries the status lamp (%s)" % lamp, st == 200 and lamp.get("level") in ("ok", "warn", "fail"))
t0 = time.time()
for _ in range(5):
    req("GET", "/api/status")
check("...worked out at most every 15 s, so status stays quick (%.2f s for 5)" % (time.time() - t0), time.time() - t0 < 3)
st, _h, body = req("GET", "/api/health")
j = json.loads(body)
check("/api/health's headline has a why", st == 200 and j["headline"].get("why"))
st, hd, _b = req("GET", "/update")
check("/update (old links) opens Health's Updates", st == 302 and hd.get("Location") == "/health#update")
st, _h, body = req("GET", "/api/update/progress")
p = json.loads(body)
check("/api/update/progress answers (not busy now)", st == 200 and p["busy"] is False and isinstance(p["steps"], list))
st, _h, body = req("POST", "/api/update", b"not a zip", {"Content-Type": "application/zip", "Content-Length": "9", "Cookie": KNOWN})
r = json.loads(body)
p = json.loads(req("GET", "/api/update/progress")[2])
check("a bad zip: nothing installed, it says why, and progress shows the same steps", st == 200 and not r["ok"] and
      p["steps"] == r["steps"] and "zip" in r["steps"][0])
st, hd, body = req("GET", "/log.txt")
check("the log downloads as a text file", st == 200 and "attachment" in hd.get("Content-Disposition", "") and
      body.startswith(b"Scoreboard "))
st, _h, body = req("GET", "/health")
check("Health: the headline is the title, with Updates and What's new inside",
      st == 200 and b'<h1 id="hl">' in body and b'id="update"' in body and b'id="new"' in body and b"Install" in body)
pages = ["/", "/settings", "/setup"] + (["/almanac"] if _premium.installed() else []) + ["/colours", "/crests", "/gallery", "/health", "/guide"]
miss = [pg for pg in pages if b'id="stat" href="/health"' not in req("GET", pg)[2]]
check("the status lamp is in every page's masthead%s" % (": not on " + ", ".join(miss) if miss else ""), not miss)
stale = [pg for pg in pages if b'href="/update' in req("GET", pg)[2]]
check("nothing links to the old Update page%s" % (": " + ", ".join(stale) if stale else ""), not stale)

# the Gallery, at the panel's own size
app.gallery.note("clock|Clock", "Clock", "clock", 0, 0, Image.new("RGB", (app.display.width, app.display.height), (9, 9, 9)))
st, _h, body = req("GET", "/api/gallery.png?s=1&k=0&key=" + "clock%7CClock")
im = Image.open(io.BytesIO(body)) if st == 200 else None
check("gallery frames come at the panel's own size for drawing as dots (%s)" % str(im.size if im else st),
      im is not None and im.size == (app.display.width, app.display.height))
st, _h, body = req("GET", "/api/gallery.png?k=0&key=" + "clock%7CClock")
check("...and still 4x by default", st == 200 and Image.open(io.BytesIO(body)).size[0] == app.display.width * 4)

# Home's crests: only for clubs the board knows; never an address from the phone
t = home._team(Team(id="NOR", abbr="NOR", name="Northampton Saints", logo="https://a.espncdn.com/x/nor.png"), True, "prem")
st, hd, body = req("GET", t["crest"])
im = Image.open(io.BytesIO(body)) if st == 200 else None
check("a club on Home's card gets its crest: a 96 px PNG (%s)" % str(im.size if im else st),
      im is not None and im.size == (96, 96) and im.mode == "RGBA" and "max-age" in hd.get("Cache-Control", ""))
n = len(fetched)
st, _h, _b = req("GET", "/api/teamcrest.png?k=" + "prem%7CEVIL%7C1")
check("a club the board doesn't know: 404, and nothing fetched", st == 404 and len(fetched) == n)
st, _h, _b = req("GET", "/api/teamcrest.png?k=" + "https://evil.example/x.png")
check("an address instead of a club: 404, nothing fetched", st == 404 and len(fetched) == n)
t2 = home._team(Team(id="BAT", abbr="BAT", name="Bath", logo=""), False, "prem")
st, _h, _b = req("GET", t2["crest"])
check("a club with no crest: 404, so the card shows its letter", st == 404)

# ------------------------------------------------------------------ Get support info (18 Nov 2026)
import logging  # noqa: E402
from scoreboard import support  # noqa: E402
for b in app.cfg.get("boards") or []:
    if isinstance(b, dict) and b.get("type") == "fpl":
        b["teamId"] = 7654321
    if isinstance(b, dict) and b.get("type") == "weather":
        b["label"], b["latitude"], b["longitude"] = "Ambridge", 51.2345, 1.2345
if health.BUFFER not in logging.getLogger().handlers:   # main.py does this on the Pi
    logging.getLogger().addHandler(health.BUFFER)
logging.getLogger("scoreboard.test").warning("fetch for sam@example.com from 192.168.1.40 at 51.2345,1.2345 "
                                             "with github_pat_11ABCDEFGHIJKLMNOPQRSTUVWXYZ012345 for 7654321 "
                                             "in Ambridge, /home/sam/pi-scoreboard; Saints 24-17")
st, _h, body = req("GET", "/api/support")
txt = json.loads(body).get("text", "") if st == 200 else ""
check("/api/support: one paste with the version, the Pi, data sources and the log",
      st == 200 and "Board %s" % health.version() in txt and "== Data sources" in txt and "== Recent log" in txt)
check("...the email, IP, coordinates, token, FPL ID, place and user name taken out",
      "[email]" in txt and "[ip]" in txt and not any(w in txt for w in ("sam@example.com", "192.168.1.40", "51.2345", "1.2345", "github_pat_", "7654321",
                                 "Ambridge", "/home/sam")))
check("...what helps stays (team names and scores)", "Saints 24-17" in txt)
check(".private-words lines can have a label: 'town: Ambridge' hides Ambridge",
      support._word("town: Ambridge") == "Ambridge" and support._word("Ambridge") == "Ambridge")
check("...the same scrubbing as the module's own", support.scrub("ip 10.0.0.7 pin: 4321") == "ip [ip] pin: [hidden]")
st, _h, body = req("GET", "/health")
check("Health has the Get support info button", b'id="supb"' in body and b"/api/support" in body)

print("\nALL GOOD" if good else "\nSOMETHING FAILED")
sys.exit(0 if good else 1)
