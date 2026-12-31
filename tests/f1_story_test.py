#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""How the race was won (f1story.py), the circuits, the weekend a page a day, and the order the F1 board's pages come in.

The race is made up (f1story.sample_race), in the shape Jolpica's answers have.

    python3 tests/f1_story_test.py
"""
import copy
import os
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from scoreboard import design, f1draw, f1story as fs, f1weekend, testcards  # noqa: E402
from scoreboard.boards.leaderboard import LeaderboardBoard, _match_team, _plain  # noqa: E402
from scoreboard.scenes import Live, SlideUp, Static  # noqa: E402

good = True
LON = ZoneInfo("Europe/London")
design.set_style("floodlight")


def check(label, ok):
    global good
    print(("ok   " if ok else "FAIL ") + label)
    good &= bool(ok)


tell = lambda r, l_, p, cid="silverstone": fs.tell(r, l_, p, _match_team, _plain, cid)       # noqa: E731
R, L, P = fs.sample_race()
s = tell(R, L, P)

# ------------------------------------------------------------------ working it out
won = R[0]["Driver"]["code"]
check("the winner, and where from: %s from %s" % (s.winner.code, fs.nth(s.winner.grid)), s.winner.code == won and s.winner.grid == int(R[0]["grid"]))
check("somebody leads every lap, one after another", [n for _, a, b in s.leads for n in range(a, b + 1)] == list(range(1, 53)))
check("...the one Jolpica has first on each", all(L[n - 1]["Timings"][0]["driverId"] == x.name.lower() for x, a, b in s.leads for n in range(a, b + 1)))
check("the pass that won it: %s on lap %d" % (s.passed[2].code, s.passed[0]), s.passed[2] is s.winner and s.passed[0] == s.leads[-1][1] and s.passed[1] is s.leads[-2][0])
n = s.passed[0]
check("...not when either had just been in the pits", tell(R, L, P + [{"driverId": s.passed[1].name.lower(), "lap": str(n)}]).passed is None
      and tell(R, L, P + [{"driverId": s.winner.name.lower(), "lap": str(n - 1)}]).passed is None)
check("...nor when the pit stops aren't known", tell(R, L, []).passed is None)
most = max(int(r["grid"]) - int(r["position"]) for r in R)
check("the biggest climb: %s, %d places" % (s.climber.name, most), s.climber.grid - s.climber.finish == most)
flat = copy.deepcopy(R)
for i, r in enumerate(flat):
    r["grid"] = str(i + 1)
check("...three places or it's not worth saying", tell(flat, L, P).climber is None)
check("the fastest lap: %s, lap %d, %.3f" % (s.fastest[0].code, s.fastest[1], s.fastest[2]), 85 < s.fastest[2] < 95)
check("1:27.335 is 87.335 seconds", abs(fs.seconds("1:27.335") - 87.335) < 1e-6 and fs.seconds("") == 0.0)
out = copy.deepcopy(R)
out[4].update(positionText="R", grid="0")
t = tell(out, L, P)
check("a retirement can't be the biggest climb, and the pit lane is the back of the grid", t.cars[4].finish == 0 and t.cars[4].grid == len(R) and t.climber is not t.cars[4])
check("half a race isn't a story", tell(R, L[:30], P) is None)
gap = copy.deepcopy(L)
gap[20]["Timings"] = gap[20]["Timings"][1:]
check("...nor one with a leader missing", tell(R, gap, P) is None)
check("...nor nothing at all", tell(R, [], []) is None and tell([], [], []) is None)
line = [x.at[k] for x in [s.winner] for k in range(53)]
check("one leader all the way", (lambda q: q.leads == [(q.winner, 1, 52)] and q.passed is None)(tell(R, [{"number": str(k), "Timings": [
    {"driverId": r["Driver"]["driverId"], "position": str(i + 1)} for i, r in enumerate(R)]} for k in range(1, 53)], P)))

# ------------------------------------------------------------------ the pictures
every = [(draw(k * secs), secs) for draw, secs, _ in fs.pages(s) for k in (0, 0.02, 0.4, 0.99)]
check("five pages, all 128 by 32 (%.0f s)" % sum(p[1] for p in fs.pages(s)), len(fs.pages(s)) == 5 and all(im.size == (128, 32) and im.mode == "RGB" for im, _ in every))
check("about 45 seconds", 38 <= sum(p[1] for p in fs.pages(s)) <= 48)
none = copy.copy(s)
none.passed = none.climber = none.fastest = None
check("what a race doesn't have is left out", len(fs.pages(none)) == 2)
far = copy.copy(s)
far.circuit = ""
check("a circuit there's no outline of: no fastest lap page", len(fs.pages(far)) == 4)
W1 = design.font("data_bold").width
for q in (s, tell(flat, L, P)):
    a, b = fs.chart(q, 5.0), fs.chart(q, 17.0)
    check("the chart grows, then says who won", a.tobytes() != b.tobytes() and design.c("HONOUR") in [b.getpixel((x, y)) for x in range(96, 128) for y in range(8, 16)])

# ------------------------------------------------------------------ the circuits
cs = f1draw.circuits()
check("%d circuits, 160 points each" % len(cs), len(cs) >= 30 and all(len(c["line"]) == 320 for c in cs.values()))
check("found by where they are", [f1draw.circuit(*x) for x in ((52.0786, -1.01694), ("26.0325", "50.5106"), (51.5, -0.1), (None, 3))] == ["silverstone", "bahrain", "", ""])
names = {"Bahrain International Circuit": "bahrain", "Circuit of the Americas": "austin", "Las Vegas Strip Circuit": "las-vegas", "Autodromo Nazionale Monza": "monza",
         "Autódromo José Carlos Pace": "interlagos", "Losail International Circuit": "lusail", "Sepang International Circuit": "sepang", "Circuit de Barcelona-Catalunya": "catalunya",
         "IFEMA Madrid": "madring", "Some New Circuit": "", "": ""}
check("...or by name, only when it's sure", all(f1draw.where(k) == v for k, v in names.items()))
credit = open(f1draw.FILE, encoding="utf-8").read(400)
check("F1DB is credited in the file, the README, the notices and the guide", "F1DB" in credit and "CC BY 4.0" in credit and all("F1DB" in open(os.path.join(os.path.dirname(HERE), p), encoding="utf-8").read()
      for p in ("README.md", "THIRD_PARTY_NOTICES.md", "scoreboard/guide.py")))


# ------------------------------------------------------------------ the board
def z(*a):
    t = datetime(*a, tzinfo=LON).astimezone(timezone.utc)
    return {"date": t.strftime("%Y-%m-%d"), "time": t.strftime("%H:%M:%SZ")}


GP = dict(z(2027, 7, 4, 15), season="2027", round="10", raceName="British Grand Prix", Circuit={"Location": {"lat": "52.0786", "long": "-1.01694"}},
          FirstPractice=z(2027, 7, 2, 12, 30), SprintQualifying=z(2027, 7, 2, 16, 30), Sprint=z(2027, 7, 3, 12), Qualifying=z(2027, 7, 3, 16))
NOW = [datetime(2027, 7, 1, 12, tzinfo=LON)]
HIDE = [False]
for r in R:
    r["points"] = "10"
TABLE = [{"round": "10", "DriverStandings": [dict(r, Constructors=[r["Constructor"]]) for r in R], "ConstructorStandings": [dict(r) for r in R]}]


class Http:
    """Jolpica with the whole weekend in it as it happens, all in one answer each."""

    def recall(self, url, params=None):
        return self.get_json(url)

    def get_json(self, url, ttl=60.0, params=None, **k):
        over = NOW[0] >= datetime(2027, 7, 4, 17, 30, tzinfo=LON)
        what = url.rsplit("/", 1)[-1]
        if "openf1" in url:
            return None
        if what == "races.json":
            races = [GP]
        elif what == "qualifying.json":
            races = [dict(GP, QualifyingResults=[dict(r, position=r["grid"]) for r in sorted(R, key=lambda r: int(r["grid"]))])]
        elif not over:
            return {"MRData": {"total": "0", "RaceTable": {"Races": []}, "StandingsTable": {"StandingsLists": []}}}
        elif "Standings" in what:
            return {"MRData": {"StandingsTable": {"StandingsLists": TABLE}}}
        else:
            races = [dict(GP, Results=R, Laps=L, PitStops=P)]
        return {"MRData": {"total": "99", "RaceTable": {"Races": races}}}


def ev(state="pre", rows=()):
    return {"events": [{"name": "Qatar Airways British Grand Prix", "circuit": {"fullName": "Silverstone Circuit"}, "competitions": [
        {"type": {"abbreviation": "Race"}, "date": "2027-07-04T14:00Z", "status": {"type": {"state": state}}, "competitors": list(rows)}]}]}


EV = [ev()]
ctx = NS(clock=NS(now=lambda: NOW[0], local=lambda d: d.astimezone(LON)), http=Http(), espn=NS(leaderboard=lambda lg: EV[0]), logos=NS(get=lambda *a, **k: None),
         golf_players=[], spoiler=lambda: HIDE[0], width=128, height=32, cfg={})


def board(**cfg):
    return LeaderboardBoard(dict({"type": "leaderboard", "league": "f1", "layout": "tower", "raceWeek": False}, **cfg), ctx)


b = board()
NOW[0] = datetime(2027, 7, 2, 13, tzinfo=LON)
sc = b.scenes()
wk = f1weekend.F1Weekend(ctx)
title = b._redesign()[0]
first = lambda x: (x.draw(0) if isinstance(x, Live) else x.first_frame(128, 32) if hasattr(x, "first_frame") else x.image).convert("RGB").tobytes()        # noqa: E731
check("Friday: the title page, then a page a day (%d scenes)" % len(sc), first(sc[0]) == first(title) and [x.duration for x in sc[1:4]] == [f1weekend.DAY] * 3 and len(sc) == 4)
days = wk.session_frames(GP)
check("FRI, SAT and SUN", len(days) == 3)
YOU, INK, QUIET = design.c("YOU"), design.c("INK"), design.c("QUIET")
inks = lambda im, box_: {im.convert("RGB").getpixel((x, y)) for x in range(box_[0], box_[2]) for y in range(box_[1], box_[3])} - {(0, 0, 0)}               # noqa: E731
check("...the race day in yellow, the others white", inks(days[0], (0, 7, 40, 24)) == {INK} and inks(days[2], (0, 7, 40, 24)) == {YOU})
NOW[0] = datetime(2027, 7, 3, 9, tzinfo=LON)
check("...and grey once it's over", inks(wk.session_frames(GP)[0], (0, 0, 126, 27)) == {QUIET})
check("Saturday night: the grid as well", (NOW.__setitem__(0, datetime(2027, 7, 3, 20, tzinfo=LON)) or len(b.scenes())) == 1 + 3 + 3)
rows = [{"order": i + 1, "athlete": {"shortName": "X. " + r["Driver"]["familyName"]}} for i, r in enumerate(R)]
EV[0], NOW[0] = ev("post", rows), datetime(2027, 7, 4, 18, 30, tzinfo=LON)
sc = b.scenes()
kinds = [type(x).__name__ for x in sc]
check("Sunday evening: the title, the story, then the standings and the tower: %s" % kinds, first(sc[0]) == first(b._redesign()[0]) and kinds[-1] not in ("Live", "Static"))
check("...the story in full", kinds[1:6] == ["Live"] * 5 and [x.duration for x in sc[1:6]] == [p[1] for p in fs.pages(s)])
check("...no session times or grid any more", sum(isinstance(x, Static) and x.duration == f1weekend.DAY for x in sc) == 0)
check("...and the slide from the title page to the tower isn't left in the middle", not any(isinstance(x, SlideUp) for x in sc))
NOW[0] += timedelta(minutes=10)
check("ten minutes later: not again", len(b.scenes()) == len(sc) - 5)
NOW[0] += timedelta(minutes=55)
check("an hour later: again", len(b.scenes()) == len(sc))
HIDE[0] = True
NOW[0] += timedelta(hours=2)
check("scores hidden: it waits", len(b.scenes()) == len(sc) - 5)
HIDE[0] = False
check("...and comes when they're back", len(b.scenes()) == len(sc))
check("switched off", len(board(raceStory=False).scenes()) == len(sc) - 5)
EV[0], NOW[0] = ev(), datetime(2027, 7, 6, 12, tzinfo=LON)
check("Tuesday: only the title page", len(b.scenes()) == 1)

# ------------------------------------------------------------------ test card T16
app = NS(display=NS(width=128, height=32), ctx=ctx, cfg={}, clock=ctx.clock)
check("T16 is on the Colours page", "t16" in testcards.CARDS)
card = testcards.scene(app, "t16")
check("...and draws", all(im.size == (128, 32) for x in card.scenes for im in [x.draw(1.0) if isinstance(x, Live) else x.image]) if hasattr(card, "scenes") else True)
check("a bigger panel: in the middle", all(x.draw(2.0).size == (128, 64) for x in fs.scenes(s, 128, 64)))

print("all good" if good else "PROBLEMS")
sys.exit(0 if good else 1)
