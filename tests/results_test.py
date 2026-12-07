#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Results and tables you can trust (audit P0.7), on made-up ESPN answers shaped like
the real broken ones of October 2026 (no network):

- a fixture list stuck on "Scheduled 0-0" for played games, the match pages right;
- a Premiership table with every team on 0 games, listed alphabetically;
- a Top 14 table from 2022-23;
- a table missing a game; a healthy table left alone;
- your live game read from its match page, with the event engine firing kick-off and scores;
- the board's own table (bonus points from tries, Premiership tie-breakers), hidden until
  every result is in, As It Stands on top of it without counting a game twice;
- ESPN's table used again once it agrees; finals kept through a restart;
- the Almanac reading the stuck rugby days again (once).

    python3 tests/results_test.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scoreboard import results as resmod  # noqa: E402
from scoreboard.config import Clock  # noqa: E402
from scoreboard.espn import ESPN  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
from scoreboard.net import Http  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


resmod.STEP_GAP = 0.0
NOW = datetime(2026, 10, 24, 14, 30, tzinfo=timezone.utc)          # Leicester v Saints kicked off at 14:05
prem, top14, epl = LEAGUES["prem"], LEAGUES["top14"], LEAGUES["epl"]
TEAMS = {"NOR": ("1", "Northampton Saints", "Saints"), "LEI": ("2", "Leicester Tigers", "Leicester"),
         "BAT": ("3", "Bath Rugby", "Bath"), "BRI": ("4", "Bristol Rugby", "Bristol"),
         "TLS": ("11", "Stade Toulousain", "Toulouse"), "BAY": ("12", "Bayonne", "Bayonne"),
         "RAC": ("13", "Racing 92", "Racing")}


def team(code):
    tid, name, short = TEAMS[code]
    return {"id": tid, "abbreviation": code, "displayName": name, "shortDisplayName": short}


def comp(gid, when, h, a, hs, as_, state, detail, clock="", period=0, details=None):
    return {"date": when, "competitors": [
        {"homeAway": "home", "team": team(h), "score": str(hs), "winner": state == "post" and hs > as_},
        {"homeAway": "away", "team": team(a), "score": str(as_), "winner": state == "post" and as_ > hs}],
        "status": {"displayClock": clock, "period": period,
                   "type": {"state": state, "completed": state == "post", "shortDetail": detail}},
        "details": details or []}


def tries(h, a, nh, na):
    out = [{"type": {"text": "Try"}, "team": {"id": TEAMS[h][0]}, "clock": {"displayValue": "%d'" % (i + 2)}}
           for i in range(nh)]
    out += [{"type": {"text": "Try"}, "team": {"id": TEAMS[a][0]}, "clock": {"displayValue": "%d'" % (i + 3)}}
            for i in range(na)]
    return out


# the season: (id, kick-off, home, away, list says, match page says)
SEASON = {
    "601": ("2026-09-25T18:45Z", "NOR", "BRI", "stuck", (59, 26, 9, 4)),
    "602": ("2026-09-25T18:45Z", "LEI", "BAT", "stuck", (20, 22, 2, 2)),
    "603": ("2026-10-03T14:05Z", "BRI", "LEI", "final", (30, 10, 4, 1)),
    "604": ("2026-10-10T14:05Z", "NOR", "BAT", "stuck", (24, 24, 3, 3)),
    "605": ("2026-10-24T14:05Z", "LEI", "NOR", "stuck", None),          # on now: see LIVE
}
LIVE = {"605": ("in", "25'", 7, 10, 1, 1)}
CALENDAR = ["2026-09-25T07:00Z", "2026-10-03T07:00Z", "2026-10-10T07:00Z", "2026-10-24T07:00Z", "2026-10-31T07:00Z"]
hits = {"summary": 0}
TOP14 = {   # id: kick-off, home, away, scores, tries
    "703": ("2026-05-30T19:05Z", "TLS", "RAC", 50, 0, 7, 0),         # last season: never counted
    "701": ("2026-09-06T19:05Z", "TLS", "BAY", 45, 34, 6, 4),        # won by 2 tries: no Top 14 try bonus
    "702": ("2026-10-17T14:35Z", "RAC", "TLS", 20, 17, 2, 2),        # not in ESPN's calendar; TLS losing bonus
}
TOP14_CAL = ["2025-09-06T07:00Z", "2026-05-30T07:00Z", "2026-06-27T07:00Z", "2026-09-06T07:00Z", "2026-10-11T07:00Z"]
TABLE = {"prem": None, "top14": None, "epl": None, "six": None}
SIX_CAL = ["2026-02-05T07:00Z", "2026-02-14T07:00Z", "2026-03-14T07:00Z", "2027-02-06T07:00Z"]


