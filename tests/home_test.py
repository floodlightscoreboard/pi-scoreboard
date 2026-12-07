#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Home (control-page redesign step 2): the headline's copy rules (brief 8.3) on made-up games for
your team, and that Home never gives away a score the panel is holding back (9.4: Spoilers, a
recording, a competition's own spoiler setting). Then, on a real preview board on a spare port:
the panel view's native frames (?since=N answers 204 until something new is shown), /api/home,
and /api/status's now_seq counting every change of what's on the panel.

    python3 tests/home_test.py
"""
import http.client
import json
import os
import shutil
import socket
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402

from scoreboard import home  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "config.yaml")
shutil.copy(os.path.join(ROOT, "config.starter.yaml"), cfg)
with open(cfg, "a") as f:
    f.write("dataDir: %s\n" % os.path.join(tmp, "data"))
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]; s.close()
app = App(cfg, preview=True)
app.cfg.setdefault("webUI", {})["port"] = PORT
app._mine = ["Northampton Saints", "NOR"]
lg = LEAGUES["prem"]
now = datetime.now(timezone.utc)


def team(abbr, name, short, score=""):
    return Team(id=abbr, abbr=abbr, name=name, short_name=short, color="0F7F3C", score=score)


def game(state, start, detail="", hs="", as_="", saints_home=True):
    s, b = team("NOR", "Northampton Saints", "Saints", hs), team("BAT", "Bath Rugby", "Bath", as_)
    if not saints_home:
        s.score, b.score = as_, hs
        s, b = b, s
    return Game(id="604700", start=start, state=state, detail=detail, clock="", period=1, home=s, away=b)


class Board:
    def __init__(self, hold=False):
        self.hold = hold

    def spoils(self, g):
        return self.hold or app.ctx.spoiler()


def setup(live=(), done=(), nxt=()):
    home.live_games = lambda a: list(live)
    home.finished_games = lambda a: list(done)
    home.next_games = lambda a: list(nxt)
    home.clear_cache()


def says(h):
    return h["pre"] + h["you"] + h["rest"]


# ------------------------------------------------------------------ the headline's copy (8.3)
setup()
check("nothing coming up: 'Nothing of yours this week'", says(home.headline(app)) == "Nothing of yours this week")
setup(nxt=[(game("pre", now + timedelta(days=3)), "prem", lg)])
h = home.headline(app)
check("a home game in 3 days names the day (%s)" % says(h),
      says(h).startswith("Saints host Bath on ") and h["you"] == "Saints")
setup(nxt=[(game("pre", now + timedelta(days=3), saints_home=False), "prem", lg)])
check("...an away one says visit", " visit Saints " not in says(home.headline(app)) and
      says(home.headline(app)).startswith("Saints visit Bath"))
setup(nxt=[(game("pre", now + timedelta(days=20)), "prem", lg)])
h = home.headline(app)
check("more than a week off: nothing this week, next game in the line under", says(h) == "Nothing of yours this week"
      and h["sub"].startswith("Next: Saints v Bath"))
setup(live=[(game("in", now, "49'", "24", "17"), "prem", lg, Board())])
h = home.headline(app)
check("live and ahead: 'Saints lead Bath' (%s / %s)" % (says(h), h["sub"]), says(h) == "Saints lead Bath" and
      h["sub"].startswith("LIVE 49'") and h["you"] == "Saints")
setup(live=[(game("in", now, "49'", "10", "17"), "prem", lg, Board())])
check("live and behind: trail", says(home.headline(app)) == "Saints trail Bath")
setup(live=[(game("in", now, "49'", "17", "17"), "prem", lg, Board())])
check("live and level", says(home.headline(app)) == "Saints and Bath level")
setup(live=[(game("in", now, "HT", "24", "17"), "prem", lg, Board())])
check("half time says so", says(home.headline(app)) == "Half time: Saints lead Bath")
setup(live=[(game("in", now, "49'", "17", "24", saints_home=False), "prem", lg, Board())])
check("...whichever end Saints are", says(home.headline(app)) == "Saints lead Bath")
for hs, as_, verb in (("31", "24", "beat"), ("10", "24", "lose to"), ("24", "24", "draw with")):
    setup(done=[(game("post", now - timedelta(hours=2), "FT", hs, as_), "prem", lg, Board())])
    check("full time %s-%s: Saints %s Bath" % (hs, as_, verb), says(home.headline(app)) == "Saints %s Bath" % verb)
setup(nxt=[(game("pre", now + timedelta(minutes=1)), "prem", lg)])
check("later today: kicks off at", " kicks off at " in says(home.headline(app)))

# ------------------------------------------------------------------ never a score the panel holds back (9.4)
WORDS = ("lead", "trail", "level", "beat", "lose", "draw", "24", "17")


def tells(h, card=None):
    text = says(h) + " " + h["sub"]
    leak = [w for w in WORDS if w in text.split() or w in text.replace("-", " ").split()]
    if card is not None and (card["left"]["score"] or card["right"]["score"]):
        leak.append("card score %s-%s" % (card["left"]["score"], card["right"]["score"]))
    return leak


g = game("in", now, "49'", "24", "17")
g.hidden = True
setup(live=[(g, "prem", lg, Board())])
h = home.headline(app)
check("recording: '... is hidden until you've watched it', no score (%s)" % says(h),
      "hidden until you've watched it" in says(h) and not tells(h, home.game_card(app)))
setup(live=[(game("in", now, "49'", "24", "17"), "prem", lg, Board(hold=True))])
h = home.headline(app)
check("a competition holding the score back: no lead/trail, no score (%s / %s)" % (says(h), h["sub"]),
      says(h) == "Saints v Bath is live" and not tells(h, home.game_card(app)))
setup(done=[(game("post", now, "FT", "31", "24"), "prem", lg, Board(hold=True))])
h = home.headline(app)
check("...nor the result at full time (%s)" % says(h), "has finished" in says(h) and not tells(h))
g = game("post", now, "FT", "31", "24")
g.hidden = True
setup(done=[(g, "prem", lg, Board())])
check("...nor a recorded game's", "hidden until you've watched it" in says(home.headline(app)) and
      not tells(home.headline(app)))
app.spoiler_on(3600)
setup(live=[(game("in", now, "49'", "24", "17"), "prem", lg, Board())])
h, card = home.headline(app), home.game_card(app)
check("Spoilers on: 'Your teams' scores are hidden', card blank (%s)" % says(h),
      says(h) == "Your teams' scores are hidden" and card["hidden"] and not tells(h, card))
app.spoiler_off()
setup(live=[(game("in", now, "49'", "24", "17"), "prem", lg, Board())])
card = home.game_card(app)
check("Spoilers off again: the card has the score", card["left"]["score"] == "24" and not card["hidden"])
info = home.info(app)
check("/api/home's parts are all there and JSON", set(info) >= {"headline", "game", "rotation"} and json.dumps(info))

# ------------------------------------------------------------------ the server: native frames, now_seq
app.start_web()


def get(path):
    for _ in range(60):
        try:
            c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
            c.request("GET", path)
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        except OSError:
            time.sleep(0.25)
    raise SystemExit("the board never answered")


st, hd, body = get("/frame.png?native=1")
n = hd.get("X-Frame")
im = Image.open(__import__("io").BytesIO(body))
check("native frame: a PNG at the panel's own size (%dx%d, %d bytes)" % (im.size + (len(body),)),
      st == 200 and im.size == (app.display.width, app.display.height) and n is not None)
st, hd, body = get("/frame.png?native=1&since=" + n)
check("...asked again with since=%s: 204, nothing sent" % n, st == 204 and body == b"" and hd.get("X-Frame") == n)
app.display.show(Image.new("RGB", (app.display.width, app.display.height), (255, 0, 0)))
st, hd, body = get("/frame.png?native=1&since=" + n)
check("...after the panel shows something new: 200 and the next number", st == 200 and int(hd["X-Frame"]) == int(n) + 1
      and Image.open(__import__("io").BytesIO(body)).getpixel((0, 0)) == (255, 0, 0))
st, hd, body = get("/frame.png")
check("the old full-size frame still answers", st == 200 and Image.open(__import__("io").BytesIO(body)).size[0] >=
      app.display.width)
st, _h, body = get("/api/status")
s1 = json.loads(body)
check("/api/status has now_seq, frame, version and time", all(k in s1 for k in ("now_seq", "now_since", "frame",
                                                                                "version", "time")))
b0 = app.boards[0]
app._now = ("board", b0)
app._now = ("board", b0)
s2 = json.loads(get("/api/status")[2])
check("now_seq counts a change of what's on the panel, once (%s -> %s)" % (s1["now_seq"], s2["now_seq"]),
      s2["now_seq"] == s1["now_seq"] + 1)
st, _h, body = get("/api/home")
check("/api/home answers", st == 200 and "headline" in json.loads(body))
st, _h, body = get("/")
check("/ is the new Home", st == 200 and b'id="led"' in body and b'id="rail"' in body and b"/api/home" in body)

print("\nALL GOOD" if good else "\nSOMETHING FAILED")
sys.exit(0 if good else 1)
