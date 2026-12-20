#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Your teams (audit P1.3): one list with roles and switches instead of five settings.

- The update (tools/update_config.py) moves a configVersion 2 config's favourite teams,
  countdown teams, rivals, Six Nations team and golfers into `yourTeams`, keeps every
  other line and comment, adds a countdown board for the national team and marks it
  configVersion 3 (then 4: national teams get their sport); running it again changes nothing; a starter config is left alone.
- Loaded, the list fills in the old settings, so everything that reads them agrees.
- Acceptance: England, as a national team in the list, follows your choices - TV Sync,
  celebrations, the live game lock and Spoiler mode - and each switch turns one off.
- An old config without the list behaves exactly as before (England: TV Sync only).

    python3 tests/yourteams_test.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import yaml  # noqa: E402

from scoreboard import yourteams  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


OLD = """# Pi Scoreboard config
timezone: Europe/London

# ---------------------------------------------------------------------
# Defaults for every `type: league` board.
# ---------------------------------------------------------------------
sportsDefaults:
  showLeagueLogo: true      # league card before its games
  watchTeams: [ALL]         # ALL, TOP25 (college), or team abbreviations/names
  # Your teams, by full name (abbreviations like NOR work too). Applies to every
  # league and cup, so they're picked up wherever they play.
  favoriteTeams:
    - Northampton Saints
    - Manchester United
  favoriteSticky: true      # lock the screen onto a favourite's live game
  stickyDelay: "2m"

boards:
  - type: clock
    enabled: true

  # Countdown to the next Saints match
  - type: countdown
    team: Northampton Saints
    leagues: [prem, championscup]

  - type: league
    league: prem
    standings: {enabled: true}   # Saints highlighted in yellow

  - type: league
    league: nationschamp       # new Nations Championship
    showNotScheduled: false

  - type: league
    league: sixnations
    standings: {enabled: true}

  - type: league
    league: epl

matchDetail:
  enabled: true
  teams: [Northampton Saints, Manchester United]
  lineups: true             # on the countdown board on match day, once announced

occasions:
  rivals: [Leicester Tigers, Bath Rugby, Manchester City]

# Your golfers: picked out in yellow on the golf leaderboards
golfPlayers: [Rory McIlroy]


# Six Nations: shown only from 2 weeks before the first match until a week after
# the last (seasonOnly on the board), with the title race and bonus-point table.
sixNationsTeam: England    # picked out in the table

# Config format version, used by updates. Leave it as it is.
configVersion: 2
"""

# ---------------------------------------------------------------- the update
tmp = tempfile.mkdtemp()
os.makedirs(os.path.join(tmp, "tools"))
for f in ("update_config.py", "add_countdowns.py"):
    shutil.copy(os.path.join(ROOT, "tools", f), os.path.join(tmp, "tools", f))
shutil.copytree(os.path.join(ROOT, "scoreboard"), os.path.join(tmp, "scoreboard"),
                ignore=shutil.ignore_patterns("__pycache__"))
cfg_path = os.path.join(tmp, "config.yaml")
open(cfg_path, "w").write(OLD)


def update():
    return subprocess.run([sys.executable, os.path.join(tmp, "tools", "update_config.py")],
                          capture_output=True, text=True, cwd=tmp)


r = update()
new = open(cfg_path).read()
data = yaml.safe_load(new)
print("     " + r.stdout.strip()[:300])
print("\n".join("     | " + ln for ln in new.splitlines() if "England" in ln or "yourTeams" in ln))
check("the update makes one list: two clubs, England (rugby) as your national team, three rivals, a golfer",
      data.get("yourTeams") == [{"name": "Northampton Saints", "role": "club"},
                                {"name": "Manchester United", "role": "club"},
                                {"name": "England", "role": "national", "sport": "rugby"},
                                {"name": "Leicester Tigers", "role": "rival"},
                                {"name": "Bath Rugby", "role": "rival"},
                                {"name": "Manchester City", "role": "rival"},
                                {"name": "Rory McIlroy", "role": "golfer"}])
check("...and the old settings are gone, with their comments",
      "favoriteTeams" not in data["sportsDefaults"] and "rivals" not in (data.get("occasions") or {})
      and "sixNationsTeam" not in data and "golfPlayers" not in data and "teams" not in data["matchDetail"]
      and "Six Nations: shown only" not in new and "Your teams, by full name" not in new)
check("...everything else is kept as written (settings, comments, boards)",
      "favoriteSticky: true      # lock the screen onto a favourite's live game" in new
      and "standings: {enabled: true}   # Saints highlighted in yellow" in new
      and "lineups: true             # on the countdown board on match day, once announced" in new)
cds = [b for b in data["boards"] if b.get("type") == "countdown"]
check("a countdown board for England (its match day), before the internationals: %s"
      % [(b["team"], b.get("leagues")) for b in cds],
      [b["team"] for b in cds] == ["Northampton Saints", "England"]
      and cds[1]["leagues"] == yourteams.NATIONAL_LEAGUES
      and [b.get("league") or b.get("team") for b in data["boards"]].index("England")
      == [b.get("league") or b.get("team") for b in data["boards"]].index("nationschamp") - 1)