def sb_event(gid):
    when, h, a, says, fin = SEASON[gid]
    if says == "final":
        hs, as_, _, _ = fin
        c = comp(gid, when, h, a, hs, as_, "post", "FT")
    else:
        c = comp(gid, when, h, a, 0, 0, "pre", "Scheduled")
    return {"id": gid, "date": when, "competitions": [c]}


def summary(gid):
    hits["summary"] += 1
    when, h, a, _, fin = SEASON[gid]
    if gid in LIVE:
        st, det, hs, as_, nh, na = LIVE[gid]
        c = comp(gid, when, h, a, hs, as_, st, det, det, 1 if st == "in" else 2, tries(h, a, nh, na))
    elif fin is None:
        return {}
    else:
        hs, as_, nh, na = fin
        c = comp(gid, when, h, a, hs, as_, "post", "FT", "80'", 2, tries(h, a, nh, na))
    return {"header": {"competitions": [c]}}


def standings_json(rows, year=2027, table_season=2027, display="2026-27"):
    entries = []
    for r in rows:
        code, played, won, drawn, lost, diff, pts = r
        entries.append({"team": team(code) if code in TEAMS else {"id": code, "abbreviation": code,
                                                                   "displayName": code, "shortDisplayName": code},
                        "stats": [{"name": n, "value": float(v), "displayValue": str(v)} for n, v in (
                            ("gamesPlayed", played), ("gamesWon", won), ("gamesDrawn", drawn), ("gamesLost", lost),
                            ("pointsDifference", diff), ("points", pts))]})
    return {"season": {"year": year, "startDate": "2026-08-30T04:00Z", "displayName": "2026-27"},
            "children": [{"name": "Table", "standings": {"season": table_season, "seasonDisplayName": display,
                                                         "entries": entries}}]}


def router(key):
    url, _, q = key.partition("?")
    params = dict(parse_qsl(q))
    if "/267979/" in url:
        if url.endswith("/summary"):
            return summary(params["event"])
        if url.endswith("/standings"):
            return TABLE["prem"]
        if url.endswith("/scoreboard"):
            if "dates" not in params:     # the default answer: still stuck on the first night, with the calendar
                return {"leagues": [{"season": {"year": 2027}, "calendar": CALENDAR}],
                        "events": [sb_event("601"), sb_event("602")]}
            d = params["dates"]
            day = "%s-%s-%s" % (d[:4], d[4:6], d[6:])
            return {"leagues": [{"season": {"year": 2027}}],
                    "events": [sb_event(g) for g, v in SEASON.items() if v[0][:10] == day]}
    if "/180659/standings" in url:
        return TABLE["six"]
    if "/180659/scoreboard" in url:
        return {"leagues": [{"season": {"year": 2027}, "calendar": SIX_CAL}], "events": []}
    if "/270559/standings" in url:
        return TABLE["top14"]
    if "/270559/" in url:
        if url.endswith("/summary"):
            when, h, a, hs, as_, nh, na = TOP14[params["event"]]
            hits["summary"] += 1
            return {"header": {"competitions": [comp(params["event"], when, h, a, hs, as_, "post", "FT", "80'", 2,
                                                     tries(h, a, nh, na))]}}
        if "dates" not in params:      # ESPN's Top 14 calendar: last season, then stops at 11 Oct
            return {"leagues": [{"season": {"year": 2026}, "calendar": TOP14_CAL}], "events": []}
        d = params["dates"]
        day = "%s-%s-%s" % (d[:4], d[4:6], d[6:])
        return {"events": [{"id": gid, "date": v[0], "competitions": [comp(gid, v[0], v[1], v[2], v[3], v[4], "post", "FT")]}
                           for gid, v in TOP14.items() if v[0][:10] == day]}
    if "/eng.1/standings" in url:
        return TABLE["epl"]
    if url.endswith("/scoreboard"):
        return {"leagues": [{}], "events": []}
    return None


