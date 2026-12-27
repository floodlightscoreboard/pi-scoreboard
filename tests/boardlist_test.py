#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Add, duplicate and remove boards from Settings (review W5), on a copy of the starter
config: every kind can be added, bad answers are refused, new boards land next to
their own sort, a removal undoes exactly, and the board still starts afterwards.

    python3 tests/boardlist_test.py
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import yaml  # noqa: E402

from scoreboard import boardlist as bl  # noqa: E402
from scoreboard import settings  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp()
cfg_path = os.path.join(tmp, "config.yaml")
shutil.copy(os.path.join(ROOT, "config.starter.yaml"), cfg_path)
with open(cfg_path, "a") as f:
    f.write("dataDir: %s\n" % os.path.join(tmp, "data"))


def boards():
    with open(cfg_path) as f:
        return yaml.safe_load(f)["boards"]


def text():
    with open(cfg_path) as f:
        return f.read()


kinds = lambda: [str(b.get("type")) + ":" + str(b.get("league", b.get("team", ""))) for b in boards()]  # noqa: E731
n0 = len(boards())

# ---------------------------------------------------------------- what the page offers
cat = bl.catalogue(yaml.safe_load(text()))
check("fifteen kinds of board to add", len(cat["types"]) == 15 and {t["kind"] for t in cat["types"]} ==
      {"league", "countdown", "leaderboard", "fights", "tennis", "cricket", "fixtures", "clock", "weather", "text", "stocks", "gifs", "fpl",
       "spotify", "calendar"})
check("competitions in three groups, the ones on the board marked",
      [g["group"] for g in cat["leagues"]] == ["Rugby", "Football", "US sports"] and "prem" in cat["have"])

# ---------------------------------------------------------------- adding each kind
r = bl.add(cfg_path, {"kind": "league", "league": "lions"})
b = boards()
check("the Lions added after the last rugby board (%d)" % r["index"],
      b[r["index"]] == {"type": "league", "league": "lions"} and b[r["index"] + 1].get("league") == "epl")
t = text()
check("...above the FOOTBALL divider, with a comment saying where it came from",
      t.index("league: lions") < t.index("# ---------------- FOOTBALL") and
      "# British & Irish Lions (added in Settings)" in t)
r = bl.add(cfg_path, {"kind": "league", "league": "sixnations"})
check("a second Six Nations board takes the starter's settings",
      boards()[r["index"]].get("standings") == {"enabled": True} and boards()[r["index"]].get("advanceDays") == 7)
r = bl.add(cfg_path, {"kind": "countdown", "team": "Bath Rugby", "league": "prem"})
b = boards()[r["index"]]
check("a countdown goes under the clock (no countdowns yet), with the team's cups too",
      boards()[r["index"] - 1]["type"] in ("clock", "fixtures") and b["team"] == "Bath Rugby" and
      b["leagues"][0] == "prem" and len(b["leagues"]) > 1)
r2 = bl.add(cfg_path, {"kind": "countdown", "team": "Arsenal", "league": "epl"})
check("...and the next countdown goes after it", r2["index"] == r["index"] + 1)
r = bl.add(cfg_path, {"kind": "leaderboard", "league": "dpwt"})
check("DP World Tour golf: a table layout, named properly",
      boards()[r["index"]]["layout"] == "table" and r["title"] == "DP World Tour")
r = bl.add(cfg_path, {"kind": "weather", "place": {"label": "Bath", "lat": 51.38, "lon": -2.36}})
b = boards()[r["index"]]
check("weather for a chosen place: its own position, no 'location' to look up",
      b["latitude"] == 51.38 and b["longitude"] == -2.36 and "location" not in b and b["label"] == "Bath" and
      "enabled" not in b)
r = bl.add(cfg_path, {"kind": "weather", "place": {"label": "Bath"}})
check("weather with just a name (search not reachable): the board looks it up", boards()[r["index"]]["location"] == "Bath")
r = bl.add(cfg_path, {"kind": "text", "text": "Come on|you Saints"})
check("a message", boards()[r["index"]]["text"] == "Come on|you Saints")
r = bl.add(cfg_path, {"kind": "stocks", "symbols": "FTSE, AAPL ,BARC.L"})
check("stocks: symbols tidied into a list", boards()[r["index"]]["symbols"] == ["FTSE", "AAPL", "BARC.L"])
r = bl.add(cfg_path, {"kind": "fpl", "teamId": "1234567"})
check("FPL with a team ID", boards()[r["index"]]["teamId"] == 1234567)
for k in ("clock", "fixtures", "gifs", "spotify"):
    r = bl.add(cfg_path, {"kind": k})
    check("%s added (switched on)" % k, boards()[r["index"]]["type"] == k and "enabled" not in boards()[r["index"]])

