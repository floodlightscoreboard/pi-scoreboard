#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""The Crests page's list (24 Oct): every Top 14 club showed twice, Perpignan showed the US
flag, and the three Top 14 clubs ESPN codes STA (Stade Français, Stade Toulousain, La
Rochelle) couldn't be told apart.

- The table colour bars drew crests without the team id, so each club with a table was
  recorded twice; the id-less copies are dropped when the board starts, and no new ones made.
- ESPN gives Perpignan (USA) the US flag and Vannes (VAN) Vanuatu's: a country's flag is
  ignored outside international competitions, and the card says to add the crest.
- Each card names the club.
- Table colours come from the right STA club (matched by team id, not code).

    python3 tests/crests_test.py
"""
import json
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scoreboard import crest_tools  # noqa: E402
from scoreboard.logos import LogoStore, flag_for_club, tidy_seen  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


ESPN = "https://a.espncdn.com/i/teamlogos/rugby/teams/500/%s.png"
FLAG = "https://a.espncdn.com/i/teamlogos/countries/500/%s.png"

root = tempfile.mkdtemp()
cache, override = os.path.join(root, "logos", "cache"), os.path.join(root, "logos", "override")
os.makedirs(cache)
seen = {
    "top14|ASM|25917": {"url": ESPN % "25917", "league": "top14", "abbr": "ASM", "id": "25917"},
    "top14|ASM|": {"url": ESPN % "25917", "league": "top14", "abbr": "ASM", "id": ""},
    "top14|STA|25921": {"url": ESPN % "25921", "league": "top14", "abbr": "STA", "id": "25921"},
    "top14|STA|25922": {"url": ESPN % "25922", "league": "top14", "abbr": "STA", "id": "25922"},
    "top14|STA|119318": {"url": ESPN % "119318", "league": "top14", "abbr": "STA", "id": "119318"},
    "top14|STA|": {"url": ESPN % "25921", "league": "top14", "abbr": "STA", "id": ""},
    "top14|USA|25920": {"url": FLAG % "usa", "league": "top14", "abbr": "USA", "id": "25920"},
    "top14|USA|": {"url": FLAG % "usa", "league": "top14", "abbr": "USA", "id": ""},
    "sixnations|ENG|": {"url": FLAG % "eng", "league": "sixnations", "abbr": "ENG", "id": ""},
}
with open(os.path.join(root, "logos", "crests_seen.json"), "w") as f:
    json.dump(seen, f)

store = LogoStore(None, cache, override)
check("the copies without a team id are dropped when the board starts (9 -> %d)" % len(store.seen),
      sorted(store.seen) == sorted(k for k in seen if not k.endswith("|") or k.startswith("sixnations")))
on_disk = json.load(open(os.path.join(root, "logos", "crests_seen.json")))
check("...and the file is tidied too", len(on_disk) == len(store.seen))
check("...a club only ever seen without an id is kept", "sixnations|ENG|" in store.seen
      and tidy_seen({"a|X|": {"league": "a", "abbr": "X", "id": ""}}) != {})

check("a country's flag for a Top 14 club isn't a crest; for England in the Six Nations it is",
      flag_for_club(FLAG % "usa", "top14") and not flag_for_club(FLAG % "eng", "sixnations")
      and not flag_for_club(ESPN % "25920", "top14"))
img = store.get(FLAG % "usa", (30, 30), "top14", "USA", "25920", name="Perpignan")
check("Perpignan: no US flag drawn (its code badge instead) and the flag forgotten (%r)"
      % store.seen["top14|USA|25920"]["url"], img is None and not store.seen["top14|USA|25920"]["url"])

for tid, name in (("25921", "Stade Francais Paris"), ("25922", "Stade Toulousain"), ("119318", "La Rochelle")):
    store._remember(ESPN % tid, "top14", "STA", tid, name)
app = SimpleNamespace(ctx=SimpleNamespace(logos=store))
cards = crest_tools.crest_list(app)["crests"]
sta = [c["name"] for c in cards if c["abbr"] == "STA"]
check("the three STA clubs are named on their cards (%s)" % ", ".join(sta),
      sorted(sta) == ["La Rochelle", "Stade Francais Paris", "Stade Toulousain"])
usa = next(c for c in cards if c["abbr"] == "USA")
check("Perpignan's card says ESPN has no crest for it (Replace)", usa["missing"] and usa["name"] == "Perpignan")
check("...a club with its crest doesn't", not next(c for c in cards if c["abbr"] == "ASM")["missing"])
check("once per club: no code and id twice", len({c["key"] for c in cards}) == len(cards) == 6)

# table colour bars: the right STA club, and no crest recorded without its id
from scoreboard.boards.sports import LeagueBoard  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
games = [Game(id="1", start=None, state="pre", detail="", clock="", period=0,
              home=Team(id="25921", abbr="STA", name="Club A", color="1e3cff"),
              away=Team(id="25922", abbr="STA", name="Club B", color="e10000"))]
board = LeagueBoard.__new__(LeagueBoard)
board.ctx = SimpleNamespace(logos=store, kits=None)
board.lg = SimpleNamespace(sport="rugby")
board._scoreboard = lambda: SimpleNamespace(games=games)
cols = board._team_kit({"abbr": "STA", "name": "Club B", "full_name": "Club B", "id": "25922"})
check("table colours for the second STA club come from its own game, not the first STA's (%s)" % (cols,),
      cols and cols[0][0] > cols[0][2])

# ---------------------------------------------------------------- 2026.10.24.6: Brive, and speed
import time  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from scoreboard import logos as logomod  # noqa: E402

root2 = tempfile.mkdtemp()
cache2, over2 = os.path.join(root2, "logos", "cache"), os.path.join(root2, "logos", "override")
os.makedirs(cache2)
day = logomod.today()
seen2 = {
    "top14|CA|25915": {"url": ESPN % "25915", "league": "top14", "abbr": "CA", "id": "25915"},          # Brive, 2022-23
    "top14|ASM|25917": {"url": ESPN % "25917", "league": "top14", "abbr": "ASM", "id": "25917", "drawn": day},
    "top14|OLD|1": {"url": ESPN % "1", "league": "top14", "abbr": "OLD", "id": "1", "drawn": day - 200},
}
with open(os.path.join(root2, "logos", "crests_seen.json"), "w") as f:
    json.dump(seen2, f)
st2 = LogoStore(SimpleNamespace(get_bytes=lambda url, quiet=False: None), cache2, over2)
app2 = SimpleNamespace(ctx=SimpleNamespace(logos=st2))
cl = {c["abbr"]: c for c in crest_tools.crest_list(app2)["crests"]}
check("a club recorded before this version and not drawn since (Brive, CA) is listed as older, hidden by default",
      cl["CA"]["old"] and not cl["ASM"]["old"])
check("a club not drawn for 120 days is forgotten", "OLD" not in cl)
st2._remember(ESPN % "25915", "top14", "CA", "25915")
st2.get(ESPN % "25915", (30, 30), "top14", "CA", "25915", style="crisp")
check("the Crests page drawing a crest doesn't count as the board drawing it",
      st2.seen["top14|CA|25915"]["drawn"] < day)
st2._mem.clear()
st2.get(ESPN % "25915", (30, 30), "top14", "CA", "25915")
check("...the board drawing it does: back in the list", st2.seen["top14|CA|25915"]["drawn"] == day
      and not {c["abbr"]: c for c in crest_tools.crest_list(app2)["crests"]}["CA"]["old"])

# the dot picture: the same as one ellipse per dot, quicker
def old_led(img, w, h, k=6):
    b = crest_tools.boxed(img, w, h)
    out = Image.new("RGB", (w * k, h * k), (6, 6, 8))
    d = ImageDraw.Draw(out)
    px = b.load()
    for y in range(h):
        for x in range(w):
            p = px[x, y]
            a = p[3] / 255.0
            col = tuple(int(v * a) for v in p[:3]) if p[3] >= 20 else (24, 24, 28)
            d.ellipse([x * k + 1, y * k + 1, x * k + k - 1, y * k + k - 1], fill=col)
    return out


import io  # noqa: E402
crest = Image.new("RGBA", (30, 30), (0, 0, 0, 0))
dd = ImageDraw.Draw(crest)
dd.ellipse([2, 2, 27, 27], fill=(200, 30, 40, 255))
dd.rectangle([10, 10, 20, 20], fill=(255, 210, 0, 128))
dd.point((0, 0), fill=(255, 255, 255, 10))
new = Image.open(io.BytesIO(crest_tools.led_png(crest, 30, 30))).convert("RGB")
ref = old_led(crest, 30, 30)
diff = max(max(abs(a - b) for a, b in zip(p, q)) for p, q in zip(new.getdata(), ref.getdata()))
t0 = time.perf_counter()
for _ in range(20):
    crest_tools.led_png(crest, 30, 30)
fast = (time.perf_counter() - t0) / 20
t0 = time.perf_counter()
for _ in range(5):
    old_led(crest, 30, 30)
slow = (time.perf_counter() - t0) / 5
check("the dot picture matches the one-ellipse-per-dot drawing (largest difference %d of 255; %.1fx as quick)"
      % (diff, slow / fast), diff <= 1)

# each picture drawn once: memory, then disk, then drawn again only when the crest changes
for _ in range(200):                  # crest_list() warms the pictures in the background: let it finish first,
    if not crest_tools._warming.is_set():   # or its drawings get counted here too
        break
    time.sleep(0.05)
made = []
real_image = crest_tools.image
crest_tools.image = lambda app, k, s, m: (made.append((k, m)), crest)[1]
st2.cache_dir = cache2
a1 = crest_tools.picture(app2, "top14|ASM|25917", "30x30", "crisp")
a2 = crest_tools.picture(app2, "top14|ASM|25917", "30x30", "crisp")
crest_tools._mem.clear()
a3 = crest_tools.picture(app2, "top14|ASM|25917", "30x30", "crisp")
check("a picture is drawn once, then served from memory and, after a restart, from disk (%d drawn)" % len(made),
      a1 == a2 == a3 and len(made) == 1)
v1 = crest_tools.version(app2, "top14|ASM|25917")
pp = st2.pixel_path("top14", "ASM", "25917", 30, 30)
os.makedirs(os.path.dirname(pp), exist_ok=True)
crest.save(pp)
check("a touch-up changes the crest's version, so the page asks for (and gets) new pictures",
      crest_tools.version(app2, "top14|ASM|25917") != v1)
crest_tools.picture(app2, "top14|ASM|25917", "30x30", "yours")
check("...drawn once more", len(made) == 2)
crest_tools.image = real_image

st2._mem[("u", (30, 30), "top14", "ASM", "25917", "smooth", None)] = None
st2._mem[("u", (30, 30), "top14", "STA", "25922", "smooth", None)] = None
st2.forget("top14|ASM|25917")
check("changing one club's style forgets only that club's drawings (not every crest on the board)",
      "ASM" not in [k[3] for k in st2._mem] and "STA" in [k[3] for k in st2._mem])

# replacing a crest on the page (the 72-hour run, Fri 13 Nov: replacing two crests dropped every crest,
# and the board redrew them all from full size mid-scroll - frames up to 843 ms late)
import io as _io  # noqa: E402
from types import SimpleNamespace as _NS  # noqa: E402
from PIL import Image as _Image  # noqa: E402
from scoreboard import logo_manager  # noqa: E402
st2._mem.clear()
for k in [("u", (30, 30), "top14", "ASM", "25917", "smooth", None, None),
          ("u", (16, 16), "championscup", "ASM", "25917", "smooth", None, None),   # the same club, another cup
          ("u", (30, 30), "top14", "STA", "25922", "smooth", None, None),
          ("u", (30, 30), "epl", "ARS", "359", "smooth", None, None)]:
    st2._mem[k] = None
st2.seen["top14|ASM|25917"] = {"url": "u", "league": "top14", "abbr": "ASM", "id": "25917"}
buf = _io.BytesIO()
_Image.new("RGBA", (40, 40), (200, 20, 20, 255)).save(buf, "PNG")
logo_manager.save(_NS(ctx=_NS(logos=st2)), "crest", "top14|ASM|25917", buf.getvalue())
st2._checked = -1e9
st2._watch_overrides()
check("replacing a crest drops that club's pictures (in every competition) and nobody else's: %s"
      % sorted((k[2], k[3]) for k in st2._mem),
      sorted((k[2], k[3]) for k in st2._mem) == [("epl", "ARS"), ("top14", "STA")])
logo_manager.remove(_NS(ctx=_NS(logos=st2)), "crest", "top14|ASM|25917")
st2._checked = -1e9
st2._watch_overrides()
check("...and so does putting ESPN's back", sorted((k[2], k[3]) for k in st2._mem) == [("epl", "ARS"), ("top14", "STA")])

# ---------------------------------------------------------------- the page over the network
import http.client  # noqa: E402
import socket  # noqa: E402
import threading  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_demo as ld  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard import web  # noqa: E402

tmp3 = tempfile.mkdtemp()
cfg = os.path.join(tmp3, "c.yaml")
open(cfg, "w").write(ld.CONFIG % (os.path.join(tmp3, "_d"), "4s"))
app3 = App(cfg, preview=True)
lg3 = app3.ctx.logos
lg3.source = lambda url, league="", abbr="", team_id="": crest      # no downloads in a test
for i in range(14):
    lg3.seen["top14|T%02d|%d" % (i, i)] = {"url": ESPN % i, "league": "top14", "abbr": "T%02d" % i, "id": str(i),
                                           "name": "Club %d" % i, "drawn": logomod.today()}
crest_tools._warming.set()                    # the background drawing off: time the page's own requests
sk = socket.socket()
sk.bind(("127.0.0.1", 0))
PORT = sk.getsockname()[1]
sk.close()
threading.Thread(target=web.serve, args=(app3, PORT), daemon=True).start()
time.sleep(1.0)


def get(p_):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
    c.request("GET", p_)
    r = c.getresponse()
    out = (r.status, r.read(), dict(r.getheaders()))
    c.close()
    return out


from urllib.parse import quote  # noqa: E402
lst = json.loads(get("/api/crests")[1])["crests"]
urls = ["/api/crest.png?k=%s&s=30x30&m=%s&v=%s" % (quote(c["key"]), m, c["v"]) for c in lst
        for m in ("smooth", "sharp", "crisp")]
t0 = time.perf_counter()
first = [get(u) for u in urls]
cold = time.perf_counter() - t0
drawn = []
real_led = crest_tools.led_png
crest_tools.led_png = lambda *a, **k: (drawn.append(1), real_led(*a, **k))[1]
t0 = time.perf_counter()
again = [get(u) for u in urls]
warm_s = time.perf_counter() - t0
crest_tools.led_png = real_led
check("every picture arrives (%d), kept by the browser for good (%s)" % (len(first), first[0][2].get("Cache-Control")),
      all(r[0] == 200 and r[1][:4] == b"\x89PNG" for r in first)
      and "immutable" in first[0][2].get("Cache-Control", ""))
check("asked again (a search, another visit): nothing drawn again (%d); %.2f s for %d pictures v %.2f s the first time"
      % (len(drawn), warm_s, len(urls), cold), not drawn and [r[1] for r in again] == [r[1] for r in first])
check("a crest that can't be drawn gives an empty grid, not a broken picture",
      get("/api/crest.png?k=nope&s=30x30&m=crisp&v=1")[1][:4] == b"\x89PNG")
page = get("/crests")[1].decode()
check("the page asks for pictures only as they come into view, with the crest's version, not the time",
      'loading="lazy"' in page and "&v='+c.v" in page and "Date.now()" not in page.split("function img")[1][:200])

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
