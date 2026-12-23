#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The games room and the darts scorer (23 Dec 2026): the checkouts all add up, a match scores as a match should,
Undo goes back past a win, the house table, the codes, the open line, and that your team's live game comes first.

    python3 tests/room_test.py
"""
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scoreboard import darts, openline, room as roommod  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.darts import CANT, CHART, TWO, route, value  # noqa: E402

bad = []


def check(label, ok):
    print(("ok   " if ok else "FAIL ") + label)
    if not ok:
        bad.append(label)


def raises(fn, word=""):
    try:
        fn()
    except ValueError as e:
        return word in str(e)
    return False


# ---------------------------------------------------------------- the way out
beds = [0] + list(range(1, 21)) + [2 * i for i in range(1, 21)] + [3 * i for i in range(1, 21)] + [25, 50]
doubles = [2 * i for i in range(1, 21)] + [50]
three = {a + b + c for a in beds for b in beds for c in beds}
outs = {a + b + c for a in beds for b in beds for c in doubles}
two_out = {a + c for a in beds for c in doubles}
wrong = [n for d in (CHART, TWO) for n, w in d.items()
         if sum(map(value, w)) != n or not (w[-1][0] == "D" or w[-1] == "BULL") or len(w) > 3]
check("every checkout on the chart adds up and ends on a double", not wrong)
check("every finish there is has one, and nothing else has", {n for n in range(2, 181) if route(n)} == {n for n in outs if n <= 180})
check("with two darts in hand: every two-dart finish, in two", all(route(n, 2) and len(route(n, 2)) <= 2 for n in two_out)
      and not any(route(n, 2) for n in range(2, 181) if n not in two_out))
check("with one: only the doubles and the bull", {n for n in range(2, 181) if route(n, 1)} == set(doubles))
check("totals no three darts make are turned away", {n for n in range(181) if n not in three} == CANT)

# ---------------------------------------------------------------- the board
TMP = tempfile.mkdtemp()
CFG = os.path.join(TMP, "config.yaml")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


PORT = free_port()
with open(CFG, "w") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\nwebUI: {port: %d}\n"
            "sportsDefaults: {favoriteTeams: [Harbour City], favoriteSticky: true}\nboards:\n  - {type: clock}\n"
            "  - {type: league, league: epl}\n" % (os.path.join(TMP, "data"), PORT))
LIVE = {"games": []}


def event(gid, home, away, hs, as_, clock, state="in", detail=None):
    def side(where, name, score):
        ab = name[:3].upper()
        return {"homeAway": where, "score": hs if where == "home" else as_,
                "team": {"id": ab, "abbreviation": ab, "displayName": name, "shortDisplayName": name, "color": "1e50c8"}}
    st = {"clock": 0, "displayClock": clock, "period": 2, "type": {"state": state, "shortDetail": detail or clock, "detail": detail or clock,
                                                                  "completed": state == "post"}}
    when = (datetime.now(timezone.utc) - timedelta(minutes=70)).strftime("%Y-%m-%dT%H:%MZ")
    return {"id": gid, "date": when, "name": "%s v %s" % (home, away), "status": st,
            "competitions": [{"id": gid, "date": when, "status": st, "competitors": [side("home", home, hs), side("away", away, as_)]}]}


def canned(key):
    if "scoreboard" in key and "eng.1" in key:
        return {"leagues": [{"calendar": []}], "events": LIVE["games"]}
    return None


app = App(CFG, preview=True)
app.ctx.http.override = canned
rm = app.ctx.room
A = lambda **k: rm.act("", k, True)                                       # noqa: E731

# ---------------------------------------------------------------- names, codes and phones
check("nobody to start with", rm.names() == [] and rm.game is None and not rm.on())
rm.add("  Sam ")
check("a name's tidied, and the same one twice is one name", rm.names() == ["Sam"] and rm.add("sam") == "Sam" and rm.names() == ["Sam"])
check("a name with nothing left in it is turned away", raises(lambda: rm.add("<>")))
check("...and markup never gets as far as a page", rm.add("<b>Al") == "bAl")
rm.drop("bAl")
rm.add("Alex")
code = rm.code()
check("a code is four letters, the same all evening", len(code) == 4 and rm.code() == code and rm.check_code(code.lower()))
check("a wrong code isn't one", not rm.check_code("ZZZZ") and not rm.check_code("") and not rm.check_code("\u00e9\u00e9\u00e9\u00e9"))
rm.d["code"]["at"] -= 13 * 3600
check("tomorrow it's a new one", not rm.check_code(code) and rm.code() != code)
rm.sit("phoneA", "Sam")
rm.sit("phoneB", "Sam")
check("one phone each: picking up another moves you to it", rm.who("phoneA") == "" and rm.who("phoneB") == "Sam")
rm.seats.clear()

# ---------------------------------------------------------------- a match
check("nobody picked: it says so", raises(lambda: rm.start("darts", [], {}), "pick who"))
check("five is one too many", raises(lambda: rm.start("darts", ["a", "b", "c", "d", "e"], {}), "4 players"))
rm.d["names"] = ["Sam", "Alex"]
g = rm.start("darts", ["Sam", "Alex"], {"start": 501, "best": 3})
check("501, first to two legs", g.s["to"] == 2 and [p["left"] for p in g.s["p"]] == [501, 501])
for b in ("T20", "T20", "T20"):
    A(do="dart", b=b)
check("a 180, and it's Alex's throw", g.s["p"][0]["left"] == 321 and g.s["p"][0]["max"] == 1 and g.s["who"] == 1)
A(do="total", n=45)
A(do="total", n=180)
check("141 left: the way out's there when it's Sam's throw again", g.s["p"][0]["left"] == 141 and g.need() == [])
A(do="total", n=60)
check("T20 T19 D12", g.need() == ["T20", "T19", "D12"])
A(do="dart", b="T20")
check("...and it's worked out again after each dart", g.need() == ["T19", "D12"])
A(do="dart", b="19")
check("a single instead: 62 left with one dart is no finish", g.left() == 62 and g.need() == [])
A(do="undo")
check("Undo takes back one dart", g.s["darts"] == ["T20"] and g.left() == 81)
A(do="dart", b="T19")
A(do="dart", b="D12")
check("game shot: a leg to Sam, and Alex throws first in the next", g.s["p"][0]["legs"] == 1 and g.s["who"] == 1 and g.s["p"][0]["left"] == 501)
check("his average counts nine darts for 501", abs(darts.average(g.s["p"][0]) - 167.0) < 0.01 and g.s["end"]["nine"])
for _ in range(2):
    A(do="total", n=0)
    A(do="total", n=180)
A(do="total", n=0)
check("a total that isn't a finish is turned away, and nothing changes", raises(lambda: A(do="total", n=163), "can't be scored")
      and g.s["p"][0]["left"] == 141)
A(do="total", n=140)
check("one left is a bust", "Bust" in g.s["msg"] and g.s["p"][0]["left"] == 141)
A(do="total", n=0)
A(do="total", n=141)
check("a total that finishes it: the match", g.s["won"] == "Sam" and g.over and rm.house("darts") == [("Sam", 1, 0), ("Alex", 0, 1)])
rec = rm.record("darts", "Sam")
check("his best checkout and his maximums are kept", rec["out"] == 141 and rec["max"] == 4)
check("nobody can throw once it's over", raises(lambda: A(do="dart", b="20"), "over"))
A(do="used", n=2)
check("two darts, not three: the average's put right", g.s["used"] == 2)
A(do="undo")
check("Undo goes back past the win, and it comes out of the table", not g.s["won"] and rm.house("darts") == []
      and rm.record("darts", "Sam")["out"] == 0 and rm.record("darts", "Sam")["max"] == 0)
check("a bed that isn't on the board", raises(lambda: A(do="dart", b="T25")) and raises(lambda: A(do="dart", b="21")))
one = rm.start("darts", ["Sam"], {"start": 170, "best": 1})
A(do="total", n=170)
check("on your own: no table for it", one.s["won"] == "Sam" and rm.house("darts") == [] and rm.record("darts", "Sam")["out"] == 170)
for n in (1, 2, 3, 4):
    g = rm.start("darts", ["Sam", "Alex", "Priya", "Jo"][:n], {"start": 501, "best": 5})
    A(do="total", n=60)
    for w, h in ((64, 32), (128, 32), (128, 64), (256, 64)):
        img = darts.score(g.s, w, h, g.left())
        check("%d playing, on %dx%d" % (n, w, h), img.size == (w, h) and img.getbbox() is not None)

# ---------------------------------------------------------------- kept
rm.start("darts", ["Sam", "Alex"], {"start": 301, "best": 1})
A(do="total", n=100)
again = roommod.Room(app, os.path.join(TMP, "data"))
check("a restart picks it up where it was", again.game is not None and again.game.s["p"][0]["left"] == 201 and again.on())
again.d["at"] = time.time() - 3600
check("nobody's touched it for an hour: kept, but off the panel", again.resting() and not again.on() and again.game is not None)
with open(rm.path) as f:
    saved = json.load(f)
saved["game"] = {"key": "darts", "s": {"p": "nonsense"}}
saved["names"] = ["Sam", 7, "x" * 40]
with open(os.path.join(TMP, "room.json"), "w") as f:
    json.dump(saved, f)
odd = roommod.Room(app, TMP)
check("a file with nonsense in it still opens", odd.names() == ["Sam"])

import io  # noqa: E402
import zipfile  # noqa: E402
from scoreboard import backup  # noqa: E402
kept = zipfile.ZipFile(io.BytesIO(backup.make(TMP, CFG, os.path.join(TMP, "data")))).namelist()
check("the names, the table and what's on are in a backup", "data/room.json" in kept)
check("...and so are your tickets, your sweepstakes and the bins, when there are any; never a guest",
      {"seen.json", "sweeps.json", "bins.json", "quiz.json"} <= set(backup.DATA_FILES) and "guests.json" not in backup.DATA_FILES)

# ---------------------------------------------------------------- the panel, and your team first
stop = threading.Thread(target=app.run_forever, daemon=True)
stop.start()


def until(fn, secs=8.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if fn():
            return True
        time.sleep(0.05)
    return False


rm.front()
check("a game takes the panel", until(lambda: app.current == "darts"))
A(do="total", n=26)
check("...and a tap shows on it", until(lambda: rm.game.s["p"][1]["left"] == 275 and app.current == "darts"))
LIVE["games"] = [event("9", "Harbour City", "Ironbridge", "1", "0", "52'")]
app.ctx.espn.http._cache.clear()
check("your team kicks off: it gives way", until(lambda: app.room_waits() and app.current != "darts", 20))
check("...and says so on the phone", rm.view("", True)["waiting"])
rm.d["anyway"] = True
rm.front()
check("asked for anyway: it's back", until(lambda: app.current == "darts"))
rm.d["anyway"] = False
check("...and gives way again", until(lambda: app.current != "darts", 12))
LIVE["games"] = []
app.ctx.espn.http._cache.clear()
check("your game's over: the darts carry on", until(lambda: app.current == "darts", 40))
q = app.ctx.quiz
rm.end()
q.act({"do": "start", "teams": ["Reds", "Blues"], "rounds": 3})
app.wake.set()
check("quiz night's on the panel the same way", until(lambda: app.current == "quiz night"))
q.act({"do": "end"})
check("...till it ends", until(lambda: app.current != "quiz night"))

# ---------------------------------------------------------------- the pages
from scoreboard import web  # noqa: E402
threading.Thread(target=web.serve, args=(app, PORT), daemon=True).start()
time.sleep(0.6)
BASE = "http://127.0.0.1:%d" % PORT


def call(path, body=None, headers=None):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                                 headers=dict({"Content-Type": "application/json"}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw, st, hd = r.read(), r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        raw, st, hd = e.read(), e.code, dict(e.headers)
    try:
        return st, json.loads(raw), hd
    except ValueError:
        return st, raw.decode("utf-8", "replace"), hd


st, page, _ = call("/play")
check("Home \u203a Games opens", st == 200 and "Who's playing?" in page and 'href="/play" class="on"' in page)
check("Quiz night's page is still there, under Games", 'href="/play" class="on"' in call("/quiz")[1])
st, v, _ = call("/api/play", {"do": "start", "device": "p1", "game": "darts", "names": ["Sam", "Alex"], "opts": {"best": 1, "start": 301}})
check("a game started from the phone", st == 200 and v["game"]["key"] == "darts" and v["game"]["start"] == 301)
st, v, _ = call("/api/play", {"do": "act", "device": "p1", "a": {"do": "dart", "b": "T20"}})
check("a dart from the phone", v["game"]["players"][0]["left"] == 241 and v["game"]["darts"] == ["T20"])
st, v, _ = call("/api/play", {"do": "act", "device": "p1", "a": {"do": "dart", "b": "T99"}})
check("nonsense gets a plain answer", st == 400 and "isn't on the board" in v["error"])
t0 = time.monotonic()
ver = rm.ver
threading.Timer(0.5, lambda: A(do="dart", b="5")).start()
st, v, _ = call("/api/play?device=p1&since=%d" % ver)
check("a waiting phone hears as soon as there's news", 0.3 < time.monotonic() - t0 < 5 and v["game"]["darts"] == ["T20", "5"])
code = rm.code()
st, page, hd = call("/g/" + code.lower())
check("a scanned phone gets its own page, with nothing of Setup on it", st == 200 and "/settings" not in page and "sb_room" in hd.get("Set-Cookie", ""))
check("it sees the game", call("/api/play/view?code=%s&device=g1" % code)[1]["game"]["key"] == "darts")
check("a finished code sees nothing", call("/api/play/view?code=AAAA&device=g1")[1].get("gone") is True)
check("...and can do nothing", call("/api/play/act", {"code": "AAAA", "device": "g1", "do": "act", "a": {"do": "undo"}})[0] == 400)
check("a guest can't end the game or start another", call("/api/play/act", {"code": code, "device": "g1", "do": "end"})[0] == 400
      and call("/api/play/act", {"code": code, "device": "g1", "do": "start", "game": "darts"})[0] == 400 and rm.game is not None)
check("another website's page can't press the buttons", call("/api/play", {"do": "end"}, {"Origin": "http://evil.example"})[0] == 403)

# ---------------------------------------------------------------- the open line
check("the handshake's answer (RFC 6455's own example)", openline.accept_key("dGhlIHNhbXBsZSBub25jZQ==") == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")


def line(origin="http://127.0.0.1:%d" % PORT, path="/api/play/line?device=p1&host=1"):
    s = socket.create_connection(("127.0.0.1", PORT), timeout=5)
    s.sendall(("GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nOrigin: %s\r\n"
               "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, PORT, origin)).encode())
    return s, s.recv(4096).decode("latin-1")


def say(s, text, mask=b"\x01\x02\x03\x04"):
    d = text.encode()
    s.sendall(bytes([0x81, 0x80 | len(d)]) + mask + bytes(b ^ mask[i & 3] for i, b in enumerate(d)))


s, head = line()
say(s, "p:42")
got = s.recv(100)
check("a line opens, and answers a ping", " 101 " in head and got == b"\x81\x04p:42")
say(s, "k:50")
say(s, "p:7")
check("a slide for a game that isn't that sort does nothing", s.recv(100) == b"\x81\x03p:7")
s.sendall(bytes([0x81, 0x80 | 126]) + struct.pack(">H", 5000) + b"\0\0\0\0")
check("a message that's too long ends it", s.recv(100) == b"")
s, head = line(origin="http://evil.example")
check("another website's page can't open one", "101" not in head.split("\r\n")[0])
s, head = line(path="/api/play/line?device=x&code=AAAA")
from scoreboard import pin  # noqa: E402
with open(CFG) as f:
    text = f.read()
h = pin.hash_pin("2468")
with open(CFG, "w") as f:
    f.write(text + "controlPin: {hash: %s, salt: %s}\n" % (h["hash"], h["salt"]))
time.sleep(0.1)
check("with a PIN: Home \u203a Games wants it", call("/api/play")[0] == 401)
check("...a scanned phone doesn't, with its code", call("/api/play/view?code=%s" % code)[1].get("ok") is True)
check("...the code's no use for anything else", call("/api/settings", {"a": 1}, {"Cookie": "sb_room=" + code})[0] == 401
      and call("/api/play", {"do": "end"}, {"Cookie": "sb_room=" + code})[0] == 401)
check("...and a wrong one gets nothing", call("/api/play/view?code=AAAA")[0] == 401)
s, head = line(path="/api/play/line?device=x&host=1&code=" + code)
check("...a guest's line opens with the code", " 101 " in head)
app.stopping = True
app.wake.set()
print("all good" if not bad else "PROBLEMS: " + "; ".join(bad))
sys.stdout.flush()
os._exit(1 if bad else 0)
