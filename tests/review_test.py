#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The code review of 16 Nov 2026: nothing the board reads may stop it, freeze it or make it spin.

1.  Damaged saved files (a power cut, a worn card): the board still starts, with every file in
    data/ empty, zeroed, garbage or readable-but-wrong; a damaged Almanac is kept aside.
2.  A scene that fails while a frame is being drawn is left out; the next one plays.
3.  Your game is on but there's nothing to show for it: the rotation carries on (the loop used to
    go round flat out, drawing nothing); and a pass that draws nothing never runs flat out.
4.  One game ESPN sends that can't be read is left out; the others are still read.
5.  One competition whose reading fails doesn't hold up the others; it's tried again later.
6.  The live events thread is started again if it ever stops.
7.  "Not found" for one address doesn't count as the whole site being down.
8.  An update cut off half-way (a power cut while the files are copied) is put back at the next start.
9.  The control page ignores changes sent from another website.
10. A cup tie won on penalties is a win; ESPN's older words for a failed two-point try.
11. A config.yaml that can't be read at start-up: the last good settings, and Health says so.
12. ESPN's answers are kept without the parts the board never reads, and for 45 minutes, not 6 hours.
13. One game in two of ESPN's lists, one behind the other: the freshest reading stands.
14. The display never waits for ESPN: an answer that's due is served as held and fetched in the background.
15. The small per-game memories are trimmed; saving settings doesn't touch the running board.
16. NO INTERNET; ESPN early warning; backup and restore.
17. The penalty shoot-out: its kicks aren't goals, and the card shows them one by one.

    python3 tests/review_test.py
"""
import io
import json
import os
import sys
import tempfile
import threading
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import logging  # noqa: E402

logging.disable(logging.CRITICAL)

from PIL import Image  # noqa: E402

from scoreboard import bootguard, events as evmod, net, ussports  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import Game, Team, parse_scoreboard  # noqa: E402
from scoreboard.scenes import Scene, Static  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %(data)s
webUI: {enabled: false}
watchdog: false
sportsDefaults:
  favoriteTeams: [Northampton Saints]
  favoriteSticky: true
almanac: {catchUpDays: 0}
boards:
  - {type: clock, style: nextUp}
  - {type: league, league: prem, standings: {enabled: true}}
  - {type: league, league: epl}
  - {type: text, text: "Hello|there", style: static}
"""


def build(folder, extra=""):
    path = os.path.join(folder, "config.yaml")
    with open(path, "w", encoding="utf-8") as f:
        f.write(CONFIG % {"data": os.path.join(folder, "data")} + extra)
    app = App(path, preview=True)
    app.ctx.http.override = lambda key: None           # offline: no answers at all
    app.ctx.recorder.enabled = False
    return app


def close(app):
    for fn in (app.ctx.flight.close, getattr(getattr(app.ctx.almanac, "db", None), "close", lambda: None)):
        try:
            fn()
        except Exception:
            pass


# ---------------------------------------------------------------- 1. damaged saved files
JSON_FILES = ["tvsync.json", "tvsync_history.json", "livetable.json", "profile.json", "recording.json",
              "whileout.json", "results.json", "pulse.json", "kits_seen.json", "leagues_seen.json",
              "crest_styles.json", "crests_seen.json", "spoiler.json", "party.json", "table_before.json",
              "whatsnew.json", "health.json", "sessions.json", "boot.json", "update_pending.json",
              "http_cache/_slowdown.json"]
KEYS = ["source", "custom", "shift", "pausedAt", "delays", "everything", "last", "taps", "marked", "v", "base",
        "rounds", "checks", "profile", "until", "sched", "phones", "log", "morning", "finals", "games", "teams",
        "days", "step", "until_wall", "hits", "asked", "seen", "game", "starts", "version", "league", "abbr", "id",
        "url", "name", "drawn", "at", "t", "restarts"]
WRONG = [None, 5, -1e18, "abc", [], {}, [1, "a", None], {"a": []}, True, [[]], {"x": {"y": 1}}, "9" * 40, 1e308]
VARIANTS = {"empty": b"", "zeros": b"\x00" * 512, "garbage": bytes((i * 37 + 11) % 256 for i in range(300)),
            "cut short": b'{"source": "stream", "delays": {"str', "a list": b"[]", "null": b"null", "text": b'"x"',
            "a number": b"12", "a list of junk": b'[1, "a", null, {"a": []}]',
            "very deep": ("[" * 3000 + "]" * 3000).encode()}
for i in range(len(WRONG)):
    VARIANTS["wrong values %d" % i] = json.dumps({k: WRONG[(i + j) % len(WRONG)] for j, k in enumerate(KEYS)}).encode()
    VARIANTS["wrong rows %d" % i] = json.dumps({r: {k: WRONG[(i + j * 3) % len(WRONG)] for j, k in enumerate(KEYS)}
                                                for r in ("1", "prem", "stream|prem", "5001")}).encode()
