#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The control page's PIN (review W12) and What's new (W10), against a real preview
board on a spare port: open without a PIN; with one, pages ask for it, the API says
so, Shortcuts get in with an X-PIN header, wrong guesses slow down, remembered
devices survive a restart, and removing the PIN opens it again. What's new shows once
after an update and not on a new install.

    python3 tests/control_test.py
"""
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import pin, whatsnew  # noqa: E402
from scoreboard.version import version  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ---------------------------------------------------------------- the PIN itself
h = pin.hash_pin("2468")
check("the PIN is kept as a salted hash", "2468" not in json.dumps(h) and len(h["salt"]) == 32 and
      pin.hash_pin("2468")["hash"] != h["hash"])
cfg = {"controlPin": h}
check("the right PIN matches, a wrong one doesn't", pin.matches(cfg, "2468") and not pin.matches(cfg, "2469"))
check("4 to 8 digits only", pin.valid_pin("1234") and pin.valid_pin("12345678") and not pin.valid_pin("123") and
      not pin.valid_pin("12a4") and not pin.valid_pin("123456789"))
check("no PIN set = open", not pin.enabled({}) and not pin.enabled({"controlPin": None}) and pin.enabled(cfg))
tmp = tempfile.mkdtemp()
g = pin.Gate(tmp)
waits = [g.check(cfg, "10.0.0.9", "0000")[1] for _ in range(6)]
check("five free guesses, then a minute's wait (%s)" % waits, waits[:4] == [0, 0, 0, 0] and waits[4] >= 59)
check("...even the right PIN waits", g.check(cfg, "10.0.0.9", "2468") == (False, g.wait("10.0.0.9")))
check("...another address isn't held up", g.check(cfg, "10.0.0.7", "2468") == (True, 0))
tok = g.new_session()
check("a remembered device is remembered after a restart", pin.Gate(tmp).valid(tok) and not pin.Gate(tmp).valid("x"))
with open(os.path.join(tmp, "sessions.json")) as f:
    check("...and only a hash of its token is on the SD card", tok not in f.read())
g.end_all()
check("changing the PIN forgets every device", not pin.Gate(tmp).valid(tok))
shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- What's new
tmp = tempfile.mkdtemp()
st = whatsnew.state(tmp, ran_before=False)
check("a new install has nothing unseen", st["unseen"] == [] and st["version"] == version())
shutil.rmtree(tmp)
tmp = tempfile.mkdtemp()
st = whatsnew.state(tmp, ran_before=True)                         # a board that has run before
check("updated from before What's new: this version's note shows (%s)" % [n["version"] for n in st["unseen"]],
      [n["version"] for n in st["unseen"]] == [whatsnew.NOTES[0][0]])
whatsnew.mark_seen(tmp, "2026.10.19.1")
check("from an older version: everything since then", [n["version"] for n in whatsnew.state(tmp)["unseen"]] ==
      [v for v, _, _ in whatsnew.NOTES if whatsnew._key(v) > whatsnew._key("2026.10.19.1")])
whatsnew.mark_seen(tmp)
check("once seen, it's gone", whatsnew.state(tmp)["unseen"] == [] and len(whatsnew.state(tmp)["notes"]) >= 3)
check("the newest note is this version", whatsnew.NOTES[0][0] == version())
shutil.rmtree(tmp)

# ---------------------------------------------------------------- a real board
s = socket.socket()
s.bind(("127.0.0.1", 0))
PORT = s.getsockname()[1]
s.close()
tmp = tempfile.mkdtemp()
cfg_path = os.path.join(tmp, "config.yaml")
shutil.copy(os.path.join(ROOT, "config.starter.yaml"), cfg_path)
with open(cfg_path, "a") as f:
    f.write("dataDir: %s\n" % os.path.join(tmp, "data"))


def start():
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "main.py"), "-c", cfg_path, "--preview", "--port", str(PORT)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        time.sleep(0.5)
        try:
            req("GET", "/login")
            return p
        except OSError:
            pass
    raise SystemExit("the board didn't start")


def req(method, path, body=None, cookie="", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    hd = dict(headers or {})
    if cookie:
        hd["Cookie"] = cookie
    data = None
    if body is not None:
        data = json.dumps(body)
        hd["Content-Type"] = "application/json"
    c.request(method, path, body=data, headers=hd)
    r = c.getresponse()
    out = (r.status, r.read(), dict(r.getheaders()))
    c.close()
    return out


def jcookie(r):
    return (r[2].get("Set-Cookie") or "").split(";")[0]


# this phone has typed the code off the board before (panelcode_test.py covers that), so it may set the first PIN
KNOWN = "sb_session=" + pin.Gate(os.path.join(tmp, "data")).new_session()
proc = start()
try:
    check("no PIN: the Board page opens", req("GET", "/")[0] == 200)
    check("...and Next board works without one", req("POST", "/api/next")[0] == 200)
    st = json.loads(req("GET", "/api/whatsnew")[1])
    check("What's new answers (version %s)" % st["version"], st["version"] == version())
    check("a phone the board doesn't know can't set the PIN", req("POST", "/api/pin/set", {"pin": "2468"})[0] == 403)
    r = req("POST", "/api/pin/set", {"pin": "12"}, cookie=KNOWN)
    check("a 2-digit PIN is refused", r[0] == 400)
    r = req("POST", "/api/pin/set", {"pin": "2468"}, cookie=KNOWN)
    me = jcookie(r)
    check("PIN set; this device stays in", r[0] == 200 and me.startswith("sb_session=") and "HttpOnly" in r[2]["Set-Cookie"])
    with open(cfg_path) as f:
        txt = f.read()
    check("config.yaml has the hash, not the PIN", "controlPin:" in txt and "2468" not in txt)
    r = req("GET", "/")
    check("another device: the Board page goes to the PIN page", r[0] == 302 and r[2]["Location"] == "/login?next=/")
    r = req("GET", "/settings")
    check("...so does Settings", r[0] == 302 and r[2]["Location"].startswith("/login"))
    r = req("GET", "/api/status")
    check("the API says it's locked", r[0] == 401 and json.loads(r[1])["locked"])
    check("the live view needs it too", req("GET", "/frame.png")[0] == 401)
    check("...and the Almanac download", req("GET", "/almanac.csv")[0] in (401, 302))
    check("the PIN page and the app icon don't", req("GET", "/login")[0] == 200 and req("GET", "/icon-192.png")[0] == 200)
    check("a POST without it does nothing", req("POST", "/api/screen?on=0")[0] == 401)
    check("the remembered device gets in", req("GET", "/", cookie=me)[0] == 200 and
          req("GET", "/api/status", cookie=me)[0] == 200)
    check("a made-up cookie doesn't", req("GET", "/api/status", cookie="sb_session=abc")[0] == 401)
    check("a Shortcut with X-PIN gets in", req("POST", "/api/next", headers={"X-PIN": "2468"})[0] == 200)
    check("...with the wrong one, it doesn't", req("POST", "/api/next", headers={"X-PIN": "1111"})[0] == 401)
    r = req("POST", "/api/login", {"pin": "2468"})
    other = jcookie(r)
    check("logging in on another device", r[0] == 200 and other and other != me)
    st = json.loads(req("GET", "/api/pin", cookie=me)[1])
    check("Settings: PIN on, devices remembered (%d)" % st["devices"], st["set"] and st["devices"] >= 2)
    codes = [req("POST", "/api/login", {"pin": "0000"})[0] for _ in range(5)]
    r = req("POST", "/api/login", {"pin": "2468"})
    check("wrong guesses: %s, then even the right PIN waits" % codes, codes[:4] == [401] * 4 and codes[4] == 429 and
          r[0] == 429 and json.loads(r[1])["wait"] > 0)
    r = req("POST", "/api/pin/set", {"pin": "1357", "current": "9999"}, cookie=me)
    check("changing it needs the current PIN", r[0] == 400 and "2468" not in r[1].decode())
    proc.terminate()
    proc.wait(10)
    proc = start()
    check("after a restart, the remembered device is still in", req("GET", "/api/status", cookie=me)[0] == 200)
    check("...and the PIN still holds", req("GET", "/api/status")[0] == 401)
    r = req("POST", "/api/pin/lock", cookie=other)
    check("Lock this device", r[0] == 200 and req("GET", "/api/status", cookie=other)[0] == 401)
    # (the wrong-guess wait is for this address, so wait it out with a fresh board for the last steps)
    proc.terminate()
    proc.wait(10)
    proc = start()
    r = req("POST", "/api/pin/set", {"pin": "1357", "current": "2468"}, cookie=me)
    me2 = jcookie(r)
    check("changed to a new PIN", r[0] == 200 and req("GET", "/api/status", cookie=me2)[0] == 200)
    check("...and the old device cookie is forgotten", req("GET", "/api/status", cookie=me)[0] == 401)
    r = req("POST", "/api/pin/remove", {"current": "1357"}, cookie=me2)
    check("PIN removed: open again", r[0] == 200 and req("GET", "/")[0] == 200 and req("GET", "/api/status")[0] == 200)
    with open(cfg_path) as f:
        check("...and gone from config.yaml", "controlPin" not in f.read())
finally:
    proc.terminate()
    proc.wait(10)
    shutil.rmtree(tmp, ignore_errors=True)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
