#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""A dropped connection is tried again at once (net.retrying_session), and old code an update left
behind is taken out at start-up (tidycode.py). 22 Nov 2026: the owner's board logged "Couldn't connect"
every 30-60 minutes ("Connection reset by peer", the next request fine), and ran an old copy of the
stats module left over from before the free/premium split.

    python3 tests/net_retry_test.py
"""
import os
import socket
import struct
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import requests  # noqa: E402
from scoreboard import net, tidycode  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ---------------------------------------------------------------- a site that drops the first connection
SEEN = {"n": 0, "drop": 1}
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", 0))
srv.listen(8)
PORT = srv.getsockname()[1]


def serve():
    while True:
        try:
            c, _ = srv.accept()
        except OSError:
            return
        c.recv(65536)
        SEEN["n"] += 1
        if SEEN["n"] <= SEEN["drop"]:
            c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))   # a reset, not a goodbye
            c.close()
            continue
        body = b'{"ok": true}'
        c.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n"
                  b"Connection: close\r\n\r\n%s" % (len(body), body))
        c.close()


threading.Thread(target=serve, daemon=True).start()
URL = "http://127.0.0.1:%d/apis/site/v2/sports/football/nfl/scoreboard" % PORT

plain = requests.Session()
try:
    plain.get(URL, timeout=5)
    check("(a plain session fails on a reset, as the board did)", False)
except requests.exceptions.ConnectionError:
    check("(a plain session fails on a reset, as the board did)", True)

SEEN["n"], SEEN["drop"] = 0, 1
h = net.Http()
data = h.get_json(URL, ttl=0)
check("a reset connection is tried again at once, and the answer arrives", data == {"ok": True} and SEEN["n"] == 2)
check("...with nothing for Health to warn about", (h.status.get("127.0.0.1:%d" % PORT) or {}).get("failed", 0) == 0)

SEEN["n"], SEEN["drop"] = 0, 99
h2 = net.Http()
h2.get_json(URL, ttl=0)
st = h2.status.get("127.0.0.1:%d" % PORT) or {}
check("a site that keeps dropping is still reported, with the real reason: %s" % st.get("error"),
      st.get("failed") == 1 and "connection" in (st.get("error") or "") and SEEN["n"] == 2)

e = requests.exceptions.ConnectionError("HTTPSConnectionPool: Failed to resolve 'site.api.espn.com' "
                                        "(NameResolutionError: Temporary failure in name resolution)")
check("an address lookup failure is told apart", "address lookup failed" in net.friendly(e))
e = requests.exceptions.ConnectionError("HTTPSConnectionPool(host='api.jolpi.ca', port=443): Max retries exceeded "
                                        "(Caused by ReadTimeoutError(\"Read timed out. (read timeout=10.0)\"))")
check("a slow site (Jolpica, 23 Nov) isn't blamed on the Pi's connection", net.friendly(e).startswith("Timed out"))

SEEN["n"], SEEN["drop"] = 0, 1
try:
    net.Http().session.post(URL, data=b"x", timeout=5)
except requests.exceptions.ConnectionError:
    pass
check("sending something (POST) is never repeated", SEEN["n"] == 1)

SEEN["n"], SEEN["drop"] = 0, 1
signed = net.Http().post_form(URL, {"grant_type": "refresh_token"})
check("...but a sign-in form (Spotify's token) is asked once more after a reset", signed == {"ok": True}
      and SEEN["n"] == 2)

# ---------------------------------------------------------------- 23 Nov: keep-alives, and quiet retries
import logging  # noqa: E402
import socket as _s  # noqa: E402
pm = net.Http().session.get_adapter("https://site.api.espn.com").poolmanager
opts = pm.connection_pool_kw.get("socket_options") or []
check("connections send keep-alives, so an idle one isn't forgotten on the way",
      (_s.SOL_SOCKET, _s.SO_KEEPALIVE, 1) in opts and (_s.IPPROTO_TCP, _s.TCP_NODELAY, 1) in opts)


class Catch(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.seen = []

    def emit(self, record):
        self.seen.append(record.getMessage())


catch = Catch()
logging.getLogger().addHandler(catch)
logging.getLogger().setLevel(logging.INFO)
SEEN["n"], SEEN["drop"] = 0, 1
net.Http().get_json(URL, ttl=0)
logging.getLogger().removeHandler(catch)
check("a retry that worked isn't a warning in Recent problems (%d warnings)" % len(catch.seen),
      SEEN["n"] == 2 and not any(m.startswith("Retrying") for m in catch.seen))
srv.close()

# ---------------------------------------------------------------- old code left behind by an update
root = tempfile.mkdtemp()
os.makedirs(os.path.join(root, "scoreboard", "boards", "__pycache__"))
os.makedirs(os.path.join(root, "scoreboard", "__pycache__"))
os.makedirs(os.path.join(root, "premium", "scoreboard"))
os.makedirs(os.path.join(root, "data"))
for rel in ("scoreboard/__init__.py", "scoreboard/cards.py", "scoreboard/stats.py", "scoreboard/boards/sports.py",
            "scoreboard/boards/old_board.py", "scoreboard/__pycache__/stats.cpython-311.pyc",
            "scoreboard/__pycache__/cards.cpython-311.pyc", "premium/scoreboard/stats.py", "data/notes.py",
            "main.py"):
    open(os.path.join(root, *rel.split("/")), "w").write("# x\n")
check("a git checkout (no CODEFILES) is left alone", tidycode.stale(root) == [] and tidycode.tidy(root) == [])
open(os.path.join(root, "CODEFILES"), "w").write("# the code files\nscoreboard/__init__.py\nscoreboard/cards.py\n"
                                                 "scoreboard/boards/sports.py\n")
check("files the version doesn't have are found", tidycode.stale(root) == ["scoreboard/boards/old_board.py",
                                                                          "scoreboard/stats.py"])
gone = tidycode.tidy(root)
exists = lambda rel: os.path.exists(os.path.join(root, *rel.split("/")))  # noqa: E731
check("...and taken out, with their compiled copies", gone == ["scoreboard/boards/old_board.py", "scoreboard/stats.py"]
      and not exists("scoreboard/stats.py") and not exists("scoreboard/__pycache__/stats.cpython-311.pyc"))
check("everything else stays: the version's own code, the premium pack, data, main.py",
      all(exists(r) for r in ("scoreboard/cards.py", "scoreboard/__pycache__/cards.cpython-311.pyc",
                              "premium/scoreboard/stats.py", "data/notes.py", "main.py", "scoreboard/boards/sports.py")))

print("\nAll good." if good else "\nSOMETHING FAILED.")
sys.exit(0 if good else 1)
