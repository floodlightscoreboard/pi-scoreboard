#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""How much of a show, Show me and the Match day groups (showlevel.py, showme.py), with the pack or without.

    python3 tests/showlevel_test.py
"""
import json
import logging
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
logging.disable(logging.CRITICAL)
import yaml  # noqa: E402

from scoreboard import design, premium, settings, showlevel, showme, web  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True
PACK = premium.installed()


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


FIELDS = {".".join(map(str, p)): (kind, extra) for _, fs in settings.SECTIONS for p, label, kind, extra in fs}

# ------------------------------------------------------------------ the levels
off = {k for k, (kind, e) in FIELDS.items() if kind == "bool" and not e.get("default") and settings.premium_of(k.split("."))
       and settings.premium_of(k.split(".")) not in ("party", "radar", "prodarts")}          # (the rain radar and the darts aren't about your match)
check("the 41 extras are every Premium match-day switch that starts switched off %s" % (sorted(off ^ set(showlevel.EXTRAS)) or ""),
      off == set(showlevel.EXTRAS) and len(showlevel.EXTRAS) == 41)
n = {lv: sum(showlevel.wants(lv)[k] for k in showlevel.EXTRAS) for lv in showlevel.NAMES}
check("Essential 0, Recommended 33, Full 41", n == {"essential": 0, "recommended": 33, "full": 41})
check("Two-legged ties come on with the two bigger ones", [showlevel.wants(lv)["matchDay.twoLegs"] for lv in showlevel.NAMES] ==
      [False, True, True])
check("...and so does F1 lights out, free since 24 Dec 2026", [showlevel.wants(lv)["matchDay.lightsOut"] for lv in showlevel.NAMES] ==
      [False, True, True] and settings.premium_of(("matchDay", "lightsOut")) == "")
check("...and so does the corner score; the typed results with Full only", [
    (w["matchDay.cornerScore"], w["matchDay.typedResults"]) for w in map(showlevel.wants, showlevel.NAMES)] ==
    [(False, False), (True, False), (True, True)])

# ------------------------------------------------------------------ the groups
md = [".".join(map(str, p)) for t, fs in settings.SECTIONS if t == "Match day" for p, *_ in fs]
paths = [p for g in showlevel.GROUPS for p in g["paths"]]
check("every Match day setting is in one group, once %s" % sorted(set(md) - set(paths)), set(md) <= set(paths) and len(paths) == len(set(paths)))
check("...and every setting in a group exists", all(p in FIELDS for p in paths))
sizes = [sum(FIELDS[p][0] == "bool" for p in g["paths"]) for g in showlevel.GROUPS]
check("10, 13, 10, 12, 5 and 4 switches, then the timing", sizes[:6] == [10, 13, 10, 12, 5, 4])
match = next(g for g in settings.GROUPS if g["id"] == "match")
check("the group's other sections are all still there", [s for g in showlevel.ALSO_HERE for s in g["sections"]] ==
      [s for s in match["sections"] if s != "Match day"])
long_ = [p for p in paths if len(str(FIELDS[p][1].get("help") or "")) > 110]
check("one short line under each %s" % long_, not long_)

# ------------------------------------------------------------------ picking, on a real config file
tmp = tempfile.mkdtemp(prefix="sblevel_")
cfg, data = os.path.join(tmp, "config.yaml"), os.path.join(tmp, "data")
os.makedirs(data)
TEXT = """# my board
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
webUI: {enabled: false}
watchdog: false
almanac: {catchUpDays: 0}
matchDay:
  enabled: true
  stadium: true   # I like this one
  liveCard: false
boards:
  - {type: clock}
  - {type: text, text: "Hello|there", style: static}
