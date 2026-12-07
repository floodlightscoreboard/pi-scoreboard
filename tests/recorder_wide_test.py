#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Health › Record US sports: a manual recording that reads every live game on the US boards
closely (each league's scoreboard and the live games' match pages, in turn), so a sport's
match day can be built from real games. trim_recording keeps every live game of such a file.

    python3 tests/recorder_wide_test.py
"""
import gzip
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import demo  # noqa: E402
from scoreboard import recorder, replay  # noqa: E402
from scoreboard.app import App  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def nfl_event(gid, state):
    return {"id": gid, "date": "2026-11-10T01:15Z", "competitions": [{
        "id": gid, "status": {"type": {"state": state, "completed": state == "post", "detail": "Q3 4:12"},
                              "period": 3, "displayClock": "4:12"},
        "competitors": [{"homeAway": "home", "score": "17", "team": {"id": "1%s" % gid, "abbreviation": "H%s" % gid,
                                                                      "displayName": "Home %s" % gid}},
                        {"homeAway": "away", "score": "10", "team": {"id": "2%s" % gid, "abbreviation": "A%s" % gid,
                                                                      "displayName": "Away %s" % gid}}],
        "situation": {"downDistanceText": "3rd & 4 at KC 35", "possession": "1%s" % gid}}]}


asked = []


def override(key):
    asked.append(key)
    if "/football/nfl/scoreboard" in key:
        later = nfl_event("403", "pre")
        later["competitions"][0]["date"] = later["date"] = "2099-01-01T01:15Z"      # not started yet
        return {"events": [nfl_event("401", "in"), nfl_event("402", "in"), later]}
    if "/football/nfl/summary" in key:
        return {"header": {"competitions": [{}]}, "drives": {"current": {"description": "8 plays, 52 yards"}}}
    if "/scoreboard" in key:
        return {"events": []}
    return demo.override(key)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "cfg.yaml")
with open(cfg, "w") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
            "boards:\n  - {type: clock}\n  - {type: league, league: nfl}\n  - {type: league, league: prem}\n"
            % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
app.ctx.http.override = override
rec = app.ctx.recorder
recorder.WIDE_EVERY = 0.2
wide = [b.lg for b in app.boards if getattr(b, "kind", "") == "league" and b.lg.sport == "football"]
check("the NFL board's league is the one to read", [lg.espn for lg in wide] == ["nfl"])
rec.manual(1, "test", wide=wide)
time.sleep(1.5)
info = rec.info()
check("Health shows what's read and how many games are live: %s, %s live" % (info["wide"], info["wide_live"]),
      info["wide"] == ["NFL"] and info["wide_live"] == 2)
rec.manual(0)
time.sleep(0.5)
rec.stop_session()
files = rec.files()
check("a recording was made: %s" % [f["name"] for f in files], files and files[0]["name"].endswith("_US.jsonl.gz"))
data = recorder.read(os.path.join(rec.folder, files[0]["name"]))
keys = [k for _, k, _ in data["answers"]]
pages = {k.split("event=")[1].split("&")[0] for k in keys if "/nfl/summary" in k}
check("the header says which leagues were read: %s" % data["header"].get("wide"), data["header"].get("wide") == ["nfl"])
check("the NFL scoreboard is in it", any("/nfl/scoreboard" in k for k in keys))
check("...with ESPN's game state (the situation) as it came: %s" % next(
    (d["events"][0]["competitions"][0].get("situation") for _, k, d in data["answers"] if "/nfl/scoreboard" in k), None),
      any("situation" in d["events"][0]["competitions"][0] for _, k, d in data["answers"] if "/nfl/scoreboard" in k))
check("both live games' match pages, the game not yet started left alone: %s" % sorted(pages), pages == {"401", "402"})
check("the reader stops with the recording", not rec._wide and not (rec._wide_thread and rec._wide_thread.is_alive()))

# trim keeps every live game of a US recording
out = os.path.join(tmp, "trimmed.jsonl.gz")
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "trim_recording.py"),
                    os.path.join(rec.folder, files[0]["name"]), out], capture_output=True, text=True)
with gzip.open(out, "rt") as f:
    head = json.loads(f.readline())
check("trim_recording keeps every live game of a US recording: %s" % head.get("trimmed"),
      sorted(head.get("trimmed", {}).get("games", [])) == ["401", "402"])
check("...and it replays", len(recorder.read(out)["answers"]) >= 3 and replay is not None)

# the Health button
page = open(os.path.join(ROOT, "scoreboard", "health_page.py"), encoding="utf-8").read()
check("Health has the button", "Record US sports, 4 hours" in page and "recset(4,1)" in page)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
