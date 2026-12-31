#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Quiet scenes (W50): when they come round, what ends one, leaving one on, the settings, and the pictures.

    python3 tests/quiet_test.py [--show out.png]
"""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scoreboard import design, premium, quiet, showme        # noqa: E402
from scoreboard.app import App                               # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


UK = ZoneInfo("Europe/London")
NOW = [datetime(2027, 1, 12, 20, 0, tzinfo=UK)]
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nember: {enabled: true, from: '00:00'}\n"
            "transitions: false\nboards:\n  - {type: clock, displayTime: 1s}\n  - {type: weather, latitude: 52.48, longitude: -1.9, location: Birmingham}\n"
            "  - {type: text, text: HELLO, name: Hello}\n" % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
app.ctx.clock.now = lambda: NOW[0]
design.set_style("floodlight")
q = app.quiet
PACK = premium.installed()
mono = [5000.0]


def at(h, m=0):
    NOW[0] = datetime(2027, 1, 12, h, m, tzinfo=UK) + timedelta(days=1 if h < 12 else 0)


def look():
    q._looked = -1e9
    q.tick()


live, soon = [False], [False]
q._live = lambda: live[0]
q._yours_soon = lambda: soon[0]

# ---------------------------------------------------------------- when
at(18, 30)
look()
check("half past six: not yet", not q.due())
at(20, 0)
look()
check("eight o'clock, nothing on: one's due", q.due() and not q.settled() and app._quiet_due())
key = q.next()
q.scene(key, 45, lambda: True)
check("then not for ten minutes", not q.due())
q._last = time.monotonic() - 700
check("...and then again", q.due())
check("they take turns", len({q.next() for _ in range(12)}) == len(q.available()) == (5 if PACK else 2))
soon[0] = True
look()
check("your team plays within two hours: no", not q.due())
soon[0], live[0] = False, True
look()
check("a game on one of your boards: no", not q.due())
live[0] = False
at(21, 45)
look()
check("9.45, but a game's only just finished: still now and then", q.due() and not q.settled())
q.last_live = time.monotonic() - 3700
check("an hour later: they have the evening", q.settled() and not q.due())
q.on_event(NS(kind="kickoff"))
check("a kick-off somewhere: not quiet, that instant", not q.calm and not q.settled())
q.last_live = time.monotonic() - 3700
look()
at(1, 30)
look()
check("after midnight the Ember clock has the panel", not app._quiet_fits())
at(22, 0)
look()
app.ctx.profiles.current = lambda: "night"
check("Night mode: no scenes", not app._quiet_due() and app._quiet_late() is False)
del app.ctx.profiles.current
q.configure({"show": "now"}, app.cfg)
check("just now and then: never the whole evening", not q.settled() and q.hours())
q.configure({"show": "off"}, app.cfg)
check("off", not q.due() and not q.settled())
q.configure({"from": "17:30", "late": "20:00", "every": "5m", "scenes": ["Fire"]}, app.cfg)
check("your own times, and only the fire", q.start == 1050 and q.late == 1200 and q.every == 300 and q.available() == ["fire"])
q.configure({}, app.cfg)
NOW[0] = datetime(2027, 7, 12, 20, 0, tzinfo=UK)
check("July: the fire sits it out, unless it's been ticked", "fire" not in q.available())
q.configure({"scenes": ["fire"]}, app.cfg)
check("...", q.available() == ["fire"])
q.configure({}, app.cfg)

# ---------------------------------------------------------------- the weather outside
W = quiet.sky_from
check("clear, cloudy, wet, snowing, thunder", W(0, 0).cloud < .1 and W(3, 0).cloud > .9 and W(65, 4).wet > .9 and W(75, 0).snow == 1 and W(95, 5).thunder)
check("rain follows how much is due", W(61, .4).wet < W(61, 4.0).wet and W(2, 0).wet == 0)
q.sky.place = None
check("no place for the weather: no window", "window" not in q.available())
q._look_outside()
check("a place: the window's there with Premium", ("window" in q.available()) == PACK)

# ---------------------------------------------------------------- on the panel
at(20, 0)
look()
seen = []
real_play = app.play


def play(scenes, transition=False, why=None):
    seen.append((why or ("",))[0:2])


app.play = play
q._last = -1e9
app.wake.clear()
app._between()
check("between boards: one scene", [w for w in seen if w[0] == "quiet"] != [])
at(22, 0)
q.last_live = time.monotonic() - 3700
look()
seen.clear()
check("late on: a scene, then the clock, and round again", app._quiet_late() is True and seen[0][0] == "quiet" and ("rotation", "clock") in [tuple(w) for w in seen]
      and not any("Hello" in str(w) or "Weather" in str(w) for w in seen))
app.play = real_play

ends = []


def run(still, seconds=None):
    t0 = time.monotonic()
    sc = quiet.Playing(quiet.fire(app), lambda: "20:00", lambda: quiet.Sky(), seconds, still)
    n = 0
    for img, d in sc.frames(128, 32):
        n += 1
        time.sleep(d)
        if time.monotonic() - t0 > 4:
            break
    return time.monotonic() - t0, n


gone = [True]
threading.Timer(0.7, lambda: gone.__setitem__(0, False)).start()
secs, n = run(lambda: gone[0])
check("a kick-off ends it within a second (%.1f s)" % (secs - .7), secs < 1.9)
secs, n = run(lambda: True, 1.0)
check("...and it's only up for its time (%.1f s, %d pictures)" % (secs, n), .9 <= secs < 1.5 and n >= 8)

# ---------------------------------------------------------------- left on for the evening
at(20, 0)
info = q.pick("fire")
check("picked: on until 5am", info["picked"] == "fire" and q.picked["until"].hour == 5 and q.picked["until"].day == 13)
again = quiet.QuietScenes(app, q.path)
check("a restart: still on", again.picked is not None and again.picked["scene"] == "fire")
check("the boards make way for it", app._interrupt())
yours = [None]
app.ctx.matchday.current = lambda max_age=30.0: yours[0]
yours[0] = ("pre", NS(game=NS(start=NOW[0] + timedelta(minutes=40))))
check("your game's in 40 minutes: it stays", app._quiet_waiting())
yours[0] = ("pre", NS(game=NS(start=NOW[0] + timedelta(minutes=9))))
check("nine minutes to go: the build-up has the panel", not app._quiet_waiting() and app._quiet_picked() is False)
yours[0] = None
t = threading.Thread(target=app._pass, daemon=True)
t.start()
time.sleep(1.2)
check("on the panel, and Home says which", app.current == "quiet scene: Log fire")
q.stop()
t.join(3)
check("stopped: it goes within a second", not t.is_alive() and not app._interrupt())
at(5, 1)
q.picked = {"scene": "fire", "until": NOW[0] - timedelta(minutes=1)}
look()
check("5am: it lets go by itself", q.picked is None)
try:
    q.pick("lava lamp")
    check("a scene there isn't", False)
except ValueError:
    check("a scene there isn't", True)

# ---------------------------------------------------------------- from the phone
at(20, 0)
port = 20000 + os.getpid() % 2000
app.cfg.setdefault("webUI", {})["port"] = port
from scoreboard.web import serve                             # noqa: E402
threading.Thread(target=serve, args=(app, port), daemon=True).start()
time.sleep(0.8)


def ask(path, body=None):
    r = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=8) as f:
            raw = f.read()
            return json.loads(raw) if raw[:1] == b"{" else raw
    except urllib.error.HTTPError as e:
        return json.loads(e.read())


check("the page", b"By themselves" in ask("/scenes"))
check("put one on", ask("/api/scenes", {"scene": "ground"})["picked"] == "ground")
check("from a Shortcut, and off again", ask("/api/scenes?scene=fire", {})["picked"] == "fire" and ask("/api/scenes?off=1", {})["picked"] == "")
got = ask("/api/scenes/settings", {"show": "now", "from": "18:15", "scenes": ["fire"]})
check("the settings are saved", got["show"] == "now" and got["from"] == "18:15" and "18:15" in open(cfg).read() and [s["key"] for s in got["scenes"] if s["on"] and s["have"]] == ["fire"])
check("all of them ticked is the same as none chosen", ask("/api/scenes/settings", {"scenes": [s["key"] for s in got["scenes"]]}) and q.chosen == [])
check("none of them: it says to turn them off instead", "turn them off" in ask("/api/scenes/settings", {"scenes": []})["error"])
check("a silly time", "19:00" in ask("/api/scenes/settings", {"from": "tea time"})["error"])
check("the pictures on the page", ask("/api/scenes/fire.png")[:4] == b"\x89PNG")

# ---------------------------------------------------------------- the pictures
for name, make in quiet.makers().items():
    d = make(app)
    skies = [quiet.Sky(.3, place=(52.5, -1.9)), quiet.Sky(.9, .9, place=(52.5, -1.9)), quiet.Sky(.9, 0, .9, place=(52.5, -1.9))]
    a = [d(t, "21:47", s) for t in (0.0, 3.3) for s in skies]
    t0 = time.perf_counter()
    for i in range(40):
        d(i * .1, "21:47", skies[1])
    ms = (time.perf_counter() - t0) * 25
    check("%s: right size, it moves or it's still, %.1f ms a picture" % (name, ms), all(p.size == (128, 32) and p.mode == "RGB" for p in a) and ms < 12)
film = quiet.Film(os.path.join(quiet.ART, "quiet_fire.png"), 12.0)


def gap(x, y):
    return sum(abs(p - r) for p, r in zip(x.tobytes(), y.tobytes()))


step = max(gap(film.picture(i), film.picture(i + 1)) for i in range(0, 149, 7))
check("the fire's end runs into its beginning", film.n == 150 and gap(film.picture(149), film.picture(0)) <= step * 1.3)
check("a panel twice the size: twice the size", next(quiet.Playing(quiet.fire(app), lambda: "20:00", quiet.Sky, 1).frames(256, 64))[0].size == (256, 64))
check("Show me: every scene, and On a call", len(list(showme.frames(app, "quietScenes.show"))) == 40 * len(quiet.makers())
      and len(list(showme.frames(app, "onCall.words"))) > 10)

if "--show" in sys.argv:
    from PIL import Image
    pics = [make(app)(4.0, "21:47", quiet.Sky(.4, place=(52.5, -1.9))) for make in quiet.makers().values()]
    out = Image.new("RGB", (768, 200 * len(pics)))
    for i, p in enumerate(pics):
        out.paste(p.resize((768, 192), Image.NEAREST), (0, i * 200))
    out.save(sys.argv[sys.argv.index("--show") + 1])

print("all good" if not bad else "PROBLEMS: %d" % len(bad))
sys.exit(1 if bad else 0)
