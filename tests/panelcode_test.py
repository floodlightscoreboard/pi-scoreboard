#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The code on the board (scoreboard/panelcode.py, 24 Dec 2026). First the code itself on a pretend panel: it's lit
there and nowhere else, whatever the board is doing. Then a real preview board: what a phone it doesn't know can't
do, what it still can, and that typing the code once is enough.

    python3 tests/panelcode_test.py
"""
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from scoreboard import display, panelcode, panels  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ------------------------------------------------------------------ on a pretend panel
class Canvas:
    brightness = 0

    def SetImage(self, img, unsafe=False):
        self.img = img.copy()


class Matrix:
    lit = None

    def SwapOnVSync(self, canvas):
        self.lit = canvas
        return Canvas()


def pretend(w=128, h=32):
    d = display.Display({"rows": h, "cols": w, "chainLength": 1, "brightness": 10}, preview_only=True)
    d.matrix, d.canvas = Matrix(), Canvas()
    return d


red = Image.new("RGB", (128, 32), (200, 0, 0))
d = pretend()
d.show(red)
pc = panelcode.PanelCode(d)
got = pc.show()
code = pc._code
want = panelcode.picture(code, 128, 32)
lit = lambda disp: disp.matrix.lit.img.tobytes()          # noqa: E731
check("six digits, on the panel, for two minutes", re.match(r"^\d{6}$", code) and lit(d) == want.tobytes() and 100 < got["seconds"] <= 120 and got["panel"])
check("...bright enough to read, even at 10%% (%d%%)" % d.matrix.lit.brightness, d.matrix.lit.brightness == 40)
no = d.frame_no
check("the live view still has the board's own frame, not the code", d.last_frame.tobytes() == red.tobytes())
green = Image.new("RGB", (128, 32), (0, 200, 0))
d.show(green)
check("the board carries on underneath: the code stays lit, the live view moves on", lit(d) == want.tobytes()
      and d.last_frame.tobytes() == green.tobytes() and d.frame_no == no + 1)
d.set_brightness(80)
check("...and at 80% it's as bright as the board", d.matrix.lit.brightness == 80)
d.blank()
check("...even with the screen off", lit(d) == want.tobytes())
check("asking again doesn't change it or give it longer", pc.show()["seconds"] <= got["seconds"] and pc._code == code)
check("a wrong code: no", pc.check("%06d" % ((int(code) + 1) % 10 ** 6))[0] is False and lit(d) == want.tobytes())
check("the right one, typed with a space: yes, and the panel is the board's again", pc.check(code[:3] + " " + code[3:]) == (True, "")
      and lit(d) == Image.new("RGB", (128, 32)).tobytes())
check("...once only", pc.check(code)[0] is False)
check("an empty answer never matches", pc.check("")[0] is False and pc.check(None)[0] is False)

pc.show()
bad = "%06d" % ((int(pc._code) + 1) % 10 ** 6)
says = [pc.check(bad)[1] for _ in range(5)]
check("five wrong codes: that one's gone and there's a wait (%s)" % says[-1], "Too many" in says[-1] and pc._code == "" and 55 <= pc.waiting() <= 60)
check("...and no new one until then", pc.show()["ok"] is False and pc._code == "")
pc._wait = 0
pc.show()
bad = "%06d" % ((int(pc._code) + 1) % 10 ** 6)
for _ in range(5):
    pc.check(bad)
check("...twice as long the next time (%d s)" % pc.waiting(), 115 <= pc.waiting() <= 120)
pc._spent, pc._wait = 30, 0
pc.show()
bad = "%06d" % ((int(pc._code) + 1) % 10 ** 6)
for _ in range(5):
    pc.check(bad)
check("...never more than a quarter of an hour", 895 <= pc.waiting() <= 900)

pc = panelcode.PanelCode(d)
pc.show()
old, pc._until = pc._code, time.monotonic() - 1
check("a code that's run out isn't taken", pc.check(old) == (False, "That code has run out. Ask for a new one."))
panelcode.LIFE, keep = 0.4, panelcode.LIFE
d.show(green)
pc.show()
time.sleep(0.9)
check("the panel gives it up by itself when its time is over", lit(d) == green.tobytes() and pc._code == "")
panelcode.LIFE = keep
pc.show()
d.blank(stopping=True)
check("nothing's left lit when the board stops", lit(d) == Image.new("RGB", (128, 32)).tobytes())
seen = set()
for _ in range(40):
    pc._end()
    pc.show()
    seen.add(pc._code)
check("a different code each time", len(seen) >= 39)

big = pretend(128, 64)
comp = panels.Compositor(big, "live", "after")
comp.show(red)
pc = panelcode.PanelCode(comp)
pc.show()
check("a 128x64 panel: over the whole of it, and neither live view has it", lit(big) == panelcode.picture(pc._code, 128, 64).tobytes()
      and comp.full_frame.tobytes() != lit(big) and comp.last_frame.tobytes() == red.tobytes())
comp.blank(stopping=True)
for w, h in ((64, 32), (128, 32), (128, 64), (192, 32), (256, 64)):
    im = panelcode.picture("888888", w, h)
    box = im.getbbox()
    check("%dx%d: it fits, with room round it %s" % (w, h, box), box[0] >= 1 and box[1] >= 1 and box[2] <= w - 1 and box[3] <= h - 1)

# ------------------------------------------------------------------ a real board, and a phone it doesn't know
s = socket.socket()
s.bind(("127.0.0.1", 0))
PORT = s.getsockname()[1]
s.close()
tmp = tempfile.mkdtemp(prefix="sbcode_")
cfg = os.path.join(tmp, "config.yaml")
SECRET = "https://calendar.example.com/private-abc123/basic.ics"
with open(os.path.join(ROOT, "config.starter.yaml"), encoding="utf-8") as f:
    text = f.read()
with open(cfg, "w", encoding="utf-8") as f:
    f.write(text.replace("\nboards:\n", "\nboards:\n  - type: calendar\n    enabled: false\n    calendars: [\"Family = %s\"]\n" % SECRET, 1)
            + "\ndataDir: %s\n" % os.path.join(tmp, "data"))
out = open(os.path.join(tmp, "out"), "w")
p = subprocess.Popen([sys.executable, os.path.join(ROOT, "main.py"), "-c", cfg, "--preview", "--port", str(PORT)],
                     stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONUNBUFFERED="1"))


def req(method, path, body=None, cookie="", raw=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60)
    hd = dict(headers or {})
    if cookie:
        hd["Cookie"] = cookie
    c.request(method, path, body=raw if raw is not None else (json.dumps(body) if body is not None else None), headers=hd)
    t = time.time()
    try:
        r = c.getresponse()
        data = r.read()
        if time.time() - t > 5:                  # (a board that's just started, reading slow feeds for the page)
            print("     %s %s took %.0f s" % (method, path, time.time() - t))
    except socket.timeout:
        raise RuntimeError("no answer in 60 seconds: %s %s" % (method, path))
    c.close()
    return r.status, data, r


def codes():
    with open(os.path.join(tmp, "out")) as f:
        return [m.replace(" ", "") for m in re.findall(r"Code for the control page: (\d{3} \d{3})", f.read())]


try:
    for _ in range(80):
        time.sleep(0.5)
        try:
            req("GET", "/login")
            break
        except OSError:
            pass
    before = open(cfg).read()
    st, body, _ = req("POST", "/api/update", raw=b"PK" + b"x" * 3000000)
    check("sending an update: asked for the code, and the answer gets through a 3 MB upload (%d)" % st, st == 403 and json.loads(body)["code"] is True)
    for path, sent in (("/api/backup/restore", b"PK"), ("/api/update/restore", b""), ("/api/pin/set", b'{"pin": "1234"}'),
                       ("/api/update/github", b'{"version": "2026.12.8.1"}')):
        st, body, _ = req("POST", path, raw=sent)
        check("%s: asked for it" % path, st == 403 and json.loads(body)["code"] is True)
    st, _, r = req("GET", "/backup.zip")
    check("the backup isn't given out", st == 302 and r.getheader("Location") == "/health#backup")
    st, body, _ = req("GET", "/api/settings")
    d = json.loads(body)
    cal = next(f for b in d["boards"] for f in b["fields"] if f["path"][-1] == "calendars")
    check("a calendar's private link isn't in Setup, only that there is one", st == 200 and SECRET.encode() not in body and cal["hidden"] == 1)
    st, body, _ = req("POST", "/api/settings", {"path": cal["path"], "value": "Mine = https://evil.example/x.ics"})
    check("...and can't be changed", st == 403 and open(cfg).read() == before)
    leaks = [u for u in ("/", "/health", "/api/health", "/api/status", "/api/support", "/api/search", "/log.txt", "/api/home", "/api/setup")
             if SECRET.encode() in req("GET", u)[1]]
    check("...nor is it anywhere else %s" % leaks, not leaks)
    check("everything else works as before", req("POST", "/api/next")[0] == 200 and req("GET", "/api/update/progress")[0] == 200
          and req("POST", "/api/message", {"text": "Hello"})[0] == 200 and json.loads(req("GET", "/api/code")[1])["needed"] is True)
    st, _, _ = req("POST", "/api/code/show", headers={"Origin": "http://evil.example"})
    check("another website can't put a code up", st == 403 and not codes())

    st, body, _ = req("POST", "/api/code/show")
    check("the phone asks: the code goes to the board (here, its own window), not to the phone", st == 200 and len(codes()) == 1
          and codes()[0] not in body.decode() and codes()[0][:3] + " " not in body.decode())
    time.sleep(0.3)
    code = codes()[0]
    check("...and not into the log, which anyone can download", code not in re.sub(r"\D", "", req("GET", "/log.txt")[1].decode())
          or code not in req("GET", "/log.txt")[1].decode().replace(" ", ""))
    check("a cookie that's made up gets nowhere", req("GET", "/backup.zip", cookie="sb_session=abc")[0] == 302)
    check("a wrong code", req("POST", "/api/code", {"code": "%06d" % ((int(code) + 1) % 10 ** 6)})[0] == 400)
    st, _, r = req("POST", "/api/code", {"code": code})
    set_ = r.getheader("Set-Cookie") or ""
    check("the right one: the phone is remembered, with a cookie pages can't read", st == 200 and "HttpOnly" in set_ and "SameSite=Strict" in set_)
    me = set_.split(";")[0]
    check("...so the backup downloads", req("GET", "/backup.zip", cookie=me)[0] == 200)
    check("...the calendar's link is there to edit", SECRET.encode() in req("GET", "/api/settings", cookie=me)[1])
    st, body, _ = req("POST", "/api/update", raw=b"not a zip", cookie=me)
    check("...an update is looked at (this one isn't a zip)", st == 200 and "isn't a zip" in body.decode())
    check("...and it isn't asked again", json.loads(req("GET", "/api/code", cookie=me)[1])["needed"] is False
          and json.loads(req("POST", "/api/code/show", cookie=me)[1])["needed"] is False and len(codes()) == 1)
    check("the phone that never typed it still can't", req("GET", "/backup.zip")[0] == 302)
    st, _, r = req("POST", "/api/pin/set", {"pin": "2468"}, cookie=me)
    pin_cookie = (r.getheader("Set-Cookie") or "").split(";")[0]
    check("it can set the PIN", st == 200)
    check("with a PIN: the PIN is what counts, and phones from before are asked for it", req("GET", "/api/settings", cookie=me)[0] == 401
          and req("GET", "/backup.zip", cookie=pin_cookie)[0] == 200 and req("GET", "/backup.zip", headers={"X-PIN": "2468"})[0] == 200)
    check("...and the code is no way round it", req("POST", "/api/code/show")[0] == 401 and req("POST", "/api/code", {"code": "000000"})[0] == 401)
finally:
    p.terminate()
    p.wait(20)
    out.close()
    shutil.rmtree(tmp, ignore_errors=True)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
