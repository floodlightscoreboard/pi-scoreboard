#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Automatic restore after a bad update (audit P0.5): a deliberately broken update that
passes the Update page's own test (it compiles and loads the settings) but falls over
when it starts for real must put the previous version back by itself.

In a copy of the scoreboard: install a version whose display loop raises, through the
real updater; start it the way systemd would, again and again; after three failed
starts the fourth puts the old version and the settings back and runs it. Plus: a
good update is cleared once it has been up a while, a normal stop isn't a failure,
and nothing happens without an update.

And from the audit of 24 Dec 2026: a version that freezes instead of falling over goes
back too (it used to be called good at 90 seconds), and so does a premium pack.

    python3 tests/bootguard_test.py
"""
import io
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import bootguard  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


SKIP = ("data", ".git", "dist", "__pycache__", "golden", "recordings")


def copy_tree(dst):
    for base, dirs, files in os.walk(ROOT):
        rel = os.path.relpath(base, ROOT)
        dirs[:] = [d for d in dirs if d not in SKIP and not (rel == "tests" and d.startswith("out"))
                   and not d.startswith(".venv")]
        for f in files:
            if f.endswith((".pyc", ".bak")) or f in ("config.yaml", ".private-words"):
                continue
            src = os.path.join(base, f)
            out = os.path.join(dst, rel, f)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copy2(src, out)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


tmp = tempfile.mkdtemp()
board = os.path.join(tmp, "pi-scoreboard")
copy_tree(board)
with open(os.path.join(board, "scoreboard", "signing.py"), "a", encoding="utf-8") as f:
    f.write("\n\nKEYS = ()\n")                      # the updates made here aren't signed (signing_test.py's are)
with open(os.path.join(board, "config.starter.yaml"), encoding="utf-8") as f:
    starter = f.read()
CFG = os.path.join(board, "config.yaml")
with open(CFG, "w", encoding="utf-8") as f:
    f.write(starter + "\nwelcome: settings before the update\n")
OLD = open(os.path.join(board, "VERSION")).read().strip()
BAD = "2099.1.1.1"
ENV = dict(os.environ, SCOREBOARD_HEALTHY_AFTER="3", PYTHONDONTWRITEBYTECODE="1")
PY = sys.executable


def make_zip(version, broken):
    """The board as a package, at another version; broken = the display loop raises at once, or "freeze" = it
    never comes back (with a watchdog that waits 6 seconds, not five minutes)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(board):
            rel = os.path.relpath(base, board)
            dirs[:] = [d for d in dirs if d not in SKIP]
            for fn in files:
                if fn in ("config.yaml",) or fn.endswith(".pyc"):
                    continue
                arc = "pi-scoreboard/" + (fn if rel == "." else rel.replace(os.sep, "/") + "/" + fn)
                data = open(os.path.join(base, fn), "rb").read()
                if arc == "pi-scoreboard/VERSION":
                    data = (version + "\n").encode()
                if broken == "freeze" and arc == "pi-scoreboard/scoreboard/app.py":
                    data = data.decode().replace("    def run_forever(self):\n", "    def run_forever(self):\n"
                                                 "        from .health import Watchdog\n        Watchdog(self, 6.0).start()\n"
                                                 "        time.sleep(600)\n", 1).encode()
                elif broken == "freeze" and arc == "pi-scoreboard/scoreboard/health.py":
                    data = data.decode().replace("            time.sleep(20)\n", "            time.sleep(1)\n", 1).encode()
                elif broken and arc == "pi-scoreboard/scoreboard/app.py":
                    src = data.decode()
                    src = src.replace("    def run_forever(self):\n",
                                      "    def run_forever(self):\n        raise RuntimeError('deliberately broken update')\n", 1)
                    data = src.encode()
                zf.writestr(arc, data)
    return buf.getvalue()


def make_pack(version):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("pi-scoreboard-premium/PACK.json", json.dumps({"name": "pi-scoreboard-premium", "version": version}))
        zf.writestr("pi-scoreboard-premium/scoreboard/madeup.py", "VERSION = %r\n" % version)
    return buf.getvalue()


def install(zdata):
    z = os.path.join(tmp, "update.zip")
    with open(z, "wb") as f:
        f.write(zdata)
    code = ("import json, sys; sys.path.insert(0, '.'); from scoreboard import updater; "
            "ok, steps = updater.install(open(%r, 'rb').read(), %r); print(json.dumps([ok, steps]))" % (z, CFG))
    r = subprocess.run([PY, "-c", code], cwd=board, capture_output=True, text=True, env=ENV, timeout=300)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return [False, [r.stdout[-500:], r.stderr[-1500:]]]