failed = []
for name, blob in VARIANTS.items():
    tmp = tempfile.mkdtemp(prefix="sbreview_")
    for rel in JSON_FILES:
        p = os.path.join(tmp, "data", rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(blob)
    try:
        app = build(tmp)
        app.ctx.tvsync.active_for
        app._apply_profile()
        if PACK:
            app.ctx.whileout.morning_due()
            app.ctx.livetables._save()
        app.ctx.results.save(force=True)
        for b in app.boards:
            b.safe_scenes()
        from scoreboard import health
        health.report(app)
        close(app)
    except Exception as e:
        import traceback
        failed.append("%s: %s: %s @ %s" % (name, type(e).__name__, e, traceback.extract_tb(e.__traceback__)[-1][:3]))
check("the board starts with every saved file damaged, %d ways%s" % (len(VARIANTS), "" if not failed else
                                                                     " - NOT: " + "; ".join(failed[:4])), not failed)

if PACK:  # (premium)
    for what, blob in (("zeros", b"\x00" * 8192), ("garbage", bytes((i * 91 + 7) % 256 for i in range(5000))),
                       ("cut short", b"SQLite format 3\x00" + b"\x10\x00\x01\x01" * 40)):
        tmp = tempfile.mkdtemp(prefix="sbreview_")
        os.makedirs(os.path.join(tmp, "data"))
        for db in ("almanac.db", "flight.db"):
            with open(os.path.join(tmp, "data", db), "wb") as f:
                f.write(blob)
        try:
            app = build(tmp)
            app.ctx.almanac.catch_up()
            tok = app.ctx.flight.begin("rotation", "clock", "", "")
            app.ctx.flight.end(tok)
            app.ctx.flight.close()
            aside = [f for f in os.listdir(os.path.join(tmp, "data")) if f.startswith("almanac.db.damaged-")]
            check("a damaged Almanac (%s): the board starts, the file is kept aside and Health says so" % what,
                  bool(app.ctx.almanac.problem) and len(aside) == 1)
            close(app)
        except Exception as e:
            check("a damaged Almanac (%s): the board starts - NOT: %s: %s" % (what, type(e).__name__, e), False)

# ---------------------------------------------------------------- 2. a scene that fails while drawing
tmp = tempfile.mkdtemp(prefix="sbreview_")
app = build(tmp)
app._watchdog = app._watcher = object()       # (no threads here)
shown = []
real_show = app.display.show
app.display.show = lambda img: (shown.append(img), real_show(img))[1]


class Bad(Scene):
    def frames(self, w, h):
        raise TypeError("type NoneType doesn't define __round__ method")      # (the weather service's missing temperature)
        yield


class BadLater(Scene):
    def frames(self, w, h):
        yield Image.new("RGB", (w, h)), 0.01
        raise ValueError("second frame")


ok_img = Image.new("RGB", (128, 32), (9, 9, 9))
try:
    app.play([Bad(), BadLater(), Static(ok_img, 0.01)])
    check("a scene that can't be drawn is left out and the next plays (2 left out, 2 frames shown)",
          len(shown) == 2 and getattr(app, "problem_count", 0) == 2)
except Exception as e:
    check("a scene that can't be drawn is left out - NOT: it ended the board: %s: %s" % (type(e).__name__, e), False)
from scoreboard import health  # noqa: E402
rep = health.report(app)
check("Health says part of the board couldn't be drawn",
      rep["left_out"]["hour"] == 2 and any("couldn't be drawn" in str(i) for i in rep["headline"].get("items", [rep["headline"]])))

# ---------------------------------------------------------------- 3. your game is on, nothing to show for it
played = []
app.play = lambda scenes, transition=False, why=None: played.append(why[0] if why else "")
app._sticky = lambda: []
app._fav_playing = lambda: True
app._match_day_due = lambda: False
t0 = time.monotonic()
app._pass()
check("your game on with nothing to show for it: the rotation carries on, and another go in half a minute",
      "rotation" in played and getattr(app, "_live_retry", 0) > t0 + 20)

passes = []
app._pass = lambda: passes.append(1)
app.longrun = object()
t = threading.Thread(target=app.run_forever, daemon=True)
t.start()
time.sleep(1.3)
app.stopping = True
app.wake.set()
t.join(3)
check("a pass that draws nothing never runs flat out (%d passes in 1.3 s)" % len(passes), 1 <= len(passes) <= 3)
app.stopping = False
app.wake.clear()

# ---------------------------------------------------------------- 4. one game ESPN sends that can't be read


def comp(home, away, hs, as_, state="in"):
    def side(name, score, ha):
        return {"homeAway": ha, "score": score, "team": {"id": name, "abbreviation": name[:3].upper(), "displayName": name}}
    return {"competitors": [side(home, hs, "home"), side(away, as_, "away")], "date": "2026-11-16T15:00Z",
            "status": {"displayClock": "12'", "period": 1, "type": {"state": state, "shortDetail": "12'"}}}


sb = parse_scoreboard({"leagues": "nonsense", "events": [
    {"id": "1", "competitions": "not a list of games"},
    {"id": "2", "competitions": [comp("Saints", "Bath", "7", "3")]},
    "junk", None, 5,
    {"id": "3", "competitions": [dict(comp("Sale", "Quins", 10, {"value": 3.0, "displayValue": "3"}), details="x")]},
    {"id": "4", "competitions": [{"competitors": [{"team": True}, {"team": {"abbreviation": 5, "displayName": ["x"]}}],
                                  "status": {"type": {"state": "in"}}}]},
]})
ids = [g.id for g in sb.games]
check("one odd game in ESPN's list is left out, the others are read (%s)" % ids, "2" in ids and "3" in ids and "1" not in ids)
check("names and scores are always text, whatever ESPN sent",
      all(isinstance(x, str) for g in sb.games for t_ in (g.home, g.away) for x in (t_.id, t_.abbr, t_.name, t_.score, t_.color)))
check("a score sent as {value, displayValue} is read", next(g for g in sb.games if g.id == "3").away.score == "3")
check("no answer, or one that isn't a list of games: no games, no error",
      parse_scoreboard(None).games == [] and parse_scoreboard(["x"]).games == [] and parse_scoreboard({"events": 5}).games == [])

# ---------------------------------------------------------------- 5. one competition's reading fails
ev = app.ctx.events
ev.reset_watch()
from scoreboard.leagues import LEAGUES  # noqa: E402
ev.watch("prem", LEAGUES["prem"], "board")
ev.watch("epl", LEAGUES["epl"], "board")
read = []


def poll_league(key, lg):
    read.append(key)
    if key == "prem":
        raise AttributeError("'int' object has no attribute 'lower'")
    with ev.lock:
        ev._comps[key]["next"] = time.monotonic() + 600


ev.poll_league = poll_league
try:
    ev.poll()
    again = ev._comps["prem"]["next"] - time.monotonic()
    check("a competition whose reading fails doesn't stop the others being read, and is tried again in %d s" % evmod.RETRY,
          read == ["prem", "epl"] and evmod.RETRY - 2 < again <= evmod.RETRY)
except Exception as e:
    check("a competition whose reading fails doesn't stop the others - NOT: %s" % e, False)

# ---------------------------------------------------------------- 6. the live events thread
dead = threading.Thread(target=lambda: None)
dead.start()
dead.join()
app._watcher = dead
app.ctx.events.poll = lambda force=False: (_ for _ in ()).throw(RuntimeError("boom"))     # every round fails
if PACK:
    app.ctx.almanac.prune = lambda: (_ for _ in ()).throw(RuntimeError("the card is full"))
wd = health.Watchdog(app)
wd._poller()
time.sleep(0.3)
alive = isinstance(app._watcher, threading.Thread) and app._watcher.is_alive()
check("the live events thread is started again if it has stopped, and failures inside it don't end it", alive
      and getattr(app, "poller_beat", 0) > 0)
app.stopping = True
close(app)

# ---------------------------------------------------------------- 7. "not found" isn't "the site is down"


class Resp:
    def __init__(self, code, body=None):
        self.status_code, self._body, self.headers, self.content = code, body, {}, b"{}"

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            e = requests.exceptions.HTTPError("%d" % self.status_code)
            e.response = self
            raise e

    def json(self):
        return self._body


class Session:
    def __init__(self):
        self.asked = []
        self.headers = {}

    def get(self, url, params=None, headers=None, timeout=None):
        self.asked.append(url)
        if "missing" in url:
            return Resp(404)
        if "broken" in url:
            return Resp(500)
        return Resp(200, {"ok": True, "n": len(self.asked)})


h = net.Http()
h.session = Session()
a = h.get_json("https://x.test/missing", ttl=5)
b = h.get_json("https://x.test/scores", ttl=5)
check("a 404 for one address: the site's other answers are still fetched", a is None and b == {"ok": True, "n": 2})
h.get_json("https://x.test/missing", ttl=5)
check("...and that address isn't asked again straight away", h.session.asked.count("https://x.test/missing") == 1)
c = h.get_json("https://x.test/broken", ttl=5)
d = h.get_json("https://x.test/other", ttl=5)
check("a 500 for one address is about that address too (25 Dec 2026)", c is None and d is not None)
for n in range(3):
    h.get_json("https://x.test/broken%d" % n, ttl=5)
e = h.get_json("https://x.test/another", ttl=5)
check("...and three of them in a row is the site in trouble: it's left alone for 20 s", e is None
      and "https://x.test/another" not in h.session.asked)

# ---------------------------------------------------------------- 8. an update cut off half-way
root = tempfile.mkdtemp(prefix="sbreview_")
os.makedirs(os.path.join(root, "data"))
os.makedirs(os.path.join(root, "scoreboard"))
for rel, text in (("VERSION", "1.0"), ("scoreboard/app.py", "old"), ("config.yaml", "old settings")):
    with open(os.path.join(root, rel), "w") as f:
        f.write(text)
backup = os.path.join(root, "data", "code-1.0.zip")
with zipfile.ZipFile(backup, "w") as zf:
    zf.writestr("VERSION", "1.0")
    zf.writestr("scoreboard/app.py", "old")
with open(os.path.join(root, "config.yaml.pre-update"), "w") as f:
    f.write("old settings")
bootguard.note_update("2.0", backup, os.path.join(root, "config.yaml"), os.path.join(root, "config.yaml.pre-update"),
                      root, installing=True)
with open(os.path.join(root, "scoreboard", "app.py"), "w") as f:      # ...the power goes after one file
    f.write("new")
with open(os.path.join(root, "config.yaml"), "w") as f:
    f.write("half-updated settings")
msg = bootguard.starting(root)
check("an update cut off while its files were being copied is put back at the next start",
      bool(msg) and "cut off" in msg and open(os.path.join(root, "scoreboard", "app.py")).read() == "old"
      and open(os.path.join(root, "config.yaml")).read() == "old settings"
      and not os.path.exists(os.path.join(root, "data", "update_pending.json")))
check("...and Health has the story", "cut off" in ((bootguard.info(root).get("restored") or {}).get("text") or ""))
bootguard.note_update("1.0", backup, os.path.join(root, "config.yaml"), os.path.join(root, "config.yaml.pre-update"), root)
check("a finished update is watched as before (no restore at its first start)", bootguard.starting(root) is None)
for blob in ("[]", "5", '"x"', '{"starts": "many"}', '{"version": 5, "backup": []}', ""):
    for fn in ("boot.json", "update_pending.json"):
        with open(os.path.join(root, "data", fn), "w") as f:
            f.write(blob)
    try:
        bootguard.starting(root)
        bootguard.stopped(root)
        bootguard.healthy(root)
        bootguard.info(root)
        bad = None
    except Exception as e:
        bad = e
        break
check("a damaged update note never stops the board starting%s" % ("" if bad is None else " - NOT: %r" % bad), bad is None)

# ---------------------------------------------------------------- 9. changes sent from another website
import socket  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402

tmp = tempfile.mkdtemp(prefix="sbreview_")
app = build(tmp)
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
from scoreboard import web  # noqa: E402
threading.Thread(target=web.serve, args=(app, port), daemon=True).start()
for _ in range(50):
    try:
        socket.create_connection(("127.0.0.1", port), 0.2).close()
        break
    except OSError:
        time.sleep(0.1)


def post(origin=None):
    req = urllib.request.Request("http://127.0.0.1:%d/api/message" % port, data=json.dumps({"text": "hi"}).encode(),
                                 method="POST")
    if origin:
        req.add_header("Origin", origin)
    try:
        return urllib.request.urlopen(req, timeout=5).status
    except urllib.error.HTTPError as e:
        return e.code


check("the control page's own buttons work (same address)", post("http://127.0.0.1:%d" % port) == 200)
check("a Shortcut (no Origin) works", post() == 200)
app._message = None
check("a change sent by another website is refused", post("https://evil.example") == 403 and app._message is None)
check("...and so is one from a page with no address of its own", post("null") == 403)


def asked_as(host, method="GET", path="/api/health"):
    data = json.dumps({"text": "rebound"}).encode() if method == "POST" else None
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data, method=method)
    req.add_header("Host", host)
    if method == "POST":
        req.add_header("Origin", "http://" + host)
    try:
        return urllib.request.urlopen(req, timeout=5).status
    except urllib.error.HTTPError as e:
        return e.code