def new_espn(folder):
    http = Http()
    http.override = router
    clock = Clock("Europe/London")
    clock.freeze(NOW)
    espn = ESPN(http, clock)

    class Ctx:
        pass
    ctx = Ctx()
    ctx.espn, ctx.clock, ctx.http, ctx.boards = espn, clock, http, []
    ctx.results = resmod.ResultBook(ctx, folder)
    espn.results = ctx.results
    return ctx


def codes(groups):
    return [r["abbr"] for r in groups[0]["rows"]]


def pts(groups):
    return {r["abbr"]: (r["points"], r["played"]) for r in groups[0]["rows"]}


def settle():
    n = 0
    while ctx.results.step() and n < 200:
        n += 1
    return n


folder = tempfile.mkdtemp()
ctx = new_espn(folder)
espn, book = ctx.espn, ctx.results

# ---------------------------------------------------------------- 1. your game, live, from its match page
today = espn.day(prem, NOW.date(), 10.0).games
g = next(x for x in today if x.id == "605")
check("stuck at 'Scheduled' 25 minutes after kick-off -> read from the match page: live, 7-10, 25'",
      (g.state, g.home.score, g.away.score, g.detail) == ("in", "7", "10", "25'") and g.mended)
check("the live game has its scoring plays (for the live card, TV Sync and celebrations)",
      sum(1 for p in g.plays if p["kind"] == "try") == 2)

from scoreboard import events as evmod  # noqa: E402

eng = evmod.EventEngine(ctx)
eng.favs = ["Northampton Saints"]
fired = []
eng.subscribe(lambda e: fired.append(e.kind), ("kickoff", "score", "final", "result"))
eng.watch("prem", prem, "board")
eng.poll(force=True)                      # first sighting: nothing
LIVE["605"] = ("in", "31'", 7, 17, 1, 2)
espn.http._cache.clear()
eng.poll(force=True)
check("the event engine sees the mended game: a Saints score fires", "score" in fired)
check("and treats it as your game (pace every 10 s)", eng._comps["prem"]["pace"] == evmod.FAST)

# ---------------------------------------------------------------- 2. finals from match pages, read once
espn.http._cache.clear()
before = hits["summary"]
first = espn.day(prem, datetime(2026, 9, 25).date(), 1800.0).games
check("played games stuck at 'Scheduled 0-0' come back as full-time results (59-26, 20-22)",
      [(x.state, x.completed, x.home.score, x.away.score) for x in first] ==
      [("post", True, "59", "26"), ("post", True, "20", "22")])
used = hits["summary"] - before
espn.http._cache.clear()
espn.day(prem, datetime(2026, 9, 25).date(), 1800.0)
check("a final is read once: the next look needs no match page", used == 2 and hits["summary"] - before == 2)

# ---------------------------------------------------------------- 3. the all-zero table
TABLE["prem"] = standings_json([(c, 0, 0, 0, 0, 0, 0) for c in ("BAT", "BRI", "LEI", "NOR")])
espn.http._cache.clear()
t = espn.standings(prem)
check("every team on 0 games after results -> not shown while the season is read (no table, not a wrong one)",
      list(t) == [] and t.source == "hidden")
check("Health says why", book.info()["tables"][0]["state"] == "hidden"
      and "0 games" in book.info()["tables"][0]["text"])
n = settle()
espn.http._cache.clear()
t = espn.standings(prem)
check("after reading the season (%d steps) the board's own table is shown" % n, t.source == "results")
check("worked out with bonus points from tries: NOR 7, BAT 6, BRI 6, LEI 1 (2 played each)",
      pts(t) == {"NOR": ("7", "2"), "BAT": ("6", "2"), "BRI": ("6", "2"), "LEI": ("1", "2")})
