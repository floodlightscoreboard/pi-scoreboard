#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The free board stands on its own (the premium pack split, 18 Nov 2026).

Always runs as the free board (the pack switched off, even when premium/ is here):
  - every module imports, and the board starts and draws every board type it has;
  - the pack's pages and buttons answer "part of Premium" instead of failing;
  - with the pack here: no free module has a pack module's name (a pack can't replace free code),
    every module premium.FEATURES lists is in the pack, and every method free code calls on TV Sync,
    the Director, Modes or Recording exists on its stand-in (absent.py).

    python3 tests/free_test.py
"""
import ast
import glob
import importlib
import json
import os
import pkgutil
import re
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

os.environ["SCOREBOARD_NO_PREMIUM"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PACK = os.path.join(ROOT, "premium", "scoreboard")
sys.path.insert(0, ROOT)

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


import scoreboard  # noqa: E402
from scoreboard import absent, premium  # noqa: E402

check("the pack is switched off for this test", not premium.installed())
bad = []
for m in sorted(pkgutil.iter_modules(scoreboard.__path__)):
    if m.name == "vendor":
        continue
    try:
        importlib.import_module("scoreboard." + m.name)
    except Exception as e:
        bad.append("%s (%s: %s)" % (m.name, type(e).__name__, e))
check("every free module imports without the pack%s" % ("" if not bad else ": not " + "; ".join(bad[:3])), not bad)

# ---------------------------------------------------------------- the board starts and draws
from scoreboard.app import App  # noqa: E402

tmp = tempfile.mkdtemp(prefix="sbfree_")
cfg = os.path.join(tmp, "config.yaml")
with open(cfg, "w", encoding="utf-8") as f:
    f.write("""timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
webUI: {enabled: false}
watchdog: false
sportsDefaults: {favoriteTeams: [Northampton Saints]}
director: {enabled: true}
almanac: {enabled: true}
programme: {enabled: true}
whileOut: {enabled: true}
boards:
  - {type: clock}
  - {type: countdown, team: Northampton Saints, leagues: [prem]}
  - {type: league, league: prem, standings: {enabled: true}}
  - {type: league, league: sixnations}
  - {type: leaderboard, league: pga}
  - {type: fixtures}
  - {type: text, text: "Hello"}
""" % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
check("the board starts with premium settings switched on and no pack (%d boards)" % len(app.boards),
      len(app.boards) == 7 and not app.config_error)
problems = []
for b in app.boards:
    try:
        for sc in b.safe_scenes() or []:
            for i, (img, secs) in enumerate(sc.frames(app.display.width, app.display.height)):
                if i > 3:
                    break
    except Exception as e:
        problems.append("%s: %s" % (b.kind, e))
check("every board draws%s" % ("" if not problems else ": not " + "; ".join(problems[:3])), not problems)
for name in ("_reel_due", "_morning_due", "_programme_due", "_almanac_due", "_programme_spot", "_almanac_spot",
             "_morning_spot", "_reel_spot"):
    try:
        r = getattr(app, name)()
        okn = r is False or r is None
    except Exception as e:
        okn = False
        problems.append("%s: %s" % (name, e))
    check("the rotation's premium spots say no: %s" % name, okn)
check("While You Were Out answers plainly", app.hello("phone").get("shown") is False and app.bye("phone"))

from scoreboard import testcards  # noqa: E402
asked = []
app.ctx.logos.get = lambda *a, **k: asked.append(a) or None
shots = [img for img, _ in testcards.scene(app, "p").frames(128, 32)]
check("test card P: ten screens to photograph (football, NFL, rugby), made-up clubs only (%d crest look-ups, "
      "none with an address)" % len(asked),
      len(shots) == 10 and all(im.getbbox() for im in shots) and not any(a and a[0] for a in asked))

# ---------------------------------------------------------------- the pack's pages and buttons
from scoreboard import web  # noqa: E402

s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
threading.Thread(target=web.serve, args=(app, port), daemon=True).start()
for _ in range(50):
    try:
        socket.create_connection(("127.0.0.1", port), 0.2).close()
        break
    except OSError:
        time.sleep(0.1)


def req(method, path):
    r = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), method=method, data=b"{}" if method == "POST" else None)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


said = []
for method, path in (("GET", "/almanac"), ("GET", "/api/almanac"), ("POST", "/api/tvsync/saw"), ("GET", "/api/tvsync"),
                     ("POST", "/api/profile?name=night"), ("POST", "/api/recording?game=1"), ("GET", "/api/party"),
                     ("GET", "/api/reels"), ("GET", "/p/ABCD")):
    st, body = req(method, path)
    said.append((path, st, b"Premium" in body))
wrong = [(p, st) for p, st, x in said if st != 404 or not x]
check("premium pages and buttons answer 'part of Premium' (404)%s" % ("" if not wrong else ": not %s" % wrong), not wrong)
st, body = req("GET", "/api/settings")
d = json.loads(body)
marked = [f["path"] for sec in d["sections"] for f in sec["fields"] if f.get("premium")]
check("Setup marks the premium settings (%d) and knows the pack isn't here" % len(marked),
      len(marked) >= 15 and d["premium"]["installed"] is False
      and {g["id"] for g in d["groups"] if g.get("premium")} == {"modes", "tv", "phones"})
for path in ("/", "/settings", "/setup", "/health", "/guide", "/colours"):
    st, _ = req("GET", path)
    check("%s opens (%d)" % (path, st), st == 200)
app.stopping = True

# ---------------------------------------------------------------- with the pack here: the seams
if os.path.isdir(PACK):
    free = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "scoreboard", "*.py"))}
    pack = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(PACK, "*.py"))}
    check("no free module has a pack module's name (%s)" % ", ".join(sorted(free & pack)), not free & pack)
    listed = {m for f in premium.FEATURES for m in f["modules"]}
    check("every module premium.FEATURES lists is in the pack%s" % (
        "" if listed <= pack else ": not " + ", ".join(sorted(listed - pack))), listed <= pack)
    check("...and every pack module belongs to a feature%s" % (
        "" if pack <= listed else ": not " + ", ".join(sorted(pack - listed))), pack <= listed)
    src = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(ROOT, "scoreboard", "*.py"))
                  + glob.glob(os.path.join(ROOT, "scoreboard", "boards", "*.py")))
    GENERIC = {"ctx", "lock", "path", "favs", "rivals", "get", "profiles", "schedule", "until", "manual", "skips",
               "preview", "yours", "comps", "paused", "pending", "shift", "source", "taps", "has", "leagues"}
    for mod, cls in (("tvsync", "TVSync"), ("director", "Director"), ("profiles", "Profiles"), ("recording", "Recording")):
        t = ast.parse(open(os.path.join(PACK, mod + ".py"), encoding="utf-8").read())
        c = next(n for n in t.body if isinstance(n, ast.ClassDef) and n.name == cls)
        names = {n.name for n in c.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")}
        used = {n for n in names if re.search(r"\.%s\(" % re.escape(n), src)} - GENERIC
        stand = getattr(absent, cls)
        missing = sorted(n for n in used if not hasattr(stand, n))
        check("%s's stand-in has every method free code calls%s" % (cls, "" if not missing else ": not " + ", ".join(missing)),
              not missing)
else:
    print("(no premium/ here: the pack's seams aren't checked)")

print("\n" + ("All good" if good else "Something failed"))
os._exit(0 if good else 1)