# ---------------------------------------------------------------- refused
for body, why in (({"kind": "toaster"}, "an unknown kind"), ({"kind": "league", "league": "nope"}, "an unknown league"),
                  ({"kind": "league", "league": "pga"}, "golf as a league"),
                  ({"kind": "countdown", "team": "<b>x</b>", "league": "prem"}, "a strange team name"),
                  ({"kind": "countdown", "team": "Bath", "league": ""}, "a countdown without a league"),
                  ({"kind": "weather", "place": {"label": ""}}, "weather with no place"),
                  ({"kind": "weather", "place": {"label": "X", "lat": 95, "lon": 0}}, "a place off the globe"),
                  ({"kind": "text", "text": "x" * 81}, "a message that's too long"),
                  ({"kind": "stocks", "symbols": "AAPL; rm -rf"}, "odd stock symbols"),
                  ({"kind": "fpl", "teamId": "12ab"}, "an FPL ID that isn't a number")):
    before = text()
    try:
        bl.add(cfg_path, body)
        check("refused %s" % why, False)
    except ValueError as e:
        check("refused %s (%s), file untouched" % (why, e), text() == before)

# a change that would break the board isn't written
before = text()
try:
    bl.add(cfg_path, {"kind": "clock"}, validate=lambda cfg: (_ for _ in ()).throw(ValueError("broken")))
    check("a change that fails the check isn't written", False)
except ValueError:
    check("a change that fails the check isn't written", text() == before)

# ---------------------------------------------------------------- duplicate
n = len(boards())
src = boards()[2]
r = bl.duplicate(cfg_path, 2)
check("duplicate: an exact copy just below (%s)" % r["title"], boards()[3] == src and len(boards()) == n + 1)
try:
    bl.duplicate(cfg_path, 999)
    check("duplicate refuses a board that isn't there", False)
except ValueError:
    check("duplicate refuses a board that isn't there", True)

# ---------------------------------------------------------------- remove and undo
before = text()
idx = next(i for i, b in enumerate(boards()) if b.get("league") == "prem")
r = bl.remove(cfg_path, idx)
check("removed %s" % r["title"], all(b.get("league") != "prem" for b in boards()) and bl.undo_title() == r["title"])
check("...with its rugby divider still in place", "# ---------------- RUGBY" in text())
r = bl.undo(cfg_path)
check("undo puts it back exactly (the file is as it was)", text() == before and bl.undo_title() is None)
try:
    bl.undo(cfg_path)
    check("only one undo", False)
except ValueError:
    check("only one undo", True)
bl.remove(cfg_path, len(boards()) - 1)
bl._undo["at"] -= bl.UNDO_FOR + 1
try:
    bl.undo(cfg_path)
    check("undo runs out after ten minutes", False)
except ValueError:
    check("undo runs out after ten minutes", True)
cfgd = yaml.safe_load(text())
ci = next(i for i, b in enumerate(cfgd["boards"]) if b["type"] == "countdown")
check("removing a countdown warns about the match-day show", "match-day" in bl.warning(cfgd, ci))
one = os.path.join(tmp, "one.yaml")
with open(one, "w") as f:
    f.write("boards:\n  - type: clock\n")
try:
    bl.remove(one, 0)
    check("the only board can't be removed", False)
except ValueError as e:
    check("the only board can't be removed (%s)" % e, True)

# ---------------------------------------------------------------- the Settings page and the board itself
d = settings.describe(yaml.safe_load(text()))
check("Settings lists every board (%d), each with its warning field" % len(d["boards"]),
      len(d["boards"]) == len(boards()) and all("warn" in b for b in d["boards"]))
from scoreboard.app import App  # noqa: E402
try:
    app = App(cfg_path, preview=True)
    check("the board starts with all %d boards (%d at the start)" % (len(app.boards), n0), len(app.boards) == len(boards()))
except Exception as e:
    check("the board starts: %s" % e, False)
shutil.rmtree(tmp, ignore_errors=True)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
