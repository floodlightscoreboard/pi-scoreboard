#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Step 5 of the control-page redesign: the title page after Finish setup (its kit read from your club's crest,
its few facts, the LED player for your first team's sport), the welcome message shown once afterwards (even across a restart), Home's
week strip (fixtures only, built in the background), and your teams' crests in Setup by name - only for clubs
the board has met.

    python3 tests/welcome_test.py
"""
import http.client
import io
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

from PIL import Image, ImageDraw  # noqa: E402

from scoreboard import espn, home, welcome, welcome_page  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ------------------------------------------------------------------ the kit from a crest
def crest(c1, c2, outline=(255, 255, 255)):
    im = Image.new("RGBA", (300, 340), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = [(20, 20), (280, 20), (280, 200), (150, 330), (20, 200)]
    d.polygon(pts, fill=c1)
    d.line(pts + [pts[0]], fill=outline, width=12)          # (Pillow 8.1 on the Pi: no outline width on polygon)
    d.rectangle([110, 20, 190, 260], fill=c2)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


k = welcome.kit_from(welcome.crest_colours(crest((15, 127, 60), (250, 200, 30), (20, 20, 20))))
check("green crest with gold: green shirt, gold trim (%s)" % k, k["S"][1] > 100 and k["S"][0] < 60 and
      k["H"][0] > 200 and k["H"][1] > 150 and k["H"][2] < 100)
k = welcome.kit_from(welcome.crest_colours(crest((218, 41, 28), (250, 250, 250))))
check("red crest with white: red shirt, white trim and shorts", k["S"][0] > 180 and min(k["H"]) > 200 and min(k["W"]) > 200)
k = welcome.kit_from(welcome.crest_colours(crest((15, 127, 60), (120, 200, 150), (20, 20, 20))))
check("a lighter shade of the shirt isn't a trim: white instead (%s)" % k["H"], min(k["H"]) > 200)
check("a crest with no colour gives no kit (the page keeps its own)", welcome.kit_from([(250, 250, 250), (10, 10, 10)]) == {})

# ------------------------------------------------------------------ the page
p = welcome_page.WELCOME_PAGE
check("the footballer is in the page as it opens: 97 rows of 69 dots, a role and a brightness each",
      len(welcome_page.ART["roles"]) == 97 and all(len(r) == 69 for r in welcome_page.ART["roles"]) and
      len(welcome_page.ART["levels"]) == 97 and '"roles":' in p)

# ------------------------------------------------------------------ a player for each sport
ROLE_SET = set(".SHWDOKRBQLPEMTVN")


def art_ok(a, sp):
    rows, lv = a.get("roles") or [], a.get("levels") or []
    if a.get("sport") != sp or not a.get("label") or not 60 <= len(rows) <= 110 or len(lv) != len(rows):
        return False
    w = len(rows[0])
    if not 30 <= w <= 78 or any(len(r) != w for r in rows + lv) or not set("".join(rows)) <= ROLE_SET:
        return False
    if any(lv[y][x] == "0" for y, r in enumerate(rows) for x, ch in enumerate(r) if ch != "."):
        return False                                    # every lit dot has a brightness
    for r, v in (a.get("kit") or {}).items():           # "S", "S:0.5" or a colour of its own
        if r not in "SHWDO" or not (isinstance(v, list) and len(v) == 3 or isinstance(v, str) and v.split(":")[0] in "SHWDO"):
            return False
    return all(len(v) == 3 for v in (a.get("base") or {}).values())


bad = [sp for sp in welcome.SPORTS if not art_ok(welcome.player(sp), sp)]
check("an LED player for each of the %d sports, each fits the poster (%s)" % (len(welcome.SPORTS), bad or "all good"), not bad)
check("a sport the board has no player for gets the footballer", welcome.player("cricket")["sport"] == "soccer")
check("the page recolours each sport's kit (vest-coloured shorts, dark breezers) and fixed colours (the ball)",
      "palette()" in p and "ART.kit" in p and "ART.base" in p)


class _B:
    def __init__(self, kind, **kw):
        self.kind, self.enabled = kind, True
        self.__dict__.update(kw)


class _A:
    def __init__(self, *boards):
        self.boards = list(boards)


from scoreboard.leagues import LEADERBOARDS  # noqa: E402
espn.CLUBS["northampton saints"] = ("https://a.espncdn.com/nor.png", "prem", "NOR", "25907")
espn.CLUBS["manchester united"] = ("https://a.espncdn.com/mun.png", "epl", "MUN", "360")
MU, NS = {"name": "Manchester United"}, {"name": "Northampton Saints"}
check("Saints first: a rugby player", welcome.main_sport(_A(), [NS, MU], []) == "rugby")
check("Manchester United first: a footballer", welcome.main_sport(_A(), [MU, NS], []) == "soccer")
check("a countdown board says which sport its team plays (Green Bay Packers: NFL)",
      welcome.main_sport(_A(_B("countdown", team="Green Bay Packers", leagues=[("nfl", LEAGUES["nfl"])])),
                         [{"name": "Green Bay Packers"}], []) == "football")
check("a first team the board hasn't met yet: the first sport in the rotation (NBA)",
      welcome.main_sport(_A(_B("text"), _B("league", lg=LEAGUES["nba"]), _B("league", lg=LEAGUES["epl"])),
                         [{"name": "Somewhere Rovers"}], []) == "basketball")
check("no teams but golfers: a golfer", welcome.main_sport(_A(_B("league", lg=LEAGUES["nhl"])), [], ["Rory McIlroy"]) == "golf")
check("no teams, Formula 1 first in the rotation: a racing driver",
      welcome.main_sport(_A(_B("leaderboard", lg=LEADERBOARDS["f1"]), _B("league", lg=LEAGUES["mlb"])), [], []) == "racing")
check("nothing to go on: a footballer", welcome.main_sport(_A(), [], []) == "soccer")
check("the sweep respects reduced motion, and the copy says you're all set",
      "prefers-reduced-motion: reduce" in p and "all set." in p and "Go to my board" in p)

# ------------------------------------------------------------------ a preview board
tmp = tempfile.mkdtemp()
cfgp = os.path.join(tmp, "config.yaml")
shutil.copy(os.path.join(ROOT, "config.starter.yaml"), cfgp)
with open(cfgp, "a") as f:
    f.write("dataDir: %s\nyourTeams:\n- {name: Northampton Saints, role: club}\n- {name: England, role: national}\n"
            "- {name: Leicester Tigers, role: rival}\n" % os.path.join(tmp, "data"))
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]; s.close()
app = App(cfgp, preview=True)
app.cfg.setdefault("webUI", {})["port"] = PORT
fetched = []
PICS = {"NOR": Image.open(io.BytesIO(crest((250, 200, 30), (15, 127, 60), (20, 20, 20)))),      # mostly gold, like the real one
        "SOM": Image.open(io.BytesIO(crest((218, 41, 28), (250, 250, 250))))}


def source(url, league="", abbr="", team_id=""):
    fetched.append(url)
    return PICS.get(abbr)


app.ctx.logos.source = source
espn.CLUBS["northampton saints"] = ("https://a.espncdn.com/nor.png", "prem", "NOR", "25907")
now = datetime.now(timezone.utc)
T = lambda a, n, sh: Team(id=a, abbr=a, name=n, short_name=sh, logo="https://a.espncdn.com/%s.png" % a)
saints = Game(id="1", start=now + timedelta(days=2), state="pre", detail="", clock="", period=1,
              home=T("NOR", "Northampton Saints", "Saints"), away=T("BAT", "Bath Rugby", "Bath"))
other = Game(id="2", start=now + timedelta(days=3), state="pre", detail="", clock="", period=1,
             home=T("SAR", "Saracens", "Saracens"), away=T("HAR", "Harlequins", "Quins"))
asked, DOWN = [], {"on": False}


def ev(g):                                      # an ESPN scoreboard event, as the feed sends it
    side = lambda t, ha: {"homeAway": ha, "team": {"id": t.id, "abbreviation": t.abbr, "displayName": t.name,
                                                  "shortDisplayName": t.short_name, "logo": t.logo}}
    return {"id": g.id, "date": g.start.strftime("%Y-%m-%dT%H:%MZ"), "competitions": [{
        "date": g.start.strftime("%Y-%m-%dT%H:%MZ"), "competitors": [side(g.home, "home"), side(g.away, "away")],
        "status": {"type": {"state": "pre"}}}]}


def feed(key):                                  # the board's HTTP layer, answering from made-up ESPN days
    if DOWN["on"]:
        raise OSError("no answer")
    asked.append(key)
    if "/267979/" not in key:                   # only the Premiership has games this week
        return {"events": []}
    d = key.split("dates=")[1][:8]
    return {"events": [ev(g) for g in (saints, other) if g.start.astimezone(timezone.utc).strftime("%Y%m%d") == d]}


app.ctx.http.override = feed
espn.WEEK_PACE = 0                              # (on the Pi the week's requests are spaced out)
app._mine = ["Northampton Saints", "NOR"]
app.start_web()


def req(method, path, body=None):
    for _ in range(60):
        try:
            c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=15)
            c.request(method, path, body)
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        except OSError:
            time.sleep(0.25)
    raise SystemExit("the board never answered")


st, _h, body = req("GET", "/welcome")
check("/welcome is the title page", st == 200 and b"all set." in body)
w = json.loads(req("GET", "/api/welcome")[2])
check("/api/welcome: Northampton Saints first, so a rugby player in their colours (%s, %s)" % (w.get("sport"), w.get("kitTeam")),
      w.get("sport") == "rugby" and w["art"]["sport"] == "rugby" and w.get("kitTeam") == "Northampton Saints"
      and w["kit"]["S"][1] > 100)
check("/api/welcome: teams followed (rivals don't count), boards in the loop, night (%s)" % {x: w[x] for x in ("teams", "boards", "night")},
      w["teams"] == 2 and w["boards"] > 0 and w["night"] in ("sunset",) or bool(w["night"]))
S_, H_ = w["kit"].get("S"), w["kit"].get("H")
check("...in Saints colours as the tables have them, green shirt with gold hoops, though the crest is mostly gold (%s, %s)"
      % (S_, H_), w["kitTeam"] == "Northampton Saints" and S_[1] > 100 and S_[0] < 100 and H_[0] > 200 and H_[2] < 100)
from scoreboard import style  # noqa: E402
style.set_team_colours({"Northampton Saints": ["#2040ff", "#ffffff"]})
k = welcome.team_kit(app, "Northampton Saints", "rugby")
check("your own colours from Setup › Colours come first (%s)" % k.get("S"), k.get("S", [0, 0, 0])[2] > 200 and min(k["H"]) > 200)
style.set_team_colours(None)
espn.CLUBS["somewhere rovers"] = ("https://a.espncdn.com/som.png", "epl", "SOM", "999")
k = welcome.team_kit(app, "Somewhere Rovers", "soccer")
check("a club the board has no colours for: read from its crest (%s)" % k.get("S"), k.get("S", [0, 0, 0])[0] > 180)
check("a white shirt keeps a visible trim and shorts", welcome.kit_of([(255, 255, 255)])["H"] != [255, 255, 255])

# the welcome message, once, after Finish setup - even if setup restarted the board
text_i = next(i for i, b in enumerate(app.boards) if b.kind == "text" and b.enabled)
app._show_req = None
app.welcome_after_setup()
app._welcome_once()
check("after Finish setup the welcome message board is shown once", app._show_req == text_i and
      not os.path.exists(os.path.join(app.ctx.data_dir, "welcome_once")))
app._show_req = None
app._welcome_once()
check("...and only once", app._show_req is None)
with open(os.path.join(app.ctx.data_dir, "welcome_once"), "w") as f:
    f.write(str(time.time() - 3600))
app._welcome_once()
check("a request left from an hour ago (the board was off) isn't news", app._show_req is None)

# the week strip
first = json.loads(req("GET", "/api/week")[2])
for _ in range(40):
    wk = json.loads(req("GET", "/api/week")[2])
    if not wk.get("loading"):
        break
    time.sleep(0.25)
check("/api/week answers at once, then fills in from the background", "days" in first and not wk.get("loading"))
days = wk["days"]
check("seven days from today", len(days) == 7 and days[0]["today"])
mine = [d for d in days if d["you"]]
x = mine[0]["items"][0] if mine else {}
check("your game is listed on its own, your team marked, with the board to show (%s)" % x.get("a"),
      bool(mine) and x["kind"] == "you" and x["a"] == "NOR" and x["am"] and not x["bm"] and x["board"] >= 0)
oth = [i for d in days for i in d["items"] if i["kind"] == "other"]
check("other games are counted per competition", oth and oth[0]["n"] == 1 and "Premiership" in oth[0]["comp"])
check("fixtures only: no scores anywhere in the strip", "score" not in json.dumps(wk))
check("one request a day per competition, like the league boards (%d requests)" % len(asked),
      all("dates=" in k and "-" not in k.split("dates=")[1][:9] for k in asked))
n = len(asked)
json.loads(req("GET", "/api/week")[2])
check("...and it isn't rebuilt on every look (%d requests, then %d)" % (n, len(asked) - n), len(asked) == n)

# ESPN not answering: the strip says so, and asks again in minutes, not a quarter of an hour
DOWN["on"] = True
home._WEEK.update(data=None, at=0)
app.ctx.http._cache.clear()
for _ in range(80):
    wk2 = json.loads(req("GET", "/api/week")[2])
    if not wk2.get("loading"):
        break
    time.sleep(0.25)
kept = [i for d in wk2.get("days", []) for i in d["items"]]
check("ESPN not answering: competitions with nothing kept are listed (%d of %d); the rest use what the board last "
      "had (%d fixtures)" % (len(wk2.get("failed", [])), wk2.get("comps", 0), len(kept)),
      wk2.get("partial") and wk2.get("failed") and (kept or len(wk2["failed"]) == wk2["comps"]))
check("...and when nothing at all came back, Home says ESPN hasn't sent the fixtures (not 'nothing you follow')",
      "ESPN hasn’t sent this week’s fixtures yet" in req("GET", "/")[2].decode())
check("...and it tries again within a couple of minutes", time.time() - home._WEEK["at"] > home.WEEK_EVERY - 180)
DOWN["on"] = False

# your teams' crests in Setup, by name
st, _h, body = req("GET", "/api/teamcrest.png?name=Northampton%20Saints")
check("Setup › Teams: Northampton Saints gets its crest", st == 200 and Image.open(io.BytesIO(body)).size == (96, 96))
n = len(fetched)
st, _h, _b = req("GET", "/api/teamcrest.png?name=Nobody%20United")
check("a team the board hasn't met: 404 (initials stay), nothing fetched", st == 404 and len(fetched) == n)
st, _h, _b = req("GET", "/api/teamcrest.png?name=https%3A%2F%2Fevil.example%2Fx.png")
check("an address instead of a name: 404, nothing fetched", st == 404 and len(fetched) == n)
st, _h, body = req("GET", "/settings")
check("Setup offers Replay the title page", b'href="/welcome"' in body)

print("\nALL GOOD" if good else "\nSOMETHING FAILED")
sys.exit(0 if good else 1)