app._message = None
evil = "rebind.attacker.example:%d" % port
check("a website's own name pointed at the board (DNS rebinding) can't change it, even with a matching Origin",
      asked_as(evil, "POST", "/api/message") == 403 and app._message is None)
check("...or read its log, backup or Health", all(asked_as(evil, "GET", p) == 403
                                                    for p in ("/log.txt", "/backup.zip", "/api/health")))
check("the board's own names still work (IP, raspberrypi, raspberrypi.local, a Tailscale name, IPv6)",
      all(web.local_host(h) for h in ("192.168.1.20", "192.168.1.20:8080", "raspberrypi", "raspberrypi.local:80",
                                      "scoreboard.tail1234.ts.net", "[::1]:80", "localhost:8000", "")))
check("...and a name listed in webUI: allowOrigins", web.local_host("board.example.com", ["board.example.com"])
      and web.local_host("board.example.com:8443", ["https://board.example.com:8443"])
      and not web.local_host("board.example.com"))
app.stopping = True
close(app)

# ---------------------------------------------------------------- 10. a shootout win; a failed two-point try
tmp = tempfile.mkdtemp(prefix="sbreview_")
app = build(tmp)
cel = app.ctx.celebrations
cel.enabled = cel.wins = True


def game(gid, hs, as_, hw, aw):
    return Game(id=gid, start=None, state="post", detail="FT-Pens", clock="", period=2, completed=True,
                home=Team(id="1", abbr="MUN", name="Manchester United", score=hs, winner=hw),
                away=Team(id="2", abbr="ARS", name="Arsenal", score=as_, winner=aw))


