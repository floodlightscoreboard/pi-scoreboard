#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The flight recorder (audit P0.1): every scene the board shows is logged with
where it came from and why; a celebration in the middle of a board splits it;
banners, skips, the corner bug and the Director's decisions are noted; the day's
summary, repeats, the CSV, the Health page API, tidying and the off switch.

    python3 tests/flight_test.py
"""
import csv
import http.client
import io
import json
import os
import shutil
import socket
import sqlite3
import sys
import tempfile
import threading
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import redesign_demo as rd  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
from scoreboard import flight as fmod  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.scenes import Static  # noqa: E402
from scoreboard.render import canvas  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "cfg.yaml")
with open(cfg, "w") as f:
    f.write(rd.CONFIG % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = rd.override
fl = app.ctx.flight
check("on by default, kept 30 days", fl.enabled and fl.keep_days == 30)
tz = app.ctx.clock.tz
today = datetime.now(tz).date().isoformat()
img = canvas(128, 32)

# ---------------------------------------------------------------- scenes as the app plays them
app.play([Static(img, 0.2)], why=("rotation", "Gallagher Premiership", "Gallagher Premiership", "rotation", 0))
app.play([Static(img, 0.1)], why=("director", "LEI v SAL (PREM)", "game:1", "LEI-SAL 60: rival, close, late"))
app.play([Static(img, 0.1)], why=("rotation", "Gallagher Premiership", "Gallagher Premiership", "rotation", 420))
app.current = "weather"
app._now = ("board", app.boards[0])
app.play([Static(img, 0.1)])                                           # no why: from what's on
fl.flush(force=True)
rows = fl.rows(time.time() - 60, time.time() + 1)
check("each scene logged with source, name and reason (%d)" % len(rows), len(rows) == 4 and
      rows[0][2:6] == ("rotation", "Gallagher Premiership", "Gallagher Premiership", "rotation") and
      rows[1][2] == "director" and "rival" in rows[1][5])
check("...for as long as it was on (%.2f s)" % rows[0][1], 0.15 <= rows[0][1] <= 0.6)
check("...with how old its data was (420 s)", rows[2][6] == 420)
check("...the profile and TV Sync delay at the time", rows[0][7] == "" and rows[0][8] == 0.0)
check("a scene without a reason is still logged, from what's on", rows[3][2] == "rotation" and rows[3][3] == "weather")

# a celebration in the middle of a board: the board pauses and carries on
tok = fl.begin("rotation", "Premier League")
time.sleep(0.15)
inner = fl.begin("celebration", "celebration", reason="your team scored")
time.sleep(0.1)
fl.end(inner)
time.sleep(0.1)
fl.end(tok)
fl.flush(force=True)
r2 = fl.rows(time.time() - 2, time.time() + 1)[-3:]
check("a celebration splits the board it interrupted (board, celebration, board carried on)",
      [x[2] for x in r2] == ["rotation", "celebration", "rotation"] and r2[2][9] == 1 and
      all(x[1] > 0.05 for x in r2))

# moments and decisions
fl.mark("skip", "La Liga", "the Director: nothing live, nothing new")
fl.mark("banner", "EPL GOAL ARS 2-1 CHE", "alert", 6.6)
fl.mark("corner", "LEI v SAL", "LEI-SAL 60", 8)
app.ctx.director.note("extra showing for LEI-SAL 60: rival, close, late")
fl.flush(force=True)
notes = fl.notes(time.time() - 5, time.time() + 1)
check("the Director's decisions are logged too", not PACK or notes and notes[-1][1] == "director" and "LEI-SAL" in notes[-1][2])

# screen off: one row, however many 15 s sleeps
for _ in range(3):
    t = fl.begin("screen_off", "screen off")
    time.sleep(0.05)
    fl.end(t)
fl.flush(force=True)
offs = [r for r in fl.rows(time.time() - 5, time.time() + 1) if r[2] == "screen_off"]
check("screen off is one row, not one a sleep (%d)" % len(offs), len(offs) == 1 and offs[0][1] >= 0.1)

# ---------------------------------------------------------------- the day's summary
s = fl.summary(today, tz)
src = {x["source"]: x for x in s["sources"]}
check("summary: time by source (%s)" % ", ".join("%s %ds" % (k, v["secs"]) for k, v in src.items()),
      {"rotation", "director", "celebration", "screen_off"} <= set(src) and src["rotation"]["pct"] > 0)
check("summary: the Premiership shown twice inside 10 minutes counts as a repeat (%d)" % s["repeats"],
      s["repeats"] == 1 and s["repeat_examples"][0][0] == "Gallagher Premiership")
check("summary: banners, corner badges, skips, decisions", (s["banners"], s["corner_bugs"], s["skips"]) == (1, 1, 1)
      and (s["decisions"] >= 1 or not PACK))
all_today = fl.rows(*fl._day_bounds(today, tz))
check("summary: time shown with out-of-date data (%d s)" % s["stale_secs"],
      s["stale_secs"] == round(sum(r[1] for r in all_today if r[6])))
check("summary: the boards with the most time", s["top"] and s["top"][0]["name"] in ("Gallagher Premiership",
                                                                                       "Premier League"))
check("days with a log, today first", fl.days(tz)[:1] == [today])

text = fl.csv(7, tz)
rows_csv = list(csv.reader(io.StringIO(text)))
check("CSV: header, every scene, then the decisions", rows_csv[0][:3] == ["time", "seconds", "source"] and
      any(r[2:3] == ["director"] for r in rows_csv) and (not PACK or any(r[1:2] == ["director"] for r in rows_csv)))

# ---------------------------------------------------------------- the real loop logs too
app2_dir = tempfile.mkdtemp(dir=tmp)
cfg2 = os.path.join(app2_dir, "cfg.yaml")
with open(cfg2, "w") as f:
    f.write(rd.CONFIG % os.path.join(app2_dir, "data"))
app2 = App(cfg2, preview=True)
app2.ctx.http.override = rd.override
th = threading.Thread(target=app2.run_forever, daemon=True)
th.start()
time.sleep(4)
app2.stopping = True
app2.wake.set()
th.join(5)
app2.ctx.flight.flush(force=True)
live_rows = app2.ctx.flight.rows(time.time() - 60, time.time() + 1)
check("the running board logs what it shows (%s)" % ", ".join("%s:%s" % (r[2], r[3]) for r in live_rows[:3]),
      live_rows and live_rows[0][2] == "rotation" and live_rows[0][3] == "clock")

# ---------------------------------------------------------------- tidying, and off
db = sqlite3.connect(fl.path)
db.execute("INSERT INTO scenes VALUES (?,?,?,?,?,?,?,?,?,?)", (time.time() - 40 * 86400, 5, "rotation", "old", "old",
                                                               "", None, "", 0, 0))
db.commit()
db.close()
fl._pruned = 0
fl.mark("skip", "x")
fl.flush(force=True)
check("rows older than 30 days are tidied away", not fl.rows(0, time.time() - 30 * 86400))
fl.configure({"enabled": False})
n0 = len(fl.rows(0, time.time() + 1))
app.play([Static(img, 0.05)], why=("rotation", "off test"))
check("switched off: nothing more is logged", len(fl.rows(0, time.time() + 1)) == n0)
fl.configure({})

# ---------------------------------------------------------------- the Health page
s_ = socket.socket()
s_.bind(("127.0.0.1", 0))
PORT = s_.getsockname()[1]
s_.close()
from scoreboard import web  # noqa: E402
threading.Thread(target=web.serve, args=(app, PORT), daemon=True).start()
time.sleep(1.0)


def get(p):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    c.request("GET", p)
    r = c.getresponse()
    out = (r.status, r.read(), dict(r.getheaders()))
    c.close()
    return out


st, body, _ = get("/api/flight")
d = json.loads(body)
check("/api/flight gives today's summary and the days", st == 200 and d["summary"]["day"] == today and d["days"])
st, body, _ = get("/api/flight?day=nonsense")
check("...a bad day falls back to today", st == 200 and json.loads(body)["summary"]["day"] == today)
st, body, hd = get("/flight.csv?days=7")
check("/flight.csv downloads", st == 200 and body.startswith(b"time,seconds,source") and
      "attachment" in hd.get("Content-Disposition", ""))
st, body, _ = get("/health")
check("Health page has the card", b"What the board showed" in body)
check("source names for the page cover every source the app uses",
      all(k in fmod.SOURCES for k in ("rotation", "live", "other_live", "live_round", "director", "matchday",
                                       "celebration", "almanac", "party", "between", "message", "show_now", "hold",
                                       "ember", "idle", "screen_off")))
app.ctx.flight.close()
app2.ctx.flight.close()
shutil.rmtree(tmp, ignore_errors=True)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