check("Premiership tie-breakers: BAT above BRI on wins then points difference", codes(t) == ["NOR", "BAT", "BRI", "LEI"])
check("the live game isn't in the table yet (As It Stands adds it)", pts(t)["NOR"][1] == "2")
check("rows keep what the boards need (rank, diff, bp, crest name)",
      t[0]["rows"][0]["rank"] == 1 and t[0]["rows"][0]["diff"] == "+33" and t[0]["rows"][0]["bp"] == "1"
      and t[0]["rows"][0]["full_name"] == "Northampton Saints")
check("Health: worked out from results", book.info()["tables"][0]["state"] == "results"
      and "worked out from 4 results" in book.info()["tables"][0]["text"])

# ---------------------------------------------------------------- 4. As It Stands on top, never twice
lt = _premium.attr("livetable", "LiveTables")(None, tempfile.mkdtemp()) if PACK else None
LIVE["605"] = ("in", "60'", 7, 24, 1, 4)
espn.http._cache.clear()
live = espn.day(prem, NOW.date(), 10.0).games
if PACK:  # (premium)
    res = lt.build(prem, t, live)
    check("As It Stands: Saints winning with 4 tries -> 7 + 5 = 12, 3 played; Leicester 1 (no losing bonus at 17 down)",
          pts(res.groups)["NOR"] == ("12", "3") and pts(res.groups)["LEI"] == ("1", "3") and res.live)
LIVE["605"] = ("post", "FT", 14, 24, 2, 4)
espn.http._cache.clear()
done = espn.day(prem, NOW.date(), 10.0).games
espn.http._cache.clear()
t2 = espn.standings(prem)
check("full time: the result is in the board's table (NOR 12, 3 played)", pts(t2)["NOR"] == ("12", "3"))
if PACK:  # (premium)
    res2 = lt.build(prem, t2, done)
    check("and As It Stands doesn't count it a second time", pts(res2.groups)["NOR"] == ("12", "3"))

# ---------------------------------------------------------------- 5. the Top 14 from 2022-23
TABLE["top14"] = standings_json([("TLS", 26, 20, 0, 6, 300, 81), ("RAC", 26, 18, 0, 8, 200, 75)],
                                 table_season=2023, display="2022-23")
t = espn.standings(top14)
v = next(x for x in book.info()["tables"] if x["league"] == top14.short)
check("a table from 2022-23 isn't shown", list(t) == [] and v["state"] == "hidden")
check("Health names the season it came from", "2022-23" in v["text"])

# ---------------------------------------------------------------- 6. a healthy table, and one missing a game
old = (NOW - timedelta(days=3)).strftime("%Y-%m-%dT15:00Z")
from scoreboard.espn import Game, Team  # noqa: E402


def fgame(gid, h, a, hs, as_):
    return Game(id=gid, start=datetime.strptime(old, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc), state="post",
                detail="FT", clock="", period=2, completed=True,
                home=Team(id=h, abbr=h, name=h, score=str(hs)), away=Team(id=a, abbr=a, name=a, score=str(as_)))


book.observe(epl, [fgame("e1", "ARS", "CHE", 2, 1), fgame("e2", "MUN", "LIV", 1, 1)], NOW)
TABLE["epl"] = standings_json([("ARS", 9, 7, 1, 1, 12, 22), ("MUN", 9, 6, 1, 2, 6, 19), ("LIV", 9, 6, 2, 1, 9, 20),
                               ("CHE", 9, 5, 3, 1, 8, 18)])
t = espn.standings(epl)
check("a table that agrees with the results is ESPN's own, untouched",
      t.source == "espn" and codes(t) == ["ARS", "MUN", "LIV", "CHE"] and t[0]["rows"][0]["points"] == "22")
book.observe(epl, [fgame("e%d" % i, "MUN", "X%d" % i, 1, 0) for i in range(3, 13)], NOW)     # 11 for MUN, table says 9
espn.http._cache.clear()
t = espn.standings(epl)
v = next(x for x in book.info()["tables"] if x["league"] == epl.short)
check("a table with fewer games than the board has seen a team finish isn't trusted",
      t.source != "espn" and "missing games (MUN 9 of 11)" in v["text"])

