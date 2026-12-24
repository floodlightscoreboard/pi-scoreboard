#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""What a stranger on the home Wi-Fi can and can't do to a board with no PIN, and guessing (the audit of 24 Dec 2026).
panelcode_test.py has the code on the board itself, bootguard_test.py the updates that freeze.

    python3 tests/safety_test.py
"""
import http.client
import http.server
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from scoreboard import logo_manager, net, pin  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp(prefix="sbsafe_")

# ------------------------------------------------------------------ 1. many PINs at once
gate, looked = pin.Gate(os.path.join(tmp, "gate")), []
cfg = {"controlPin": pin.hash_pin("4821")}
real, pin.matches = pin.matches, lambda c, p: (looked.append(p), time.sleep(0.02), real(c, p))[2]
ts = [threading.Thread(target=gate.check, args=(cfg, "10.0.0.9", "%04d" % i)) for i in range(100)]
[t.start() for t in ts]
[t.join() for t in ts]
check("a hundred wrong PINs sent together: five are looked at, then that address waits (%d)" % len(looked),
      len(looked) == pin.FREE_TRIES and gate.wait("10.0.0.9") > 0)
check("...the right one doesn't get in during the wait, and another phone isn't held up",
      gate.check(cfg, "10.0.0.9", "4821")[0] is False and gate.check(cfg, "10.0.0.8", "4821") == (True, 0))
pin.matches = real

# ------------------------------------------------------------------ 2. guessing a game's code
g = pin.Guesses()
check("a phone asking with last night's code, 500 times: never held up", not any(g.ok("a", "OLD1", False) for _ in range(500))
      and g.ok("a", "GOOD", True))
for i in range(19):
    g.ok("b", "AA%02d" % i, False)
check("nineteen different wrong codes: still let in with the right one", g.ok("b", "GOOD", True))
g.ok("b", "ZZZZ", False)
check("the twentieth: that address waits, even with the right one", not g.ok("b", "GOOD", True))
check("...and nobody else does", g.ok("c", "GOOD", True) and not g.ok("c", "", True))
g._by["b"][2] = 0.0
check("...until the wait is over", g.ok("b", "GOOD", True))
for r in range(6):
    g._by["b"][2] = 0.0
    for i in range(20):
        g.ok("b", "B%d%02d" % (r, i), False)
left = g._by["b"][2] - time.monotonic()
check("...which gets longer, up to a quarter of an hour (%d s)" % left, 890 < left <= 900)
for i in range(700):
    g.ok("ip%d" % i, "NOPE", False)
check("it doesn't grow for ever (%d addresses kept)" % len(g._by), len(g._by) <= 500)

# ------------------------------------------------------------------ 3. a picture's address
called = []


class Home(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        called.append(self.path)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"<html>your router")

    def log_message(self, *a):
        pass


home = http.server.HTTPServer(("127.0.0.1", 0), Home)
threading.Thread(target=home.serve_forever, daemon=True).start()
H = net.Http(os.path.join(tmp, "http"))


def fetch(address):
    try:
        return logo_manager._fetch(H, address)
    except ValueError as e:
        return str(e)


said = [fetch("http://%s:%d/reboot" % (h, home.server_port)) for h in ("127.0.0.1", "localhost", "[::ffff:127.0.0.1]", "0.0.0.0")]
check("the Pi itself is never called: %r" % said[0][:52], not called and all("from the web" in s for s in said))
for h in ("192.168.1.1", "10.0.0.138", "172.16.4.4", "169.254.1.1", "100.100.4.4", "[fe80::1]", "[fd00::5]", "[::1]", "224.0.0.1"):
    check("...nor %s" % h, "from the web" in fetch("http://%s/x.png" % h))
check("a name that isn't there says so", "check the address" in fetch("http://nothing.invalid/x.png"))
check("anything but http(s)", "check the address" in fetch("file:///etc/passwd") and "check the address" in fetch("http://"))


class Answer:
    def __init__(self, to=None, body=b""):
        self.is_redirect, self.headers, self.body = bool(to), {"Location": to}, body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def raise_for_status(self):
        pass

    def iter_content(self, n):
        return [self.body[i:i + n] for i in range(0, len(self.body), n)]


class Session:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def get(self, url, **k):
        assert k["allow_redirects"] is False and k["timeout"]
        self.asked.append(url)
        return self.pages[url]


names = {"pics.example": "93.184.215.14", "home.example": "192.168.1.1", "both.example": "93.184.215.14"}
real_lookup = socket.getaddrinfo
socket.getaddrinfo = lambda h, *a, **k: ([(2, 1, 6, "", (names[h], 0))] + ([(2, 1, 6, "", ("10.0.0.1", 0))] if h == "both.example" else [])
                                         if h in names else real_lookup(h, *a, **k))
buf = io.BytesIO()
Image.new("RGB", (40, 40), (200, 0, 0)).save(buf, "PNG")
png = buf.getvalue()
H.session = Session({"https://pics.example/a": Answer("/b.png"), "https://pics.example/b.png": Answer(body=png),
                     "https://pics.example/sly": Answer("http://home.example/reboot"),
                     "https://pics.example/loop": Answer("https://pics.example/loop"),
                     "https://pics.example/vast": Answer(body=b"x" * (logo_manager.MAX_BYTES + 200000))})
check("a picture on the web is fetched, through a redirect", fetch("https://pics.example/a") == png)
check("a redirect to something at home isn't followed", "from the web" in fetch("https://pics.example/sly") and not any("home.example" in u for u in H.session.asked))
check("a name with one address on the web and one at home isn't either", "from the web" in fetch("http://both.example/x"))
check("round and round: given up", "check the address" in fetch("https://pics.example/loop"))
check("one that never ends is cut off at 8 MB", logo_manager.MAX_BYTES < len(fetch("https://pics.example/vast")) <= logo_manager.MAX_BYTES + 65536)
socket.getaddrinfo = real_lookup


# ------------------------------------------------------------------ 4. a picture's size
def picture(w, h, mode="1", colour=0):
    b = io.BytesIO()
    Image.new(mode, (w, h), colour).save(b, "PNG")
    return b.getvalue()


def prepare(data):
    t = time.thread_time()                       # (the work itself: other tests are running at the same time)
    try:
        return logo_manager.prepare(data), time.thread_time() - t
    except ValueError as e:
        return str(e), time.thread_time() - t


vast = picture(9400, 9400)
said, took = prepare(vast)
check("%d KB that would unpack to 88 million dots: turned down at once (%.2f s)" % (len(vast) // 1024, took), "too big (9400 by 9400" in said and took < 1)
said, took = prepare(picture(3000, 3000, "RGB"))
check("a blank 3000 by 3000 picture doesn't hold the board up (%.1f s; it was 24)" % took, took < 6)
im = Image.new("RGBA", (4000, 3000), (0, 0, 0, 0))
im.paste((220, 30, 30, 255), (1500, 1000, 1900, 1400))
b = io.BytesIO()
im.save(b, "PNG")
out, _ = prepare(b.getvalue())
check("a small crest in the middle of a big see-through picture keeps its detail %s" % (out.size,), out.size == (256, 256))
im = Image.new("RGB", (4032, 3024), (255, 255, 255))
im.paste((10, 60, 160), (1000, 500, 3000, 2500))
b = io.BytesIO()
im.save(b, "JPEG")
out, _ = prepare(b.getvalue())
mid = out.getpixel((out.width // 2, out.height // 2))
check("a phone photo of a badge on white: the white goes, the badge stays %s %s" % (out.size, mid), out.size[1] == 256 and mid[2] > 120 and mid[3] == 255)

# ------------------------------------------------------------------ 5. a real board, set up, with no PIN
s = socket.socket()
s.bind(("127.0.0.1", 0))
PORT = s.getsockname()[1]
s.close()
cfg = os.path.join(tmp, "config.yaml")
with open(os.path.join(ROOT, "config.starter.yaml"), encoding="utf-8") as f:
    starter = f.read()
with open(cfg, "w", encoding="utf-8") as f:
    f.write(re.sub(r"(?m)^( +)teamId: 0", r"\1teamId: 7654321", starter, count=1) + "\ndataDir: %s\n" % os.path.join(tmp, "data"))
out = open(os.path.join(tmp, "out"), "w")
p = subprocess.Popen([sys.executable, os.path.join(ROOT, "main.py"), "-c", cfg, "--preview", "--port", str(PORT)],
                     stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONUNBUFFERED="1"))


def req(method, path, body=None, cookie=""):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60)
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers={"Cookie": cookie} if cookie else {})
    t = time.time()
    try:
        r = c.getresponse()
        data = r.read()
        if time.time() - t > 5:                  # (a board that's just started, reading slow feeds for the page)
            print("     %s %s took %.0f s" % (method, path, time.time() - t))
    except socket.timeout:
        raise RuntimeError("no answer in 60 seconds: %s %s" % (method, path))
    c.close()
    try:
        return r.status, json.loads(data), r
    except ValueError:
        return r.status, data, r


try:
    for _ in range(80):
        time.sleep(0.5)
        try:
            req("GET", "/login")
            break
        except OSError:
            pass
    st, d, _ = req("GET", "/api/setup")
    check("a new board: Setup is open, whoever's standing at it", st == 200 and d["done"] is False)
    answers = {"teams": [], "boards": {}, "fpl": "7654321", "panel": {"preset": d["panel"]["preset"]},
               "place": {"lat": 52.2345, "lon": -0.8765, "label": "Testville", "timezone": "Europe/London", "country": "GB"}}
    st, d, r = req("POST", "/api/setup", answers)
    first = (r.getheader("Set-Cookie") or "").split(";")[0]
    check("...and the phone that sets it up is one it knows from then on", st == 200 and d["ok"] and first.startswith("sb_session="))
    st, d, _ = req("GET", "/api/setup", cookie=first)
    check("...so it can come back, and put the wiring right if the panel's gone blank", st == 200 and d["done"] and d["fpl"] == "7654321"
          and req("POST", "/api/setup", dict(answers, place=None), cookie=first)[0] == 200)
    st, d, _ = req("GET", "/api/setup")
    check("a phone it doesn't know: asked for the code, and not told where the board lives", st == 403 and d["code"] is True and "place" not in d)
    before = open(cfg).read()
    st, d, _ = req("POST", "/api/setup", dict(answers, teams=[{"name": "Someone Else", "league": "epl"}]))
    check("...nor can it run Setup", st == 403 and d["code"] is True and open(cfg).read() == before)
    everywhere = [u for u in ("/", "/health", "/api/health", "/api/status", "/api/support", "/api/search", "/log.txt", "/api/home", "/api/settings",
                              "/api/week", "/api/welcome", "/api/boards/catalogue")
                  for x in ("52.2345", "0.8765") if x in str(req("GET", u)[1])]
    check("...and where you live isn't on any other page %s" % everywhere, not everywhere)
    for path, what in (("/api/reboot", "restart the Pi"), ("/api/restart", "restart the board"), ("/api/premium/unlink", "unlink Premium"),
                       ("/api/recorder/delete?name=x", "delete a recording")):
        st, d, _ = req("POST", path)
        check("it can't %s" % what, st == 403 and d["code"] is True)
    time.sleep(2.5)
    check("...and the board is still up", p.poll() is None and req("GET", "/api/status")[0] == 200)
    for key, v in (("gpioSlowdown", 1), ("hardwareMapping", "regular"), ("panelMode", "photo")):
        st, d, _ = req("POST", "/api/settings", {"path": ["display", key], "value": v})
        check("it can't change how the panel is driven (%s)" % key, st == 403 and d["code"] is True and open(cfg).read() == before)
    for path, v in ((["setupDone"], False), (["webUI", "enabled"], False), (["controlPin"], None)):
        check("%s can't be set from the page at all" % ".".join(path), req("POST", "/api/settings", {"path": path, "value": v})[0] == 400)
    check("what anybody in the room may do still works", all(req("POST", u)[0] == 200 for u in ("/api/next", "/api/hold", "/api/release", "/api/spoiler",
                                                                                              "/api/spoiler?off=1", "/api/brightness?value=40"))
          and req("POST", "/api/settings", {"path": ["display", "brightness"], "value": 50})[0] == 200)
    check("a phone it knows can delete a recording and is told if there isn't one", req("POST", "/api/recorder/delete?name=x", cookie=first)[0] == 404)
    codes = ["%04d" % i for i in range(1000, 1060)]
    said = [req("GET", "/api/play/view?code=" + c)[1] for c in codes]
    check("sixty codes for a game tried from one phone: none gets in", all(isinstance(x, dict) and x.get("gone") for x in said))
    st, d, _ = req("POST", "/api/restart", cookie=first)
    check("the phone it knows can restart it", st == 200)
finally:
    p.terminate()
    try:
        p.wait(20)
    except subprocess.TimeoutExpired:
        p.kill()
    out.close()
    home.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
