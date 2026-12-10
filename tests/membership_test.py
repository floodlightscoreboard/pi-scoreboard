#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Premium updates paused (membership.py): what the licence server says, the daily check, the
reminder's timing and conditions, Remind me less, renewing and unlinking.

    python3 tests/membership_test.py
"""
import os
import sys
import tempfile
import time
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import requests  # noqa: E402

from scoreboard import design, licence, membership  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp()
membership.PATH = os.path.join(tmp, "premium_status.json")
licence.KEY_FILE = os.path.join(tmp, "premium_key")
open(licence.KEY_FILE, "w").write("k" * 64)
CFG = {"updates": {"licenceServer": "https://licence.example"}}


class Answer:
    def __init__(self, code, body):
        self.status_code, self._body = code, body

    def json(self):
        return self._body


SERVER = {"code": 200, "calls": 0}
PACK = {"version": "2026.12.12.1", "url": "https://x/p.zip", "sha256": "a" * 64}


def fake_get(url, params=None, headers=None, timeout=None):
    SERVER["calls"] += 1
    if SERVER["code"] == "down":
        raise requests.ConnectionError("no route")
    if SERVER["code"] == 200:
        return Answer(200, PACK)
    return Answer(SERVER["code"], {"message": "This membership isn't active."})


requests.get = fake_get
requests.post = lambda *a, **k: Answer(200, {"ok": True})          # never the real licence server

# ---------------------------------------------------------------- what the server says
licence.latest(CFG)
check("an active membership: no reminder", membership.state()["status"] == "active" and not membership.paused())
SERVER["code"] = 402
try:
    licence.latest(CFG)
except licence.LicenceError:
    pass
st = membership.state()
check("402: paused, since now", st["status"] == "paused" and abs(st["since"] - time.time()) < 5 and membership.paused())
now = time.time()
check("due at 10:00", membership.reminder_due(10, now))
check("not before 8am", not membership.reminder_due(7, now))
check("not from 10pm", not membership.reminder_due(22, now))
membership.shown(now)
check("shown: not again within the hour", not membership.reminder_due(10, now + 3500))
check("...but after it", membership.reminder_due(10, now + 3601))
membership.set_less(True)
check("Remind me less: not again for a day", not membership.reminder_due(10, now + 7200) and
      membership.reminder_due(10, now + 86401))
try:
    licence.latest(CFG)
except licence.LicenceError:
    pass
check("still paused at the next check: when it was last shown is kept", membership.state()["shown"] == now and
      membership.state()["less"])
membership.set_less(False)
SERVER["code"] = 200
licence.latest(CFG)
check("renewed: active again, no reminder", not membership.paused() and not membership.reminder_due(10, now + 99999))

SERVER["code"] = 402
try:
    licence.latest(CFG)
except licence.LicenceError:
    pass
check("lapsed again: a fresh reminder straight away", membership.reminder_due(12))
SERVER["code"] = 401
try:
    licence.latest(CFG)
except licence.LicenceError:
    pass
check("401 (unlinked on the server): no reminder", membership.state()["status"] == "unlinked" and not membership.paused())
SERVER["code"] = 402
try:
    licence.latest(CFG)
except licence.LicenceError:
    pass
os.remove(licence.KEY_FILE)
check("no key on the board: no reminder", not membership.paused())
open(licence.KEY_FILE, "w").write("k" * 64)
check("the key back: paused again", membership.paused())
licence.unlink(dict(CFG, updates={"licenceServer": ""}))
check("Unlink this board: the reminder's gone with the key", not membership.paused() and membership.state() == {})
open(licence.KEY_FILE, "w").write("k" * 64)

# ---------------------------------------------------------------- the daily check
membership._first = time.time() + 600
check("not in the first minutes after starting", not membership.check_due())
membership._first = 0
check("then due (never checked)", membership.check_due())
SERVER["code"], SERVER["calls"] = 200, 0
membership.tick(lambda: CFG)
for _ in range(50):
    if not membership._busy.is_set() and SERVER["calls"]:
        break
    time.sleep(0.05)
check("the poller's tick asks the server once, in the background", SERVER["calls"] == 1)
check("...then not again for a day", not membership.check_due() and membership.check_due(time.time() + 86401))
SERVER["code"] = "down"
membership.check(CFG)
c = membership.state()["checked"]
check("the server down: the state stands, tried again in an hour",
      membership.state()["status"] == "active" and not membership.check_due(c + 86400 - 3700) and
      membership.check_due(time.time() + 3601))
os.remove(licence.KEY_FILE)
check("no key: never checks", not membership.check_due(time.time() + 10 ** 6))
open(licence.KEY_FILE, "w").write("k" * 64)

# ---------------------------------------------------------------- the card
img = membership.card()
check("the QR code on the left", img.getpixel((5, 5)) != (0, 0, 0) or img.getpixel((6, 6)) != (0, 0, 0))
check("PAUSED in gold", any(img.getpixel((x, y)) == design.c("HONOUR") for x in range(30, 80) for y in range(8, 15)))
check("128x64 too", membership.card(128, 64).size == (128, 64))

# ---------------------------------------------------------------- on the board
import live_demo as ld  # noqa: E402
from scoreboard.app import App  # noqa: E402

cfgp = os.path.join(tmp, "c.yaml")
open(cfgp, "w").write(ld.CONFIG % (os.path.join(tmp, "d"), "4s"))
app = App(cfgp, preview=True)
app.ctx.http.override = ld.override
app.ctx.clock.freeze(datetime(2026, 12, 12, 11, 0, tzinfo=LON))
SERVER["code"] = 402
try:
    licence.latest(CFG)
except licence.LicenceError:
    pass
played = []
app.play = lambda scenes, **k: played.append((scenes, k)) or False
app.screen_on = lambda: True
app._fav_playing = lambda: False
check("paused, 11:00, nothing on: due between boards", app._paused_due())
check("...and it's one of the between-board extras", "paused" in app.BETWEEN)
for label, setup, undo in (("spoiler mode", lambda: setattr(app.ctx, "spoiler", lambda: True),
                            lambda: setattr(app.ctx, "spoiler", lambda: False)),
                           ("a celebration", lambda: setattr(app, "_celebrating", True),
                            lambda: setattr(app, "_celebrating", False)),
                           ("your live game", lambda: setattr(app, "_fav_playing", lambda: True),
                            lambda: setattr(app, "_fav_playing", lambda: False)),
                           ("the screen off", lambda: setattr(app, "screen_on", lambda: False),
                            lambda: setattr(app, "screen_on", lambda: True))):
    setup()
    check("not during %s" % label, not app._paused_due())
    undo()
app.ctx.clock.freeze(datetime(2026, 12, 12, 23, 0, tzinfo=LON))
check("not at 11pm", not app._paused_due())
app.ctx.clock.freeze(datetime(2026, 12, 12, 11, 0, tzinfo=LON))
check("shown between boards: 5 seconds", app._paused_spot() and played and played[0][0][0].duration == 5.0)
check("...then not again this hour", not app._paused_due())

print("ALL OK" if good else "SOME CHECKS FAILED")
sys.exit(0 if good else 1)