# ---------------------------------------------------------------- 7. ESPN fixed: its table again
TABLE["prem"] = standings_json([("NOR", 3, 2, 1, 0, 43, 12), ("BAT", 2, 1, 1, 0, 2, 6),
                                ("BRI", 2, 1, 0, 1, -13, 6), ("LEI", 3, 0, 0, 3, -32, 1)])
espn.http._cache.clear()
t = espn.standings(prem)
check("once ESPN's table agrees with the results it's used again", t.source == "espn" and "267979" not in book.need)
TABLE["prem"] = standings_json([("NOR", 3, 2, 1, 0, 43, 10), ("BAT", 2, 1, 1, 0, 2, 6),
                                ("BRI", 2, 1, 0, 1, -13, 6), ("LEI", 3, 0, 0, 3, -32, 1)])
espn.http._cache.clear()
book.need["267979"] = prem                        # (as if it had failed before) -> compared in full
t = espn.standings(prem)
v = next(x for x in book.info()["tables"] if x["league"] == prem.short)
check("same games, different points (a deduction?): ESPN's kept, the difference shown on Health",
      t.source == "espn" and "points differ for NOR" in v["text"])

# ---------------------------------------------------------------- 8. odds and ends
book.observe(prem, [Game(id="h1", start=NOW - timedelta(days=1), state="post", detail="FT", clock="", period=2,
                         completed=True, hidden=True, home=Team(id="1", abbr="NOR", score="?"),
                         away=Team(id="3", abbr="BAT", score="?"))], NOW)
check("a recorded (hidden) game isn't noted until it's watched", "h1" not in book.games.get("267979", {}))
ko = Game(id="k1", start=NOW - timedelta(days=2), state="post", detail="FT", clock="", period=2, completed=True,
          note="Semifinal", home=Team(id="1", abbr="NOR", score="30"), away=Team(id="3", abbr="BAT", score="20"))
book.observe(prem, [ko], NOW)
check("a semi-final is noted but never counted against the league table",
      book.games["267979"]["k1"].get("ko") and book.counts("267979", "2026-08-30").get("1") == 2)
SEASON["606"] = ("2026-10-24T16:30Z", "BRI", "BAT", "stuck", None)
ctx.clock.freeze(NOW + timedelta(hours=2, minutes=10))
espn.http._cache.clear()
late = espn.day(prem, NOW.date(), 10.0).games
g6 = next(x for x in late if x.id == "606")
check("no match page either: left as ESPN has it, no crash", g6.state == "pre" and "606" in book.no_page)
info = book.info()
check("Health lists the games read from match pages", any(m["game"].startswith("LEI 14-24 NOR") for m in info["mended"]))
book.save(force=True)
ctx2 = new_espn(folder)
before = hits["summary"]
again = ctx2.espn.day(prem, datetime(2026, 10, 10).date(), 1800.0).games
check("finals kept through a restart: mended with no match page read",
      again[0].home.score == "24" and again[0].state == "post" and hits["summary"] == before)

# ---------------------------------------------------------------- 10. the Top 14: another season, odd dates
check("season start from ESPN's calendar after the summer break",
      resmod.season_start(["2025-09-06", "2026-05-30", "2026-06-27", "2026-09-06", "2026-10-11"], "2026-10-24")
      == "2026-09-06"
      and resmod.season_start(["2026-09-25", "2026-10-31", "2026-12-04", "2027-01-22", "2027-03-19"], "2027-04-01")
      == "2026-09-25")
TABLE["top14"] = {"season": {"year": 2027, "startDate": "2027-06-14T15:50Z"},
                  "children": [{"name": "Top 14", "standings": {"season": 2023, "seasonDisplayName": "2022-23",
                                "entries": standings_json([("TLS", 26, 20, 0, 6, 300, 81), ("RAC", 26, 18, 0, 8, 200, 75)])
                                ["children"][0]["standings"]["entries"]}}]}
