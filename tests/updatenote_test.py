#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""A full or failing SD card in the middle of an update (audit, 25 Dec 2026). Before it replaces a file the updater leaves
a note that brings the old version back if the power goes half-way. When the card wouldn't save that note nothing said
so, and the update went on without it. Now it stops there, with nothing changed: for the board and for a premium pack.
Also here: a league table is asked for through TV Sync, so it can wait for your TV.

In a copy of the scoreboard, through the real updater, with the card refusing the note.

    python3 tests/updatenote_test.py
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp()
board = os.path.join(tmp, "pi-scoreboard")
shutil.copytree(ROOT, board, ignore=lambda d, names: [n for n in names if n in (
    "data", ".git", "dist", "__pycache__", "golden", "recordings", "premium", "premium.old", "premium.new", "config.yaml", ".private-words")
    or n.startswith((".venv", "out_")) or n.endswith((".pyc", ".bak"))])
with open(os.path.join(board, "scoreboard", "signing.py"), "a", encoding="utf-8") as f:
    f.write("\n\nKEYS = ()\n")                      # the updates made here aren't signed (signing_test.py's are)
CFG = os.path.join(board, "config.yaml")
shutil.copy2(os.path.join(board, "config.starter.yaml"), CFG)
OLD = open(os.path.join(board, "VERSION")).read().strip()


def package(version):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(board):
            rel = os.path.relpath(base, board).replace(os.sep, "/")
            dirs[:] = [d for d in dirs if d not in ("data", "premium", "__pycache__") and not d.startswith("premium.")]
            for fn in files:
                if fn != "config.yaml" and not fn.endswith((".pyc", ".pre-update")):
                    data = open(os.path.join(base, fn), "rb").read()
                    arc = fn if rel == "." else rel + "/" + fn
                    zf.writestr("pi-scoreboard/" + arc, (version + "\n").encode() if arc == "VERSION" else data)
    return buf.getvalue()


def pack(version):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("pi-scoreboard-premium/PACK.json", json.dumps({"name": "pi-scoreboard-premium", "version": version, "requires": OLD}))
        zf.writestr("pi-scoreboard-premium/scoreboard/nothing.py", "V = %r\n" % version)
    return buf.getvalue()


RUN = r'''
import errno, json, os, sys
sys.path.insert(0, os.getcwd())
from scoreboard import bootguard, updater
what, zip_, refuse = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
real, asked = os.replace, {}
def replace(a, b, **k):
    n = os.path.basename(b)
    asked[n] = asked.get(n, 0) + 1
    if asked[n] in refuse.get(n, []):
        raise OSError(errno.ENOSPC, "No space left on device")
    return real(a, b, **k)
os.replace = replace
ok, steps = updater.install(open(zip_, "rb").read(), os.path.abspath("config.yaml"))
print("ANSWER" + json.dumps([ok, steps]))
'''


def install(data, refuse):
    path = os.path.join(tmp, "update.zip")
    with open(path, "wb") as f:
        f.write(data)
    r = subprocess.run([sys.executable, "-c", RUN, "x", path, json.dumps(refuse)], cwd=board, capture_output=True, text=True, timeout=300)
    line = next((x for x in r.stdout.splitlines() if x.startswith("ANSWER")), None)
    if line is None:
        print(r.stdout[-1500:], r.stderr[-1500:])
        return None, []
    return json.loads(line[6:])


def state():
    """Every file of the board and its pack, but its data."""
    out = {}
    for base, dirs, files in os.walk(board):
        dirs[:] = [d for d in dirs if d not in ("data", "__pycache__")]
        for fn in files:
            if not fn.endswith((".pyc", ".pre-update")):
                p = os.path.join(base, fn)
                out[os.path.relpath(p, board)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


def start():
    r = subprocess.run([sys.executable, "-c", "from scoreboard import bootguard; print(bootguard.starting() or '')"], cwd=board,
                       capture_output=True, text=True, timeout=120)
    return r.stdout.strip()


was = state()
new = package("2099.1.1.1")
ok, steps = install(new, {"update_pending.json": [1]})
check("the card won't save the way back: the update stops (%s)" % " / ".join(steps[-2:]), ok is False and steps[-1] == "Nothing was changed." and "SD card" in steps[-2])
check("...with every file as it was, and nothing left behind", state() == was)
check("...and the board starts as usual", start() == "")

ok, steps = install(new, {"update_pending.json": [2]})
check("it won't save that the update finished: it says the old one comes back", ok and any("comes back when the board restarts" in s for s in steps))
said = start()
check("...and it does, at the next start (%s)" % said[:60], open(os.path.join(board, "VERSION")).read().strip() == OLD and OLD in said)
check("...every file", state() == was)

P = os.path.join(board, "premium")
os.makedirs(os.path.join(P, "scoreboard"))
with zipfile.ZipFile(io.BytesIO(pack("2099.1.1.1"))) as z:
    for n in z.namelist():
        with open(os.path.join(P, *n.split("/")[1:]), "wb") as f:
            f.write(z.read(n))
was = state()
ok, steps = install(pack("2099.1.1.2"), {"pack_pending.json": [1]})
check("the same for a premium pack: it stops (%s)" % " / ".join(steps[-2:]), ok is False and steps[-1] == "Nothing was changed.")
check("...and the pack you have is still there", state() == was)
ok, steps = install(pack("2099.1.1.2"), {"premium.old": [1]})
check("the old pack can't be moved aside: it's left where it is", ok is False and state() == was)
ok, steps = install(pack("2099.1.1.2"), {})
check("a card with room: the new pack goes in", ok is True and json.load(open(os.path.join(P, "PACK.json")))["version"] == "2099.1.1.2")
shutil.rmtree(tmp, ignore_errors=True)

# ------------------------------------------------------------------ the table and your TV
from types import SimpleNamespace as NS  # noqa: E402

from scoreboard.espn import ESPN  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

entry = {"team": {"id": "1", "abbreviation": "HAR", "displayName": "Harbour"}, "stats": [{"name": "gamesPlayed", "displayValue": "3"}, {"name": "points", "displayValue": "9"}]}
answer = {"children": [{"name": "", "standings": {"entries": [entry]}}]}
e = ESPN(NS(get_json=lambda *a, **k: answer, peek=lambda *a: answer), None)
lg = LEAGUES["epl"]
check("no TV Sync: the table as ESPN has it", e.standings(lg)[0]["rows"][0]["points"] == e.standings_held(lg)[0]["rows"][0]["points"] == "9")
e.tvsync = NS(table_for_tv=lambda league, groups: [{"name": "as your TV has it", "rows": groups[0]["rows"]}])
check("with it: the one your TV has got to, for every way of asking", e.standings(lg)[0]["name"] == e.standings_held(lg)[0]["name"] == "as your TV has it")
e.tvsync = NS()
check("an older pack without it: as before", e.standings(lg)[0]["rows"][0]["points"] == "9")
e.tvsync = NS(table_for_tv=lambda league, groups: 1 / 0)
import logging  # noqa: E402

logging.disable(logging.CRITICAL)
check("if that breaks: no table, rather than one that gives the score away", e.standings(lg) == [])

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
