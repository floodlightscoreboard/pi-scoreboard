#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""A team carries its sport (12 Nov 2026): {name: England, role: national, sport: soccer} is England's
football team and {..., sport: rugby} the rugby one - two teams, either or both. A team with a sport
only matches games in it (ESPN's uid says which: "s:600~..." is football); without one, a name
matches in any sport, as before.

    python3 tests/sport_teams_test.py
"""
import os
import sys
import tempfile
from datetime import date, datetime, timezone
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import yaml  # noqa: E402

from scoreboard import settings, teamfinder, yourteams  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
from scoreboard.espn import Game, Team, TeamKey, _team  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


# ------------------------------------------------------------------ matching
eng_rugby = _team({"team": {"id": "1", "abbreviation": "ENG", "displayName": "England", "uid": "s:300~l:180659~t:1"}})
eng_fc = _team({"team": {"id": "448", "abbreviation": "ENG", "displayName": "England", "uid": "s:600~l:2395~t:448"}})
check("the sport from ESPN's uid: %s, %s" % (eng_rugby.sport, eng_fc.sport), (eng_rugby.sport, eng_fc.sport) == ("rugby", "soccer"))
fc, rugby = TeamKey("England", "soccer"), TeamKey("England", "rugby")
check("England (football) matches the football team only", eng_fc.matches(fc) and not eng_rugby.matches(fc))
check("...England (rugby) the rugby one", eng_rugby.matches(rugby) and not eng_fc.matches(rugby))
check("...a plain 'England' (no sport, as before) both", eng_rugby.matches("England") and eng_fc.matches("England"))
g = Game(id="1", start=None, state="in", detail="", clock="", period=1, home=eng_fc,
         away=_team({"team": {"id": "2", "abbreviation": "SRB", "displayName": "Serbia", "uid": "s:600~l:2395~t:2"}}))
check("a Nations League game involves England (football), not England (rugby)", g.involves([fc]) and not g.involves([rugby]))
check("two of one name stay two (in a list made unique), and read as the name: %s" % list(dict.fromkeys([fc, rugby, "England"])),
      len(dict.fromkeys([fc, rugby, "England"])) == 2 and fc == "England" and fc.label() == "England (football)")

# ------------------------------------------------------------------ the list
yt = yourteams.YourTeams([{"name": "England", "role": "national", "sport": "rugby"},
                          {"name": "England", "role": "national", "sport": "soccer", "without": ["live"]},
                          {"name": "Northampton Saints", "role": "club"}])
check("both Englands in the list: %s" % yt.to_config(), yt.to_config() == [
    {"name": "England", "role": "national", "sport": "rugby"},
    {"name": "England", "role": "national", "sport": "soccer", "without": ["live"]},
    {"name": "Northampton Saints", "role": "club"}])
check("...each with its own switches: the football team's live game off, the rugby team's on",
      yt.on(fc, "live") is False and yt.on(rugby, "live") is True)
check("...and for an ESPN team: %s / %s" % (yt.team_on(eng_fc, "live"), yt.team_on(eng_rugby, "live")),
      yt.team_on(eng_fc, "live") is False and yt.team_on(eng_rugby, "live") is True)
check("an unknown sport is dropped (the team matches in any sport)",
      yourteams.YourTeams([{"name": "X", "sport": "cricket"}]).to_config() == [{"name": "X", "role": "club"}])
eff = yourteams.effective({"yourTeams": yt.to_config(), "boards": []})
check("the board's favourites carry the sports, your Six Nations team is the rugby one: %s"
      % [(str(t), getattr(t, "sport", "")) for t in eff["sportsDefaults"]["favoriteTeams"]],
      [getattr(t, "sport", "") for t in eff["sportsDefaults"]["favoriteTeams"]] == ["rugby", "soccer", ""]
      and getattr(eff["sixNationsTeam"], "sport", "") == "rugby")
check("Setup › Teams takes the sport and refuses one it doesn't know",
      settings.clean_teams([{"name": "England", "role": "national", "sport": "soccer"}])
      == [{"name": "England", "role": "national", "sport": "soccer"}])
try:
    settings.clean_teams([{"name": "England", "role": "national", "sport": "darts"}])
    check("...refused", False)
except ValueError:
    check("...refused", True)

# ------------------------------------------------------------------ a countdown for each, in its own sport
text = """yourTeams:
  - {name: England, role: national, sport: rugby}
boards:
  - type: countdown
    team: England
    leagues: [sixnations, nationschamp, tests, rwc]
  - type: league
    league: nationsleague
"""
new = settings.save_teams_text(text, [{"name": "England", "role": "national", "sport": "rugby"},
                                      {"name": "England", "role": "national", "sport": "soccer"}])
cds = [b for b in yaml.safe_load(new)["boards"] if b["type"] == "countdown"]
check("adding England (football) adds its own countdown, over the football competitions: %s"
      % [b["leagues"] for b in cds],
      len(cds) == 2 and any(b["leagues"][0] == "nationsleague" and "friendlies" in b["leagues"] for b in cds))
check("...and saving again doesn't add another", settings.save_teams_text(new, [
    {"name": "England", "role": "national", "sport": "rugby"},
    {"name": "England", "role": "national", "sport": "soccer"}]) == new)

# ------------------------------------------------------------------ the boards
from scoreboard.app import App  # noqa: E402
tmp = tempfile.mkdtemp()
cfg = os.path.join(tmp, "c.yaml")
with open(cfg, "w") as f:
    f.write("""timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
webUI: {enabled: false}
yourTeams:
  - {name: England, role: national, sport: rugby}
  - {name: England, role: national, sport: soccer}
boards:
  - {type: league, league: sixnations}
  - {type: league, league: nationsleague}
  - {type: league, league: epl}
""" % os.path.join(tmp, "data"))
app = App(cfg, preview=True)
fav = {b.key: [(str(t), getattr(t, "sport", "")) for t in b.favs] for b in app.boards}
check("each league board picks out your team in its own sport: %s" % fav,
      fav["sixnations"] == [("England", "rugby")] and fav["nationsleague"] == [("England", "soccer")])
check("...and both are your teams for the Director, the live events and TV Sync",
      sorted(getattr(t, "sport", "") for t in app.ctx.mine) == ["rugby", "soccer"])

# ------------------------------------------------------------------ finding them
check("'England football' is England, in football: %s" % (teamfinder.split_sport("England football"),),
      teamfinder.split_sport("England football") == ("England", "soccer")
      and teamfinder.split_sport("England rugby") == ("England", "rugby")
      and teamfinder.split_sport("Crawley Town FC") == ("Crawley Town FC", ""))
by_league = {"sixnations": [eng_rugby], "nationsleague": [eng_fc]}
ctx = NS(espn=NS(teams=lambda lg: list(by_league.get([k for k, v in teamfinder.LEAGUES.items() if v is lg][0], []))))
hits = teamfinder.find_all(ctx, "England")
check("searching 'England' offers both: %s" % [(h["sport"], h["league"], h["national"]) for h in hits],
      [(h["sport"], h["national"]) for h in hits] == [("rugby", True), ("soccer", True)])
check("...'England football' just the football team",
      [h["sport"] for h in teamfinder.find_all(ctx, "England football")] == ["soccer"])
page = open(os.path.join(ROOT, "scoreboard", "settings_page.py"), encoding="utf-8").read()
check("Setup › Teams asks which one (or both), and has a sport for each team",
      "/api/teams/find" in page and "'Both'" in page and "'Sport for '" in page)

# ------------------------------------------------------------------ the Almanac keeps them apart
from scoreboard.leagues import LEAGUES  # noqa: E402
if PACK:  # (premium)
    from scoreboard.almanac import Almanac  # noqa: E402
    actx = NS(width=128, height=32, boards=[], clock=NS(now=lambda: datetime(2026, 11, 20, tzinfo=timezone.utc),
                                                       local=lambda d: d))
    al = Almanac(actx, None)
    for gid, key, opp_uid, d, h, a in (("r1", "nationschamp", "s:300", date(2026, 11, 7), "24", "20"),
                                       ("f1", "nationsleague", "s:600", date(2026, 11, 14), "2", "0")):
        home = eng_rugby if opp_uid == "s:300" else eng_fc
        gm = Game(id=gid, start=datetime(d.year, d.month, d.day, 15, tzinfo=timezone.utc), state="post", detail="FT",
                  clock="", period=2, home=Team(id=home.id, abbr="ENG", name="England", score=h),
                  away=Team(id="9" + gid, abbr="OPP", name="Opp", score=a), completed=True)
        al.record(key, LEAGUES[key], gm)
    check("the Almanac's England (football) results aren't England (rugby)'s: %s / %s"
          % ([r.league for r in al.rows(fc)], [r.league for r in al.rows(rugby)]),
          [r.league for r in al.rows(fc)] == ["nationsleague"] and [r.league for r in al.rows(rugby)] == ["nationschamp"]
          and len(al.rows("England")) == 2)
# ------------------------------------------------------------------ the update, and an England in any sport
sys.path.insert(0, os.path.join(ROOT, "tools"))
import update_config  # noqa: E402
v3 = """yourTeams:
  - {name: England, role: national}
  - {name: Scotland, role: national}
  - {name: Northampton Saints, role: club}
boards:
  - type: countdown
    team: England
    leagues: [sixnations, nationschamp, tests, rwc]
  - type: countdown
    team: Scotland
    leagues: [nationsleague, euroq, friendlies]

configVersion: 3
"""
changes = []
v4 = update_config.to_v4(v3, changes)
data = yaml.safe_load(v4)
check("the update gives each national team its sport, from its countdown board (else rugby, your Six Nations "
      "team until now): %s" % changes,
      [(e["name"], e.get("sport")) for e in data["yourTeams"]]
      == [("England", "rugby"), ("Scotland", "soccer"), ("Northampton Saints", None)] and data["configVersion"] == 4)
check("...and running it again changes nothing", update_config.to_v4(v4, []) == v4)
both = yourteams.YourTeams([{"name": "England", "role": "national", "without": ["celebrate"]},
                            {"name": "England", "role": "national", "sport": "soccer", "without": ["live"]}])
check("an England in any sport and England (football): football's own switches for football, the other's for rugby",
      both.on(fc, "live") is False and both.on(fc, "celebrate") is True
      and both.on(rugby, "celebrate") is False and both.team_on(eng_fc, "live") is False
      and both.team_on(eng_rugby, "celebrate") is False)
only = yourteams.YourTeams([{"name": "England", "role": "national", "sport": "rugby", "without": ["live"]}])
check("...and England (rugby)'s switches aren't England (football)'s", only.entry(fc) is None and only.on(fc, "live"))
from scoreboard import logos  # noqa: E402
nat = set(yourteams.NATIONAL_SOCCER) | set(yourteams.national_leagues("rugby"))
check("every national team competition shows the country's flag (ESPN's picture for a nation): %s"
      % sorted(nat - logos.INTERNATIONAL), nat <= logos.INTERNATIONAL
      and not logos.flag_for_club("https://a.espncdn.com/i/teamlogos/countries/500/eng.png", "friendlies"))
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