check("configVersion 4, and a backup kept", data["configVersion"] == 4 and os.path.exists(cfg_path + ".bak"))
again = update()
check("running the update again changes nothing", open(cfg_path).read() == new and "up to date" in again.stdout)
starter = open(os.path.join(ROOT, "config.starter.yaml")).read()
open(cfg_path, "w").write(starter)
update()
check("a new owner's starter config (version 4, an empty list) is left alone", open(cfg_path).read() == starter
      and yaml.safe_load(starter).get("yourTeams") == [] and yaml.safe_load(starter)["configVersion"] == 4)

# ---------------------------------------------------------------- the list, loaded
from scoreboard import config  # noqa: E402
open(cfg_path, "w").write(new)
eff = config.load(cfg_path)
check("loaded, the list fills in the old settings: favourite teams include England, rivals, golfers, "
      "Six Nations and World Cup team",
      eff["sportsDefaults"]["favoriteTeams"] == ["Northampton Saints", "Manchester United", "England"]
      and eff["occasions"]["rivals"] == ["Leicester Tigers", "Bath Rugby", "Manchester City"]
      and eff["golfPlayers"] == ["Rory McIlroy"] and eff["sixNationsTeam"] == "England"
      and eff["worldCupTeam"] == "England")
check("...line-ups for the teams with their match day on",
      eff["matchDetail"]["teams"] == ["Northampton Saints", "Manchester United", "England"])

# ---------------------------------------------------------------- England in the app
import live_demo as ld  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402


def _offline(url):
    raise ConnectionError("offline (the test never asks ESPN)")


def app_for(text):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "c.yaml")
    open(p, "w").write(text + "\ndataDir: %s\nwebUI: {enabled: false}\n" % os.path.join(d, "data"))
    app_ = App(p, preview=True)
    # /api/status reads your countdown boards' next games (Mark as recorded): with the internet there (on
    # GitHub), a slow ESPN made the request time out (20 Dec). The test needs none of it.
    app_.ctx.http.override = _offline
    return app_


def game(h, a):
    return Game(id="g1", start=None, state="in", detail="20'", clock="20'", period=1,
                home=Team(id="1", abbr=h[:3].upper(), name=h, score="5"),
                away=Team(id="2", abbr=a[:3].upper(), name=a, score="0"))


eng = game("England", "Wales")
a = app_for(new)
six = next(b for b in a.boards if getattr(b, "key", "") == "sixnations")
check("England is one of your teams: TV Sync delays it", not PACK or a.ctx.tvsync.watching(eng))
check("...celebrations: your teams for the live event engine include England",
      "England" in a.ctx.events.favs and a.ctx.yourteams.on("England", "celebrate"))
check("...the live game lock: the Six Nations board locks onto England's game", "England" in six.live_favs)
a.ctx.spoiler = lambda: True
check("...Spoiler mode hides England's score", six.spoils(eng))
check("...no alert banner for England (it's celebrated instead)", "England" in a.ctx.alerts.favs)
check("...the Director, occasions and Almanac follow England too",
      not PACK or "England" in a.ctx.director.favs and "England" in a.ctx.occasions.favs)

off = new.replace("{name: England, role: national, sport: rugby}", "{name: England, role: national, sport: rugby, without: [celebrate, live, tvSync, spoiler, matchDay]}")
b = app_for(off)
six_b = next(x for x in b.boards if getattr(x, "key", "") == "sixnations")
b.ctx.spoiler = lambda: True
check("each switch turns one off: no TV Sync, no live lock, not hidden, banner instead of celebration",
      not b.ctx.tvsync.watching(eng) and "England" not in six_b.live_favs and not six_b.spoils(eng)
      and "England" not in b.ctx.alerts.favs and not b.ctx.yourteams.on("England", "celebrate"))
check("...and Match day off turns England's countdown board off",
      not next(x for x in b.boards if x.kind == "countdown" and getattr(x, "team", "") == "England").enabled)

# celebrations: England's try goes to the celebrations queue only with Celebrations on
from scoreboard import events as evmod  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402


def celebrated(app_):
    got = []
    app_.ctx.celebrations.scored = lambda *x, **k: got.append(x)
    app_.ctx.celebrations.remember = lambda *x, **k: None
    ev = evmod.Event("score", game("England", "Wales"), "sixnations", LEAGUES["sixnations"], mine=True,
                     side="home", delta=5)
    evmod.celebrations(app_.ctx)(ev)
    return bool(got)


a.ctx.spoiler = lambda: False
check("England's try is celebrated with the list; not with Celebrations switched off", celebrated(a) and not celebrated(b))