def start(wait=25.0, until=None):
    """One start, as systemd does it. Returns (exit code or None if still running, output, process)."""
    port = free_port()
    p = subprocess.Popen([PY, "main.py", "-c", CFG, "--preview", "--port", str(port)], cwd=board, env=ENV,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    t0 = time.time()
    while time.time() - t0 < wait:
        if p.poll() is not None:
            return p.returncode, p.stdout.read(), p
        if until is not None and until():
            break
        time.sleep(0.25)
    return None, "", p


def stop(p):
    p.send_signal(signal.SIGTERM)
    try:
        p.wait(timeout=20)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


def version():
    return open(os.path.join(board, "VERSION")).read().strip()


def boot():
    try:
        return json.load(open(os.path.join(board, "data", "boot.json")))
    except (OSError, ValueError):
        return {}


PENDING = os.path.join(board, "data", "update_pending.json")

# ---------------------------------------------------------------- 1. a broken update
ok, steps = install(make_zip(BAD, broken=True))
check("the broken version passes the Update page's own test (%s)" % (steps[-1] if steps else "-"), ok and version() == BAD)
check("...and the updater leaves a note to watch its first starts", os.path.exists(PENDING) and
      any("watched" in s for s in steps))
codes = []
for i in range(3):
    code, out, _ = start()
    codes.append(code)
check("three starts, each falls over (exit codes %s, 'deliberately broken' in the log)" % codes,
      all(c not in (None, 0) for c in codes) and "deliberately broken" in out)
check("...counted: %d failed starts" % boot().get("starts", 0), boot().get("starts") == 3 and version() == BAD)
code, out, p = start(wait=40, until=lambda: not os.path.exists(PENDING) and version() == OLD and
                     boot().get("last_restore") is not None)
time.sleep(5)                                    # the old version runs (and passes its own health check)
running = p.poll() is None
stop(p)
rest = boot().get("last_restore") or {}
check("the 4th start puts version %s back by itself (now %s)" % (OLD, version()), version() == OLD and rest.get("ok"))
check("...and runs it: the board is up %s" % ("and still running after 5 s" if running else "- NOT running"), running)
check("...with the settings as they were before the update", "settings before the update" in open(CFG).read())
check("...recorded for the Health page: %r" % rest.get("text", "")[:90],
      rest.get("bad") == BAD and rest.get("good") == OLD and "put back automatically" in rest.get("text", ""))
check("...with what went wrong kept for the Health page (%r)" % (rest.get("crash") or "").strip()[-60:],
      "deliberately broken update" in (rest.get("crash") or ""))
check("...and the note is cleared", not os.path.exists(PENDING))
info = bootguard.info(board)
check("Health sees it (restored, not watching)", info["restored"] and not info["watching"])

# ---------------------------------------------------------------- 2. a good update
GOOD = "2099.2.2.2"
ok, steps = install(make_zip(GOOD, broken=False))
check("a good update installs and is watched", ok and version() == GOOD and os.path.exists(PENDING))
code, out, p = start(wait=40, until=lambda: not os.path.exists(PENDING))
up = p.poll() is None
stop(p)
check("...once it has been up a while (3 s here, 90 s on the Pi) the note is cleared: the update is good",
      up and not os.path.exists(PENDING) and version() == GOOD and boot().get("good"))

# ---------------------------------------------------------------- 3. normal stops and no update
bootguard.note_update("x", "nowhere.zip", CFG, CFG + ".pre-update", board)
with open(os.path.join(board, "VERSION"), "w") as f:
    f.write("x\n")
for _ in range(5):
    bootguard.starting(board)
    bootguard.stopped(board)                     # systemctl stop / the Restart button
check("five starts each stopped normally don't add up to a failure (count %d)" % boot().get("starts", 0),
      boot().get("starts") == 0 and os.path.exists(PENDING))
for _ in range(3):
    bootguard.starting(board)
msg = bootguard.starting(board)
check("...but three crashes do; a missing backup is reported, not hidden: %r" % (msg or "")[:80],
      msg and "failed" in msg and not os.path.exists(PENDING) and boot()["last_restore"]["ok"] is False)
for _ in range(6):
    r = bootguard.starting(board)
check("with no update being watched, starts are never counted or acted on", r is None and boot().get("starts") == 0)
bootguard.note_update("y", "nowhere.zip", CFG, CFG + ".pre-update", board)
check("a note for another version (restored by hand) is dropped", bootguard.starting(board) is None
      and not os.path.exists(PENDING))
with open(os.path.join(board, "VERSION"), "w") as f:
    f.write(OLD + "\n")

# ---------------------------------------------------------------- 4. a version that freezes
with open(os.path.join(board, "VERSION"), "w") as f:
    f.write(OLD + "\n")
ICE = "2099.3.3.3"
ENV["INVOCATION_ID"] = "test"                       # (as a service: the watchdog ends it, and systemd starts it again)
ok, steps = install(make_zip(ICE, broken="freeze"))
check("a version that freezes passes the Update page's own test", ok and version() == ICE and os.path.exists(PENDING))
ends = []
for i in range(3):
    code, out, p = start(wait=60)
    ends.append((code, os.path.exists(PENDING), boot().get("starts")))
    if code is None:
        stop(p)
check("three starts: frozen for longer than the 3-second health check, never called good, each ended by the watchdog %s" % ends,
      [e[:2] for e in ends] == [(0, True)] * 3)
check("...and each counts as a failed start", [e[2] for e in ends] == [1, 2, 3])
code, out, p = start(wait=60, until=lambda: not os.path.exists(PENDING) and version() == OLD)
time.sleep(3)
running = p.poll() is None
stop(p)
check("the 4th start puts version %s back, and it runs" % OLD, version() == OLD and running)

# ---------------------------------------------------------------- 5. a premium pack
PACK = os.path.join(board, "premium")
OLDPACK, NOTE = PACK + ".old", os.path.join(board, "data", "pack_pending.json")


def pack():
    try:
        return json.load(open(os.path.join(PACK, "PACK.json")))["version"]
    except OSError:
        return None


shutil.rmtree(PACK, ignore_errors=True)
ok, steps = install(make_pack("1.1.1.1"))
check("a first pack goes in, watched (%s)" % steps[-2:], ok and pack() == "1.1.1.1" and os.path.exists(NOTE) and any("taken out again" in s for s in steps))
code, out, p = start(wait=40, until=lambda: not os.path.exists(NOTE))
stop(p)
check("...and it's good once the board has run with it", not os.path.exists(NOTE) and pack() == "1.1.1.1")
ok, steps = install(make_pack("2.2.2.2"))
check("the next one: the first is kept until it has shown it can run", ok and pack() == "2.2.2.2" and os.path.isdir(OLDPACK) and os.path.exists(NOTE))
for _ in range(3):
    check("...a failed start doesn't change anything yet", bootguard.starting(board) is None and pack() == "2.2.2.2") if _ == 2 else bootguard.starting(board)
msg = bootguard.starting(board)
check("the 4th start puts the first back: %r" % msg, msg and pack() == "1.1.1.1" and not os.path.exists(OLDPACK) and not os.path.exists(NOTE)
      and boot()["last_restore"]["ok"] and boot()["last_restore"]["bad"] == "Premium 2.2.2.2")
check("...and Health says so", "Premium 1.1.1.1 was put back" in bootguard.info(board)["restored"]["text"])
install(make_pack("3.3.3.3"))
for _ in range(5):
    bootguard.starting(board)
    bootguard.stopped(board)
check("starts that were stopped on purpose don't add up", pack() == "3.3.3.3" and bootguard.info(board)["watching"] and bootguard.info(board)["starts"] == 0)
check("a good one: the old pack goes", bootguard.healthy(board) and pack() == "3.3.3.3" and not os.path.exists(OLDPACK) and not os.path.exists(NOTE))

for when in ("before anything moved", "with the old one moved out", "with the new one in"):
    os.makedirs(PACK + ".new/scoreboard")
    json.dump({"version": "4.4.4.4"}, open(PACK + ".new/PACK.json", "w"))
    bootguard.note_pack("4.4.4.4", True, board, installing=True)
    if when != "before anything moved":
        os.replace(PACK, OLDPACK)
    if when == "with the new one in":
        os.replace(PACK + ".new", PACK)
    msg = bootguard.starting(board)
    check("the power goes %s: 3.3.3.3 is back" % when, pack() == "3.3.3.3" and "cut off" in msg and not os.path.exists(OLDPACK) and not os.path.exists(NOTE))
    shutil.rmtree(PACK + ".new", ignore_errors=True)
shutil.move(PACK, PACK + ".keep")
bootguard.note_pack("4.4.4.4", False, board, installing=True)
os.makedirs(PACK)
json.dump({"version": "4.4.4.4"}, open(PACK + "/PACK.json", "w"))
bootguard.starting(board)
check("...and a first pack that was cut off is taken out", pack() is None and not os.path.isdir(PACK))
shutil.move(PACK + ".keep", PACK)

# board and pack in one go
ok, steps = install(make_zip(BAD, broken=True))
ok2, steps = install(make_pack("5.5.5.5"))
check("the board and the pack updated together", ok and ok2 and version() == BAD and pack() == "5.5.5.5")
z = zipfile.ZipFile(json.load(open(PENDING))["backup"])
check("...and the copy of the old board has no pack in it", not [n for n in z.namelist() if n.startswith("premium")])
for _ in range(3):
    bootguard.starting(board)
msg = bootguard.starting(board)
check("...go back together: %r" % msg, version() == OLD and pack() == "3.3.3.3" and "Premium went back to 3.3.3.3" in msg
      and not os.path.exists(NOTE) and not os.path.exists(PENDING) and not os.path.exists(OLDPACK))
check("nothing is watched after that", bootguard.starting(board) is None and not bootguard.info(board)["watching"])

shutil.rmtree(tmp, ignore_errors=True)
print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