espn.http._cache.clear()
espn.standings(top14)
settle()
espn.http._cache.clear()
t = espn.standings(top14)
check("Top 14 from 2022-23 -> worked out from this season (every day read, not just the calendar's)",
      t.source == "results" and pts(t) == {"TLS": ("5", "2"), "RAC": ("4", "1"), "BAY": ("0", "1")})
check("... with this season's teams (Bayonne weren't in the 2022-23 table) and Top 14 bonus rules",
      codes(t) == ["TLS", "RAC", "BAY"])

# ---------------------------------------------------------------- 11. last season's table before the new one starts
six = LEAGUES["sixnations"]
TABLE["six"] = standings_json([("FRA", 5, 4, 0, 1, 80, 21), ("ENG", 5, 4, 0, 1, 60, 20)],
                               table_season=2026, display="2026")
TABLE["six"]["seasons"] = [{"year": 2027, "startDate": "2026-11-01T00:00Z", "endDate": "2027-10-31T00:00Z"},
                           {"year": 2026, "startDate": "2025-11-01T00:00Z", "endDate": "2026-03-22T00:00Z"}]
espn.http._cache.clear()
t = espn.standings(six)
v = next(x for x in book.info()["tables"] if x["league"] == six.short)
check("October: the Six Nations table is 2026's and the 2027 tournament hasn't started -> ESPN's, nothing to read",
      t.source == "espn" and codes(t) == ["FRA", "ENG"] and "hasn't started" in v["text"] and "180659" not in book.need)

# ---------------------------------------------------------------- 12. Show now: the whole board
from scoreboard.app import App  # noqa: E402

sd = tempfile.mkdtemp()
cfgp = os.path.join(sd, "c.yaml")
with open(cfgp, "w") as f:
    f.write("timezone: Europe/London\ndisplay: {rows: 32, cols: 128, chainLength: 1}\ndataDir: %s\n"
            "espnRegion: off\nboards:\n  - {type: league, league: prem, standings: {enabled: true},"
            " headlines: {enabled: true}}\n" % os.path.join(sd, "data"))
app = App(cfgp, preview=True)
app.ctx.http.override = router
app.ctx.clock.freeze(NOW)
TABLE["prem"] = standings_json([("NOR", 3, 2, 1, 0, 43, 12), ("BAT", 2, 1, 1, 0, 2, 6),
                                ("BRI", 2, 1, 0, 1, -13, 6), ("LEI", 3, 0, 0, 3, -32, 1)])
b = app.boards[0]
app.ctx.rotation = 0                                   # the news turn: no table in the rotation
normal = [type(x).__name__ for x in b.scenes()]
b.asked = True
asked = [type(x).__name__ for x in b.scenes()]
b.asked = False
check("in the rotation, news and table take turns (table not this time round)", len(asked) > len(normal))
check("Show now: the table is shown whichever turn it is", b._standings_scene() is not None
      and len(asked) == len(normal) + 1)

# ---------------------------------------------------------------- 9. the Almanac reads stuck rugby days again, once
if PACK:  # (premium)
    from scoreboard.almanac import Almanac  # noqa: E402

    ad = tempfile.mkdtemp()
    al = Almanac(ctx, ad)
    for k, d in (("prem", "2026-10-03"), ("prem", "2026-07-01"), ("epl", "2026-10-03")):
        al.db.execute("insert into covered values (?,?)", (k, d))
    al.db.execute("delete from meta where k='recheck_p07'")
    al.db.commit()
    al.db.close()
    al2 = Almanac(ctx, ad)
    left = sorted(al2.db.execute("select league, day from covered"))
    check("Almanac: the last 60 days of rugby read again (football and older days kept)",
          left == [("epl", "2026-10-03"), ("prem", "2026-07-01")])
    al2.db.execute("insert into covered values ('prem','2026-10-10')")
    al2.db.commit()
    al2.db.close()
    al3 = Almanac(ctx, ad)
    check("... only once", ("prem", "2026-10-10") in set(al3.db.execute("select league, day from covered")))

print("\nALL GOOD" if good else "\nSOME CHECKS FAILED")
sys.exit(0 if good else 1)