# ---------------------------------------------------------------- an old config, as before
old_app = app_for(OLD)
six_o = next(x for x in old_app.boards if getattr(x, "key", "") == "sixnations")
check("an old config (no list) is read as before: England delayed by TV Sync, not celebrated, locked onto "
      "or one of your teams", (not PACK or old_app.ctx.tvsync.watching(eng)) and "England" not in old_app.ctx.events.favs
      and "England" not in six_o.favs and not celebrated(old_app))

# ---------------------------------------------------------------- Settings: the one editor
from scoreboard import settings  # noqa: E402
d3 = tempfile.mkdtemp()
p3 = os.path.join(d3, "config.yaml")
open(p3, "w").write(new)
desc = settings.describe(yaml.safe_load(new))
team_sec = next(x for x in desc["sections"] if x["title"] == "Your teams")
check("Settings shows one Your teams editor in place of the five fields (%s)" % [f["label"] for f in team_sec["fields"]],
      [f["kind"] for f in team_sec["fields"]] == ["teams"] and team_sec["fields"][0]["value"][2] ==
      {"name": "England", "role": "national", "sport": "rugby"})
lst = [{"name": "Northampton Saints", "role": "club"}, {"name": "Manchester United", "role": "club",
                                                         "without": ["matchDay", "nonsense"]},
       {"name": "England", "role": "national"}, {"name": "Scotland", "role": "national", "without": ["celebrate"]},
       {"name": "Leicester Tigers", "role": "rival"}, {"name": "Rory McIlroy", "role": "golfer", "without": ["live"]}]
settings.save(p3, ["yourTeams"], lst)
saved = yaml.safe_load(open(p3))
check("saving writes the list, one team a line, switches as written (unknown ones and a golfer's dropped)",
      saved["yourTeams"][1] == {"name": "Manchester United", "role": "club", "without": ["matchDay"]}
      and saved["yourTeams"][5] == {"name": "Rory McIlroy", "role": "golfer"}
      and "  - {name: Scotland, role: national, without: [celebrate]}\n" in open(p3).read())
check("...a new national team with Match day on gets its countdown board (Scotland)",
      [b["team"] for b in saved["boards"] if b.get("type") == "countdown"] == ["Northampton Saints", "England", "Scotland"])
import difflib  # noqa: E402
gone = [ln for ln in difflib.ndiff(new.splitlines(), open(p3).read().splitlines()) if ln.startswith("- ")]
check("...and the rest of the file is untouched (only list lines replaced: %d)" % len(gone),
      gone and all(ln.startswith("-   - {name:") for ln in gone))
for wrong, why in (([{"name": "Bath Rugby", "role": "club"}, {"name": "Bath Rugby", "role": "rival"}], "both"),
                   ([{"name": "<b>x</b>", "role": "club"}], "odd name"), ([{"name": "X", "role": "boss"}], "role")):
    try:
        settings.save(p3, ["yourTeams"], wrong)
        check("refused: %s" % why, False)
    except ValueError as e:
        check("refused (%s): %s" % (why, e), True)
old_cfg = yaml.safe_load(OLD)
check("an old config still gets the old fields on the Settings page",
      [f["path"] for f in next(x for x in settings.describe(old_cfg)["sections"] if x["title"] == "Your teams")["fields"]][0]
      == ["sportsDefaults", "favoriteTeams"])
check("a hand-written `off:` (which YAML reads as false) still works",
      yourteams.YourTeams(yaml.safe_load("[{name: X, role: club, off: [live]}]")).with_switch("live") == [])

# the pages that list your teams read the list (25 Oct: the Look page's celebration test had no teams,
# so a rugby test played the blue "YOUR TEAM" stand-in)
from scoreboard import boardlist  # noqa: E402
check("the board catalogue's favourites come from the list",
      boardlist.catalogue(yaml.safe_load(new))["favourites"] == ["Northampton Saints", "Manchester United", "England"])
import http.client  # noqa: E402
import json as _json  # noqa: E402
import socket  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from scoreboard import web  # noqa: E402
sk = socket.socket()
sk.bind(("127.0.0.1", 0))
port = sk.getsockname()[1]
sk.close()
threading.Thread(target=web.serve, args=(a, port), daemon=True).start()
time.sleep(1.0)
c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
c.request("GET", "/api/status")
st = _json.loads(c.getresponse().read())
check("/api/status lists your teams from the list (%s)" % st.get("favs"),
      st.get("favs") == ["Northampton Saints", "Manchester United", "England"])
cel = a.ctx.celebrations
cel._last_team["northampton saints"] = (game("Northampton Saints", "Bath Rugby"), "prem", "rugby", True, True)
from scoreboard import teamfinder  # noqa: E402
real_find = teamfinder.find
teamfinder.find = lambda ctx, name, sport=None: ({"sport": "soccer", "league": "epl",
                                                  "team": Team(id="360", abbr="MAN", name=name)}
                                                 if "united" in name.lower() else None)
fav, opp, *_ = cel._test_team("rugby", "Manchester United")
teamfinder.find = real_find
check("a rugby test with United picked uses your rugby team instead of the blue stand-in (%s)" % fav.name,
      fav.name == "Northampton Saints")

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