""" % data
with open(cfg, "w") as f:
    f.write(TEXT)
load = lambda: yaml.safe_load(open(cfg, encoding="utf-8"))  # noqa: E731
st = showlevel.state(load(), data)
check("one extra switched on already: your own mix, nothing changed", st["level"] == "own" and st["on"] == 1 and open(cfg).read() == TEXT)
check("Home asks only when the pack's there", st["ask"] is PACK)
showlevel.pick(cfg, data, "recommended")
now = showlevel.state(load(), data)
check("Recommended: 33 on, in one save, everything else as it was", now["level"] == "recommended" and now["on"] == 33
      and load()["matchDay"]["liveCard"] is False and "# my board" in open(cfg).read() and "I like this one" in open(cfg).read())
check("...and Home stops asking", not now["ask"])
showlevel.undo(cfg, data)
back = load()
check("Undo: just the one that was on", showlevel.values(back)["matchDay.stadium"] and sum(showlevel.values(back).values()) == 1
      and back["matchDay"]["liveCard"] is False)
showlevel.pick(cfg, data, "full")
check("Full show: all 41, and the four free ones", all(showlevel.values(load()).values()))
showlevel.pick(cfg, data, "essential")
check("Essential: none", not any(showlevel.values(load()).values()))
try:
    showlevel.pick(cfg, data, "everything")
    check("an unknown level is refused", False)
except ValueError:
    check("an unknown level is refused", showlevel.level_of(load()) == "essential")
try:
    showlevel.pick(cfg, data, "full", lambda c: 1 / 0)
except ZeroDivisionError:
    pass
check("a config that wouldn't load is never written", showlevel.level_of(load()) == "essential")
for bad in ("", "[]", '{"before": 5, "picked": []}', '{"before": {"values": [1]}}'):
    with open(os.path.join(data, "showlevel.json"), "w") as f:
        f.write(bad)
    showlevel.state(load(), data)
    showlevel.undo(cfg, data)
    showlevel.first_unlock(data, True)
check("a damaged showlevel.json never stops the board", True)
os.unlink(os.path.join(data, "showlevel.json"))
got = [showlevel.first_unlock(data, x) for x in (False, False, True, True, True)]
check("Premium arriving is noticed once", got == [False, False, True, False, False])
os.unlink(os.path.join(data, "showlevel.json"))
check("...and not on a board that already had it", not showlevel.first_unlock(data, True))
os.unlink(os.path.join(data, "showlevel.json"))

# ------------------------------------------------------------------ Show me, drawn
app = App(cfg, preview=True)
app.ctx.http.override = lambda key: None
app.ctx.recorder.enabled = False
keys = showme.keys(app)
check("%d switches have a Show me" % len(keys), all(k in FIELDS for k in keys) and set(showme.FREE) <= set(keys))
free = [k for k in paths if FIELDS[k][0] == "bool" and not settings.premium_of(k.split(".")) and k not in keys]
check("every free switch in the groups has one %s" % (free or ""), not free)
kept = sorted(os.listdir(data))
for k in showme.FREE:
    seq = list(showme.frames(app, k))
    secs = sum(d for _, d in seq)
    if not (seq and all(im.size == (128, 32) for im, _ in seq) and 2.5 <= secs <= 21):
        check("%s: %d frames, %.1f s" % (k, len(seq), secs), False)
check("each free one draws, in 3 to 20 seconds, and nothing is saved", sorted(os.listdir(data)) == kept)
check("the look and the edges are put back", design.margin() == 1)

# ------------------------------------------------------------------ over the web, on a running board
import socket  # noqa: E402
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
threading.Thread(target=web.serve, args=(app, port), daemon=True).start()
threading.Thread(target=app.run_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % port


def ask(path, body=None):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if "json" in r.headers.get("Content-Type", "") else raw)
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, (json.loads(raw) if raw[:1] == b"{" else raw)


def until(fn, secs=8.0):
    t = time.time()
    while time.time() - t < secs:
        if fn():
            return True
        time.sleep(0.05)
    return False


for _ in range(60):
    try:
        ask("/api/status")
        break
    except OSError:
        time.sleep(0.1)
up = lambda: ask("/api/status")[1]["showing_me"]  # noqa: E731
code, d = ask("/api/settings")
check("Setup gets the groups, the levels and what can be shown", code == 200 and len(d["show"]["groups"]) == 11
      and d["show"]["samples"] == keys and d["show"]["extras"] == showlevel.EXTRAS)
check("Show me puts it on the panel", ask("/api/showme", {"key": "matchDay.crowdCard"})[0] == 200 and until(lambda: up() == "matchDay.crowdCard"))
frame = app.display.last_frame.convert("RGB").tobytes()
check("another one takes its place", ask("/api/showme", {"key": "matchDay.subsBoard"})[0] == 200
      and until(lambda: up() == "matchDay.subsBoard") and until(lambda: app.display.last_frame.convert("RGB").tobytes() != frame))
check("Stop takes it off, and the first one doesn't come back", ask("/api/showme", {"stop": True})[0] == 200
      and until(lambda: up() == "" and app.current not in ("made-up teams", "message")))
check("nothing to show: it says so", ask("/api/showme", {"key": "matchDay.startBefore"})[0] == 400)
playing, app._fav_playing = app._fav_playing, lambda: True
code, r = ask("/api/showme", {"key": "matchDay.crowdCard"})
check("never over your own game (%s)" % r.get("error"), code == 400 and "playing" in r["error"])
app._fav_playing = playing
code, r = ask("/api/showlevel", {"level": "recommended"})
if PACK:
    check("a level saves from the phone", code == 200 and r["level"] == "recommended" and showlevel.level_of(load()) == "recommended")
    check("...and undoes", ask("/api/showlevel", {"undo": True})[1]["level"] == "essential")
    code, page = ask("/show")
    check("the page: three levels, their pictures, the tour", code == 200 and all(x.encode() in page for x in
          ("Essential", "33 of 41 extras", "Full show", "60-second tour")))
    pics = {lv: ask("/api/showlevel/picture.png?level=" + lv)[1] for lv in showlevel.NAMES}
    check("...three different pictures", all(p[:4] == b"\x89PNG" for p in pics.values()) and len(set(pics.values())) == 3)
    ask("/api/showlevel", {"later": True})
    check("Not now: Home stops asking", not ask("/api/showlevel")[1]["ask"])
else:
    check("the free board: no levels to pick, no page, no tour", code == 400 and ask("/show")[0] == 404 and ask("/api/tour", {})[0] == 404
          and not ask("/api/showlevel")[1]["here"])
    check("...and a Premium switch's Show me isn't offered", "matchDay.tifo" not in keys
          and ask("/api/showme", {"key": "matchDay.tifo"})[0] == 400)
print("ALL OK" if good else "SOME CHECKS FAILED")
sys.stdout.flush()
os._exit(0 if good else 1)