cel.finished(game("p1", "1", "1", True, False), "facup", "soccer", True, True)
n1 = len(cel.queue)
cel.finished(game("p2", "1", "1", False, True), "facup", "soccer", True, True)
cel.finished(game("p3", "1", "1", False, False), "facup", "soccer", True, True)
check("a cup tie won on penalties (1-1, your team the winner) is celebrated; lost or drawn isn't",
      n1 == 1 and len(cel.queue) == 1)
check("ESPN's older words for a failed two-point try",
      ussports.pat_result("Dalton Kincaid 5 Yd pass from Josh Allen (Pass failed)") == "2pt_failed"
      and ussports.pat_result("James Cook 1 Yd Run (Tyler Bass Kick)") == "good")
app.stopping = True
close(app)

# ---------------------------------------------------------------- 11. a config.yaml that can't be read
tmp = tempfile.mkdtemp(prefix="sbreview_")
app = build(tmp)                                   # a good start: the settings are kept as "last good"
n_boards = len(app.boards)
app.stopping = True
close(app)
cfg_path = os.path.join(tmp, "config.yaml")
good_text = open(cfg_path, encoding="utf-8").read()
check("settings that load are kept as the last good ones", os.path.exists(os.path.join(tmp, "data", "config.last-good.yaml")))
for what, text in (("a slip while editing", good_text.replace("boards:", "boards: [oops")), ("an empty file", ""),
                   ("zeros", "\x00" * 200), ("not settings at all", "- just\n- a list\n")):
    with open(cfg_path, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        app = App(cfg_path, preview=True)
        okay = len(app.boards) == n_boards and bool(app.config_error)
        app.stopping = True
        close(app)
    except Exception as e:
        okay = False
        what += " - NOT: %s: %s" % (type(e).__name__, str(e)[:80])
    check("config.yaml unreadable at start-up (%s): the board starts with the last good settings and says so" % what, okay)
with open(cfg_path, "w", encoding="utf-8") as f:
    f.write(good_text + "  - {type: nonsense}\n  - {type: league, league: no-such-league}\n")
try:
    app = App(cfg_path, preview=True)
    check("a board that can't be made is left out at start-up, the rest start, and Health says which",
          len(app.boards) >= n_boards and "left out" in app.config_error)
    from scoreboard.app import build_boards
    try:
        build_boards(app.cfg, app.ctx)
        strict = False
    except Exception:
        strict = True
    check("...but saving such settings from the control page, or an update's test start, still refuses them", strict)
    app.stopping = True
    close(app)
except Exception as e:
    check("a board that can't be made is left out at start-up - NOT: %s: %s" % (type(e).__name__, e), False)

# ---------------------------------------------------------------- 12. ESPN's answers without what's never read
import copy  # noqa: E402

import demo  # noqa: E402
import matchday_demo as mdemo  # noqa: E402
from scoreboard import slim  # noqa: E402
from scoreboard.espn import ESPN  # noqa: E402
from scoreboard.net import Http  # noqa: E402

page = copy.deepcopy(mdemo.SUMMARY)
page.update({"drives": {"previous": [{"plays": [{"text": "x" * 50}] * 400}]}, "news": {"articles": [{"h": "y" * 80}] * 60},
             "winprobability": [{"homeWinPercentage": 0.5}] * 900, "videos": [{"v": "z" * 200}] * 40,
             "commentary": [{"text": "c" * 90}] * 300})
for r in page.get("rosters") or []:
    for pl in r.get("roster") or []:
        pl["stats"] = [{"name": "n", "value": 1}] * 60
        pl.setdefault("athlete", {}).update({"links": [{"href": "l" * 60}] * 5, "jerseyImages": [{"href": "j" * 80}] * 4})
lists = copy.deepcopy(demo.PREM)
for e in lists.get("events") or []:
    e["links"] = [{"href": "l" * 70}] * 6
    for c in e.get("competitions") or []:
        c["highlights"], c["headlines"] = [{"t": "h" * 300}] * 12, [{"t": "h" * 300}] * 12
        for side in c.get("competitors") or []:
            side["leaders"] = [{"leaders": [{"athlete": {"n": "a" * 200}}] * 5}] * 4


class _Clock:
    def now(self):
        from datetime import datetime, timezone
        return datetime(2026, 10, 27, 15, 30, tzinfo=timezone.utc)

    def local(self, d):
        return d


def read(slimmed):
    h = Http()
    h.override = lambda key: copy.deepcopy(page if "/summary" in key else lists)
    h.slim = slim.answer if slimmed else None
    e = ESPN(h, _Clock())
    lg = LEAGUES["prem"]
    summ = e.summary(lg, "1")
    sb = e.scoreboard(lg)
    held = sum(len(json.dumps(v[1], default=str)) for v in h._cache.values())
    return summ, [(g.id, g.state, g.home.abbr, g.home.score, g.away.score, g.clock, g.plays, g.home.stats, g.note) for g in sb.games], held


s1, g1, kb1 = read(True)
s0, g0, kb0 = read(False)
check("a match page and a list of scores read exactly the same without the parts nobody reads", s1 == s0 and g1 == g0 and bool(g1))
check("...and take much less room (%d KB instead of %d KB)" % (kb1 // 1024, kb0 // 1024), kb1 < kb0 * 0.5)
h = Http()
h.override = lambda key: {"daily": {"time": ["2026-11-16"]}, "news": [1, 2], "drives": 5}
h.slim = slim.answer
check("answers that aren't ESPN's are left alone", h.get_json("https://api.met.no/weatherapi/locationforecast/2.0/complete") ==
      {"daily": {"time": ["2026-11-16"]}, "news": [1, 2], "drives": 5})
check("an answer nobody has asked for in 45 minutes is dropped from memory (it was 6 hours)", net.IDLE_KEEP == 45 * 60)

# ---------------------------------------------------------------- 13. one game, two lists: the freshest reading stands
from scoreboard.freshest import Freshest  # noqa: E402


def nfl(hs, as_, period, clock, state="in"):
    return Game(id="77", start=None, state=state, detail="Final" if state == "post" else "%s - %d" % (clock, period),
                clock=clock, period=period, completed=state == "post",
                home=Team(id="1", abbr="NYJ", name="New York Jets", score=str(hs)),
                away=Team(id="2", abbr="BUF", name="Buffalo Bills", score=str(as_)))


_fr = Freshest()
_a = nfl(9, 17, 3, "8:02")
_fr.apply([_a], LEAGUES["nfl"])
_b = nfl(9, 10, 3, "8:07")
_fr.apply([_b], LEAGUES["nfl"])
check("every board (no TV Sync): the slower list's 9-10 after 9-17 shows 9-17", (_b.home.score, _b.away.score) == ("9", "17"))
for delay, fav in ((0, []), (0, ["Buffalo Bills"]), (30, ["Buffalo Bills"])) if PACK else ():
    from scoreboard import tvsync as tvmod
    tvx = tvmod.TVSync(tempfile.mkdtemp())
    tvx.set_favourites(fav)
    if delay:
        tvx.set("stream", delay)
    real_mono, real_time = time.monotonic, time.time
    now = [1000.0]
    tvmod.time.monotonic = lambda: now[0]
    tvmod.time.time = lambda: 1.7e9 + now[0]
    shown = []

    def note(g, shown=shown):
        if str(g.home.score).isdigit() and str(g.away.score).isdigit():       # (not while it's held back as "?")
            shown.append((int(g.home.score), int(g.away.score), g.period))
    try:
        # the week's list (fresh) and the list by date (a touchdown behind), read turn and turn about
        fresh = [(9, 10, 3, "8:40"), (9, 16, 3, "8:07"), (9, 17, 3, "8:02"), (9, 17, 3, "7:20"), (9, 17, 3, "6:30"),
                 (9, 17, 3, "5:40"), (9, 17, 3, "4:50"), (9, 17, 3, "4:00"), (12, 17, 3, "3:10"), (12, 17, 4, "15:00")]
        slow = [(9, 10, 3, "9:30"), (9, 10, 3, "8:40"), (9, 10, 3, "8:07"), (9, 10, 3, "8:05"), (9, 16, 3, "8:07"),
                (9, 17, 3, "8:02"), (9, 17, 3, "7:20"), (9, 17, 3, "6:30"), (9, 17, 3, "5:40"), (12, 17, 3, "3:10")]
        for a, b in zip(fresh, slow):
            for reading in (a, b):
                now[0] += 5
                g = nfl(*reading)
                tvx.apply([g], LEAGUES["nfl"])
                note(g)
        for _ in range(12):                      # (let a delay run out)
            now[0] += 5
            g = nfl(12, 17, 4, "15:00")
            tvx.apply([g], LEAGUES["nfl"])
            note(g)
        back = sum(1 for x, y in zip(shown, shown[1:]) if y[0] < x[0] or y[1] < x[1] or y[2] < x[2])
        check("the NFL's slower list never takes a score or the quarter back (%s, %d s delay): %d steps back in %d readings"
              % ("your game" if fav else "someone else's", delay, back, len(shown)), back == 0 and shown[-1] == (12, 17, 4))
        # a touchdown taken off after a review - the clock where it was, or further on - is real, and shows
        now[0] += 5
        g = nfl(12, 23, 4, "14:20")
        tvx.apply([g], LEAGUES["nfl"])
        seen = []
        for clock in ("14:20", "14:20", "14:05", "13:30", "13:00", "12:30", "12:00", "11:30", "11:00", "10:30"):
            now[0] += 5
            g = nfl(12, 17, 4, clock)
            tvx.apply([g], LEAGUES["nfl"])
            seen.append(int(g.away.score) if str(g.away.score).isdigit() else -1)
        check("...but a score really taken off (the clock where it was or on) still shows (%d s delay)" % delay, seen[-1] == 17
              and (delay or seen[0] == 17))
        # full time, then the slower list still "live": full time stands
        now[0] += 5
        g = nfl(12, 17, 4, "0:00", state="post")
        tvx.apply([g], LEAGUES["nfl"])
        states = []
        for _ in range(10):
            now[0] += 5
            g = nfl(12, 17, 4, "0:21")
            tvx.apply([g], LEAGUES["nfl"])
            states.append(g.state)
        check("...and full time is never taken back by the slower list (%d s delay)" % delay, states[-1] == "post"
              and (delay or states[0] == "post"))
    finally:
        tvmod.time.monotonic, tvmod.time.time = real_mono, real_time

# ---------------------------------------------------------------- 14. the display never waits for ESPN
import matchday_demo as _md  # noqa: E402


class _SlowESPN:
    """ESPN answering everything, but taking a second over it."""
    headers = {}

    def __init__(self):
        self.asked = 0

    def get(self, url, params=None, headers=None, timeout=None):
        self.asked += 1
        time.sleep(1.0)
        key = url + ("?" + "&".join("%s=%s" % kv for kv in sorted((params or {}).items())) if params else "")
        data = _md.override(key)
        if data is None:
            data = {}
        body = json.dumps(data).encode()

        class R:
            status_code, headers, content = 200, {}, body

            def raise_for_status(self):
                pass

            def json(self):
                return json.loads(body)
        return R()


tmp = tempfile.mkdtemp(prefix="sbreview_")
path = os.path.join(tmp, "config.yaml")
with open(path, "w", encoding="utf-8") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nwebUI: {enabled: false}\n"
            "almanac: {catchUpDays: 0}\nboards:\n  - {type: weather, latitude: 52.2, longitude: -0.9, label: Town}\n"
            % os.path.join(tmp, "data"))
app = App(path, preview=True)
app.ctx.recorder.enabled = False
slow = _SlowESPN()
app.ctx.http.session = slow
app.ctx.http.display_thread = threading.current_thread()
board = app.boards[0]
first = board.safe_scenes()                           # the first time: nothing held, so it has to wait
for k in list(app.ctx.http._cache):                   # ...then everything comes due
    t_, d_ = app.ctx.http._cache[k]
    app.ctx.http._cache[k] = (t_ - 3600, d_)
asked = slow.asked
t0 = time.time()
sc = board.safe_scenes()
took = time.time() - t0
check("a board's turn with every answer due again draws at once (%.2f s) from what's held (%d scenes, as before)"
      % (took, len(sc)), took < 0.5 and len(sc) == len(first) > 0 and slow.asked == asked)
for _ in range(50):
    if not app.ctx.http._bg_want and not app.ctx.http._bg_now and slow.asked > asked:
        break
    time.sleep(0.2)
check("...and the fresh answers are fetched in the background (%d fetched)" % (slow.asked - asked), slow.asked > asked
      and not app.ctx.http._bg_want)
app.ctx.http.display_thread = None
t0 = time.time()
for k in list(app.ctx.http._cache):
    t_, d_ = app.ctx.http._cache[k]
    app.ctx.http._cache[k] = (t_ - 3600, d_)
board.safe_scenes()
check("(off the display's thread nothing changes: it waits as before, %.1f s)" % (time.time() - t0), time.time() - t0 >= 0.9)
app.stopping = True
close(app)

# ---------------------------------------------------------------- 15. small per-game memories; saving settings
from scoreboard import tidy  # noqa: E402

tmp = tempfile.mkdtemp(prefix="sbreview_")
app = build(tmp)
app.ctx.celebrations._seen = {("g%d" % i, "score", i) for i in range(5000)}
app.ctx.matchday._was_live = {"g%d" % i: float(i) for i in range(5000)}
b0 = app.boards[1]
b0._scores = {"g%d" % i: ("1", "0") for i in range(5000)}
from scoreboard import cards as _cards  # noqa: E402
_cards._ROLLS.update({"x%d" % i: {} for i in range(5000)})
roll_ref = _cards._ROLLS
tidy.run(app)
check("the small per-game memories are cut back to their newest entries (%d, %d, %d, %d)" % (
    len(app.ctx.celebrations._seen), len(app.ctx.matchday._was_live), len(b0._scores), len(_cards._ROLLS)),
    len(app.ctx.celebrations._seen) <= tidy.KEEP and len(app.ctx.matchday._was_live) == tidy.KEEP
    and "g4999" in app.ctx.matchday._was_live and len(b0._scores) == tidy.KEEP and _cards._ROLLS is roll_ref
    and len(_cards._ROLLS) <= tidy.KEEP)
from scoreboard import web as _web  # noqa: E402
before = (app.ctx.boards, app.ctx.countdowns, app.ctx.yourteams)
import copy as _copy  # noqa: E402
from scoreboard.app import build_boards  # noqa: E402
cfg2 = _copy.deepcopy(app.cfg)
cfg2["boards"] = [{"type": "countdown", "team": "Bath Rugby", "leagues": ["prem"]}]
build_boards(cfg2, _copy.copy(app.ctx))
check("test-building saved settings leaves the running board's boards, countdowns and teams alone",
      (app.ctx.boards, app.ctx.countdowns, app.ctx.yourteams) == before)
check("...and the control page builds them in a copy", "build_boards(cfg, app.ctx)" not in open(_web.__file__).read())
app.stopping = True
close(app)

# ---------------------------------------------------------------- 16. no internet; ESPN early warning; backup
from scoreboard import offline as _off  # noqa: E402
from scoreboard import espn as _espn  # noqa: E402

h = net.Http()
now = time.time()
h.status = {"site.api.espn.com": {"ok_at": now - 2900, "fail_at": now - 20}}
check("nothing has answered for 48 minutes: the board knows it's offline", _off.offline_since(h) == now - 2900)
h.status = {"site.api.espn.com": {"ok_at": now - 100, "fail_at": now - 20}}
check("...a 100-second blip isn't 'offline'", _off.offline_since(h) is None)
h.status = {"site.api.espn.com": {"ok_at": now - 5, "fail_at": now - 2900}}
check("...and once anything answers, the card stops", _off.offline_since(h) is None)
_espn.SHAPE.update(since=time.time(), games=0, missing={}, where={})


def _ev(i, abbr=True):
    t = {"displayName": "T%d" % i}
    if abbr:
        t["abbreviation"] = "T%d" % i
    return {"id": str(i), "date": "2026-11-16T15:00Z", "competitions": [{"competitors": [
        {"homeAway": "home", "team": t, "score": "1"}, {"team": {"abbreviation": "X", "displayName": "X"}, "score": "0"}],
        "status": {"displayClock": "12'", "type": {"state": "in"}}}]}


_espn.parse_scoreboard({"leagues": [{"name": "Test"}], "events": [_ev(i) for i in range(30)]})
check("ESPN early warning: quiet while every game has what the board needs", _espn.shape_report() == [])
_espn.parse_scoreboard({"leagues": [{"name": "Test"}], "events": [_ev(i, abbr=False) for i in range(30)]})
check("...and says so when team codes stop coming", [x[0] for x in _espn.shape_report()] == ["abbreviation"])
_espn.SHAPE.update(since=time.time(), games=0, missing={}, where={})

from scoreboard import backup as _bk  # noqa: E402
import sqlite3 as _sq  # noqa: E402
tmp = tempfile.mkdtemp(prefix="sbreview_")
app = build(tmp)
if PACK:
    with app.ctx.almanac.lock:
        app.ctx.almanac.db.execute("create table if not exists _review (x text)")
        app.ctx.almanac.db.execute("insert into _review values ('saints 59-26')")
        app.ctx.almanac.db.commit()
root = os.path.join(tmp, "root")
os.makedirs(os.path.join(root, "logos", "override"))
Image.new("RGBA", (8, 8), (0, 128, 0, 255)).save(os.path.join(root, "logos", "override", "rugby_25907.png"))
for name, body in (("tvsync.json", '{"source": "stream", "delays": {"stream": 30}}'), ("sessions.json", '{"secret": 1}')):
    with open(os.path.join(app.ctx.data_dir, name), "w") as f:
        f.write(body)
zbytes = _bk.make(root, app.config_path, app.ctx.data_dir, "2026.11.16.5")
names = zipfile.ZipFile(io.BytesIO(zbytes)).namelist()
check("the backup has the settings, the Almanac, the crests and TV Sync - and no secrets (%d files)" % len(names),
      {"config.yaml", "logos/override/rugby_25907.png", "data/tvsync.json"} | ({"data/almanac.db"} if PACK else set())
      <= set(names)
      and "data/sessions.json" not in names)
app.stopping = True
close(app)
tmp2 = tempfile.mkdtemp(prefix="sbreview_")              # a new SD card
app2 = build(tmp2)
root2 = os.path.join(tmp2, "root")
if PACK:
    with app2.ctx.almanac.lock:
        app2.ctx.almanac.db.close()
from scoreboard import config as _cfgmod  # noqa: E402
from scoreboard.app import build_boards as _bb  # noqa: E402
ok, st = _bk.restore(zbytes, root2, app2.config_path, app2.ctx.data_dir,
                     check=lambda p: _bb(_cfgmod.load(p), _copy.copy(app2.ctx)))
rows = [("saints 59-26",)]
if PACK:
    db = _sq.connect(os.path.join(app2.ctx.data_dir, "almanac.db"))
    rows = db.execute("select x from _review").fetchall()
    db.close()
check("restoring it on a new card brings everything back (%s)" % st[-1], ok and rows == [("saints 59-26",)]
      and os.path.exists(os.path.join(root2, "logos", "override", "rugby_25907.png"))
      and "stream" in open(os.path.join(app2.ctx.data_dir, "tvsync.json")).read()
      and any(f.startswith("before-restore-") for f in os.listdir(os.path.join(app2.ctx.data_dir, "backups"))))
bad_zip = io.BytesIO()
with zipfile.ZipFile(bad_zip, "w") as zf:
    zf.writestr("scoreboard-backup.json", "{}")
    zf.writestr("config.yaml", "boards: [oops")
before = open(app2.config_path).read()
ok, st = _bk.restore(bad_zip.getvalue(), root2, app2.config_path, app2.ctx.data_dir,
                     check=lambda p: _bb(_cfgmod.load(p), _copy.copy(app2.ctx)))
check("a backup whose settings don't load changes nothing", not ok and open(app2.config_path).read() == before)
ok, st = _bk.restore(b"not a zip", root2, app2.config_path, app2.ctx.data_dir)
check("...and nor does a file that isn't one", not ok)
evil = io.BytesIO()
with zipfile.ZipFile(evil, "w") as zf:
    zf.writestr("scoreboard-backup.json", "{}")
    zf.writestr("config.yaml", open(app2.config_path).read())
    zf.writestr("../../outside.txt", "x")
    zf.writestr("scoreboard/app.py", "x")
    zf.writestr("data/sessions.json", "{}")
ok, st = _bk.restore(evil.getvalue(), root2, app2.config_path, app2.ctx.data_dir)
check("a backup can only put back settings, crests and the board's own data files", ok
      and not os.path.exists(os.path.join(tmp2, "outside.txt")) and not os.path.exists(os.path.join(root2, "scoreboard"))
      and not os.path.exists(os.path.join(app2.ctx.data_dir, "sessions.json")))
app2.stopping = True

# ---------------------------------------------------------------- 17. the penalty shoot-out
from scoreboard import shootout as _so  # noqa: E402
from scoreboard import feed as _feed  # noqa: E402


def _kick(team, scored, who):
    return {"type": {"text": "Penalty - Scored" if scored else "Penalty - Missed"}, "team": {"id": team},
            "scoringPlay": scored, "shootout": True, "penaltyKick": True, "clock": {"displayValue": "120'"},
            "athletesInvolved": [{"displayName": who}]}


comp = {"date": "2026-11-16T15:00Z", "competitors": [
    {"homeAway": "home", "score": "1", "shootoutScore": 4, "team": {"id": "360", "abbreviation": "MUN", "displayName": "Manchester United"}},
    {"homeAway": "away", "score": "1", "shootoutScore": 3, "team": {"id": "359", "abbreviation": "ARS", "displayName": "Arsenal"}}],
    "status": {"displayClock": "120'", "period": 5, "type": {"state": "in", "shortDetail": "Pens"}},
    "details": [{"type": {"text": "Goal"}, "team": {"id": "360"}, "scoringPlay": True, "shootout": False,
                 "clock": {"displayValue": "34'", "value": 2040}, "athletesInvolved": [{"displayName": "B. Fernandes"}]},
                {"type": {"text": "Goal"}, "team": {"id": "359"}, "scoringPlay": True, "shootout": False,
                 "clock": {"displayValue": "77'", "value": 4620}, "athletesInvolved": [{"displayName": "B. Saka"}]}]
    + [_kick(t, sc, "P%d" % i) for i, (t, sc) in enumerate((("360", True), ("359", True), ("360", True), ("359", False),
                                                            ("360", False), ("359", True), ("360", True), ("359", True),
                                                            ("360", True)))]}
g = parse_scoreboard({"events": [{"id": "9", "competitions": [comp]}]}).games[0]
goals = [p for p in g.plays if p["kind"] == "goal"]
check("shoot-out kicks are their own kind, not goals (%d goals, %d kicks)" % (len(goals), sum(p["kind"] == "shootout" for p in g.plays)),
      len(goals) == 2 and sum(p["kind"] == "shootout" for p in g.plays) == 9)
check("...so the match feed lists the two goals, not eleven", len([e for e in _feed.events(g, g.plays) if e["kind"] == "goal"]) == 2)
hk, ak = _so.kicks(g, g.plays)
check("the shoot-out read kick by kick: MUN 4 of 5, ARS 3 of 4; ESPN's shoot-out score agrees",
      (sum(hk), len(hk), sum(ak), len(ak)) == (4, 5, 3, 4) and _so.tally(g, hk, ak) == (4, 3) and g.home.shootout == 4)
check("...not decided while Arsenal can still level it; decided when their last kick misses",
      _so.decided(hk, ak) is None and _so.decided(hk, ak + [False]) == "home")
check("sudden death: decided only after each pair", _so.decided([True] * 6, [True] * 5) is None
      and _so.decided([True] * 6, [True] * 5 + [False]) == "home")
img = _so.frame(g, LEAGUES["epl"], g.plays, ["Manchester United"], 128, 32)
check("the shoot-out card draws (128x32)", img.size == (128, 32) and img.getbbox() is not None)

# ---------------------------------------------------------------- 18. test card V (the visitor glance test)
from scoreboard import glancetest, testcards  # noqa: E402
check("card V is on the test-card list", "v" in testcards.CARDS)
key = glancetest.answers()
check("the answer sheet: 10 frames, a mix of left, right and level (%s)" % " ".join(w[0] for _, w, _ in key),
      len(key) == 10 and {w for _, w, _ in key} == {"LEFT", "RIGHT", "LEVEL"})
with tempfile.TemporaryDirectory() as gt:
    app = build(gt)
    try:
        fr = list(glancetest.scene(app).frames(128, 32))
        lives = [im for im, secs in fr[2:-1:3] if secs == glancetest.SHOW]     # intro, then (look, card, write) x 10, end
        total = sum(secs for _, secs in fr)
        check("card V: 10 live cards on show for exactly 2 s each, all different, about %d s in all" % total,
              len(lives) == 10 and len({im.tobytes() for im in lives}) == 10 and 120 <= total <= 140
              and all(im.size == (128, 32) and im.getbbox() for im in lives))
    finally:
        app.stopping = True
        close(app)

print("\n" + ("All good" if good else "Something failed"))
os._exit(0 if good else 1)
