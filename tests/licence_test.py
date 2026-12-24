#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Unlocking Premium (licence.py) and the premium pack from the licence server (release.py), against a
pretend licence server on this computer.

    python3 tests/licence_test.py

Nothing here talks to the real licence server, Patreon or GitHub.
"""
import hashlib
import io
import json
import os
import socket
import stat
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def pack_zip(v):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("premium/PACK.json", json.dumps({"version": v}))
        z.writestr("premium/__init__.py", "")
    return buf.getvalue()


# ---------------------------------------------------------------- a pretend licence server
S = {"polls": 0, "approve_after": 2, "answer": "ok", "key": "k" * 43, "seen": [], "latest": 200,
     "zip": pack_zip("2026.12.1.1"), "started": [], "unlinked": 0, "sha": None, "interval": 5}


class FakeLicence(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _seen(self):
        S["seen"].append((self.command, self.path.split("?")[0], self.headers.get("Authorization")))

    def do_POST(self):
        self._seen()
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/v1/link/start":
            S["started"].append(body)
            S["polls"] = 0
            return self._json(200, {"device_code": "dev-123", "user_code": "FLD7-KQ2X", "url": BASE + "/v1/link",
                                    "url_complete": BASE + "/v1/link?code=FLD7-KQ2X", "interval": S["interval"],
                                    "expires_in": 900})
        if self.path == "/v1/link/poll":
            S["polls"] += 1
            if S["polls"] < S["approve_after"]:
                return self._json(200, {"status": "pending"})
            if S["answer"] == "ok":
                return self._json(200, {"status": "ok", "key": S["key"]})
            return self._json(200, {"status": S["answer"]})
        if self.path == "/v1/board/unlink":
            S["unlinked"] += 1
            return self._json(200, {"ok": True})
        self._json(404, {})

    def do_GET(self):
        self._seen()
        if self.path.startswith("/v1/pack/latest"):
            if self.headers.get("Authorization") != "Bearer " + S["key"]:
                return self._json(401, {"message": "unknown board"})
            if S["latest"] == 402:
                return self._json(402, {"status": "former_patron", "message": "This membership has ended."})
            sha = S["sha"] or hashlib.sha256(S["zip"]).hexdigest()
            return self._json(200, {"version": "2026.12.1.1", "requires": "2026.11.19.1", "sha256": sha,
                                    "size": len(S["zip"]), "name": "pi-scoreboard-premium-2026.12.1.1.zip",
                                    "beta": False, "notes": "Better reels.",
                                    "url": BASE + "/v1/pack/download/p.zip?exp=1&sig=abc"})
        if self.path.startswith("/v1/pack/download/"):
            self.send_response(200)
            self.send_header("Content-Length", str(len(S["zip"])))
            self.end_headers()
            self.wfile.write(S["zip"])
            return
        self._json(404, {})


srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeLicence)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % srv.server_address[1]

tmp = tempfile.mkdtemp()
from scoreboard import panelcode, licence, release, updater, qr    # noqa: E402

licence.KEY_FILE = os.path.join(tmp, "data", "premium_key")
licence.ID_FILE = os.path.join(tmp, "data", "board_id")
release.TOKEN_FILE = os.path.join(tmp, "data", "github_token")
release.save_token("github-secret-token")
updater.pack_version = lambda: "2026.11.19.1"
CFG = {"updates": {"licenceServer": BASE + "/"}}

# ---------------------------------------------------------------- the server setting
check("the launch server is built in, over https",
      licence.DEFAULT_SERVER.startswith("https://") and licence.server({}) == licence.DEFAULT_SERVER)
_default, licence.DEFAULT_SERVER = licence.DEFAULT_SERVER, ""
check("no licence server set: Premium sign-in not offered", licence.server({}) == "" and not licence.ready({}))
check("an https server is used as given", licence.server({"updates": {"licenceServer": "https://p.example/"}})
      == "https://p.example")
check("plain http is refused except on this Pi (the key never travels unencrypted)",
      licence.server({"updates": {"licenceServer": "http://p.example"}}) == "" and licence.server(CFG) == BASE)
check("rubbish isn't a server", licence.server({"updates": {"licenceServer": "premium"}}) == "")

# ---------------------------------------------------------------- linking
linked = []
lk = licence.Linker(lambda: CFG, on_linked=lambda: linked.append(1), sleep=lambda s: None)
st = lk.start(wait=True)
check("the board shows the server's code", st["code"] == "FLD7-KQ2X" and st["url"].endswith("/v1/link"))
check("the board asked until the owner confirmed, then kept its key", lk.status()["state"] == "linked"
      and licence.key() == S["key"] and linked == [1])
check("the key file is the owner's alone (0600)", stat.S_IMODE(os.stat(licence.KEY_FILE).st_mode) == 0o600)

# `scoreboard premium status` without sudo can't read the key (26 Nov 2026: it said "not linked")
import argparse  # noqa: E402
import contextlib  # noqa: E402
from scoreboard import cli  # noqa: E402
_cfg, _has, _access = cli._config, licence.has_key, os.access
cli._config = lambda: CFG


def status_text():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli.cmd_premium(argparse.Namespace(action="status"))
    return buf.getvalue()


check("premium status: linked", "is linked" in status_text())
licence.has_key = lambda: False
os.access = lambda path, mode: False if path == licence.KEY_FILE else _access(path, mode)
check("...without sudo it says to use sudo, not 'not linked'", "Run it with sudo" in status_text()
      and "not linked" not in status_text())
os.access = _access
cli._config, licence.has_key = _cfg, _has
sent = S["started"][-1]
check("only a random board ID, a name and the version are sent",
      set(sent) == {"board_id", "name", "version"} and len(sent["board_id"]) >= 8
      and sent["name"].startswith("Scoreboard "))
bid = licence.board_id()
check("the board ID is kept, so linking again replaces the old key", licence.board_id() == bid == sent["board_id"])

for answer, state in (("denied", "denied"), ("expired", "expired")):
    S["answer"] = answer
    lk2 = licence.Linker(lambda: CFG, sleep=lambda s: None)
    lk2.start(wait=True)
    check("the owner's '%s' reaches the board" % answer, lk2.status()["state"] == state
          and lk2.status().get("message"))
S["answer"] = "ok"
try:
    licence.Linker(lambda: {}).start()
    check("no server: unlocking says it isn't available yet", False)
except licence.LicenceError as e:
    check("no server: unlocking says it isn't available yet", "isn't available" in str(e))
licence.DEFAULT_SERVER = _default

# ---------------------------------------------------------------- the pack from the licence server
S["seen"].clear()
info = release.check(CFG, pack=True)
check("a linked board's premium pack comes from the licence server", info.get("source") == "licence"
      and info["latest"] == "2026.12.1.1" and info["newer"] and info["notes"] == "Better reels.")
check("the install steps name the Premium server", release.source(info) == "the Premium server")
steps = []
data = release.download(info["release"], steps, updater.PACK_MAX)
check("the pack is downloaded and checked against the server's SHA-256 (no SHA256SUMS needed)",
      data == S["zip"] and any("Checksum matches" in x for x in steps))
auths = {(p, a) for m, p, a in S["seen"]}
check("the board's key goes only to the licence server's pack check",
      ("/v1/pack/latest", "Bearer " + S["key"]) in auths)
check("the GitHub token is never sent to the licence server or its download link",
      all("github-secret-token" not in (a or "") for m, p, a in S["seen"])
      and ("/v1/pack/download/p.zip", None) in auths)
check("...and only goes to GitHub", "Authorization" in release._headers(url="https://api.github.com/repos/x")
      and "Authorization" not in release._headers(url=BASE + "/v1/pack/download/p.zip")
      and "Authorization" not in release._headers(url="https://api.github.com.evil.example/"))

S["sha"] = "0" * 64
try:
    release.download(release.check(CFG, pack=True)["release"], [], updater.PACK_MAX)
    check("a pack that doesn't match the server's SHA-256 isn't installed", False)
except release.ReleaseError as e:
    check("a pack that doesn't match the server's SHA-256 isn't installed", "checksum" in str(e))
S["sha"] = None
S["zip"] = pack_zip("2026.11.1.1")
try:
    release.download(release.check(CFG, pack=True)["release"], [], updater.PACK_MAX)
    check("a pack whose PACK.json says another version isn't installed", False)
except release.ReleaseError as e:
    check("a pack whose PACK.json says another version isn't installed", "says it's version" in str(e))
S["zip"] = pack_zip("2026.12.1.1")

S["latest"] = 402
try:
    release.check(CFG, pack=True)
    check("a lapsed membership: told why, nothing installed", False)
except release.ReleaseError as e:
    check("a lapsed membership: told why, nothing installed", "ended" in str(e))
S["latest"] = 200

# ---------------------------------------------------------------- unlinking
licence.unlink(CFG)
check("unlinking tells the server and forgets the key", S["unlinked"] == 1 and not licence.has_key()
      and not licence.ready(CFG))
release.TOKEN_FILE = os.path.join(tmp, "nothing")
S["seen"].clear()
asked = []
release.releases = lambda repo, pack=False: asked.append(repo) or []      # (no real GitHub here)
try:
    release.check(dict(CFG, updates=dict(CFG["updates"], premiumRepo="nobody/none")), pack=True)
except release.ReleaseError:
    pass
check("an unlinked board goes back to GitHub for the pack (never the licence server)",
      not S["seen"] and asked == ["nobody/none"])

# ---------------------------------------------------------------- Health › Premium
from scoreboard import web  # noqa: E402
from scoreboard.app import App  # noqa: E402

home = os.path.join(tmp, "app")
os.makedirs(home)
with open(os.path.join(home, "config.yaml"), "w", encoding="utf-8") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
            "webUI: {enabled: false}\nwatchdog: false\nalmanac: {catchUpDays: 0}\n"
            "updates: {licenceServer: '%s'}\nboards:\n  - {type: clock}\n" % (os.path.join(home, "data"), BASE))
app = App(os.path.join(home, "config.yaml"), preview=True)
app.ctx.http.override = lambda key: None
sk = socket.socket()
sk.bind(("127.0.0.1", 0))
port = sk.getsockname()[1]
sk.close()
threading.Thread(target=web.serve, args=(app, port), daemon=True).start()
for _ in range(50):
    try:
        socket.create_connection(("127.0.0.1", port), 0.2).close()
        break
    except OSError:
        time.sleep(0.1)


def http(path, post=False, origin=None, cookie=None, body=b""):
    h = {"Origin": origin} if origin else {}
    if cookie:
        h["Cookie"] = cookie
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=body if post else None,
                                 method="POST" if post else "GET", headers=h)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read()
            return r.status, (json.loads(body) if r.headers.get_content_type() == "application/json" else body)
    except urllib.error.HTTPError as e:
        return e.code, None


try:
    S["interval"], S["polls"] = 2, 0
    code, p = http("/api/premium")
    check("Health shows Premium (not unlocked) when a licence server is set",
          code == 200 and p["available"] and not p["linked"])
    check("...and another website can't start a link", http("/api/premium/link", True, "https://evil.example")[0] == 403)
    code, p = http("/api/premium/link", True)
    check("Unlock Premium: Health gets the code and the address", p.get("ok") and p.get("code") == "FLD7-KQ2X"
          and p.get("state") == "waiting" and p.get("url", "").endswith("/v1/link"))
    msg = getattr(app, "_message", None)
    check("...and the code goes on the panel too", bool(msg) and "FLD7-KQ2X" in msg[0])
    code, png = http("/api/premium/qr.png")
    check("...with a QR code to scan", code == 200 and png[:8] == b"\x89PNG\r\n\x1a\n")
    for _ in range(40):
        p = http("/api/premium")[1]
        if p.get("state") != "waiting":
            break
        time.sleep(0.25)
    check("once the owner confirms, Health says it's unlocked", p.get("state") == "linked" and p["linked"])
    check("no code to scan once linked", http("/api/premium/qr.png")[0] == 404)
    S["unlinked"] = 0
    refused = [http(u, True)[0] for u in ("/api/premium/unlink", "/api/premium/link")]
    check("a phone the board doesn't know can't unlink it, or link it to somebody else %s" % refused,
          refused == [403, 403] and S["unlinked"] == 0 and http("/api/premium")[1]["linked"])
    panelcode.secrets.randbelow = lambda n: 402917
    http("/api/code/show", True)
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/api/code" % port, data=b'{"code": "402917"}',
                                                       method="POST"), timeout=20) as r:
        known = r.headers["Set-Cookie"].split(";")[0]
    code, p = http("/api/premium/unlink", True, cookie=known)
    check("Unlink this board, once the code's been typed", p.get("ok") and not p["linked"] and S["unlinked"] == 1)
finally:
    app.stopping = True
    for fn in (app.ctx.flight.close, getattr(getattr(app.ctx.almanac, "db", None), "close", lambda: None)):
        try:
            fn()
        except Exception:
            pass

# ---------------------------------------------------------------- the QR code in a terminal
art = qr.terminal("https://premium.example/v1/link?code=FLD7-KQ2X")
rows = art.splitlines()
check("sudo scoreboard premium link draws a QR code in the terminal",
      len(rows) > 10 and len(set(map(len, rows))) == 1 and "▄" in art)

print("\nAll good." if good else "\nSOMETHING FAILED.")
srv.shutdown()
sys.exit(0 if good else 1)
