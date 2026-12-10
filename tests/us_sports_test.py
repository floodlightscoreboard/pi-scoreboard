#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""US sports groundwork (scoreboard/ussports.py, claude/us-sports-design.md), on real recordings:
Bills @ Vikings (Monday Night Football) and 13 NBA games, 9-10 Nov 2026 (tests/recordings/us/,
never packaged). Without them only the made-up checks run.

- what an NFL score is (touchdown, field goal, extra point...), the extra point quiet, a missed
  one noticed; the scorer and yards from the match page; ESPN's game state kept (down and
  distance, the ball, the red zone)
- the clock as the board writes it ("Q2 10:08", "HALF", "END Q3", "OT 4:12") and "late"
- the live event engine reads the NFL's week list (ESPN's dated one ran minutes behind)
- the NBA celebrates runs of 8-0 or more, buzzer-beaters and the win - not every basket
- KICKOFF / TIP-OFF on the walk-out; the Director's close and late in quarters

    python3 tests/us_sports_test.py
"""
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from scoreboard import recorder, replay, ussports  # noqa: E402

good = True


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


def G(state="in", detail="", clock="", period=0, **kw):
    return NS(state=state, detail=detail, clock=clock, period=period, **kw)


# ------------------------------------------------------------------ made-up checks
check("NFL kinds from ESPN's play types", [ussports.nfl_kind(6, "Passing Touchdown"), ussports.nfl_kind(3, "Field Goal Good"),
                                           ussports.nfl_kind(1, "Extra Point Good"), ussports.nfl_kind(2, "Safety"),
                                           ussports.nfl_kind(7, "Rushing Touchdown"), ussports.nfl_kind(3, "")]
      == ["TD", "FG", "PAT", "SAFETY", "TD", "FG"])
check("after a touchdown: kick good / failed / two-point", [ussports.pat_result(t) for t in (
    "Keleki Latu 25 Yd pass from Josh Allen (Tyler Bass Kick)", "James Cook III 3 Yd Run (PAT failed)",
    "Josh Allen 1 Yd Run (Two-Point Pass Conversion Failed)", "X 2 Yd Run (Two-Point Run Conversion)")]
      == ["good", "missed", "2pt_failed", "2pt"])
clocks = [ussports.clock_text(G(detail="10:08 - 2nd", clock="10:08", period=2), "football"),
          ussports.clock_text(G(detail="Halftime", clock="0:00", period=2), "football"),
          ussports.clock_text(G(detail="End of 3rd", clock="0.0", period=3), "basketball"),
          ussports.clock_text(G(detail="4:12 - OT", clock="4:12", period=5), "football"),
          ussports.clock_text(G(state="post", detail="Final/OT", period=5), "basketball"),
          ussports.clock_text(G(detail="36.4 - 4th", clock="36.4", period=4), "basketball")]
check("the clock as the board writes it: %s" % clocks, clocks == ["Q2 10:08", "HALF", "END Q3", "OT 4:12", "FINAL/OT", "Q4 36.4"])
check("late: the NFL's last 5 minutes, the NBA's last 3, overtime",
      ussports.is_late(G(clock="4:59", period=4), "football") and not ussports.is_late(G(clock="5:01", period=4), "football")
      and ussports.is_late(G(clock="2:59", period=4), "basketball") and ussports.is_late(G(clock="9:00", period=5), "football")
      and not ussports.is_late(G(clock="1:00", period=3), "basketball"))
check("game time played: Q3 6:11 in the NFL is 38:49 in", ussports.elapsed(G(clock="6:11", period=3), "football") == 2329)
r = ussports.Runs()
for h, a in ((10, 10), (12, 10), (15, 10), (17, 10), (19, 10), (19, 12), (21, 12)):
    r.update("g", h, a)
check("runs from readings: 9-0, then broken", r.celebrate("g", "home", 8) is None)
r = ussports.Runs()
for h, a in ((10, 10), (12, 10), (15, 10), (17, 10), (20, 10)):
    r.update("g", h, a)
n = r.celebrate("g", "home", 8)
check("a 10-0 run celebrates once (%s), not again as it grows" % n, n == 10 and (r.update("g", 22, 10) or True)
      and r.celebrate("g", "home", 8) is None)
check("buzzer-beater: the period over by this reading, a few seconds left at the last",
      ussports.buzzer(4.2, 2, G(detail="Halftime", clock="0.0", period=2), "basketball")
      and not ussports.buzzer(48.0, 2, G(detail="Halftime", clock="0.0", period=2), "basketball")
      and ussports.buzzer(20.0, 4, G(detail="2.1 - 4th", clock="2.1", period=4), "basketball"))
from scoreboard import premium as _premium  # noqa: E402
PACK = _premium.installed()          # the premium pack's parts only run with it
occ = [ussports.occasion(n) for n in ("Super Bowl LXI", "AFC Wild Card Playoffs", "NBA Finals - Game 4",
                                      "NBA Finals - Game 7", "East First Round - Game 7", "Regular Season")]
check("big days from ESPN's notes: %s" % occ, occ == [("final", "SUPER BOWL LXI", "CHAMPIONS"), ("playoff", "PLAYOFFS", ""),
                                                      ("playoff", "NBA FINALS", ""), ("final", "NBA FINALS · GAME 7", "CHAMPIONS"),
                                                      ("playoff", "GAME 7", ""), None])
if PACK:  # (premium)
    from scoreboard.occasion import Occasions  # noqa: E402
    from scoreboard.espn import Game, Team  # noqa: E402
    from scoreboard.leagues import LEAGUES  # noqa: E402
    oc = Occasions.__new__(Occasions)
    oc.ctx, oc.favs, oc.rivals = NS(espn=None), ["BUF"], []


    def gm(i, h, a, note):
        return Game(id=i, start=None, state="pre", detail="", clock="", period=0, home=Team(id=h, abbr=h), away=Team(id=a, abbr=a),
                    note=note)


    got = oc.detect("nfl", LEAGUES["nfl"], [gm("1", "KC", "PHI", "Super Bowl LXI"), gm("2", "BUF", "MIA", "AFC Wild Card Playoffs"),
                                            gm("3", "DAL", "GB", "NFC Wild Card Playoffs")], res=None)
    check("the Super Bowl is everyone's big day, a playoff game only yours: %s" % [(o.kind, o.title, o.focal.id) for o in got],
          [(o.kind, o.title, o.focal.id) for o in got] == [("final", "SUPER BOWL LXI", "1"), ("playoff", "PLAYOFFS", "2")])
check("walk-out words", [ussports.walkout_word(s) for s in ("football", "basketball", "soccer")] == ["KICKOFF", "TIP-OFF", "KICK-OFF"])

REC = os.path.join(HERE, "recordings", "us")
nfl_file = os.path.join(REC, "20261109-2308_US.jsonl.gz")
if not os.path.exists(nfl_file):
    print("skipped the replays: tests/recordings/us isn't here (it's kept out of packages)")
    print("all good" if good else "PROBLEMS")
    sys.exit(0 if good else 1)

from scoreboard.app import App  # noqa: E402


def load(path, keep, games=None):
    """A recording with only the answers these tests use (read whole, an NBA evening is gigabytes):
    addresses containing `keep`, and of the match pages only those of `games`."""
    def trim(k, d):                       # scoreboards: only these games
        if games is None or "/scoreboard" not in k or not isinstance(d, dict):
            return d
        return dict(d, events=[e for e in d.get("events") or [] if str(e.get("id")) in games])
    return recorder.read_filtered(path, lambda k: keep in k and ("/summary" not in k or games is None or
                                                                   any("event=%s" % g in k for g in games)), trim)


def run(rec, favs, leagues, start=None, until=None, inside=None):
    rec = dict(rec, header=dict(rec["header"], favs=favs, leagues={k: k for k in leagues}, tvsync={}))
    tmp = tempfile.mkdtemp()
    try:
        app = App(replay.config_for(rec, tmp), preview=True)
        cel = app.ctx.celebrations
        pushed = []
        orig = cel._push

        def push(ev, key):
            n = len(cel.queue)
            orig(ev, key)
            if len(cel.queue) > n:
                pushed.append(ev)
        cel._push = push
        with replay.Player(app, rec) as p:
            p.run(step=10.0, start=start, until=until)
            extra = inside(pushed) if inside else None
        return app, p, pushed, extra
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ the NFL: Bills @ Vikings
rec = load(nfl_file, "/football/nfl/", games=["401873051"])
sb = [(t, d) for t, k, d in rec["answers"] if "/nfl/scoreboard" in k and "dates=" not in k]
from scoreboard.espn import parse_scoreboard  # noqa: E402
g = next(x for x in parse_scoreboard(sb[len(sb) // 2][1]).games if x.id == "401873051")
si = g.situation
check("ESPN's game state kept: %s, ball %s, red zone %s, timeouts %s/%s, last play %r" % (
    si.get("shortDownDistanceText"), si.get("possession"), si.get("isRedZone"), si.get("awayTimeouts"),
    si.get("homeTimeouts"), (si.get("lastPlay") or {}).get("type")),
      si.get("shortDownDistanceText") and si.get("possession") and "isRedZone" in si and (si.get("lastPlay") or {}).get("type"))
first = {}
for t, d in sb:
    for x in parse_scoreboard(d).games:
        if x.id == "401873051" and x.state == "in":
            first.setdefault((x.away.score, x.home.score), t)
def scorer(pushed):
    td = next((e for e in pushed if e.what == "TD"), None)     # (asked while the replay still serves ESPN)
    return td.lookup() if td is not None and td.lookup else None


app, p, cels, got = run(rec, ["Buffalo Bills"], ["nfl"], start=rec["header"]["started"] + 2 * 3600, inside=scorer)
scores = [e for e in p.timeline if e["kind"] == "score" and e.get("game") == "401873051"]
lags = []
for e in scores:
    sc = e["what"].split(" ")[2]                     # "nfl MIN 3-10 BUF": home-away
    h, a = sc.split("-")
    if (a, h) in first:
        lags.append(round(e["t"] - first[(a, h)]))
check("every score of yours from the week list, within 20 s of ESPN having it (%s s)" % lags,
      len(scores) >= 4 and lags and max(lags) <= 20)
check("no score went backwards (the dated list's old copies are gone)",
      not [e for e in p.timeline if e["kind"] in ("ruled_out", "correction") and e.get("game") == "401873051"])
what = [(e.kind, e.what, e.level, e.tag) for e in cels]
print("     celebrations:", what)
check("Bills FG, Vikings FG (against), Bills TD, Vikings FG (against): %s" % [w[:2] for w in what],
      [w[:2] for w in what][:4] == [("score", "FG"), ("conceded", "FG"), ("score", "TD"), ("conceded", "FG")])
check("...the extra point after the touchdown is quiet (no celebration of its own)", not [w for w in what if w[1] == "PAT"])
check("...a field goal is small, the touchdown normal", [w[2] for w in what if w[0] == "score"][:2] == ["small", "normal"])
check("...tagged with the quarter clock: %s" % [w[3] for w in what][:3], what and what[0][3].startswith("FG Q1"))
check("the touchdown's scorer and yards from the match page: %s" % (got,), got == ("Keleki Latu", "25 YD PASS"))
check("no missed extra point claimed (it was good)", not [w for w in what if "MISSED" in w[1]])

# ------------------------------------------------------------------ the NBA: runs and buzzer-beaters
del rec, app, p
rec = load(nfl_file, "/basketball/nba/", games=["401909952"])
app, p, cels, _ = run(rec, ["Los Angeles Lakers"], ["nba"])
lal = [e for e in cels if "LAL" in (e.left.abbr, e.right.abbr)]
scored = [e for e in p.timeline if e["kind"] == "score" and "LAL" in e["what"]]
print("     LAL celebrations:", [(e.kind, e.what, e.minute or "", e.level, e.tag) for e in lal])
check("not every basket: %d celebrations for %d score changes" % (len(lal), len(scored)), 0 < len(lal) <= len(scored) // 6)
runs = [e for e in lal if e.what == "RUN"]
check("runs of 8-0 or more for the Lakers, 10-0 or more against: %s" % [(e.kind, e.minute) for e in runs],
      runs and all(int(e.minute.split("-")[0]) >= (8 if e.kind == "score" else 10) for e in runs))
check("...each run celebrated once", len({(e.kind, e.key) for e in runs}) == len(runs))
check("TIP-OFF on the walk-out", ussports.walkout_word(app.boards[1].lg.sport) == "TIP-OFF")

# the buzzer rule against the truth, over all 13 games (the match pages' plays). The files are
# streamed: read whole, two NBA evenings take gigabytes
del rec, app, p
import gzip  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
truth, found = set(), set()
for f in sorted(os.listdir(REC)):
    prev, plays = {}, {}
    with gzip.open(os.path.join(REC, f), "rt", encoding="utf-8") as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except ValueError:
                break
            k = x.get("k") or ""
            if "/nba/summary" in k:
                plays[re.search(r"event=(\d+)", k).group(1)] = [
                    (pl["period"]["number"], (pl.get("clock") or {}).get("displayValue") or "")
                    for pl in (x.get("d") or {}).get("plays") or [] if pl.get("scoringPlay") and pl.get("scoreValue", 0) >= 2]
            elif "/nba/scoreboard" in k:
                for g in parse_scoreboard(x.get("d")).games:
                    if g.state not in ("in", "post"):
                        continue
                    pv = prev.get(g.id)
                    tot = (g.home.score, g.away.score)
                    if pv and tot != pv[2] and ussports.buzzer(pv[0], pv[1], g, "basketball"):
                        found.add((g.id, pv[1]))
                    prev[g.id] = (ussports.clock_secs(g), int(g.period or 0), tot)
    for gid, pls in plays.items():
        for per, c in pls:
            secs = ussports.clock_secs(NS(clock=c))
            if secs is not None and secs <= ussports.BUZZER:
                truth.add((gid, per))
hit, false = truth & found, found - truth
print("     buzzer baskets (ESPN's plays): %s; the readings alone suggest %s" % (sorted(truth), sorted(found)))
check("the readings catch every real buzzer-beater (%d of %d) - the match page then sorts out the %d wrong guesses"
      % (len(hit), len(truth), len(false)), hit == truth)

# end to end: one favourite in each game with a real buzzer basket or a wrong guess
# (Pacers: real, Q2; Rockets: real Q1, a wrong guess Q3; Hornets, Pistons, Warriors: wrong guesses only)
rec = load(nfl_file, "/basketball/nba/", games=["401909956", "401909957", "401909953", "401909954", "401909959"])
favs = ["Indiana Pacers", "Houston Rockets", "Charlotte Hornets", "Detroit Pistons", "Golden State Warriors"]
app, p, cels, _ = run(rec, favs, ["nba"])
bz = [(e.kind, e.tag, e.scorer, e.level) for e in cels if e.what == "BUZZER"]
print("     buzzer celebrations:", bz)
check("buzzer-beaters celebrated once confirmed: the Pacers' (Q2) and the Rockets' (Q1), and no others",
      sorted(t for _, t, _, _ in bz) == ["BUZZER END Q1", "BUZZER END Q2"])
check("...with the scorer from the match page: %s" % [x[2] for x in bz], all(x[2] for x in bz))

# a whole NBA game, tip-off to final buzzer (11 Nov: Lakers @ Bucks, 123-112)
full = os.path.join(REC, "20261111-2310_US.jsonl.gz")
if os.path.exists(full):
    del rec, app, p
    rec = load(full, "/basketball/nba/", games=["401909971"])

    def after(pushed):
        from scoreboard import premium as p_
        cards_ = p_.module("whatitmeans")
        from scoreboard.leagues import LEAGUES as L
        g_ = next(x for x in APP[0].ctx.espn.scoreboard(L["nba"], 1, 1).games if x.id == "401909971")
        summ = APP[0].ctx.espn.summary(L["nba"], "401909971", ttl=0)
        return g_, (cards_.mattered_lines(APP[0].ctx, g_, L["nba"], "Los Angeles Lakers", summ) if cards_ else None)
    APP = []
    orig_app = App

    class _App(orig_app):                      # (to reach the app from inside the replay)
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            APP.append(self)
    App = _App
    app, p, cels, (g_, lines) = run(rec, ["Los Angeles Lakers"], ["nba"], inside=after)
    App = orig_app
    what = [(e.kind, e.what, e.tag) for e in cels]
    print("     Lakers @ Bucks:", what)
    check("a whole game: %s %s-%s, the win celebrated at the final buzzer"
          % (ussports.clock_text(g_, "basketball"), g_.away.score, g_.home.score),
          ussports.clock_text(g_, "basketball") == "FINAL" and what[-1][:2] == ("win", "WIN"))
    check("...Doncic's basket with 1.4 s left in the 3rd is the buzzer-beater", ("score", "BUZZER", "BUZZER END Q3") in what)
    check("...What it means on the final data: the new record before ESPN's table has it, the top scorer: %s" % lines,
          lines == ["11-2 · 1ST PACIFIC", "DONCIC 32 PTS"] if PACK else lines is None)
print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
